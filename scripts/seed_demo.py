"""Invented history for demonstrations: one admin and five users.

    python -m scripts.seed_demo

Every number here is made up. Nothing in it says anything about real model accuracy.
"""

import asyncio
import random
from datetime import timedelta

from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.analyzers.schemas import Cue, RepEvent
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.security import hash_password
from app.db.models.identity import User, UserProfile
from app.db.models.workout import ExerciseSet, RepRecord, WorkoutSession
from app.db.session import dispose_engine, session_factory
from app.repositories import exercises as exercise_repo
from app.repositories import users as users_repo
from app.schemas.engagement import GoalIn
from app.services import goals, sessions
from scripts.seed_exercises import seed as seed_catalog

# Public development credentials. The script refuses to run in production.
PASSWORD = "Demo-Passw0rd!"
ADMIN_EMAIL = "admin@fitcoach.test"
NAMES = ["Ayesha", "Bilal", "Hina", "Usman", "Zara"]
EXERCISES = ["squat", "pushup", "lunge", "jumping_jack"]


async def _user(db: AsyncSession, email: str, name: str, role: str) -> User:
    profile = UserProfile(weight_kg=68, height_cm=170)
    user = User(
        email=email,
        name=name,
        role=role,
        password_hash=hash_password(PASSWORD),
        profile=profile,
    )
    db.add(user)
    await db.commit()
    return user


def _rep(rng: random.Random, number: int, total: int, skill: float, cue) -> RepEvent:
    tired = max(0, number - total // 2) * rng.uniform(0.5, 2.0)
    score = min(100.0, max(20.0, rng.gauss(skill, 7) - tired))
    asymmetry = rng.uniform(2, 9) + (12 if rng.random() < 0.1 else 0)
    cues = []
    if cue is not None and score < 72:
        cues = [Cue(joint=cue.joint, phase=cue.phase, message=cue.message, severity=cue.severity)]
    duration = int(rng.gauss(2200, 250) + tired * 40)
    return RepEvent(
        rep_number=number,
        quality_score=round(score, 1),
        duration_ms=duration,
        eccentric_ms=duration // 2,
        concentric_ms=duration - duration // 2,
        range_of_motion_deg=round(rng.gauss(75, 6), 1),
        left_right_asymmetry_deg=round(asymmetry, 1),
        cues=cues,
    )


async def _history(db: AsyncSession, user: User, rng: random.Random) -> None:
    """20 to 40 sessions over the last 90 days, getting better with time."""
    exercises = [await exercise_repo.get_by_slug(db, slug) for slug in EXERCISES]
    # One habit per exercise, so the same mistake repeats and shows up in the analytics.
    habits = {e.id: (e.cues[0] if e.cues else None) for e in exercises}
    total = rng.randint(20, 40)
    days = sorted(rng.sample(range(90), total), reverse=True)
    start_skill = rng.uniform(55, 68)
    now = utcnow()
    for index, days_ago in enumerate(days):
        exercise = rng.choice(exercises)
        skill = start_skill + 25 * index / total
        started = now - timedelta(days=days_ago, minutes=rng.randint(60, 600))
        reps, sets = rng.randint(8, 14), rng.randint(1, 3)
        length = timedelta(seconds=sets * (reps * 3 + 40))
        session = WorkoutSession(
            user_id=user.id,
            status="interrupted",
            analyzer_name="demo_data",
            started_at=started,
            last_heartbeat_at=started + length,
        )
        db.add(session)
        await db.flush()
        for set_number in range(1, sets + 1):
            row = ExerciseSet(
                session_id=session.id,
                exercise_id=exercise.id,
                set_number=set_number,
                target_reps=reps,
                started_at=started + timedelta(seconds=(set_number - 1) * (reps * 3 + 40)),
            )
            db.add(row)
            await db.flush()
            for number in range(1, reps + 1):
                rep = _rep(rng, number, reps, skill, habits[exercise.id])
                recorded = row.started_at + timedelta(seconds=number * 3)
                habit = habits[exercise.id]
                cue_ids = {habit.message: habit.id} if habit else {}
                await sessions.save_rep(db, session.id, row.id, rep, cue_ids, number * 90)
                await _backdate(db, row.id, number, recorded)
        await sessions.finalize(db, session.id)


async def _backdate(db: AsyncSession, set_id: int, rep_number: int, when) -> None:
    await db.execute(
        update(RepRecord)
        .where(RepRecord.set_id == set_id, RepRecord.rep_number == rep_number)
        .values(recorded_at=when)
    )
    await db.commit()


async def seed_demo(db: AsyncSession) -> int:
    """Create the accounts that do not exist yet. Returns how many were created."""
    await seed_catalog(db)
    created = 0
    if await users_repo.get_by_email(db, ADMIN_EMAIL) is None:
        await _user(db, ADMIN_EMAIL, "Demo Admin", "admin")
        created += 1
    for index, name in enumerate(NAMES):
        email = f"{name.lower()}@fitcoach.test"
        if await users_repo.get_by_email(db, email):
            continue
        user = await _user(db, email, name, "exerciser")
        await goals.create(
            db, user, GoalIn(type="total_reps", target_value=300 + 100 * index).model_dump()
        )
        await goals.create(
            db, user, GoalIn(type="sessions_per_period", period="week", target_value=3).model_dump()
        )
        await _history(db, user, random.Random(1000 + index))
        created += 1
    return created


async def main() -> None:
    if get_settings().ENV == "prod":
        raise SystemExit("Refusing to create demo accounts in production.")
    async with session_factory() as db:
        created = await seed_demo(db)
    await dispose_engine()
    print(f"Created {created} accounts (existing ones are left alone).")
    print(f"Development logins, password {PASSWORD}: {ADMIN_EMAIL}, ayesha@fitcoach.test, ...")


if __name__ == "__main__":
    asyncio.run(main())
