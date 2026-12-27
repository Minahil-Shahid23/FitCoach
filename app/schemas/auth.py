"""Request and response bodies of the auth routes (spec 8.1)."""

from typing import Annotated

from email_validator import EmailNotValidError, validate_email
from pydantic import AfterValidator, Field, StringConstraints

from app.core.config import get_settings
from app.core.security import password_problem
from app.schemas.common import StrictModel
from app.schemas.user import UserOut


def _strong_enough(value: str) -> str:
    problem = password_problem(value)
    if problem:
        raise ValueError(problem)
    return value


def valid_email(value: str) -> str:
    """Syntax check only, lowercased. `.test` addresses work outside production for demo data."""
    try:
        result = validate_email(
            value,
            check_deliverability=False,
            test_environment=get_settings().ENV != "prod",
        )
    except EmailNotValidError as error:
        raise ValueError(f"value is not a valid email address: {error}") from error
    return result.normalized.lower()


Email = Annotated[str, Field(max_length=254), AfterValidator(valid_email)]
NewPassword = Annotated[str, Field(max_length=128), AfterValidator(_strong_enough)]
Secret = Annotated[str, Field(min_length=1, max_length=200)]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RegisterIn(StrictModel):
    """Sign-up form."""

    name: Name
    email: Email
    password: NewPassword


class LoginIn(StrictModel):
    """Login form. No password rules here: old rules must not lock people out."""

    email: Email
    password: Secret


class TokenPair(StrictModel):
    """What a successful login or refresh returns. The refresh token is shown only once."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserOut


class RefreshIn(StrictModel):
    """A refresh token to exchange or revoke."""

    refresh_token: Secret


class ForgotPasswordIn(StrictModel):
    """Ask for a reset email."""

    email: Email


class ResetPasswordIn(StrictModel):
    """Set a new password using the emailed token."""

    token: Secret
    new_password: NewPassword


class VerifyEmailIn(StrictModel):
    """Token from the verification email."""

    token: Secret


class ChangePasswordIn(StrictModel):
    """Change the password while logged in.

    Send the current refresh_token to stay logged in on this device; all others are revoked.
    """

    current_password: Secret
    new_password: NewPassword
    refresh_token: str | None = Field(default=None, max_length=200)
