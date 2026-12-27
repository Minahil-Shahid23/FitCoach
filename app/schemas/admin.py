"""Admin bodies."""

from datetime import date, datetime
from typing import Literal

from pydantic import ConfigDict, Field

from app.schemas.common import ORMModel, StrictModel
from app.schemas.session import SessionDetail

Role = Literal["exerciser", "admin"]
ModelKind = Literal["classifier", "form"]


class AdminUserOut(ORMModel):
    id: int
    email: str
    name: str
    role: Role
    is_active: bool
    created_at: datetime
    deleted_at: datetime | None


class AdminUserPatch(StrictModel):
    role: Role | None = None
    is_active: bool | None = None


class AuditOut(ORMModel):
    id: int
    user_id: int | None
    action: str
    target_table: str | None
    target_id: int | None
    ip: str | None
    details: dict | None
    created_at: datetime


class DayCount(ORMModel):
    date: date
    sessions: int


class Stats(ORMModel):
    users: int
    active_users: int
    sessions: int
    sessions_per_day: list[DayCount] = Field(description="Last 30 days, UTC")
    reps: int
    average_score: float | None
    average_latency_p50_ms: float | None
    average_latency_p95_ms: float | None
    thumbs_up_rate: float | None


class AdminSessionOut(SessionDetail):
    user_id: int


class ModelOut(ORMModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())

    id: int
    kind: ModelKind
    exercise_id: int | None
    version: str
    file_path: str
    sha256: str
    metrics: dict
    is_active: bool
    uploaded_by: int | None
    created_at: datetime


class DatasetOut(ORMModel):
    id: int
    filename: str
    path: str
    size_bytes: int
    created_at: datetime


class RetrainIn(StrictModel):
    params: dict = Field(default_factory=dict)


class RetrainOut(ORMModel):
    id: int
    status: str
    params: dict
    created_at: datetime
