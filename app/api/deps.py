"""Dependencies shared by the routers."""

from typing import Annotated

from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError
from app.core.security import decode_access_token
from app.db.models.identity import User
from app.db.session import get_db
from app.repositories import users as users_repo
from app.schemas.common import ErrorBody, PageParams

DbDep = Annotated[AsyncSession, Depends(get_db)]


def page_params(page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)) -> PageParams:
    """Read pagination query parameters with the limits from spec section 5."""
    return PageParams(page=page, page_size=page_size)


PageDep = Annotated[PageParams, Depends(page_params)]

# Attached to routers so Swagger documents the error shape.
ERROR_RESPONSES = {code: {"model": ErrorBody} for code in (400, 401, 403, 404, 409, 422, 429)}

bearer = HTTPBearer(auto_error=False)


async def current_user(
    request: Request,
    db: DbDep,
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> User:
    """Authenticate the access token and load the user.

    The user is read from the database on each request so that deactivating or deleting an
    account takes effect immediately, not only when the token expires.
    """
    user_id = decode_access_token(credentials.credentials) if credentials else None
    user = await users_repo.get_active(db, user_id) if user_id else None
    if user is None:
        raise ApiError(401, "unauthenticated", "Sign in to continue")
    request.state.user_id = user.id
    return user


CurrentUser = Annotated[User, Depends(current_user)]


async def admin_user(user: CurrentUser) -> User:
    """Only admins. The role is taken from the database, not from the token."""
    if user.role != "admin":
        raise ApiError(403, "forbidden", "Administrator access is required")
    return user


AdminUser = Annotated[User, Depends(admin_user)]
