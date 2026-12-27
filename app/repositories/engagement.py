"""Queries about goals, achievements and notifications."""

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.engagement import Achievement, Goal, Notification, UserAchievement


async def goals(db: AsyncSession, user_id: int, offset: int = 0, limit: int | None = None) -> list:
    query = select(Goal).where(Goal.user_id == user_id).order_by(Goal.id.desc())
    return list(await db.scalars(query.offset(offset).limit(limit)))


async def count_goals(db: AsyncSession, user_id: int) -> int:
    return await db.scalar(select(func.count(Goal.id)).where(Goal.user_id == user_id)) or 0


async def active_goals(db: AsyncSession, user_id: int | None = None) -> list[Goal]:
    query = select(Goal).where(Goal.status == "active")
    if user_id is not None:
        query = query.where(Goal.user_id == user_id)
    return list(await db.scalars(query))


async def get_goal(db: AsyncSession, goal_id: int, user_id: int) -> Goal | None:
    return await db.scalar(select(Goal).where(Goal.id == goal_id, Goal.user_id == user_id))


async def achievements(db: AsyncSession) -> list[Achievement]:
    return list(await db.scalars(select(Achievement).order_by(Achievement.id)))


async def earned(db: AsyncSession, user_id: int) -> list[UserAchievement]:
    return list(await db.scalars(select(UserAchievement).where(UserAchievement.user_id == user_id)))


async def award(db: AsyncSession, **values) -> bool:
    """False if the user already had it, so nothing is ever awarded twice."""
    statement = (
        insert(UserAchievement)
        .values(**values)
        .on_conflict_do_nothing(index_elements=["user_id", "achievement_id"])
        .returning(UserAchievement.id)
    )
    return await db.scalar(statement) is not None


async def achievements_of_session(db: AsyncSession, session_id: int) -> list[str]:
    query = (
        select(Achievement.name)
        .join(UserAchievement, UserAchievement.achievement_id == Achievement.id)
        .where(UserAchievement.session_id == session_id)
        .order_by(Achievement.id)
    )
    return list(await db.scalars(query))


async def goals_of_session(db: AsyncSession, session_id: int) -> list[int]:
    query = select(Goal.id).where(Goal.achieved_session_id == session_id).order_by(Goal.id)
    return list(await db.scalars(query))


async def notifications(
    db: AsyncSession, user_id: int, unread_only: bool, offset: int, limit: int
) -> tuple[list[Notification], int]:
    where = [Notification.user_id == user_id]
    if unread_only:
        where.append(Notification.is_read.is_(False))
    total = await db.scalar(select(func.count(Notification.id)).where(*where))
    query = select(Notification).where(*where).order_by(Notification.id.desc())
    return list(await db.scalars(query.offset(offset).limit(limit))), total or 0


async def get_notification(
    db: AsyncSession, notification_id: int, user_id: int
) -> Notification | None:
    query = select(Notification).where(
        Notification.id == notification_id, Notification.user_id == user_id
    )
    return await db.scalar(query)


async def mark_all_read(db: AsyncSession, user_id: int) -> None:
    await db.execute(
        update(Notification).where(Notification.user_id == user_id).values(is_read=True)
    )
