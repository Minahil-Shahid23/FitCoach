"""User and profile bodies (spec 8.2)."""

from datetime import date, datetime, time
from typing import Literal
from zoneinfo import available_timezones

from pydantic import Field, field_validator

from app.schemas.common import ORMModel, StrictModel

FitnessLevel = Literal["beginner", "intermediate", "advanced"]
Units = Literal["metric", "imperial"]


class ProfileOut(ORMModel):
    """Stored profile."""

    date_of_birth: date | None
    sex: str | None
    height_cm: float | None
    weight_kg: float | None
    fitness_level: FitnessLevel
    timezone: str
    reminder_enabled: bool
    reminder_time: time | None
    units: Units


class UserOut(ORMModel):
    """A user as shown to clients. Never contains the password hash."""

    id: int
    email: str
    name: str
    role: Literal["exerciser", "admin"]
    is_active: bool
    email_verified_at: datetime | None
    created_at: datetime


class MeOut(UserOut):
    """The logged-in user with their profile."""

    profile: ProfileOut


class UpdateMeIn(StrictModel):
    """All fields optional: only the ones sent are changed. Heights and weights are metric."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    date_of_birth: date | None = None
    sex: str | None = Field(default=None, max_length=20)
    height_cm: float | None = Field(default=None, ge=100, le=250)
    weight_kg: float | None = Field(default=None, ge=25, le=300)
    fitness_level: FitnessLevel | None = None
    timezone: str | None = Field(default=None, max_length=64)
    reminder_enabled: bool | None = None
    reminder_time: time | None = None
    units: Units | None = None

    @field_validator("name", "fitness_level", "timezone", "reminder_enabled", "units")
    @classmethod
    def not_null(cls, value):
        """These columns cannot be empty, so an explicit null is a mistake."""
        if value is None:
            raise ValueError("cannot be null")
        return value

    @field_validator("timezone")
    @classmethod
    def known_timezone(cls, value: str | None) -> str | None:
        if value is not None and value not in available_timezones():
            raise ValueError("unknown time zone")
        return value

    @field_validator("date_of_birth")
    @classmethod
    def in_the_past(cls, value: date | None) -> date | None:
        if value is not None and not date(1900, 1, 1) <= value < date.today():
            raise ValueError("must be a date in the past")
        return value


class DeleteMeIn(StrictModel):
    """Deleting an account requires the password again."""

    password: str = Field(min_length=1, max_length=200)
