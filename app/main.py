"""Application factory: wires middleware, error handlers and routers together."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api import system, v1
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.logging import setup_logging
from app.core.middleware import RequestContextMiddleware
from app.core.ratelimit import limiter
from app.core.scheduler import create_scheduler
from app.db.session import dispose_engine
from app.ws import workout


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Start-up and shutdown work."""
    scheduler = None
    if get_settings().ENV != "test":
        scheduler = create_scheduler()
        scheduler.start()
    yield
    if scheduler:
        scheduler.shutdown(wait=False)
    await dispose_engine()


def create_app() -> FastAPI:
    """Build a new application. A factory lets tests create apps with different settings."""
    settings = get_settings()
    setup_logging(settings.ENV, settings.LOG_LEVEL)
    app = FastAPI(
        title="FitCoach API",
        version=__version__,
        lifespan=lifespan,
        docs_url="/docs" if settings.DOCS_ENABLED else None,
        redoc_url=None,
        openapi_url="/openapi.json" if settings.DOCS_ENABLED else None,
    )
    app.state.limiter = limiter
    limiter.reset()  # a new application starts with empty counters
    install_error_handlers(app)
    # Middleware added last runs first: request id wraps everything, including CORS.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )
    app.add_middleware(RequestContextMiddleware)
    app.include_router(system.router)
    app.include_router(v1.router)
    app.include_router(workout.router)
    return app


app = create_app()
