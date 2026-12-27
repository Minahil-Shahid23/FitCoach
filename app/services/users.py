"""Profile changes and account deletion (spec 8.2)."""

from anyio import to_thread
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.clock import utcnow
from app.core.errors import ApiError
from app.db.models.identity import User
from app.repositories import users as repo
from app.services import audit


async def update_me(db: AsyncSession, user: User, changes: dict) -> User:
    """Apply only the fields the client sent."""
    if "name" in changes:
        user.name = changes.pop("name")
    for field, value in changes.items():
        setattr(user.profile, field, value)
    await db.commit()
    await db.refresh(user)
    await db.refresh(user.profile)
    return user


async def delete_me(db: AsyncSession, user: User, password: str, ip: str) -> None:
    """Soft delete now; the nightly job removes the data after 30 days."""
    if not await to_thread.run_sync(security.verify_password, password, user.password_hash):
        raise ApiError(400, "wrong_password", "The password is incorrect")
    now = utcnow()
    user.deleted_at = now
    user.is_active = False
    await repo.revoke_refresh_tokens(db, user.id, now)
    audit.record(db, "account_deletion", user.id, ip)
    await db.commit()
