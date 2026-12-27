"""Synthetic landmark frames and exercise configs used by several tests."""

from app.analyzers.base import ExerciseConfig
from app.analyzers.schemas import Cue, FrameIn, RepEvent
from scripts.seed_exercises import EXERCISES, cue_rows


def frame_data(index: int, visibility: float = 0.99, fps: float = 15) -> dict:
    """A plain standing pose as JSON-ready data."""
    landmarks = [
        {"x": 0.4 + (i % 2) * 0.2, "y": 0.1 + i * 0.025, "z": 0.0, "visibility": visibility}
        for i in range(33)
    ]
    return {
        "frame_index": index,
        "timestamp_ms": round(index * 1000 / fps),
        "frame_width": 640,
        "frame_height": 480,
        "landmarks": landmarks,
    }


def frame(index: int, visibility: float = 0.99, fps: float = 15) -> FrameIn:
    return FrameIn.model_validate(frame_data(index, visibility, fps))


def exercise_config(slug: str = "squat") -> ExerciseConfig:
    """The config a connection would build from the seeded database."""
    spec = next(e for e in EXERCISES if e["slug"] == slug)
    cues = [
        Cue(joint=r["joint"], phase=r["phase"], message=r["message"], severity=r["severity"])
        for r in cue_rows(spec)
    ]
    return ExerciseConfig(
        slug=slug,
        name=spec["name"],
        joints=spec["joints"],
        reference_angles={},
        rep_config=spec["rep_config"],
        ml_config=spec["ml_config"],
        cues=cues,
    )


def rep_event(number: int, score: float | None = 80, cues: list[Cue] | None = None, **extra):
    """A rep as the analyzer would report it."""
    values = {
        "rep_number": number,
        "quality_score": score,
        "is_correct": None,
        "duration_ms": 3000,
        "eccentric_ms": 1600,
        "concentric_ms": 1400,
        "range_of_motion_deg": 80,
        "left_right_asymmetry_deg": 4,
        "angle_trajectory": {"right_knee": [170, 90, 170]},
        "attention_weights": [0.5, 0.5],
        "cues": cues or [],
    }
    return RepEvent.model_validate(values | extra)


KNEE_CUE = Cue(
    joint="right_knee", phase="bottom", message="Go deeper: bend your right knee more",
    severity="warning",
)  # fmt: skip
