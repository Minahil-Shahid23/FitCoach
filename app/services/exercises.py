"""Exercise catalog rules (spec 8.3 and the admin exercise routes)."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError, not_found
from app.db.models.exercise import CueDef, ExerciseType
from app.repositories import exercises as repo


def summary(exercise: ExerciseType) -> dict:
    """List row. The two flags are derived from ml_config so they cannot drift from it."""
    ml = exercise.ml_config or {}
    return {
        "id": exercise.id,
        "slug": exercise.slug,
        "name": exercise.name,
        "difficulty": exercise.difficulty,
        "target_muscles": exercise.target_muscles,
        "supports_recognition": ml.get("classifier_index") is not None,
        "experimental": bool(ml.get("experimental", False)),
    }


def detail(exercise: ExerciseType) -> dict:
    """Detail view with the active cues and the mistakes they describe."""
    cues = [c for c in exercise.cues if c.is_active]
    mistakes = [c.message.replace("{side} ", "") for c in cues if c.severity != "info"]
    return summary(exercise) | {
        "description": exercise.description,
        "met_value": exercise.met_value,
        "joints": exercise.joints,
        "cues": cues,
        "common_mistakes": list(dict.fromkeys(mistakes)),
    }


async def list_exercises(db: AsyncSession, offset: int, limit: int) -> tuple[list[dict], int]:
    """Active exercises only."""
    rows, total = await repo.list_active(db, offset, limit)
    return [summary(e) for e in rows], total


async def get_detail(db: AsyncSession, slug: str) -> dict:
    """404 for unknown or deactivated exercises."""
    exercise = await repo.get_by_slug(db, slug)
    if exercise is None or not exercise.is_active:
        raise not_found("Exercise")
    return detail(exercise)


async def _commit_unique(db: AsyncSession, code: str, message: str) -> None:
    try:
        await db.commit()
    except IntegrityError as error:
        await db.rollback()
        raise ApiError(409, code, message) from error


async def create_exercise(db: AsyncSession, data: dict) -> ExerciseType:
    """Add an exercise; the slug must be new."""
    exercise = ExerciseType(**data)
    db.add(exercise)
    await _commit_unique(db, "slug_exists", "An exercise with this slug already exists")
    await db.refresh(exercise, ["created_at", "updated_at", "is_active", "cues"])
    return exercise


async def _existing(db: AsyncSession, exercise_id: int) -> ExerciseType:
    exercise = await repo.get(db, exercise_id)
    if exercise is None:
        raise not_found("Exercise")
    return exercise


async def update_exercise(db: AsyncSession, exercise_id: int, changes: dict) -> ExerciseType:
    """Change the sent fields."""
    exercise = await _existing(db, exercise_id)
    for field, value in changes.items():
        setattr(exercise, field, value)
    await db.commit()
    await db.refresh(exercise)
    return exercise


async def deactivate_exercise(db: AsyncSession, exercise_id: int) -> None:
    """Exercises are never removed, because workout history points at them."""
    exercise = await _existing(db, exercise_id)
    exercise.is_active = False
    await db.commit()


async def add_cue(db: AsyncSession, exercise_id: int, data: dict) -> CueDef:
    """Add a cue to an exercise."""
    await _existing(db, exercise_id)
    cue = CueDef(exercise_id=exercise_id, **data)
    db.add(cue)
    await _commit_unique(db, "cue_exists", "This cue already exists for the exercise")
    await db.refresh(cue)
    return cue


async def _existing_cue(db: AsyncSession, cue_id: int) -> CueDef:
    cue = await repo.get_cue(db, cue_id)
    if cue is None:
        raise not_found("Cue")
    return cue


async def update_cue(db: AsyncSession, cue_id: int, changes: dict) -> CueDef:
    """Change the sent fields."""
    cue = await _existing_cue(db, cue_id)
    for field, value in changes.items():
        setattr(cue, field, value)
    await db.commit()
    await db.refresh(cue)
    return cue


async def delete_cue(db: AsyncSession, cue_id: int) -> None:
    """Remove a cue. Stored feedback keeps its own copy of the message."""
    await db.delete(await _existing_cue(db, cue_id))
    await db.commit()
