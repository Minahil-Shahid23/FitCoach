"""The interface every analyzer implements (spec section 6)."""

from typing import Protocol

from pydantic import BaseModel

from app.analyzers.schemas import Cue, FrameIn, FrameResult


class ExerciseConfig(BaseModel):
    """What an analyzer is told about the chosen exercise, read from the database."""

    slug: str
    name: str
    joints: list[str]  # trackable joints for this exercise
    reference_angles: dict  # from exercise_types.reference_angles
    rep_config: dict  # from exercise_types.rep_config
    ml_config: dict  # from exercise_types.ml_config
    cues: list[Cue]  # the cue library for this exercise


class WorkoutAnalyzer(Protocol):
    """Stateful, one instance per WebSocket connection."""

    name: str  # 'dummy', 'real' or 'aiml'

    def start(self, config: ExerciseConfig, starting_rep_count: int = 0) -> None:
        """Begin a set. starting_rep_count lets numbering continue after a reconnect."""

    def process_frame(self, frame: FrameIn) -> FrameResult:
        """Synchronous and CPU-bound. Called from a worker thread."""

    def reset(self) -> None:
        """Clear all internal state (buffers, phase, counters)."""
