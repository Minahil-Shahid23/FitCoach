"""Queries about users and their tokens. No business rules here."""

from datetime import datetime

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.identity import RefreshToken, User, UserProfile


async def get_by_email(db: AsyncSession, email: str) -> User | None:
    """Includes deleted users, because their address is still taken."""
    return await db.scalar(select(User).where(User.email == email))


async def get_active(db: AsyncSession, user_id: int) -> User | None:
    """A user who may still use the API."""
    return await db.scalar(
        select(User).where(User.id == user_id, User.is_active, User.deleted_at.is_(None))
    )


def add_user(db: AsyncSession, email: str, password_hash: str, name: str, role: str) -> User:
    """Add a user with an empty profile."""
    user = User(email=email, password_hash=password_hash, name=name, role=role)
    user.profile = UserProfile()
    db.add(user)
    return user


async def get_token(db: AsyncSession, model: type, token_hash: str):
    """Find a token row and lock it, so two requests cannot both use it."""
    return await db.scalar(select(model).where(model.token_hash == token_hash).with_for_update())


async def revoke_refresh_tokens(
    db: AsyncSession, user_id: int, now: datetime, keep_hash: str | None = None
) -> None:
    """Log the user out everywhere, optionally except one device."""
    query = update(RefreshToken).where(
        RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None)
    )
    if keep_hash:
        query = query.where(RefreshToken.token_hash != keep_hash)
    await db.execute(query.values(revoked_at=now))


async def mark_tokens_used(db: AsyncSession, model: type, user_id: int, now: datetime) -> None:
    """Invalidate every unused reset or verification link of a user."""
    await db.execute(
        update(model).where(model.user_id == user_id, model.used_at.is_(None)).values(used_at=now)
    )
