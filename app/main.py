"""Application factory: wires middleware, error handlers and routers together."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api import system
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.db.session import dispose_engine


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start-up and shutdown work."""
    yield
    await dispose_engine()


def create_app() -> FastAPI:
    """Build a new application. A factory lets tests create apps with different settings."""
    settings = get_settings()
    app = FastAPI(
        title="FitCoach API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if settings.DOCS_ENABLED else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.DOCS_ENABLED else None,
    )
    install_error_handlers(app)
    app.include_router(system.router)
    return app


app = create_app()
