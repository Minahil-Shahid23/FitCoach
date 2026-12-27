"""Queries about exercises and their cues."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.exercise import CueDef, ExerciseType


async def list_active(db: AsyncSession, offset: int, limit: int) -> tuple[list, int]:
    """One page of active exercises and the total number."""
    where = ExerciseType.is_active
    total = await db.scalar(select(func.count()).select_from(ExerciseType).where(where))
    query = select(ExerciseType).where(where).order_by(ExerciseType.id)
    rows = await db.scalars(query.offset(offset).limit(limit))
    return list(rows), total or 0


async def get_by_slug(db: AsyncSession, slug: str) -> ExerciseType | None:
    """Active or not: old sessions still refer to deactivated exercises."""
    return await db.scalar(select(ExerciseType).where(ExerciseType.slug == slug))


async def get(db: AsyncSession, exercise_id: int) -> ExerciseType | None:
    """By primary key."""
    return await db.get(ExerciseType, exercise_id)


async def get_cue(db: AsyncSession, cue_id: int) -> CueDef | None:
    """By primary key."""
    return await db.get(CueDef, cue_id)
