"""Exercise catalog bodies, public and admin."""

from typing import Literal

from pydantic import Field, field_validator

from app.schemas.common import ORMModel, StrictModel

Difficulty = Literal["beginner", "intermediate", "advanced"]
CueSeverity = Literal["info", "warning", "error"]
SLUG_PATTERN = r"^[a-z0-9_]{2,60}$"


class ExerciseSummary(ORMModel):
    """One row of the exercise list."""

    id: int
    slug: str
    name: str
    difficulty: Difficulty
    target_muscles: list[str]
    supports_recognition: bool
    experimental: bool


class CueOut(ORMModel):
    """A cue from the library."""

    id: int
    code: str
    joint: str
    phase: str
    message: str
    severity: CueSeverity
    measurable: bool


class ExerciseDetail(ExerciseSummary):
    """Everything a user needs before starting."""

    description: str
    met_value: float
    joints: list[str]
    cues: list[CueOut]
    common_mistakes: list[str]


class ExerciseAdminOut(ORMModel):
    """The full stored row, for administrators."""

    id: int
    slug: str
    name: str
    description: str
    target_muscles: list[str]
    difficulty: Difficulty
    met_value: float
    is_active: bool
    joints: list[str]
    reference_angles: dict
    phase_thresholds: dict
    rep_config: dict
    ml_config: dict


class ExerciseCreate(StrictModel):
    """Fields of a new exercise."""

    slug: str = Field(pattern=SLUG_PATTERN)
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=2000)
    target_muscles: list[str] = Field(default_factory=list, max_length=20)
    difficulty: Difficulty = "beginner"
    met_value: float = Field(gt=0, le=30)
    joints: list[str] = Field(default_factory=list, max_length=12)
    reference_angles: dict = Field(default_factory=dict)
    phase_thresholds: dict = Field(default_factory=dict)
    rep_config: dict = Field(default_factory=dict)
    ml_config: dict = Field(default_factory=dict)


class ExerciseUpdate(StrictModel):
    """Only the sent fields change."""

    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=2000)
    target_muscles: list[str] | None = Field(default=None, max_length=20)
    difficulty: Difficulty | None = None
    met_value: float | None = Field(default=None, gt=0, le=30)
    is_active: bool | None = None
    joints: list[str] | None = Field(default=None, max_length=12)
    reference_angles: dict | None = None
    phase_thresholds: dict | None = None
    rep_config: dict | None = None
    ml_config: dict | None = None

    @field_validator("*")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("cannot be null")
        return value


class CueCreate(StrictModel):
    """A new cue. `{side}` in the message is replaced by left or right."""

    code: str = Field(pattern=SLUG_PATTERN)
    joint: str = Field(min_length=1, max_length=40)
    phase: str = Field(min_length=1, max_length=20)
    message: str = Field(min_length=1, max_length=300)
    severity: CueSeverity = "warning"
    measurable: bool = False


class CueUpdate(StrictModel):
    """Only the sent fields change."""

    message: str | None = Field(default=None, min_length=1, max_length=300)
    severity: CueSeverity | None = None
    measurable: bool | None = None
    is_active: bool | None = None

    @field_validator("*")
    @classmethod
    def not_null(cls, value):
        if value is None:
            raise ValueError("cannot be null")
        return value
