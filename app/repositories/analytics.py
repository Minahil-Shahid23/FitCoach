"""Read-only queries over completed workouts. Totals are then worked out in Python."""

from datetime import datetime

from sqlalchemy import Row, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.exercise import ExerciseType
from app.db.models.workout import (
    ExerciseSet,
    FeedbackEvent,
    RepRecord,
    WorkoutSession,
)


def _conditions(
    user_id: int, start: datetime | None, end: datetime | None, slug: str | None
) -> list:
    conditions = [WorkoutSession.user_id == user_id, WorkoutSession.status == "completed"]
    if start:
        conditions.append(WorkoutSession.started_at >= start)
    if end:
        conditions.append(WorkoutSession.started_at < end)
    if slug:
        conditions.append(ExerciseType.slug == slug)
    return conditions


def _from_sets(query):
    return (
        query.select_from(WorkoutSession)
        .join(ExerciseSet, ExerciseSet.session_id == WorkoutSession.id)
        .join(ExerciseType, ExerciseType.id == ExerciseSet.exercise_id)
    )


async def sessions(
    db: AsyncSession,
    user_id: int,
    start: datetime | None = None,
    end: datetime | None = None,
    slug: str | None = None,
) -> list[Row]:
    """Completed sessions, including those without reps."""
    query = select(
        WorkoutSession.id,
        WorkoutSession.started_at,
        WorkoutSession.total_reps,
        WorkoutSession.avg_quality_score,
        WorkoutSession.calories_est,
    )
    if slug:
        query = _from_sets(query).distinct()
    query = query.where(*_conditions(user_id, start, end, slug))
    return list(await db.execute(query.order_by(WorkoutSession.started_at)))


async def reps(
    db: AsyncSession,
    user_id: int,
    start: datetime | None = None,
    end: datetime | None = None,
    slug: str | None = None,
) -> list[Row]:
    """One row per rep with its session, set and exercise."""
    query = _from_sets(
        select(
            WorkoutSession.id.label("session_id"),
            WorkoutSession.started_at,
            ExerciseSet.id.label("set_id"),
            ExerciseSet.set_number,
            ExerciseSet.fatigue_index,
            ExerciseType.slug.label("exercise"),
            ExerciseType.met_value,
            RepRecord.id.label("rep_id"),
            RepRecord.rep_number,
            RepRecord.quality_score,
            RepRecord.is_correct,
            RepRecord.duration_ms,
            RepRecord.eccentric_ms,
            RepRecord.concentric_ms,
            RepRecord.range_of_motion_deg,
            RepRecord.left_right_asymmetry_deg,
        )
    ).join(RepRecord, RepRecord.set_id == ExerciseSet.id)
    query = query.where(*_conditions(user_id, start, end, slug)).order_by(
        WorkoutSession.started_at, ExerciseSet.set_number, RepRecord.rep_number
    )
    return list(await db.execute(query))


async def feedback(
    db: AsyncSession,
    user_id: int,
    start: datetime | None = None,
    end: datetime | None = None,
    slug: str | None = None,
) -> list[Row]:
    """One row per feedback event that reports a problem."""
    query = (
        _from_sets(
            select(
                ExerciseType.slug.label("exercise"),
                FeedbackEvent.joint,
                FeedbackEvent.phase,
                FeedbackEvent.message,
                RepRecord.id.label("rep_id"),
            )
        )
        .join(RepRecord, RepRecord.set_id == ExerciseSet.id)
        .join(FeedbackEvent, FeedbackEvent.rep_id == RepRecord.id)
        .where(*_conditions(user_id, start, end, slug), FeedbackEvent.severity != "info")
    )
    return list(await db.execute(query))
