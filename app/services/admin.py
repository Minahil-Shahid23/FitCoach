"""Everything only administrators may do (spec 8.10)."""

from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import Date, cast, func, or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import clock
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import ApiError, not_found
from app.db.models.engagement import FeedbackRating
from app.db.models.identity import User
from app.db.models.ops import AuditLog, DatasetUpload, RetrainJob
from app.db.models.workout import ModelVersion, RepRecord, WorkoutSession
from app.repositories import exercises as exercise_repo
from app.repositories import sessions as session_repo
from app.repositories import users as users_repo
from app.services import audit, metrics, uploads
from app.services import sessions as session_service

MODEL_TYPES = (".h5", ".keras")
DATASET_TYPES = (".csv", ".zip", ".npz", ".json")


async def _page(db: AsyncSession, model, where: list, offset: int, limit: int) -> tuple[list, int]:
    """Newest first."""
    total = await db.scalar(select(func.count(model.id)).where(*where))
    query = select(model).where(*where).order_by(model.id.desc()).offset(offset).limit(limit)
    return list(await db.scalars(query)), total or 0


async def list_users(db, search, role, is_active, offset, limit) -> tuple[list, int]:
    where = []
    if search:
        # autoescape keeps % and _ typed by the admin from acting as wildcards.
        where.append(
            or_(
                User.email.icontains(search, autoescape=True),
                User.name.icontains(search, autoescape=True),
            )
        )
    if role:
        where.append(User.role == role)
    if is_active is not None:
        where.append(User.is_active == is_active)
    return await _page(db, User, where, offset, limit)


async def update_user(db: AsyncSession, admin: User, user_id: int, changes: dict) -> User:
    """Admins cannot demote or lock out themselves."""
    user = await db.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise not_found("User")
    if user.id == admin.id:
        raise ApiError(409, "cannot_change_self", "You cannot change your own role or status")
    for field in ("role", "is_active"):
        if changes.get(field) is not None:
            setattr(user, field, changes[field])
    if not user.is_active:
        await users_repo.revoke_refresh_tokens(db, user.id, utcnow())
    await db.commit()
    return user


async def audit_logs(db, user_id, action, date_from, date_to, offset, limit) -> tuple[list, int]:
    where = []
    utc = clock.zone("UTC")
    if user_id is not None:
        where.append(AuditLog.user_id == user_id)
    if action:
        where.append(AuditLog.action == action)
    if date_from:
        where.append(AuditLog.created_at >= clock.day_start(date_from, utc))
    if date_to:
        where.append(AuditLog.created_at < clock.day_start(date_to + timedelta(days=1), utc))
    return await _page(db, AuditLog, where, offset, limit)


async def stats(db: AsyncSession) -> dict:
    day = cast(func.timezone("UTC", WorkoutSession.started_at), Date)
    since: datetime = utcnow() - timedelta(days=30)
    per_day: list[tuple[date, int]] = list(
        await db.execute(
            select(day, func.count()).where(WorkoutSession.started_at >= since)
            .group_by(day).order_by(day)
        )
    )  # fmt: skip
    users, active = (
        await db.execute(
            select(func.count(), func.count().filter(User.is_active)).where(
                User.deleted_at.is_(None)
            )
        )
    ).one()
    p50, p95 = (
        await db.execute(
            select(func.avg(WorkoutSession.latency_p50_ms), func.avg(WorkoutSession.latency_p95_ms))
        )
    ).one()
    ratings, helpful = (
        await db.execute(
            select(func.count(), func.count().filter(FeedbackRating.helpful)).select_from(
                FeedbackRating
            )
        )
    ).one()
    score = await db.scalar(select(func.avg(RepRecord.quality_score)))
    return {
        "users": users,
        "active_users": active,
        "sessions": await db.scalar(select(func.count(WorkoutSession.id))),
        "sessions_per_day": [{"date": d, "sessions": n} for d, n in per_day],
        "reps": await db.scalar(select(func.count(RepRecord.id))),
        "average_score": metrics.mean([score]),
        "average_latency_p50_ms": metrics.mean([p50]),
        "average_latency_p95_ms": metrics.mean([p95]),
        "thumbs_up_rate": round(helpful / ratings, 3) if ratings else None,
    }


async def read_session(db: AsyncSession, admin: User, session_id: int, ip: str) -> dict:
    """Another person's workout. The read is written to the audit log."""
    session = await db.get(WorkoutSession, session_id)
    if session is None:
        raise not_found("Session")
    audit.record(
        db, "admin_read_session", admin.id, ip, "workout_sessions", session_id,
        {"owner_user_id": session.user_id},
    )  # fmt: skip
    await db.commit()
    sets = await session_repo.sets_with_reps(db, session_id)
    return session_service.session_dict(session, sets) | {
        "user_id": session.user_id,
        "sets": [session_service.set_dict(s) | {"reps": s.reps} for s in sets],
    }


async def list_models(db, offset, limit) -> tuple[list, int]:
    return await _page(db, ModelVersion, [], offset, limit)


async def register_model(
    db: AsyncSession, admin_id: int, kind: str, slug: str | None, version: str, file
) -> ModelVersion:
    """Save the file under MODELS_DIR/uploads and record it. It is not active yet."""
    if (kind == "form") != bool(slug):
        raise ApiError(422, "validation_error", "exercise_slug is required for form models only")
    exercise = await exercise_repo.get_by_slug(db, slug) if slug else None
    if slug and exercise is None:
        raise not_found("Exercise")
    name = uploads.safe_filename(file.filename, MODEL_TYPES)
    path, _, sha = await uploads.save(file, Path(get_settings().MODELS_DIR) / "uploads", name)
    row = ModelVersion(
        kind=kind,
        exercise_id=exercise.id if exercise else None,
        version=version,
        file_path=str(path),
        sha256=sha,
        metrics={},
        is_active=False,
        uploaded_by=admin_id,
    )
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def activate_model(db: AsyncSession, model_id: int) -> ModelVersion:
    """Make this the only active version for its kind and exercise."""
    row = await db.get(ModelVersion, model_id)
    if row is None:
        raise not_found("Model version")
    same = ModelVersion.exercise_id.is_not_distinct_from(row.exercise_id)
    await db.execute(
        update(ModelVersion).where(ModelVersion.kind == row.kind, same).values(is_active=False)
    )
    row.is_active = True
    try:
        await db.commit()
    except IntegrityError as error:  # someone else activated one at the same moment
        await db.rollback()
        raise ApiError(409, "activation_conflict", "Try again") from error
    return row


async def add_dataset(db: AsyncSession, admin_id: int, file) -> DatasetUpload:
    name = uploads.safe_filename(file.filename, DATASET_TYPES)
    path, size, _ = await uploads.save(file, Path(get_settings().DATASETS_DIR), name)
    row = DatasetUpload(filename=name, path=str(path), size_bytes=size, uploaded_by=admin_id)
    db.add(row)
    await db.commit()
    await db.refresh(row)
    return row


async def request_retrain(db: AsyncSession, admin_id: int, params: dict) -> RetrainJob:
    """Only records the request; nothing trains inside the backend."""
    job = RetrainJob(status="queued", params=params, requested_by=admin_id)
    db.add(job)
    await db.commit()
    await db.refresh(job)
    return job
