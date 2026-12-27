"""Routes about the logged-in user."""

from fastapi import APIRouter, Request

from app.api.deps import ERROR_RESPONSES, CurrentUser, DbDep
from app.core.ratelimit import client_ip
from app.schemas.common import Message
from app.schemas.user import DeleteMeIn, MeOut, UpdateMeIn
from app.services import account
from app.services import users as service

router = APIRouter(prefix="/users", tags=["users"], responses=ERROR_RESPONSES)


@router.get("/me", response_model=MeOut, summary="Your account and profile")
async def get_me(user: CurrentUser):
    return user


@router.patch("/me", response_model=MeOut, summary="Update your name or profile")
async def update_me(body: UpdateMeIn, user: CurrentUser, db: DbDep):
    return await service.update_me(db, user, body.model_dump(exclude_unset=True))


@router.delete("/me", response_model=Message, summary="Delete your account")
async def delete_me(request: Request, body: DeleteMeIn, user: CurrentUser, db: DbDep):
    await service.delete_me(db, user, body.password, client_ip(request))
    return Message(message="Account deleted. Your data is removed after 30 days.")


@router.get("/me/export", summary="Download all your data as JSON")
async def export_me(request: Request, user: CurrentUser, db: DbDep) -> dict:
    return await account.export(db, user, client_ip(request))
