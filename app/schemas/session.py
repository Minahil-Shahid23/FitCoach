"""Workout session bodies."""

from datetime import datetime
from typing import Literal

from pydantic import Field

from app.schemas.common import ORMModel, StrictModel

SessionStatus = Literal["active", "paused", "completed", "interrupted"]
TargetReps = Field(ge=1, le=100)


class StartSessionIn(StrictModel):
    exercise_slug: str = Field(min_length=1, max_length=60)
    target_reps: int = TargetReps
    plan_id: int | None = None


class NewSetIn(StrictModel):
    """Both fields default to those of the previous set."""

    exercise_slug: str | None = Field(default=None, min_length=1, max_length=60)
    target_reps: int | None = Field(default=None, ge=1, le=100)


class NotesIn(StrictModel):
    notes: str | None = Field(max_length=1000)


class SetOut(ORMModel):
    id: int
    set_number: int
    exercise: str
    target_reps: int
    reps_done: int
    avg_score: float | None
    fatigue_index: float | None
    started_at: datetime
    ended_at: datetime | None


class SessionOut(ORMModel):
    id: int
    status: SessionStatus
    plan_id: int | None
    started_at: datetime
    ended_at: datetime | None
    total_reps: int
    avg_quality_score: float | None
    duration_s: int | None
    calories_est: float | None = Field(description="Estimate from MET, weight and active time")
    notes: str | None
    analyzer_name: str
    exercises: list[str] = Field(default_factory=list)


class StartSessionOut(ORMModel):
    session: SessionOut
    set: SetOut
    ws_url: str


class FeedbackOut(ORMModel):
    id: int
    joint: str
    phase: str
    message: str
    severity: str
    attention_weight: float | None


class RepOut(ORMModel):
    id: int
    rep_number: int
    quality_score: float | None
    is_correct: bool | None
    duration_ms: int
    eccentric_ms: int | None
    concentric_ms: int | None
    range_of_motion_deg: float | None
    left_right_asymmetry_deg: float | None
    recorded_at: datetime
    feedback: list[FeedbackOut]


class SetDetail(SetOut):
    reps: list[RepOut]


class SessionDetail(SessionOut):
    sets: list[SetDetail]


class ReplayOut(ORMModel):
    rep_id: int
    rep_number: int
    angle_trajectory: dict[str, list[float]]
    attention_weights: list[float]


class SummarySet(ORMModel):
    set_number: int
    exercise: str
    reps: int
    avg_score: float | None
    fatigue_index: float | None
    fatigued: bool


class ScorePoint(ORMModel):
    set_number: int
    rep_number: int
    score: float | None


class ErrorCount(ORMModel):
    joint: str
    phase: str
    count: int


class RepScore(ORMModel):
    rep_id: int
    set_number: int
    rep_number: int
    score: float


class Tempo(ORMModel):
    eccentric_ms: float | None
    concentric_ms: float | None
    duration_ms: float | None


class SummaryOut(ORMModel):
    session: SessionOut
    sets: list[SummarySet]
    scores: list[ScorePoint]
    top_errors: list[ErrorCount]
    best_rep: RepScore | None
    worst_rep: RepScore | None
    average_tempo: Tempo
    average_asymmetry_deg: float | None
    asymmetric: bool
    calories_est: float | None
    calories_note: str = "Estimate only"
    new_achievements: list[str]
    goals_completed: list[int]
