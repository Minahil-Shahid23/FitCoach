"""Chat, feedback rating and plan bodies."""

from datetime import datetime
from typing import Annotated

from pydantic import Field, StringConstraints

from app.schemas.common import ORMModel, StrictModel

Text500 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class ChatIn(StrictModel):
    message: Text500
    session_id: int | None = None


class ChatOut(ORMModel):
    reply: str
    message_id: int


class ChatMessageOut(ORMModel):
    id: int
    role: str
    content: str
    session_id: int | None
    created_at: datetime


class RatingIn(StrictModel):
    helpful: bool


class PlanItemIn(StrictModel):
    exercise_slug: str = Field(min_length=1, max_length=60)
    target_sets: int = Field(ge=1, le=20)
    target_reps: int = Field(ge=1, le=100)
    rest_seconds: int = Field(default=60, ge=0, le=600)


class PlanIn(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    notes: str | None = Field(default=None, max_length=1000)
    items: list[PlanItemIn] = Field(min_length=1, max_length=20)


class PlanItemOut(ORMModel):
    position: int
    exercise_slug: str
    target_sets: int
    target_reps: int
    rest_seconds: int


class PlanOut(ORMModel):
    id: int
    name: str
    notes: str | None
    created_at: datetime
    updated_at: datetime
    items: list[PlanItemOut]
