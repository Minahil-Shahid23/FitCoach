"""A user's right to get a copy of their data, and to have it removed."""

from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload, undefer

from app.core.clock import utcnow
from app.db.models.engagement import ChatMessage, FeedbackRating, Goal
from app.db.models.identity import User
from app.db.models.workout import ExerciseSet, RepRecord, WorkoutPlan, WorkoutSession
from app.services import audit, plans

DELETE_AFTER_DAYS = 30


def _fields(row: object, *names: str) -> dict:
    return {name: getattr(row, name) for name in names}


async def export(db: AsyncSession, user: User, ip: str) -> dict:
    """Everything about the user as JSON. No passwords or tokens."""
    query = (
        select(WorkoutSession)
        .where(WorkoutSession.user_id == user.id)
        .options(
            selectinload(WorkoutSession.sets)
            .selectinload(ExerciseSet.reps)
            .options(
                selectinload(RepRecord.feedback),
                undefer(RepRecord.angle_trajectory),
                undefer(RepRecord.attention_weights),
            )
        )
        .order_by(WorkoutSession.id)
        .execution_options(populate_existing=True)
    )
    sessions = [
        _fields(
            s,
            "id",
            "status",
            "started_at",
            "ended_at",
            "total_reps",
            "avg_quality_score",
            "duration_s",
            "calories_est",
            "notes",
        )  # fmt: skip
        | {
            "sets": [
                _fields(e, "set_number", "target_reps", "reps_done", "avg_score", "fatigue_index")
                | {
                    "exercise": e.exercise.slug,
                    "reps": [
                        _fields(
                            r,
                            "rep_number",
                            "quality_score",
                            "is_correct",
                            "duration_ms",
                            "eccentric_ms",
                            "concentric_ms",
                            "range_of_motion_deg",
                            "left_right_asymmetry_deg",
                            "angle_trajectory",
                            "attention_weights",
                            "recorded_at",
                        )  # fmt: skip
                        | {
                            "feedback": [
                                _fields(f, "joint", "phase", "message", "severity")
                                for f in r.feedback
                            ]
                        }
                        for r in e.reps
                    ],
                }
                for e in s.sets
            ]
        }
        for s in await db.scalars(query)
    ]

    async def rows(model):
        return await db.scalars(select(model).where(model.user_id == user.id).order_by(model.id))

    profile = user.profile
    data = {
        "exported_at": utcnow(),
        "user": _fields(user, "id", "email", "name", "role", "created_at"),
        "profile": _fields(
            profile,
            "date_of_birth",
            "sex",
            "height_cm",
            "weight_kg",
            "fitness_level",
            "timezone",
            "reminder_enabled",
            "reminder_time",
            "units",
        )  # fmt: skip
        if profile
        else None,
        "sessions": sessions,
        "goals": [
            _fields(g, "type", "target_value", "period", "start_date", "end_date", "status")
            for g in await rows(Goal)
        ],
        "chat": [_fields(c, "role", "content", "created_at") for c in await rows(ChatMessage)],
        "feedback_ratings": [
            _fields(r, "feedback_id", "helpful") for r in await rows(FeedbackRating)
        ],
        "plans": [plans.plan_dict(p) for p in await rows(WorkoutPlan)],
    }
    audit.record(db, "data_export", user.id, ip, target_table="users", target_id=user.id)
    await db.commit()
    return data


async def hard_delete_expired(db: AsyncSession) -> int:
    """Permanently remove accounts deleted more than 30 days ago. The database cascades."""
    cutoff = utcnow() - timedelta(days=DELETE_AFTER_DAYS)
    ids = list(await db.scalars(select(User.id).where(User.deleted_at < cutoff)))
    for user_id in ids:
        audit.record(
            db, "account_hard_deleted", None, None, target_table="users", target_id=user_id
        )
    if ids:
        await db.execute(delete(User).where(User.id.in_(ids)))
    await db.commit()
    return len(ids)
