"""Goals and their live progress (spec 10.3)."""

from datetime import date, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError, not_found
from app.db.models.engagement import Goal
from app.db.models.identity import User
from app.repositories import engagement as repo
from app.repositories import exercises as exercise_repo
from app.services import dashboard, metrics


def period_window(goal: Goal, today: date) -> tuple[date, date]:
    """First and last day that count towards the goal right now."""
    if goal.period == "week":
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(days=6)
    if goal.period == "month":
        start = today.replace(day=1)
        next_month = (start + timedelta(days=32)).replace(day=1)
        return start, next_month - timedelta(days=1)
    return goal.start_date, today


async def current_value(db: AsyncSession, user: User, goal: Goal) -> float:
    slug = goal.exercise.slug if goal.exercise else None
    scope = dashboard.Scope.of(user, exercise_slug=slug)
    if goal.type == "streak_days":
        return (await dashboard.streak(db, scope))["current"]
    scope.date_from, scope.date_to = period_window(goal, scope.today())
    totals = await dashboard.summary(db, scope)
    if goal.type == "sessions_per_period":
        return totals["total_sessions"]
    if goal.type == "total_reps":
        return totals["total_reps"]
    return totals["average_score"] or 0


def percent(value: float, target: float) -> float:
    return round(min(100.0, 100 * value / target), 1)


def is_expired(goal: Goal, today: date) -> bool:
    return goal.status == "active" and goal.end_date is not None and goal.end_date < today


async def view(db: AsyncSession, user: User, goal: Goal) -> dict:
    """The goal with progress. An achieved goal stays at 100 %."""
    value = await current_value(db, user, goal)
    fields = ("id", "type", "target_value", "period", "start_date", "end_date", "status")
    return {name: getattr(goal, name) for name in (*fields, "achieved_at")} | {
        "exercise_slug": goal.exercise.slug if goal.exercise else None,
        "current_value": round(value, 2),
        "percent": 100.0 if goal.status == "achieved" else percent(value, goal.target_value),
    }


def _check(goal_type: str, target: float) -> None:
    if goal_type == "avg_score" and target > 100:
        raise ApiError(422, "validation_error", "A score target cannot be above 100")


async def create(db: AsyncSession, user: User, data: dict) -> dict:
    _check(data["type"], data["target_value"])
    slug = data.pop("exercise_slug", None)
    exercise = None
    if slug:
        exercise = await exercise_repo.get_by_slug(db, slug)
        if exercise is None or not exercise.is_active:
            raise not_found("Exercise")
    today = dashboard.Scope.of(user).today()
    data["start_date"] = data.get("start_date") or today
    if data.get("end_date") and data["end_date"] < data["start_date"]:
        raise ApiError(422, "validation_error", "end_date is before start_date")
    goal = Goal(user_id=user.id, exercise=exercise, status="active", **data)
    db.add(goal)
    await db.commit()
    return await view(db, user, goal)


async def list_goals(db: AsyncSession, user: User, offset: int, limit: int) -> tuple[list, int]:
    """Expiry is checked on read."""
    today = dashboard.Scope.of(user).today()
    for goal in await repo.active_goals(db, user.id):
        if is_expired(goal, today):
            goal.status = "expired"
    await db.commit()
    rows = await repo.goals(db, user.id, offset, limit)
    return [await view(db, user, g) for g in rows], await repo.count_goals(db, user.id)


async def _owned(db: AsyncSession, user_id: int, goal_id: int) -> Goal:
    goal = await repo.get_goal(db, goal_id, user_id)
    if goal is None:
        raise not_found("Goal")
    return goal


async def update(db: AsyncSession, user: User, goal_id: int, changes: dict) -> dict:
    """Change the target or cancel. Finished goals cannot be changed."""
    goal = await _owned(db, user.id, goal_id)
    if goal.status != "active":
        raise ApiError(409, "goal_not_active", f"This goal is {goal.status}")
    if changes.get("target_value") is not None:
        _check(goal.type, changes["target_value"])
        goal.target_value = changes["target_value"]
    if changes.get("status") == "cancelled":
        goal.status = "cancelled"
    await db.commit()
    return await view(db, user, goal)


async def delete(db: AsyncSession, user_id: int, goal_id: int) -> None:
    await db.delete(await _owned(db, user_id, goal_id))
    await db.commit()


async def reached(db: AsyncSession, user: User) -> list[Goal]:
    """Active, unexpired goals whose progress is now 100 %."""
    today = dashboard.Scope.of(user).today()
    done = []
    for goal in await repo.active_goals(db, user.id):
        if is_expired(goal, today):
            goal.status = "expired"
        elif goal.start_date <= today:
            value = await current_value(db, user, goal)
            if metrics.mean([value]) >= goal.target_value:
                done.append(goal)
    return done
