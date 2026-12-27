"""Dashboard numbers (spec 8.6 and 10.2). Dates are calendar days in the user's time zone."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.core import clock
from app.db.models.identity import User
from app.repositories import analytics as repo
from app.services import metrics

WEEKLY_BUCKETS_ABOVE_DAYS = 60


@dataclass
class Scope:
    """Whose workouts, which days, which exercise."""

    user_id: int
    tz: ZoneInfo
    weight_kg: float | None
    date_from: date | None = None
    date_to: date | None = None
    exercise_slug: str | None = None

    @classmethod
    def of(cls, user: User, date_from=None, date_to=None, exercise_slug=None) -> "Scope":
        profile = user.profile
        return cls(
            user.id,
            clock.zone(profile.timezone if profile else None),
            profile.weight_kg if profile else None,
            date_from,
            date_to,
            exercise_slug,
        )

    def window(self) -> tuple[datetime | None, datetime | None]:
        start = clock.day_start(self.date_from, self.tz) if self.date_from else None
        end = None
        if self.date_to:
            end = clock.day_start(self.date_to + timedelta(days=1), self.tz)
        return start, end

    def today(self) -> date:
        return clock.local_day(clock.utcnow(), self.tz)

    def day(self, moment: datetime) -> date:
        return clock.local_day(moment, self.tz)


async def _load(db: AsyncSession, query, scope: Scope) -> list:
    start, end = scope.window()
    return await query(db, scope.user_id, start, end, scope.exercise_slug)


def _minutes(reps: list) -> float:
    return round(sum(r.duration_ms for r in reps) / 60_000, 2)


async def summary(db: AsyncSession, scope: Scope) -> dict:
    sessions = await _load(db, repo.sessions, scope)
    reps = await _load(db, repo.reps, scope)
    if scope.exercise_slug:  # the stored figure covers the whole session, so recompute
        burned = sum(
            metrics.calories(float(r.met_value), scope.weight_kg, r.duration_ms) for r in reps
        )
    else:
        burned = sum(s.calories_est or 0 for s in sessions)
    return {
        "total_sessions": len(sessions),
        "total_reps": len(reps),
        "average_score": metrics.mean(r.quality_score for r in reps),
        "active_minutes": _minutes(reps),
        "calories_est": round(burned, 2),
    }


async def trend(db: AsyncSession, scope: Scope) -> dict:
    """Mean rep score per day, or per week (from Monday) when the range exceeds 60 days."""
    reps = [r for r in await _load(db, repo.reps, scope) if r.quality_score is not None]
    if not reps:
        return {"bucket": "day", "points": []}
    first = scope.date_from or scope.day(reps[0].started_at)
    last = scope.date_to or scope.day(reps[-1].started_at)
    weekly = (last - first).days + 1 > WEEKLY_BUCKETS_ABOVE_DAYS
    buckets: dict[date, list[float]] = defaultdict(list)
    for rep in reps:
        day = scope.day(rep.started_at)
        if weekly:
            day -= timedelta(days=day.weekday())
        buckets[day].append(rep.quality_score)
    return {
        "bucket": "week" if weekly else "day",
        "points": [
            {"date": day, "average_score": metrics.mean(scores), "reps": len(scores)}
            for day, scores in sorted(buckets.items())
        ],
    }


def _group_errors(events: list) -> list[dict]:
    """Most frequent first; percent of all problem events in the range."""
    counts = Counter((e.exercise, e.joint, e.phase) for e in events)
    return [
        {
            "exercise": exercise,
            "joint": joint,
            "phase": phase,
            "count": count,
            "percent": round(100 * count / len(events), 1),
        }
        for (exercise, joint, phase), count in sorted(counts.items(), key=lambda i: (-i[1], i[0]))
    ]


async def errors(db: AsyncSession, scope: Scope) -> list[dict]:
    return _group_errors(await _load(db, repo.feedback, scope))


def streaks(days: set[date], today: date) -> dict:
    """Current and longest run of consecutive active days.

    The current run still counts if the last active day was yesterday.
    """
    longest = run = 0
    previous = None
    for day in sorted(days):
        run = run + 1 if previous and day - previous == timedelta(days=1) else 1
        longest = max(longest, run)
        previous = day
    current = run if previous and (today - previous).days <= 1 else 0
    return {"current": current, "longest": longest, "last_active_day": previous}


async def streak(db: AsyncSession, scope: Scope) -> dict:
    reps = await _load(db, repo.reps, scope)
    return streaks({scope.day(r.started_at) for r in reps}, scope.today())


def _by(rows: list, key: str) -> dict:
    groups = defaultdict(list)
    for row in rows:
        groups[getattr(row, key)].append(row)
    return groups


async def personal_bests(db: AsyncSession, scope: Scope) -> dict:
    reps = await _load(db, repo.reps, scope)
    exercises = []
    for slug, rows in sorted(_by(reps, "exercise").items()):
        sets = _by(rows, "set_id").values()
        averages = [metrics.mean(r.quality_score for r in s) for s in sets if len(s) >= 5]
        exercises.append(
            {
                "exercise": slug,
                "best_set_avg_score": max((a for a in averages if a is not None), default=None),
                "most_reps_in_set": max(len(s) for s in sets),
                "best_rep_score": max(
                    (r.quality_score for r in rows if r.quality_score is not None), default=None
                ),
            }
        )
    days = {scope.day(r.started_at) for r in reps}
    return {"exercises": exercises, "longest_streak": streaks(days, scope.today())["longest"]}


async def insights(db: AsyncSession, scope: Scope) -> list[dict]:
    """Fatigue, asymmetry, tempo and range of motion per exercise."""
    result = []
    for slug, rows in sorted(_by(await _load(db, repo.reps, scope), "exercise").items()):
        fatigue = metrics.mean(s[0].fatigue_index for s in _by(rows, "set_id").values())
        asymmetry = metrics.mean(r.left_right_asymmetry_deg for r in rows)
        ranges = []
        for session_id, session_rows in _by(rows, "session_id").items():
            value = metrics.mean(r.range_of_motion_deg for r in session_rows)
            if value is not None:
                day = scope.day(session_rows[0].started_at)
                ranges.append({"session_id": session_id, "date": day, "range_of_motion_deg": value})
        result.append(
            {
                "exercise": slug,
                "fatigue_index": fatigue,
                "fatigued": metrics.is_fatigued(fatigue),
                "asymmetry_deg": asymmetry,
                "asymmetric": metrics.is_asymmetric(asymmetry),
                "eccentric_ms": metrics.mean(r.eccentric_ms for r in rows),
                "concentric_ms": metrics.mean(r.concentric_ms for r in rows),
                "duration_ms": metrics.mean(r.duration_ms for r in rows),
                "range_of_motion_deg": metrics.mean(r.range_of_motion_deg for r in rows),
                "range_of_motion_trend": ranges,
            }
        )
    return result


async def weekly_report(db: AsyncSession, scope: Scope) -> dict:
    """The 7 days ending today (or date_to) against the 7 days before them."""
    end = scope.date_to or scope.today()
    start = end - timedelta(days=6)
    weeks = []
    for first in (start, start - timedelta(days=7)):
        window = Scope(**vars(scope) | {"date_from": first, "date_to": first + timedelta(days=6)})
        sessions = await _load(db, repo.sessions, window)
        reps = await _load(db, repo.reps, window)
        stats = {
            "sessions": len(sessions),
            "reps": len(reps),
            "average_score": metrics.mean(r.quality_score for r in reps),
            "active_minutes": _minutes(reps),
        }
        weeks.append((stats, reps, window))
    (current, reps, window), (previous, _, _) = weeks

    change = {}
    for name, value in current.items():
        before = previous[name]
        missing = value is None or before is None
        change[name] = None if missing else round(value - before, 2)

    days = defaultdict(list)
    for rep in reps:
        days[scope.day(rep.started_at)].append(rep.quality_score)
    best = max(days, key=lambda d: (metrics.mean(days[d]) or 0, len(days[d])), default=None)
    common = _group_errors(await _load(db, repo.feedback, window))
    return {
        "start": start,
        "end": end,
        "current": current,
        "previous": previous,
        "change": change,
        "most_common_error": common[0] if common else None,
        "best_day": best,
    }
