"""Goals, achievements and notifications of the signed-in user."""

from fastapi import APIRouter

from app.api.deps import ERROR_RESPONSES, CurrentUser, DbDep, PageDep
from app.repositories import engagement as repo
from app.schemas.common import Message, Page
from app.schemas.engagement import AchievementOut, GoalIn, GoalOut, GoalPatch, NotificationOut
from app.services import achievements, goals, notifications

router = APIRouter(tags=["engagement"], responses=ERROR_RESPONSES)


@router.post("/goals", response_model=GoalOut, status_code=201)
async def create_goal(body: GoalIn, user: CurrentUser, db: DbDep):
    return await goals.create(db, user, body.model_dump())


@router.get("/goals", response_model=Page[GoalOut])
async def list_goals(user: CurrentUser, db: DbDep, page: PageDep):
    """Each goal carries its live progress."""
    items, total = await goals.list_goals(db, user, page.offset, page.page_size)
    return Page(items=items, page=page.page, page_size=page.page_size, total=total)


@router.patch("/goals/{goal_id}", response_model=GoalOut)
async def update_goal(goal_id: int, body: GoalPatch, user: CurrentUser, db: DbDep):
    return await goals.update(db, user, goal_id, body.model_dump())


@router.delete("/goals/{goal_id}", response_model=Message)
async def delete_goal(goal_id: int, user: CurrentUser, db: DbDep):
    await goals.delete(db, user.id, goal_id)
    return Message(message="Goal deleted")


@router.get("/achievements", response_model=list[AchievementOut])
async def list_achievements(user: CurrentUser, db: DbDep):
    return await achievements.listing(db, user.id)


@router.get("/notifications", response_model=Page[NotificationOut])
async def list_notifications(
    user: CurrentUser, db: DbDep, page: PageDep, unread_only: bool = False
):
    items, total = await repo.notifications(db, user.id, unread_only, page.offset, page.page_size)
    return Page(items=items, page=page.page, page_size=page.page_size, total=total)


@router.patch("/notifications/read-all", response_model=Message)
async def read_all(user: CurrentUser, db: DbDep):
    await notifications.mark_all_read(db, user.id)
    return Message(message="All notifications marked as read")


@router.patch("/notifications/{notification_id}/read", response_model=NotificationOut)
async def read_one(notification_id: int, user: CurrentUser, db: DbDep):
    return await notifications.mark_read(db, user.id, notification_id)
