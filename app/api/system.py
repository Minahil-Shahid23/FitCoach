"""Unversioned health routes used by Docker, load balancers and humans."""

from fastapi import APIRouter
from pydantic import BaseModel

from app import __version__
from app.core.config import get_settings
from app.core.errors import ApiError
from app.db.session import ping_database

router = APIRouter(tags=["system"])


class Health(BaseModel):
    """Liveness or readiness answer."""

    status: str


class Version(BaseModel):
    """What is deployed."""

    version: str
    analyzer: str


@router.get("/health", response_model=Health, summary="Liveness probe (no database)")
async def health() -> Health:
    """Say the process is alive. Deliberately touches nothing else."""
    return Health(status="ok")


@router.get("/ready", response_model=Health, summary="Readiness probe (checks the database)")
async def ready() -> Health:
    """Only report ready when requests could actually be served."""
    if not await ping_database():
        raise ApiError(503, "database_unavailable", "The database is not reachable")
    return Health(status="ready")


@router.get("/version", response_model=Version, summary="App version and active analyzer")
async def version() -> Version:
    """Lets the frontend team see whether they are talking to the dummy or the real analyzer."""
    return Version(version=__version__, analyzer=get_settings().ANALYZER)
