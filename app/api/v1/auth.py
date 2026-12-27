"""Auth routes. They only translate HTTP into service calls."""

from fastapi import APIRouter, BackgroundTasks, Request

from app.api.deps import ERROR_RESPONSES, CurrentUser, DbDep
from app.core.ratelimit import client_ip, limiter
from app.integrations.email import get_email_sender
from app.schemas.auth import (
    ChangePasswordIn,
    ForgotPasswordIn,
    LoginIn,
    RefreshIn,
    RegisterIn,
    ResetPasswordIn,
    TokenPair,
    VerifyEmailIn,
)
from app.schemas.common import Message
from app.schemas.user import UserOut
from app.services import auth as service

router = APIRouter(prefix="/auth", tags=["auth"], responses=ERROR_RESPONSES)


def _send_later(tasks: BackgroundTasks, mail: service.OutgoingEmail | None) -> None:
    if mail:
        tasks.add_task(get_email_sender().send, mail.to, mail.subject, mail.body)


def _pair(login: service.Login) -> TokenPair:
    return TokenPair(
        access_token=login.access_token,
        refresh_token=login.refresh_token,
        user=UserOut.model_validate(login.user),
    )


@router.post("/register", response_model=UserOut, status_code=201, summary="Create an account")
@limiter.limit("10/hour")
async def register(request: Request, body: RegisterIn, db: DbDep, tasks: BackgroundTasks):
    user, mail = await service.register(db, body.name, body.email, body.password)
    _send_later(tasks, mail)
    return user


@router.post("/login", response_model=TokenPair, summary="Sign in")
@limiter.limit("5/minute")
async def login(request: Request, body: LoginIn, db: DbDep):
    agent = request.headers.get("user-agent")
    return _pair(await service.login(db, body.email, body.password, client_ip(request), agent))


@router.post("/refresh", response_model=TokenPair, summary="Rotate the refresh token")
async def refresh(request: Request, body: RefreshIn, db: DbDep):
    agent = request.headers.get("user-agent")
    return _pair(await service.refresh(db, body.refresh_token, agent))


@router.post("/logout", response_model=Message, summary="Revoke a refresh token")
async def logout(body: RefreshIn, user: CurrentUser, db: DbDep):
    await service.logout(db, user.id, body.refresh_token)
    return Message(message="Logged out")


@router.post("/forgot-password", response_model=Message, summary="Email a password reset link")
@limiter.limit("3/hour")
async def forgot_password(
    request: Request, body: ForgotPasswordIn, db: DbDep, tasks: BackgroundTasks
):
    _send_later(tasks, await service.forgot_password(db, body.email))
    return Message(message="If the account exists, a reset email has been sent")


@router.post("/reset-password", response_model=Message, summary="Set a new password")
async def reset_password(request: Request, body: ResetPasswordIn, db: DbDep):
    await service.reset_password(db, body.token, body.new_password, client_ip(request))
    return Message(message="Password updated")


@router.post("/verify-email", response_model=Message, summary="Confirm an email address")
async def verify_email(body: VerifyEmailIn, db: DbDep):
    await service.verify_email(db, body.token)
    return Message(message="Email verified")


@router.post("/resend-verification", response_model=Message, summary="Send the link again")
@limiter.limit("5/hour")
async def resend_verification(
    request: Request, user: CurrentUser, db: DbDep, tasks: BackgroundTasks
):
    _send_later(tasks, await service.resend_verification(db, user))
    return Message(message="If your email is not verified yet, a link has been sent")


@router.post("/change-password", response_model=Message, summary="Change your password")
async def change_password(request: Request, body: ChangePasswordIn, user: CurrentUser, db: DbDep):
    await service.change_password(
        db,
        user,
        body.current_password,
        body.new_password,
        body.refresh_token,
        client_ip(request),
    )
    return Message(message="Password changed")
