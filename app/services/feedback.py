"""Rating how useful a cue was."""

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.db.models.engagement import FeedbackRating
from app.db.models.workout import ExerciseSet, FeedbackEvent, RepRecord, WorkoutSession


async def rate(db: AsyncSession, user_id: int, feedback_id: int, helpful: bool) -> None:
    """Create or change the rating. Only for feedback from the user's own workouts."""
    own = await db.scalar(
        select(FeedbackEvent.id)
        .join(RepRecord, RepRecord.id == FeedbackEvent.rep_id)
        .join(ExerciseSet, ExerciseSet.id == RepRecord.set_id)
        .join(WorkoutSession, WorkoutSession.id == ExerciseSet.session_id)
        .where(FeedbackEvent.id == feedback_id, WorkoutSession.user_id == user_id)
    )
    if own is None:
        raise not_found("Feedback")
    statement = insert(FeedbackRating).values(
        feedback_id=feedback_id, user_id=user_id, helpful=helpful
    )
    await db.execute(
        statement.on_conflict_do_update(
            index_elements=["feedback_id", "user_id"], set_={"helpful": helpful}
        )
    )
    await db.commit()
