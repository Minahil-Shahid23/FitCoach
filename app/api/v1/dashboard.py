"""Progress dashboard. Only the signed-in user's completed sessions are counted."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import ERROR_RESPONSES, CurrentUser, DbDep
from app.schemas import dashboard as s
from app.services import dashboard as service

router = APIRouter(prefix="/dashboard", tags=["dashboard"], responses=ERROR_RESPONSES)


def scope(
    user: CurrentUser,
    date_from: date | None = None,
    date_to: date | None = None,
    exercise_slug: str | None = None,
) -> service.Scope:
    """The optional filters every dashboard route takes."""
    return service.Scope.of(user, date_from, date_to, exercise_slug)


ScopeDep = Annotated[service.Scope, Depends(scope)]


@router.get("/summary", response_model=s.Totals)
async def summary(where: ScopeDep, db: DbDep):
    return await service.summary(db, where)


@router.get("/trend", response_model=s.Trend)
async def trend(where: ScopeDep, db: DbDep):
    return await service.trend(db, where)


@router.get("/errors", response_model=list[s.CommonError])
async def errors(where: ScopeDep, db: DbDep):
    return await service.errors(db, where)


@router.get("/personal-bests", response_model=s.PersonalBests)
async def personal_bests(where: ScopeDep, db: DbDep):
    return await service.personal_bests(db, where)


@router.get("/streak", response_model=s.Streak)
async def streak(where: ScopeDep, db: DbDep):
    return await service.streak(db, where)


@router.get("/insights", response_model=list[s.Insight])
async def insights(where: ScopeDep, db: DbDep):
    return await service.insights(db, where)


@router.get("/weekly-report", response_model=s.WeeklyReport)
async def weekly_report(where: ScopeDep, db: DbDep):
    return await service.weekly_report(db, where)
