"""Exercise catalog for signed-in users."""

from fastapi import APIRouter

from app.api.deps import ERROR_RESPONSES, CurrentUser, DbDep, PageDep
from app.schemas.common import Page
from app.schemas.exercise import ExerciseDetail, ExerciseSummary
from app.services import exercises as service

router = APIRouter(prefix="/exercises", tags=["exercises"], responses=ERROR_RESPONSES)


@router.get("", response_model=Page[ExerciseSummary], summary="List active exercises")
async def list_exercises(user: CurrentUser, db: DbDep, page: PageDep):
    items, total = await service.list_exercises(db, page.offset, page.page_size)
    return Page(items=items, page=page.page, page_size=page.page_size, total=total)


@router.get("/{slug}", response_model=ExerciseDetail, summary="Exercise with its cue library")
async def get_exercise(slug: str, user: CurrentUser, db: DbDep):
    return await service.get_detail(db, slug)
