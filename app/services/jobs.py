"""Scheduled work (spec 10.5). Each function takes a database session so tests can call it."""

from datetime import datetime, timedelta

from anyio import to_thread
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import clock
from app.core.clock import utcnow
from app.core.config import get_settings
from app.db.models.engagement import Notification
from app.db.models.identity import User, UserProfile
from app.db.models.workout import RepRecord
from app.integrations.email import get_email_sender
from app.repositories import engagement as repo
from app.services import account, dashboard, goals, notifications, sessions


async def finalize_stale(db: AsyncSession) -> int:
    return await sessions.finalize_stale(db)


async def _already_sent(db: AsyncSession, user_id: int, kind: str, since: datetime) -> bool:
    query = select(Notification.id).where(
        Notification.user_id == user_id, Notification.type == kind, Notification.created_at >= since
    )
    return await db.scalar(query.limit(1)) is not None


async def send_reminders(db: AsyncSession, now: datetime | None = None) -> int:
    """Users whose reminder time is this minute in their own time zone, once per day."""
    now = now or utcnow()
    query = (
        select(User)
        .join(UserProfile, UserProfile.user_id == User.id)
        .where(
            User.is_active,
            User.deleted_at.is_(None),
            UserProfile.reminder_enabled,
            UserProfile.reminder_time.is_not(None),
        )
    )
    mail = []
    for user in await db.scalars(query):
        tz = clock.zone(user.profile.timezone)
        local = now.astimezone(tz)
        wanted = user.profile.reminder_time
        if (local.hour, local.minute) != (wanted.hour, wanted.minute):
            continue
        if await _already_sent(db, user.id, "reminder", clock.day_start(local.date(), tz)):
            continue
        text = "It is time for your workout."
        notifications.notify(db, user.id, "reminder", "Workout reminder", text)
        mail.append((user.email, "FitCoach workout reminder", text))
    await db.commit()
    sender = get_email_sender()
    for message in mail:
        await to_thread.run_sync(sender.send, *message)
    return len(mail)


async def expire_goals(db: AsyncSession) -> int:
    expired = 0
    for goal in await repo.active_goals(db):
        user = await db.get(User, goal.user_id)
        if goals.is_expired(goal, dashboard.Scope.of(user).today()):
            goal.status = "expired"
            expired += 1
    await db.commit()
    return expired


async def drop_old_rep_detail(db: AsyncSession) -> int:
    """Scores are kept for ever; joint angle curves only for the retention period."""
    cutoff = utcnow() - timedelta(days=get_settings().REP_DETAIL_RETENTION_DAYS)
    has_detail = or_(
        RepRecord.angle_trajectory.is_not(None), RepRecord.attention_weights.is_not(None)
    )
    result = await db.execute(
        update(RepRecord)
        .where(RepRecord.recorded_at < cutoff, has_detail)
        .values(angle_trajectory=None, attention_weights=None)
    )
    await db.commit()
    return result.rowcount


async def nightly(db: AsyncSession) -> None:
    await expire_goals(db)
    await drop_old_rep_detail(db)
    await account.hard_delete_expired(db)


async def weekly_reports(db: AsyncSession) -> int:
    """A notification for everyone who trained in the last two weeks."""
    sent = 0
    for user in await db.scalars(select(User).where(User.is_active, User.deleted_at.is_(None))):
        report = await dashboard.weekly_report(db, dashboard.Scope.of(user))
        current, previous = report["current"], report["previous"]
        if not current["sessions"] and not previous["sessions"]:
            continue
        if await _already_sent(db, user.id, "weekly_report", utcnow() - timedelta(days=6)):
            continue
        score = current["average_score"]
        body = (
            f"{current['sessions']} sessions and {current['reps']} reps in the last 7 days"
            f" (the week before: {previous['sessions']} and {previous['reps']})."
            + (f" Average score {score:.0f}." if score is not None else "")
        )
        notifications.notify(db, user.id, "weekly_report", "Your week", body)
        sent += 1
    await db.commit()
    return sent
