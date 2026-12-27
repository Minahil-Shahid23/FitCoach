"""Registration, login, token rotation and password rules (spec 8.1)."""

from dataclasses import dataclass
from datetime import datetime, timedelta

from anyio import to_thread
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import security
from app.core.clock import utcnow
from app.core.config import get_settings
from app.core.errors import ApiError
from app.db.models.identity import (
    EmailVerificationToken,
    PasswordResetToken,
    RefreshToken,
    User,
)
from app.repositories import users as repo
from app.services import audit

RESET_LIFETIME = timedelta(hours=1)
VERIFY_LIFETIME = timedelta(days=2)


@dataclass
class OutgoingEmail:
    """An email the router should send after the response (keeps timing the same for everyone)."""

    to: str
    subject: str
    body: str


@dataclass
class Login:
    """Tokens handed to the client."""

    user: User
    access_token: str
    refresh_token: str


def _invalid_credentials() -> ApiError:
    # One message for "no such email" and "wrong password", so accounts cannot be discovered.
    return ApiError(401, "invalid_credentials", "Email or password is incorrect")


def _new_link_token(db: AsyncSession, model: type, user_id: int, lifetime: timedelta) -> str:
    token = security.new_token()
    db.add(
        model(
            user_id=user_id,
            token_hash=security.hash_token(token),
            expires_at=utcnow() + lifetime,
        )
    )
    return token


def _verification_email(db: AsyncSession, user: User) -> OutgoingEmail:
    token = _new_link_token(db, EmailVerificationToken, user.id, VERIFY_LIFETIME)
    link = f"{get_settings().FRONTEND_URL}/verify-email?token={token}"
    return OutgoingEmail(user.email, "Verify your FitCoach email", f"Open this link: {link}")


async def register(
    db: AsyncSession, name: str, email: str, password: str, role: str = "exerciser"
) -> tuple[User, OutgoingEmail]:
    """Create an account. The unique constraint settles races between two identical sign-ups."""
    exists = ApiError(409, "email_exists", "An account with this email already exists")
    if await repo.get_by_email(db, email):
        raise exists
    password_hash = await to_thread.run_sync(security.hash_password, password)
    user = repo.add_user(db, email, password_hash, name, role)
    try:
        await db.flush()
    except IntegrityError as error:
        await db.rollback()
        raise exists from error
    mail = _verification_email(db, user)
    await db.commit()
    await db.refresh(user)
    return user, mail


def _issue_tokens(db: AsyncSession, user: User, user_agent: str | None) -> Login:
    refresh_token = security.new_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=security.hash_token(refresh_token),
            expires_at=utcnow() + timedelta(days=get_settings().REFRESH_TOKEN_DAYS),
            user_agent=(user_agent or "")[:200] or None,
        )
    )
    access_token = security.create_access_token(user.id, user.role)
    return Login(user, access_token, refresh_token)


_DUMMY_HASH: str | None = None


def _dummy_hash() -> str:
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = security.hash_password("no-such-user-placeholder-1")
    return _DUMMY_HASH


async def login(
    db: AsyncSession, email: str, password: str, ip: str, user_agent: str | None
) -> Login:
    """Check credentials and issue tokens. Both outcomes are audited."""
    user = await repo.get_by_email(db, email)
    usable = user is not None and user.is_active and user.deleted_at is None
    # A hash is checked even when the user is unknown, so response time reveals nothing.
    stored = user.password_hash if usable else await to_thread.run_sync(_dummy_hash)
    matches = await to_thread.run_sync(security.verify_password, password, stored)
    if not (usable and matches):
        audit.record(db, "login_failure", user.id if user else None, ip)
        await db.commit()
        raise _invalid_credentials()
    audit.record(db, "login_success", user.id, ip)
    result = _issue_tokens(db, user, user_agent)
    await db.commit()
    return result


async def refresh(db: AsyncSession, token: str, user_agent: str | None) -> Login:
    """Swap a refresh token for a new pair.

    A token that was already swapped must have been copied by someone, so all of the user's
    refresh tokens are revoked.
    """
    invalid = ApiError(401, "invalid_token", "Refresh token is invalid or expired")
    row = await repo.get_token(db, RefreshToken, security.hash_token(token))
    if row is None:
        raise invalid
    now = utcnow()
    if row.revoked_at is not None:
        await repo.revoke_refresh_tokens(db, row.user_id, now)
        audit.record(db, "refresh_token_reuse", row.user_id)
        await db.commit()
        raise invalid
    user = await repo.get_active(db, row.user_id)
    if row.expires_at <= now or user is None:
        raise invalid
    row.revoked_at = now
    result = _issue_tokens(db, user, user_agent)
    await db.commit()
    return result


async def logout(db: AsyncSession, user_id: int, token: str) -> None:
    """Revoke one refresh token. Unknown or foreign tokens are ignored."""
    row = await repo.get_token(db, RefreshToken, security.hash_token(token))
    if row and row.user_id == user_id and row.revoked_at is None:
        row.revoked_at = utcnow()
    await db.commit()


async def forgot_password(db: AsyncSession, email: str) -> OutgoingEmail | None:
    """Create a reset link if the account exists. The caller answers the same either way."""
    user = await repo.get_by_email(db, email)
    if user is None or not user.is_active or user.deleted_at is not None:
        return None
    token = _new_link_token(db, PasswordResetToken, user.id, RESET_LIFETIME)
    await db.commit()
    link = f"{get_settings().FRONTEND_URL}/reset-password?token={token}"
    return OutgoingEmail(user.email, "Reset your FitCoach password", f"Open this link: {link}")


async def _usable_link(db: AsyncSession, model: type, token: str, now: datetime):
    row = await repo.get_token(db, model, security.hash_token(token))
    if row is None or row.used_at is not None or row.expires_at <= now:
        raise ApiError(400, "invalid_token", "This link is invalid, expired or already used")
    user = await repo.get_active(db, row.user_id)
    if user is None:
        raise ApiError(400, "invalid_token", "This link is invalid, expired or already used")
    return row, user


async def reset_password(db: AsyncSession, token: str, new_password: str, ip: str) -> None:
    """Set the new password and log out every device."""
    now = utcnow()
    _, user = await _usable_link(db, PasswordResetToken, token, now)
    user.password_hash = await to_thread.run_sync(security.hash_password, new_password)
    await repo.mark_tokens_used(db, PasswordResetToken, user.id, now)
    await repo.revoke_refresh_tokens(db, user.id, now)
    audit.record(db, "password_reset", user.id, ip)
    await db.commit()


async def verify_email(db: AsyncSession, token: str) -> None:
    """Record that the address belongs to the user."""
    now = utcnow()
    row, user = await _usable_link(db, EmailVerificationToken, token, now)
    row.used_at = now
    user.email_verified_at = user.email_verified_at or now
    await db.commit()


async def resend_verification(db: AsyncSession, user: User) -> OutgoingEmail | None:
    """Send a new verification link unless already verified."""
    if user.email_verified_at is not None:
        return None
    mail = _verification_email(db, user)
    await db.commit()
    return mail


async def change_password(
    db: AsyncSession, user: User, current: str, new: str, keep_token: str | None, ip: str
) -> None:
    """Change the password and revoke the other devices' refresh tokens."""
    if not await to_thread.run_sync(security.verify_password, current, user.password_hash):
        raise ApiError(400, "wrong_password", "The current password is incorrect")
    user.password_hash = await to_thread.run_sync(security.hash_password, new)
    keep_hash = security.hash_token(keep_token) if keep_token else None
    await repo.revoke_refresh_tokens(db, user.id, utcnow(), keep_hash)
    audit.record(db, "password_change", user.id, ip)
    await db.commit()
