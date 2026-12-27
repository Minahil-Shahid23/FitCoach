"""Saved workout plans."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.db.models.identity import User
from app.db.models.workout import ExerciseSet, WorkoutPlan, WorkoutPlanItem, WorkoutSession
from app.repositories import exercises as exercise_repo
from app.services import sessions


def plan_dict(plan: WorkoutPlan) -> dict:
    fields = ("position", "target_sets", "target_reps", "rest_seconds")
    return {
        "id": plan.id,
        "name": plan.name,
        "notes": plan.notes,
        "created_at": plan.created_at,
        "updated_at": plan.updated_at,
        "items": [
            {"exercise_slug": i.exercise.slug} | {f: getattr(i, f) for f in fields}
            for i in plan.items
        ],
    }


async def _items(db: AsyncSession, items: list[dict]) -> list[WorkoutPlanItem]:
    rows = []
    for position, item in enumerate(items, start=1):
        exercise = await exercise_repo.get_by_slug(db, item["exercise_slug"])
        if exercise is None or not exercise.is_active:
            raise not_found("Exercise")
        values = {k: v for k, v in item.items() if k != "exercise_slug"}
        rows.append(WorkoutPlanItem(exercise=exercise, position=position, **values))
    return rows


async def _owned(db: AsyncSession, user_id: int, plan_id: int) -> WorkoutPlan:
    plan = await db.get(WorkoutPlan, plan_id)
    if plan is None or plan.user_id != user_id:
        raise not_found("Plan")
    return plan


async def _reload(db: AsyncSession, plan: WorkoutPlan) -> dict:
    await db.refresh(plan)
    return plan_dict(plan)


async def create(db: AsyncSession, user_id: int, name: str, notes: str | None, items: list) -> dict:
    plan = WorkoutPlan(user_id=user_id, name=name, notes=notes, items=await _items(db, items))
    db.add(plan)
    await db.commit()
    return await _reload(db, plan)


async def get(db: AsyncSession, user_id: int, plan_id: int) -> dict:
    return plan_dict(await _owned(db, user_id, plan_id))


async def list_plans(db: AsyncSession, user_id: int, offset: int, limit: int) -> tuple[list, int]:
    where = WorkoutPlan.user_id == user_id
    total = await db.scalar(select(func.count(WorkoutPlan.id)).where(where))
    query = select(WorkoutPlan).where(where).order_by(WorkoutPlan.id)
    rows = await db.scalars(query.offset(offset).limit(limit))
    return [plan_dict(p) for p in rows], total or 0


async def replace(
    db: AsyncSession, user_id: int, plan_id: int, name: str, notes: str | None, items: list
) -> dict:
    plan = await _owned(db, user_id, plan_id)
    new_items = await _items(db, items)
    plan.items.clear()
    await db.flush()  # delete the old rows first so positions can be reused
    plan.name, plan.notes = name, notes
    plan.items.extend(new_items)
    plan.updated_at = func.now()
    await db.commit()
    return await _reload(db, plan)


async def delete(db: AsyncSession, user_id: int, plan_id: int) -> None:
    await db.delete(await _owned(db, user_id, plan_id))
    await db.commit()


async def start(db: AsyncSession, user: User, plan_id: int) -> tuple[WorkoutSession, ExerciseSet]:
    """A session whose first set is the plan's first item."""
    first = (await _owned(db, user.id, plan_id)).items[0]
    return await sessions.start_session(db, user, first.exercise.slug, first.target_reps, plan_id)
