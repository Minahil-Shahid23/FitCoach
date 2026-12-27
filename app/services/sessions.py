"""Workout session lifecycle and finalization (spec 8.4 and 10.1)."""

import logging
from collections import Counter
from datetime import date, datetime, timedelta

from sqlalchemy import exists
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.analyzers.schemas import RepEvent
from app.core import clock
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import ApiError, not_found
from app.db.models.exercise import ExerciseType
from app.db.models.identity import User
from app.db.models.workout import (
    OPEN_STATUSES,
    ExerciseSet,
    FeedbackEvent,
    RepRecord,
    WorkoutPlan,
    WorkoutSession,
)
from app.repositories import exercises as exercise_repo
from app.repositories import sessions as repo
from app.services import engagement, metrics

logger = logging.getLogger(__name__)


# --- helpers ---------------------------------------------------------------


def resume_deadline(now: datetime) -> datetime:
    """Sessions silent since before this moment can no longer be resumed."""
    return now - timedelta(minutes=get_settings().RESUME_WINDOW_MINUTES)


def is_resumable(session: WorkoutSession, now: datetime) -> bool:
    return session.status in OPEN_STATUSES and session.last_heartbeat_at >= resume_deadline(now)


def set_dict(row: ExerciseSet) -> dict:
    fields = ("id", "set_number", "target_reps", "reps_done", "avg_score", "fatigue_index")
    data = {name: getattr(row, name) for name in (*fields, "started_at", "ended_at")}
    return data | {"exercise": row.exercise.slug}


def session_dict(session: WorkoutSession, sets: list[ExerciseSet]) -> dict:
    fields = (
        "id", "status", "plan_id", "started_at", "ended_at", "total_reps",
        "avg_quality_score", "duration_s", "calories_est", "notes", "analyzer_name",
    )  # fmt: skip
    data = {name: getattr(session, name) for name in fields}
    return data | {"exercises": list(dict.fromkeys(s.exercise.slug for s in sets))}


async def owned(
    db: AsyncSession, session_id: int, user_id: int, lock: bool = False
) -> WorkoutSession:
    """404 for other people's sessions, so their existence is not revealed."""
    session = await repo.get_owned(db, session_id, user_id, lock)
    if session is None:
        raise not_found("Session")
    return session


async def _exercise(db: AsyncSession, slug: str) -> ExerciseType:
    exercise = await exercise_repo.get_by_slug(db, slug)
    if exercise is None or not exercise.is_active:
        raise not_found("Exercise")
    return exercise


def _require_status(session: WorkoutSession, allowed: tuple[str, ...]) -> None:
    if session.status not in allowed:
        raise ApiError(409, "invalid_session_state", f"Session is {session.status}")


def _new_set(session_id: int, exercise: ExerciseType, number: int, reps: int) -> ExerciseSet:
    return ExerciseSet(
        session_id=session_id,
        exercise=exercise,
        exercise_id=exercise.id,
        set_number=number,
        target_reps=reps,
        reps_done=0,
        started_at=utcnow(),
    )


# --- lifecycle -------------------------------------------------------------


async def start_session(
    db: AsyncSession, user: User, slug: str, target_reps: int, plan_id: int | None = None
) -> tuple[WorkoutSession, ExerciseSet]:
    """Create a session with its first set. Only one resumable session may exist per user."""
    exercise = await _exercise(db, slug)
    if plan_id is not None:
        plan = await db.get(WorkoutPlan, plan_id)
        if plan is None or plan.user_id != user.id:
            raise not_found("Plan")

    # Lock the user row so two simultaneous "start" requests cannot both succeed.
    await db.get(User, user.id, with_for_update=True)
    now = utcnow()
    stale = []
    for other in await repo.open_sessions(db, user.id):
        if other.status != "interrupted" and is_resumable(other, now):
            raise ApiError(
                409,
                "session_already_active",
                "You already have a workout in progress",
                {"session_id": other.id},
            )
        if not is_resumable(other, now):
            stale.append(other.id)

    session = WorkoutSession(
        user_id=user.id,
        plan_id=plan_id,
        status="active",
        started_at=now,
        last_heartbeat_at=now,
        total_reps=0,
        analyzer_name=get_settings().ANALYZER,
    )
    db.add(session)
    await db.flush()
    first = _new_set(session.id, exercise, 1, target_reps)
    db.add(first)
    await db.commit()
    for old_id in stale:
        await finalize(db, old_id)
    return session, first


async def add_set(
    db: AsyncSession, user_id: int, session_id: int, slug: str | None, target_reps: int | None
) -> ExerciseSet:
    """Close the current set and open the next one."""
    session = await owned(db, session_id, user_id, lock=True)
    _require_status(session, ("active", "paused"))
    previous = await repo.current_set(db, session.id)
    assert previous is not None, "every session is created with a set"
    exercise = await _exercise(db, slug) if slug else previous.exercise
    previous.ended_at = previous.ended_at or utcnow()
    new = _new_set(
        session.id, exercise, previous.set_number + 1, target_reps or previous.target_reps
    )
    db.add(new)
    session.last_heartbeat_at = utcnow()
    await db.commit()
    return new


async def pause(db: AsyncSession, user_id: int, session_id: int) -> WorkoutSession:
    session = await owned(db, session_id, user_id, lock=True)
    _require_status(session, ("active", "paused"))
    session.status = "paused"
    session.last_heartbeat_at = utcnow()
    await db.commit()
    return session


async def resume(db: AsyncSession, user_id: int, session_id: int) -> WorkoutSession:
    """Also brings back an interrupted session while the resume window is open."""
    session = await owned(db, session_id, user_id, lock=True)
    now = utcnow()
    if not is_resumable(session, now):
        raise ApiError(409, "invalid_session_state", "This session can no longer be resumed")
    session.status = "active"
    session.last_heartbeat_at = now
    await db.commit()
    return session


# --- saving reps -----------------------------------------------------------


async def save_rep(
    db: AsyncSession,
    session_id: int,
    set_id: int,
    rep: RepEvent,
    cue_ids: dict[str, int],
    frame_index: int | None,
) -> bool:
    """Store one rep and its feedback in one transaction. False if it was not stored.

    Nothing is stored for a finished session, and a repeated rep number is ignored.
    """
    session = await repo.get_locked(db, session_id)
    if session is None or session.status == "completed":
        return False
    exercise_set = await db.get(ExerciseSet, set_id)
    if exercise_set is None or exercise_set.session_id != session_id:
        return False

    threshold = get_settings().CORRECT_SCORE_THRESHOLD
    values = rep.model_dump(
        include={
            "rep_number",
            "quality_score",
            "duration_ms",
            "eccentric_ms",
            "concentric_ms",
            "range_of_motion_deg",
            "left_right_asymmetry_deg",
        }  # fmt: skip
    )
    statement = (
        insert(RepRecord)
        .values(
            **values,
            set_id=set_id,
            is_correct=metrics.is_correct(rep.is_correct, rep.quality_score, threshold),
            angle_trajectory=rep.angle_trajectory or None,
            attention_weights=rep.attention_weights or None,
            recorded_at=utcnow(),
        )
        .on_conflict_do_nothing(index_elements=["set_id", "rep_number"])
        .returning(RepRecord.id)
    )
    rep_id = await db.scalar(statement)
    if rep_id is None:
        await db.rollback()
        return False
    for cue in rep.cues:
        db.add(
            FeedbackEvent(
                rep_id=rep_id,
                cue_id=cue_ids.get(cue.message),
                joint=cue.joint,
                phase=cue.phase,
                frame_index=frame_index,
                attention_weight=cue.attention_weight,
                message=cue.message,
                severity=cue.severity,
            )
        )
    await db.flush()
    sets = await repo.sets_with_reps(db, session_id)
    current = next(s for s in sets if s.id == set_id)
    current.reps_done = len(current.reps)
    current.avg_score = metrics.mean(r.quality_score for r in current.reps)
    session.total_reps = sum(len(s.reps) for s in sets)
    await db.commit()
    return True


# --- finalization and summary ----------------------------------------------


async def finalize(db: AsyncSession, session_id: int) -> None:
    """Spec 10.1. Safe to call twice: a completed session is left as it is."""
    session = await repo.get_locked(db, session_id)
    if session is None or session.status == "completed":
        await db.commit()  # releases the row lock
        return
    sets = await repo.sets_with_reps(db, session_id)
    user = await db.get(User, session.user_id)
    assert user is not None
    weight = user.profile.weight_kg if user.profile else None

    now = utcnow()
    # An abandoned session ended when the client was last heard from, not when the job ran.
    ended = now if session.last_heartbeat_at >= resume_deadline(now) else session.last_heartbeat_at
    scores, burned, total = [], 0.0, 0
    for row in sets:
        row.ended_at = row.ended_at or max(ended, row.started_at)
        row.reps_done = len(row.reps)
        row.avg_score = metrics.mean(r.quality_score for r in row.reps)
        row.fatigue_index = metrics.fatigue_index([r.quality_score for r in row.reps])
        # Active time is the time spent in reps, which leaves out pauses and rest.
        active_ms = sum(r.duration_ms for r in row.reps)
        burned += metrics.calories(float(row.exercise.met_value), weight, active_ms)
        scores += [r.quality_score for r in row.reps]
        total += len(row.reps)
    session.status = "completed"
    session.ended_at = max(ended, session.started_at)
    session.duration_s = int((session.ended_at - session.started_at).total_seconds())
    session.total_reps = total
    session.avg_quality_score = metrics.mean(scores)
    session.calories_est = round(burned, 2)
    user_id = session.user_id
    await db.commit()

    try:
        await engagement.after_session(db, user_id, session_id)
    except Exception:  # the workout is already saved; goals must not break "stop"
        logger.exception("Post-session evaluation failed for session %s", session_id)
        await db.rollback()


async def stop(db: AsyncSession, user_id: int, session_id: int) -> dict:
    """Finalize and return the summary. Idempotent."""
    await owned(db, session_id, user_id)
    await finalize(db, session_id)
    return await summary(db, user_id, session_id)


async def finalize_stale(db: AsyncSession) -> int:
    """Close sessions nobody came back to within the resume window."""
    ids = await repo.stale_sessions(db, resume_deadline(utcnow()))
    await db.commit()
    for session_id in ids:
        await finalize(db, session_id)
    return len(ids)


async def summary(db: AsyncSession, user_id: int, session_id: int) -> dict:
    """The summary payload of spec 10.1."""
    session = await owned(db, session_id, user_id)
    await db.refresh(session)
    sets = await repo.sets_with_reps(db, session_id)
    reps = [(s.set_number, r) for s in sets for r in s.reps]
    errors = Counter(
        (f.joint, f.phase) for _, r in reps for f in r.feedback if f.severity != "info"
    )
    scored = [
        {"rep_id": r.id, "set_number": n, "rep_number": r.rep_number, "score": r.quality_score}
        for n, r in reps
        if r.quality_score is not None
    ]
    asymmetry = metrics.mean(r.left_right_asymmetry_deg for _, r in reps)
    achievements, goals = await engagement.earned_in_session(db, session_id)
    return {
        "session": session_dict(session, sets),
        "sets": [
            {
                "set_number": s.set_number,
                "exercise": s.exercise.slug,
                "reps": len(s.reps),
                "avg_score": s.avg_score,
                "fatigue_index": s.fatigue_index,
                "fatigued": metrics.is_fatigued(s.fatigue_index),
            }
            for s in sets
        ],
        "scores": [
            {"set_number": n, "rep_number": r.rep_number, "score": r.quality_score} for n, r in reps
        ],
        "top_errors": [
            {"joint": joint, "phase": phase, "count": count}
            for (joint, phase), count in errors.most_common(3)
        ],
        "best_rep": max(scored, key=lambda r: r["score"], default=None),
        "worst_rep": min(scored, key=lambda r: r["score"], default=None),
        "average_tempo": {
            name: metrics.mean(getattr(r, name) for _, r in reps)
            for name in ("eccentric_ms", "concentric_ms", "duration_ms")
        },
        "average_asymmetry_deg": asymmetry,
        "asymmetric": metrics.is_asymmetric(asymmetry),
        "calories_est": session.calories_est,
        "new_achievements": achievements,
        "goals_completed": goals,
    }


# --- reading and editing ---------------------------------------------------


async def detail(db: AsyncSession, user_id: int, session_id: int) -> dict:
    session = await owned(db, session_id, user_id)
    sets = await repo.sets_with_reps(db, session_id)
    return session_dict(session, sets) | {"sets": [set_dict(s) | {"reps": s.reps} for s in sets]}


def filters(
    tz_name: str | None,
    date_from: date | None = None,
    date_to: date | None = None,
    exercise_slug: str | None = None,
    status: str | None = None,
) -> list:
    """SQL conditions for the session list. Dates are calendar days in the user's time zone."""
    tz = clock.zone(tz_name)
    conditions = []
    if date_from:
        conditions.append(WorkoutSession.started_at >= clock.day_start(date_from, tz))
    if date_to:
        conditions.append(
            WorkoutSession.started_at < clock.day_start(date_to + timedelta(days=1), tz)
        )
    if exercise_slug:
        conditions.append(
            exists().where(
                ExerciseSet.session_id == WorkoutSession.id,
                ExerciseSet.exercise_id == ExerciseType.id,
                ExerciseType.slug == exercise_slug,
            )
        )
    if status:
        conditions.append(WorkoutSession.status == status)
    return conditions


async def list_sessions(
    db: AsyncSession, user_id: int, conditions: list, offset: int, limit: int
) -> tuple[list[dict], int]:
    """conditions come from filters()."""
    rows, total = await repo.list_page(
        db, [WorkoutSession.user_id == user_id, *conditions], offset, limit
    )
    return [session_dict(s, s.sets) for s in rows], total


async def set_notes(db: AsyncSession, user_id: int, session_id: int, notes: str | None) -> dict:
    session = await owned(db, session_id, user_id, lock=True)
    session.notes = notes
    await db.commit()
    return await detail(db, user_id, session_id)


async def delete(db: AsyncSession, user_id: int, session_id: int) -> None:
    """Hard delete; the database cascades to sets, reps and feedback."""
    session = await owned(db, session_id, user_id, lock=True)
    await db.delete(session)
    await db.commit()


async def replay(db: AsyncSession, user_id: int, rep_id: int) -> dict:
    """What the frontend needs to animate one rep."""
    rep = await repo.rep_with_detail(db, rep_id, user_id)
    if rep is None:
        raise not_found("Rep")
    return {
        "rep_id": rep.id,
        "rep_number": rep.rep_number,
        "angle_trajectory": rep.angle_trajectory or {},
        "attention_weights": rep.attention_weights or [],
    }
