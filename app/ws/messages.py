"""WebSocket messages (spec 9.2)."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.analyzers.schemas import FrameIn, FrameResult

ControlType = Literal["pause", "resume", "stop", "next_set", "ping"]
WarningCode = Literal["no_person", "low_visibility", "server_busy", "exercise_mismatch"]


class AuthMsg(BaseModel):
    type: Literal["auth"]
    token: str


class FrameMsg(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["frame"]
    data: FrameIn


class ControlMsg(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: ControlType
    exercise_slug: str | None = Field(default=None, max_length=60)  # only for next_set
    target_reps: int | None = Field(default=None, ge=1, le=100)  # only for next_set


client_message = TypeAdapter(Annotated[FrameMsg | ControlMsg, Field(discriminator="type")])


class ReadyMsg(BaseModel):
    type: Literal["ready"] = "ready"
    session_id: int
    set_id: int
    set_number: int
    exercise: str
    resumed: bool
    last_rep_number: int


class ResultMsg(BaseModel):
    type: Literal["result"] = "result"
    data: FrameResult


class WarningMsg(BaseModel):
    type: Literal["warning"] = "warning"
    code: WarningCode
    message: str


class StateMsg(BaseModel):
    type: Literal["state"] = "state"
    status: Literal["active", "paused", "completed"]


class SummaryMsg(BaseModel):
    type: Literal["summary"] = "summary"
    data: dict


class ErrorMsg(BaseModel):
    type: Literal["error"] = "error"
    code: str
    message: str


class PongMsg(BaseModel):
    type: Literal["pong"] = "pong"
