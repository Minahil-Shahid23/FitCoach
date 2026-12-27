"""Version 1 of the REST API: every router under /api/v1."""

from fastapi import APIRouter

from app.api.v1 import (
    admin,
    assistant,
    auth,
    dashboard,
    engagement,
    exercises,
    plans,
    sessions,
    users,
)

router = APIRouter(prefix="/api/v1")
for module in (auth, users, exercises, sessions, dashboard, engagement, assistant, plans, admin):
    router.include_router(module.router)
