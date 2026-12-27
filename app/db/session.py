"""Database engine and session handling.

The engine is created lazily so importing the application never needs a running database.
"""

from collections.abc import AsyncIterator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

_engine: AsyncEngine | None = None
_maker: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    """Return the shared engine.

    Tests use NullPool because each test client runs its own event loop, and a pooled asyncpg
    connection cannot move between loops.
    """
    global _engine, _maker
    if _engine is None:
        settings = get_settings()
        if settings.ENV == "test":
            options: dict = {"poolclass": NullPool}
        else:
            options = {"pool_size": 10, "max_overflow": 20, "pool_pre_ping": True}
        _engine = create_async_engine(settings.DATABASE_URL, **options)
        _maker = async_sessionmaker(_engine, expire_on_commit=False)
    return _engine


def session_factory() -> AsyncSession:
    """Open a new session. Used by code that lives outside a request (WebSocket, jobs)."""
    get_engine()
    assert _maker is not None
    return _maker()


async def get_db() -> AsyncIterator[AsyncSession]:
    """FastAPI dependency: one session per request. Services decide when to commit."""
    async with session_factory() as session:
        yield session


async def ping_database() -> bool:
    """True when the database answers. Used by the readiness probe."""
    try:
        async with get_engine().connect() as connection:
            await connection.execute(text("SELECT 1"))
        return True
    except Exception:  # any failure means "not ready"; the probe must never raise
        return False


async def dispose_engine() -> None:
    """Close pooled connections on shutdown."""
    global _engine, _maker
    if _engine is not None:
        await _engine.dispose()
    _engine, _maker = None, None
