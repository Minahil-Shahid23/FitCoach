"""What happens after a session is finalized: goals, achievements, notifications."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.clock import utcnow
from app.db.models.identity import User
from app.repositories import engagement as repo
from app.services import achievements, dashboard, goals, notifications


async def after_session(db: AsyncSession, user_id: int, session_id: int) -> None:
    user = await db.get(User, user_id)
    assert user is not None

    for goal in await goals.reached(db, user):
        goal.status = "achieved"
        goal.achieved_at = utcnow()
        goal.achieved_session_id = session_id
        label = goal.type.replace("_", " ")
        notifications.notify(
            db, user_id, "goal_achieved", "Goal reached", f"You reached your {label} goal."
        )

    codes = await achievements.codes_for(db, dashboard.Scope.of(user))
    for item in await repo.achievements(db):
        if item.code not in codes:
            continue
        new = await repo.award(
            db,
            user_id=user_id,
            achievement_id=item.id,
            session_id=session_id,
            earned_at=utcnow(),
        )
        if new:
            notifications.notify(db, user_id, "achievement", item.name, item.description)
    await db.commit()


async def earned_in_session(db: AsyncSession, session_id: int) -> tuple[list[str], list[int]]:
    """Names of achievements and ids of goals completed by this session."""
    return (
        await repo.achievements_of_session(db, session_id),
        await repo.goals_of_session(db, session_id),
    )
