"""Keep the model_versions table in step with the model files the server loaded."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.exercise import ExerciseType
from app.db.models.workout import ModelVersion

CLASSIFIER = "classifier"


async def _keys(db: AsyncSession) -> dict[str, int | None]:
    """Store key -> exercise id (None for the classifier)."""
    keys: dict[str, int | None] = {CLASSIFIER: None}
    for exercise in await db.scalars(select(ExerciseType)):
        keys[exercise.ml_config["form_model_file"]] = exercise.id
    return keys


async def active_paths(db: AsyncSession) -> dict[str, str]:
    """Files of the versions marked active, which may be uploads by an administrator."""
    by_id = {(("form", i) if i else (CLASSIFIER, None)): k for k, i in (await _keys(db)).items()}
    paths = {}
    for row in await db.scalars(select(ModelVersion).where(ModelVersion.is_active)):
        if key := by_id.get((row.kind, row.exercise_id)):
            paths[key] = row.file_path
    return paths


async def register(db: AsyncSession, files: dict) -> int:
    """Add a row for every loaded file not yet known. It becomes active if nothing else is."""
    keys = await _keys(db)
    added = 0
    for key, (path, sha) in files.items():
        if key not in keys:
            continue
        exercise_id = keys[key]
        kind = "form" if exercise_id else CLASSIFIER
        same = [
            ModelVersion.kind == kind,
            ModelVersion.exercise_id.is_not_distinct_from(exercise_id),
        ]
        if await db.scalar(select(ModelVersion.id).where(*same, ModelVersion.sha256 == sha)):
            continue
        has_active = await db.scalar(
            select(ModelVersion.id).where(*same, ModelVersion.is_active).limit(1)
        )
        db.add(
            ModelVersion(
                kind=kind,
                exercise_id=exercise_id,
                version=sha[:12],
                file_path=str(path),
                sha256=sha,
                metrics={},
                is_active=has_active is None,
            )
        )
        await db.flush()
        added += 1
    await db.commit()
    return added
