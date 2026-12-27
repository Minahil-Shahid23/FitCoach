"""Goals, achievements and notifications."""

from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import ORMModel, StrictModel

GoalType = Literal["sessions_per_period", "avg_score", "total_reps", "streak_days"]
Period = Literal["week", "month", "none"]


class GoalIn(StrictModel):
    type: GoalType
    target_value: float = Field(gt=0, le=1_000_000)
    period: Period = "none"
    exercise_slug: str | None = Field(default=None, max_length=60)
    start_date: date | None = None
    end_date: date | None = None


class GoalPatch(StrictModel):
    target_value: float | None = Field(default=None, gt=0, le=1_000_000)
    status: Literal["cancelled"] | None = None


class GoalOut(ORMModel):
    id: int
    type: GoalType
    target_value: float
    period: Period
    exercise_slug: str | None
    start_date: date
    end_date: date | None
    status: str
    achieved_at: datetime | None
    current_value: float
    percent: float


class AchievementOut(ORMModel):
    code: str
    name: str
    description: str
    icon: str
    earned: bool
    earned_at: datetime | None


class NotificationOut(ORMModel):
    id: int
    type: str
    title: str
    body: str
    is_read: bool
    created_at: datetime
