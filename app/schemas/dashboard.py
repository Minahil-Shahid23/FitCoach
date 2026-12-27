"""Dashboard responses."""

from datetime import date
from typing import Literal

from pydantic import BaseModel


class Totals(BaseModel):
    total_sessions: int
    total_reps: int
    average_score: float | None
    active_minutes: float
    calories_est: float
    calories_note: str = "Estimate only"


class TrendPoint(BaseModel):
    date: date
    average_score: float
    reps: int


class Trend(BaseModel):
    bucket: Literal["day", "week"]
    points: list[TrendPoint]


class CommonError(BaseModel):
    exercise: str
    joint: str
    phase: str
    count: int
    percent: float


class ExerciseBest(BaseModel):
    exercise: str
    best_set_avg_score: float | None
    most_reps_in_set: int
    best_rep_score: float | None


class PersonalBests(BaseModel):
    exercises: list[ExerciseBest]
    longest_streak: int


class Streak(BaseModel):
    current: int
    longest: int
    last_active_day: date | None


class SessionRange(BaseModel):
    session_id: int
    date: date
    range_of_motion_deg: float


class Insight(BaseModel):
    exercise: str
    fatigue_index: float | None
    fatigued: bool
    asymmetry_deg: float | None
    asymmetric: bool
    eccentric_ms: float | None
    concentric_ms: float | None
    duration_ms: float | None
    range_of_motion_deg: float | None
    range_of_motion_trend: list[SessionRange]


class Week(BaseModel):
    sessions: int
    reps: int
    average_score: float | None
    active_minutes: float


class WeekChange(BaseModel):
    sessions: int
    reps: int
    average_score: float | None
    active_minutes: float


class WeeklyReport(BaseModel):
    start: date
    end: date
    current: Week
    previous: Week
    change: WeekChange
    most_common_error: CommonError | None
    best_day: date | None
