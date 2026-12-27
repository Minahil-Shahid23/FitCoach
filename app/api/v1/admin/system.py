"""Users, audit log, statistics, models and datasets."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, Form, Query, Request, UploadFile

from app.api.deps import AdminUser, DbDep, PageDep
from app.core.ratelimit import client_ip
from app.schemas import admin as s
from app.schemas.common import Page
from app.services import admin as service

router = APIRouter()


def _page(page: PageDep, result: tuple[list, int]) -> Page:
    items, total = result
    return Page(items=items, page=page.page, page_size=page.page_size, total=total)


@router.get("/users", response_model=Page[s.AdminUserOut], summary="Search users")
async def list_users(
    db: DbDep,
    page: PageDep,
    search: Annotated[str | None, Query(max_length=100)] = None,
    role: s.Role | None = None,
    is_active: bool | None = None,
):
    result = await service.list_users(db, search, role, is_active, page.offset, page.page_size)
    return _page(page, result)


@router.patch("/users/{user_id}", response_model=s.AdminUserOut, summary="Change role or status")
async def update_user(user_id: int, body: s.AdminUserPatch, admin: AdminUser, db: DbDep):
    return await service.update_user(db, admin, user_id, body.model_dump())


@router.get("/audit-logs", response_model=Page[s.AuditOut], summary="Audit log")
async def audit_logs(
    db: DbDep,
    page: PageDep,
    user_id: int | None = None,
    action: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
):
    result = await service.audit_logs(
        db, user_id, action, date_from, date_to, page.offset, page.page_size
    )
    return _page(page, result)


@router.get("/stats", response_model=s.Stats, summary="System statistics")
async def stats(db: DbDep):
    return await service.stats(db)


@router.get("/sessions/{session_id}", response_model=s.AdminSessionOut, summary="Read any workout")
async def read_session(session_id: int, request: Request, admin: AdminUser, db: DbDep):
    return await service.read_session(db, admin, session_id, client_ip(request))


@router.get("/models", response_model=Page[s.ModelOut], summary="Model versions")
async def list_models(db: DbDep, page: PageDep):
    return _page(page, await service.list_models(db, page.offset, page.page_size))


@router.post("/models", response_model=s.ModelOut, status_code=201, summary="Upload a model")
async def register_model(
    admin: AdminUser,
    db: DbDep,
    kind: Annotated[s.ModelKind, Form()],
    version: Annotated[str, Form(min_length=1, max_length=50)],
    file: Annotated[UploadFile, File()],
    exercise_slug: Annotated[str | None, Form(max_length=60)] = None,
):
    return await service.register_model(db, admin.id, kind, exercise_slug, version, file)


@router.post("/models/{model_id}/activate", response_model=s.ModelOut, summary="Activate")
async def activate_model(model_id: int, db: DbDep):
    return await service.activate_model(db, model_id)


@router.post("/datasets", response_model=s.DatasetOut, status_code=201, summary="Upload data")
async def add_dataset(admin: AdminUser, db: DbDep, file: Annotated[UploadFile, File()]):
    return await service.add_dataset(db, admin.id, file)


@router.post("/retrain", response_model=s.RetrainOut, status_code=202, summary="Queue retraining")
async def retrain(body: s.RetrainIn, admin: AdminUser, db: DbDep):
    return await service.request_retrain(db, admin.id, body.params)
