"""The only types the rest of the backend sees from the machine learning side (spec section 6)."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Severity = Literal["info", "warning", "error"]
Phase = Literal["up", "down", "transition", "unknown"]


class Landmark(BaseModel):
    """One body point. Extra fields are refused so nothing like image data can be smuggled in."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    x: float  # normalized 0..1 by frame width
    y: float  # normalized 0..1 by frame height
    z: float  # MediaPipe relative depth
    visibility: float = Field(ge=0, le=1)


class FrameIn(BaseModel):
    """The landmarks of one camera frame. Never the picture itself."""

    model_config = ConfigDict(extra="forbid")

    frame_index: int = Field(ge=0)
    timestamp_ms: int = Field(ge=0)
    frame_width: int = Field(gt=0)  # needed to correct angles for aspect ratio
    frame_height: int = Field(gt=0)
    landmarks: list[Landmark] = Field(min_length=33, max_length=33)


class Cue(BaseModel):
    """A corrective message."""

    joint: str  # e.g. 'right_knee'
    phase: str  # e.g. 'descent'
    message: str  # e.g. 'Right knee bends inward'
    severity: Severity
    attention_weight: float | None = Field(default=None, ge=0, le=1)


class RepEvent(BaseModel):
    """Everything known about one finished repetition."""

    rep_number: int = Field(ge=1)
    # None only when the real analyzer has neither a model nor a reference rule for the exercise:
    # the rep is counted, but no score is invented.
    quality_score: float | None = Field(default=None, ge=0, le=100)
    is_correct: bool | None = None
    duration_ms: int
    eccentric_ms: int | None = None
    concentric_ms: int | None = None
    range_of_motion_deg: float | None = None
    left_right_asymmetry_deg: float | None = None
    # joint name -> angles over the rep, downsampled to at most 120 samples per joint
    angle_trajectory: dict[str, list[float]] = Field(default_factory=dict)
    attention_weights: list[float] = Field(default_factory=list)  # may be empty
    cues: list[Cue] = Field(default_factory=list)


class FrameResult(BaseModel):
    """The answer to one frame."""

    frame_index: int
    person_detected: bool
    exercise: str | None = None  # detected exercise slug
    exercise_confidence: float | None = None
    exercise_matches_selection: bool | None = None
    phase: Phase = "unknown"
    rep_count: int = 0
    live_cue: Cue | None = None  # shown immediately on screen
    rep_event: RepEvent | None = None  # present only on the frame a rep completes
    processing_ms: float = 0.0
