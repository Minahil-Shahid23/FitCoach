"""Queries about workout sessions, sets, reps and feedback."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, undefer

from app.db.models.workout import (
    OPEN_STATUSES,
    ExerciseSet,
    RepRecord,
    WorkoutSession,
)


async def get_owned(
    db: AsyncSession, session_id: int, user_id: int, lock: bool = False
) -> WorkoutSession | None:
    """A session only if it belongs to the user. lock=True serializes writers on this session."""
    query = select(WorkoutSession).where(
        WorkoutSession.id == session_id, WorkoutSession.user_id == user_id
    )
    if lock:
        query = query.with_for_update()
    return await db.scalar(query)


async def get_locked(db: AsyncSession, session_id: int) -> WorkoutSession | None:
    """By id, locked until commit. Only for trusted callers (writer task, jobs)."""
    query = select(WorkoutSession).where(WorkoutSession.id == session_id).with_for_update()
    return await db.scalar(query)


async def open_sessions(db: AsyncSession, user_id: int) -> list[WorkoutSession]:
    """Sessions that are not completed."""
    query = select(WorkoutSession).where(
        WorkoutSession.user_id == user_id, WorkoutSession.status.in_(OPEN_STATUSES)
    )
    return list(await db.scalars(query))


async def stale_sessions(db: AsyncSession, before: datetime) -> list[int]:
    """Ids of unfinished sessions silent since before the given moment."""
    query = select(WorkoutSession.id).where(
        WorkoutSession.status.in_(OPEN_STATUSES), WorkoutSession.last_heartbeat_at < before
    )
    return list(await db.scalars(query))


async def sets_with_reps(db: AsyncSession, session_id: int) -> list[ExerciseSet]:
    """Sets in order, each with its reps and their feedback (no trajectories)."""
    query = (
        select(ExerciseSet)
        .where(ExerciseSet.session_id == session_id)
        .options(selectinload(ExerciseSet.reps).selectinload(RepRecord.feedback))
        .order_by(ExerciseSet.set_number)
        .execution_options(populate_existing=True)
    )
    return list(await db.scalars(query))


async def current_set(db: AsyncSession, session_id: int) -> ExerciseSet | None:
    """The set with the highest number."""
    query = (
        select(ExerciseSet)
        .where(ExerciseSet.session_id == session_id)
        .order_by(ExerciseSet.set_number.desc())
        .limit(1)
    )
    return await db.scalar(query)


async def last_rep_number(db: AsyncSession, set_id: int) -> int:
    """Highest saved rep number in the set, 0 if none."""
    query = select(func.max(RepRecord.rep_number)).where(RepRecord.set_id == set_id)
    return await db.scalar(query) or 0


async def list_page(
    db: AsyncSession, conditions: list, offset: int, limit: int
) -> tuple[list[WorkoutSession], int]:
    """Newest first."""
    total = await db.scalar(select(func.count()).select_from(WorkoutSession).where(*conditions))
    query = (
        select(WorkoutSession)
        .where(*conditions)
        .options(selectinload(WorkoutSession.sets))
        .order_by(WorkoutSession.started_at.desc(), WorkoutSession.id.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(await db.scalars(query)), total or 0


async def rep_with_detail(db: AsyncSession, rep_id: int, user_id: int) -> RepRecord | None:
    """One rep including trajectories, only if it belongs to the user."""
    query = (
        select(RepRecord)
        .join(ExerciseSet, ExerciseSet.id == RepRecord.set_id)
        .join(WorkoutSession, WorkoutSession.id == ExerciseSet.session_id)
        .where(RepRecord.id == rep_id, WorkoutSession.user_id == user_id)
        .options(undefer(RepRecord.angle_trajectory), undefer(RepRecord.attention_weights))
    )
    return await db.scalar(query)
