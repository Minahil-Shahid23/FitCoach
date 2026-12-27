"""Synthetic movements with a known number of repetitions."""

import math

from app.analyzers.real.analyzer import RealAnalyzer
from app.analyzers.real.model_store import ModelStore
from app.analyzers.schemas import FrameIn
from scripts.replay_landmarks import config_for
from scripts.synthetic import squat_frame


def squat_frames(reps: int, fps: float = 15, period_s: float = 2.4, start: int = 0):
    """Stand, squat `reps` times, stand."""
    total = int((reps * period_s + 1.0) * fps)
    for index in range(total):
        seconds = index / fps
        depth = 0.0
        if seconds < reps * period_s:
            depth = (1 - math.cos(2 * math.pi * seconds / period_s)) / 2
        yield FrameIn.model_validate(
            squat_frame(start + index, start + round(seconds * 1000), depth)
        )


def reference(threshold=100.0, direction="correct_lower", reliable=True) -> dict:
    return {
        "threshold": threshold,
        "direction": direction,
        "scale": 10.0,
        "rule_reliable": reliable,
    }


def squat_analyzer(store: ModelStore | None = None, ref: dict | None = None, **ml):
    config = config_for("squat")
    config.ml_config.update({"reference": ref} | ml)
    analyzer = RealAnalyzer(store or ModelStore())
    analyzer.start(config)
    return analyzer


class FakeModel:
    """Fixed answers, to test the wiring around a model."""

    def __init__(self, probabilities, weights=None):
        import numpy as np

        self.probabilities = np.array(probabilities)
        self.weights = np.array(weights or [1 / 7] * 7)
        self.windows = []

    def predict(self, window):
        self.windows.append(window)
        return self.probabilities, self.weights


def run(analyzer, frames):
    results = [analyzer.process_frame(frame) for frame in frames]
    return results, [r.rep_event for r in results if r.rep_event]
