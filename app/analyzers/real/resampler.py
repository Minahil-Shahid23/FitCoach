"""Turn frames arriving at any rate into a steady 25 Hz stream.

Velocity features depend on the time between frames, and the training clips had 25 per second.
"""

from dataclasses import dataclass, replace

import numpy as np

TRAIN_FPS = 25  # UCF101; assumed, the notebooks do not record it
STEP_MS = 1000 // TRAIN_FPS
RESTART_GAP_MS = 2000


@dataclass
class Sample:
    """Everything the analyzer keeps about one instant. No pictures, no raw landmarks."""

    t_ms: float
    angles: np.ndarray  # six 2D angles
    visible: np.ndarray  # six flags
    angles_3d: np.ndarray  # right and left of the decisive joint, NaN if unknown
    wrist: float  # hands above shoulders, NaN if unknown
    valid: bool = True


def _between(a: Sample, b: Sample, t_ms: float) -> Sample:
    share = (t_ms - a.t_ms) / (b.t_ms - a.t_ms)

    def mix(x, y):
        return x + (y - x) * share

    return Sample(
        t_ms,
        mix(a.angles, b.angles),
        a.visible & b.visible,
        mix(a.angles_3d, b.angles_3d),
        mix(a.wrist, b.wrist),
    )


class Resampler:
    """Linear interpolation on the client's timestamps."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        self._last_time: float | None = None  # last frame received, usable or not
        self._last: Sample | None = None  # last usable frame
        self._gap = False  # an unusable frame arrived since the last usable one
        self._next = 0.0  # next grid instant

    def push(self, t_ms: int, sample: Sample | None) -> list[Sample]:
        """Add one frame (None if unusable) and return the grid samples it completes.

        Instants next to an unusable frame repeat the last good values and are marked invalid.
        """
        if self._last_time is not None and t_ms <= self._last_time:
            return []
        if self._last_time is not None and t_ms - self._last_time > RESTART_GAP_MS:
            self.reset()
        self._last_time = t_ms

        if self._last is None:
            if sample is None:
                return []
            self._last, self._next = sample, t_ms + STEP_MS
            return [sample]

        out = []
        while self._next <= t_ms:
            if sample is None or self._gap:
                out.append(replace(self._last, t_ms=self._next, valid=False))
            else:
                out.append(_between(self._last, sample, self._next))
            self._next += STEP_MS
        if sample is None:
            self._gap = True
        else:
            self._last, self._gap = sample, False
        return out
