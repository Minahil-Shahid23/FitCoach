"""Hooks run after a session is finalized. Goals and achievements are added in phase 7."""

from sqlalchemy.ext.asyncio import AsyncSession


async def after_session(db: AsyncSession, user_id: int, session_id: int) -> None:
    """Nothing to evaluate yet."""


async def earned_in_session(db: AsyncSession, session_id: int) -> tuple[list[str], list[int]]:
    """Names of achievements and ids of goals completed by this session."""
    return [], []
