"""Database work needed by a live WebSocket workout. Each function uses its own short session."""

from pydantic import BaseModel
from sqlalchemy import update

from app.analyzers.base import ExerciseConfig
from app.analyzers.schemas import Cue
from app.core.clock import utcnow
from app.core.security import decode_access_token
from app.db.models.exercise import ExerciseType
from app.db.models.workout import WorkoutSession
from app.db.session import session_factory
from app.repositories import sessions as repo
from app.repositories import users as users_repo
from app.services import sessions as session_service


class LiveContext(BaseModel):
    """What a connection needs to analyse the current set."""

    set_id: int
    set_number: int
    exercise: ExerciseConfig
    cue_ids: dict[str, int]  # formatted message -> cue id
    last_rep_number: int
    status: str


async def authenticate(token: str) -> int | None:
    """User id for a valid token of an active account."""
    user_id = decode_access_token(token)
    if user_id is None:
        return None
    async with session_factory() as db:
        return user_id if await users_repo.get_active(db, user_id) else None


async def check_session(user_id: int, session_id: int) -> str:
    """'ok', 'missing' (unknown or someone else's) or 'closed' (finished or too old)."""
    async with session_factory() as db:
        session = await repo.get_owned(db, session_id, user_id)
        if session is None:
            return "missing"
        return "ok" if session_service.is_resumable(session, utcnow()) else "closed"


def build_config(exercise: ExerciseType) -> tuple[ExerciseConfig, dict[str, int]]:
    """The analyzer's view of an exercise, and a map from shown message back to cue id."""
    cues, ids, measurable = [], {}, {}
    for row in exercise.cues:
        if not row.is_active:
            continue
        cue = Cue(joint=row.joint, phase=row.phase, message=row.message, severity=row.severity)
        cues.append(cue)
        if row.measurable:
            measurable[row.code] = cue.model_dump()
        for side in ("left", "right"):
            ids[row.message.replace("{side}", side)] = row.id
    config = ExerciseConfig(
        slug=exercise.slug,
        name=exercise.name,
        joints=exercise.joints,
        reference_angles=exercise.reference_angles,
        rep_config=exercise.rep_config,
        # The real analyzer needs to know which message belongs to which detectable problem.
        ml_config=exercise.ml_config | {"measurable_cues": measurable},
        cues=cues,
    )
    return config, ids


async def activate(session_id: int) -> LiveContext:
    """Load the current set. An interrupted session becomes active again."""
    async with session_factory() as db:
        session = await repo.get_locked(db, session_id)
        assert session is not None
        if session.status == "interrupted":
            session.status = "active"
        session.last_heartbeat_at = utcnow()
        current = await repo.current_set(db, session_id)
        assert current is not None
        config, cue_ids = build_config(current.exercise)
        context = LiveContext(
            set_id=current.id,
            set_number=current.set_number,
            exercise=config,
            cue_ids=cue_ids,
            last_rep_number=await repo.last_rep_number(db, current.id),
            status=session.status,
        )
        await db.commit()
        return context


async def _update_session(session_id: int, only_open: bool, **values) -> None:
    statement = update(WorkoutSession).where(WorkoutSession.id == session_id)
    if only_open:
        statement = statement.where(WorkoutSession.status != "completed")
    async with session_factory() as db:
        await db.execute(statement.values(**values))
        await db.commit()


async def heartbeat(session_id: int) -> None:
    await _update_session(session_id, True, last_heartbeat_at=utcnow())


async def mark_interrupted(session_id: int) -> None:
    await _update_session(session_id, True, status="interrupted")


async def save_latency(session_id: int, p50: float, p95: float) -> None:
    await _update_session(session_id, False, latency_p50_ms=p50, latency_p95_ms=p95)
