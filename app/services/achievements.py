"""Achievement definitions and the rules for earning them (spec 10.4)."""

from datetime import timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories import analytics
from app.repositories import engagement as repo
from app.services import dashboard

# code, name, description, icon
DEFINITIONS = [
    ("first_session", "First workout", "Complete your first session", "flag"),
    ("ten_sessions", "Ten workouts", "Complete 10 sessions", "medal"),
    ("fifty_sessions", "Fifty workouts", "Complete 50 sessions", "trophy"),
    ("hundred_reps", "100 reps", "Do 100 reps in total", "fire"),
    ("thousand_reps", "1000 reps", "Do 1000 reps in total", "rocket"),
    ("perfect_rep", "Perfect rep", "Score 95 or more on a rep", "star"),
    ("streak_3", "3 day streak", "Train 3 days in a row", "calendar"),
    ("streak_7", "7 day streak", "Train 7 days in a row", "calendar-check"),
    ("consistent_week", "Consistent week", "3 sessions scoring 85+ within 7 days", "target"),
    ("form_master", "Form master", "A set of 10+ reps with every rep correct", "crown"),
]
GOOD_SCORE = 85


def qualified(sessions: list, reps: list, scope: dashboard.Scope) -> set[str]:
    """Codes earned by this history. Only sessions with at least one rep count."""
    real = [s for s in sessions if s.total_reps > 0]
    days = {scope.day(r.started_at) for r in reps}
    longest = dashboard.streaks(days, scope.today())["longest"]
    good = sorted(scope.day(s.started_at) for s in real if (s.avg_quality_score or 0) >= GOOD_SCORE)
    sets: dict[int, list] = {}
    for rep in reps:
        sets.setdefault(rep.set_id, []).append(rep.is_correct)
    rules = {
        "first_session": len(real) >= 1,
        "ten_sessions": len(real) >= 10,
        "fifty_sessions": len(real) >= 50,
        "hundred_reps": len(reps) >= 100,
        "thousand_reps": len(reps) >= 1000,
        "perfect_rep": any((r.quality_score or 0) >= 95 for r in reps),
        "streak_3": longest >= 3,
        "streak_7": longest >= 7,
        "consistent_week": any(
            later - first <= timedelta(days=6) for first, later in zip(good, good[2:], strict=False)
        ),
        "form_master": any(len(s) >= 10 and all(s) for s in sets.values()),
    }
    return {code for code, met in rules.items() if met}


async def listing(db: AsyncSession, user_id: int) -> list[dict]:
    mine = {u.achievement_id: u.earned_at for u in await repo.earned(db, user_id)}
    return [
        {
            "code": a.code,
            "name": a.name,
            "description": a.description,
            "icon": a.icon,
            "earned": a.id in mine,
            "earned_at": mine.get(a.id),
        }
        for a in await repo.achievements(db)
    ]


async def codes_for(db: AsyncSession, scope: dashboard.Scope) -> set[str]:
    sessions = await analytics.sessions(db, scope.user_id)
    reps = await analytics.reps(db, scope.user_id)
    return qualified(sessions, reps, scope)
