"""Saved workout plans."""

from fastapi import APIRouter, Request

from app.api.deps import ERROR_RESPONSES, CurrentUser, DbDep, PageDep
from app.api.v1.sessions import ws_url
from app.schemas.chat import PlanIn, PlanOut
from app.schemas.common import Message, Page
from app.schemas.session import StartSessionOut
from app.services import plans
from app.services import sessions as session_service

router = APIRouter(prefix="/plans", tags=["plans"], responses=ERROR_RESPONSES)


def _values(body: PlanIn) -> tuple:
    return body.name, body.notes, [i.model_dump() for i in body.items]


@router.post("", response_model=PlanOut, status_code=201)
async def create_plan(body: PlanIn, user: CurrentUser, db: DbDep):
    return await plans.create(db, user.id, *_values(body))


@router.get("", response_model=Page[PlanOut])
async def list_plans(user: CurrentUser, db: DbDep, page: PageDep):
    items, total = await plans.list_plans(db, user.id, page.offset, page.page_size)
    return Page(items=items, page=page.page, page_size=page.page_size, total=total)


@router.get("/{plan_id}", response_model=PlanOut)
async def get_plan(plan_id: int, user: CurrentUser, db: DbDep):
    return await plans.get(db, user.id, plan_id)


@router.put("/{plan_id}", response_model=PlanOut)
async def replace_plan(plan_id: int, body: PlanIn, user: CurrentUser, db: DbDep):
    return await plans.replace(db, user.id, plan_id, *_values(body))


@router.delete("/{plan_id}", response_model=Message)
async def delete_plan(plan_id: int, user: CurrentUser, db: DbDep):
    await plans.delete(db, user.id, plan_id)
    return Message(message="Plan deleted")


@router.post("/{plan_id}/start", response_model=StartSessionOut, status_code=201)
async def start_plan(plan_id: int, request: Request, user: CurrentUser, db: DbDep):
    session, first = await plans.start(db, user, plan_id)
    return {
        "session": session_service.session_dict(session, [first]),
        "set": session_service.set_dict(first),
        "ws_url": ws_url(request, session.id),
    }
