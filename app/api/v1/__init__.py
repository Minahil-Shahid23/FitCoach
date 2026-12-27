"""Version 1 of the REST API: every router under /api/v1."""

from fastapi import APIRouter

from app.api.v1 import admin, auth, dashboard, engagement, exercises, sessions, users

router = APIRouter(prefix="/api/v1")
for module in (auth, users, exercises, sessions, dashboard, engagement, admin):
    router.include_router(module.router)
