"""Workout sessions of the signed-in user."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query, Request, Response

from app.api.deps import ERROR_RESPONSES, CurrentUser, DbDep, PageDep
from app.schemas.common import Message, Page
from app.schemas.session import (
    NewSetIn,
    NotesIn,
    ReplayOut,
    SessionDetail,
    SessionOut,
    SessionStatus,
    SetOut,
    StartSessionIn,
    StartSessionOut,
    SummaryOut,
)
from app.services import dashboard, export
from app.services import sessions as service
from app.ws.manager import manager

router = APIRouter(tags=["sessions"], responses=ERROR_RESPONSES)


def ws_url(request: Request, session_id: int) -> str:
    scheme = "wss" if request.url.scheme == "https" else "ws"
    return f"{scheme}://{request.url.netloc}/ws/workout?session_id={session_id}"


@router.post("/sessions/start", response_model=StartSessionOut, status_code=201)
async def start(body: StartSessionIn, request: Request, user: CurrentUser, db: DbDep):
    """Start a workout, then open the returned WebSocket URL."""
    session, first = await service.start_session(
        db, user, body.exercise_slug, body.target_reps, body.plan_id
    )
    return {
        "session": service.session_dict(session, [first]),
        "set": service.set_dict(first),
        "ws_url": ws_url(request, session.id),
    }


@router.post("/sessions/{session_id}/sets", response_model=SetOut, status_code=201)
async def add_set(session_id: int, body: NewSetIn, user: CurrentUser, db: DbDep):
    new = await service.add_set(db, user.id, session_id, body.exercise_slug, body.target_reps)
    await manager.notify(session_id, "new_set")
    return service.set_dict(new)


@router.post("/sessions/{session_id}/pause", response_model=SessionOut)
async def pause(session_id: int, user: CurrentUser, db: DbDep):
    session = await service.pause(db, user.id, session_id)
    await manager.notify(session_id, "paused")
    return session


@router.post("/sessions/{session_id}/resume", response_model=SessionOut)
async def resume(session_id: int, user: CurrentUser, db: DbDep):
    session = await service.resume(db, user.id, session_id)
    await manager.notify(session_id, "active")
    return session


@router.post("/sessions/{session_id}/stop", response_model=SummaryOut)
async def stop(session_id: int, user: CurrentUser, db: DbDep):
    """Finish the workout. Calling it again returns the same summary."""
    await service.owned(db, session_id, user.id)
    await db.commit()  # release the connection; rollback would expire `user`
    await manager.close(session_id, "Session stopped")  # saves pending reps first
    return await service.stop(db, user.id, session_id)


@router.get("/sessions", response_model=Page[SessionOut])
async def list_sessions(
    user: CurrentUser,
    db: DbDep,
    page: PageDep,
    date_from: date | None = None,
    date_to: date | None = None,
    exercise_slug: str | None = None,
    status: Annotated[SessionStatus | None, Query()] = None,
):
    """Newest first."""
    tz = user.profile.timezone if user.profile else None
    conditions = service.filters(tz, date_from, date_to, exercise_slug, status)
    items, total = await service.list_sessions(db, user.id, conditions, page.offset, page.page_size)
    return Page(items=items, page=page.page, page_size=page.page_size, total=total)


# Declared before /sessions/{session_id}, which would otherwise claim "export.csv".
@router.get("/sessions/export.csv", response_class=Response)
async def export_csv(
    user: CurrentUser,
    db: DbDep,
    date_from: date | None = None,
    date_to: date | None = None,
):
    """One row per rep of completed sessions."""
    scope = dashboard.Scope.of(user, date_from, date_to)
    return Response(
        await export.reps_csv(db, scope),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="fitcoach-reps.csv"'},
    )


@router.get("/sessions/{session_id}", response_model=SessionDetail)
async def get_session(session_id: int, user: CurrentUser, db: DbDep):
    return await service.detail(db, user.id, session_id)


@router.get("/sessions/{session_id}/summary", response_model=SummaryOut)
async def get_summary(session_id: int, user: CurrentUser, db: DbDep):
    return await service.summary(db, user.id, session_id)


@router.patch("/sessions/{session_id}", response_model=SessionDetail)
async def edit_notes(session_id: int, body: NotesIn, user: CurrentUser, db: DbDep):
    return await service.set_notes(db, user.id, session_id, body.notes)


@router.delete("/sessions/{session_id}", response_model=Message)
async def delete_session(session_id: int, user: CurrentUser, db: DbDep):
    await service.owned(db, session_id, user.id)
    await db.commit()  # release the connection; rollback would expire `user`
    await manager.close(session_id, "Session deleted")
    await service.delete(db, user.id, session_id)
    return Message(message="Session deleted")


@router.get("/reps/{rep_id}/replay", response_model=ReplayOut)
async def replay(rep_id: int, user: CurrentUser, db: DbDep):
    """Joint angles and attention weights of one rep, for animation."""
    return await service.replay(db, user.id, rep_id)
