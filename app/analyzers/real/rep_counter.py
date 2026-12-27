"""Count repetitions from one signal over time."""

from collections import deque

import numpy as np

GENERIC_EXCURSION = 30.0  # degrees


class RepCounter:
    """Hysteresis between two thresholds, or peak and valley detection for "generic".

    update() returns the start time of a repetition when one has just finished.
    """

    def __init__(self, rep_config: dict) -> None:
        self.kind = rep_config["signal"]
        self.min_rep_ms = rep_config.get("min_rep_ms") or 0
        self._window: deque = deque(maxlen=rep_config.get("smoothing_window") or 1)
        bottom, top = rep_config.get("bottom_below"), rep_config.get("top_above")
        if self.kind == "wrist_above_shoulder":
            # Negated, so that rest (hands down) is "top" and a rep ends back at rest.
            top = 0.15 if top is None else top
            bottom = -0.35 if bottom is None else bottom
            bottom, top = -top, -bottom
        self.bottom, self.top = bottom, top
        self.phase = "unknown"
        self.away = False  # in the middle of a repetition
        self.value: float | None = None  # smoothed signal
        self._start: float | None = None
        self._direction = 0
        self._low = self._high = None
        self._peak = 0.0

    def update(self, value: float, t_ms: float) -> float | None:
        if np.isnan(value):
            return None
        if self.kind == "wrist_above_shoulder":
            value = -value
        self._window.append(value)
        self.value = float(np.mean(self._window))  # only past samples: live, not centred
        if self._start is None:
            self._start = t_ms
        if self.kind == "generic":
            return self._peaks(self.value, t_ms)
        return self._thresholds(self.value, t_ms)

    def _finish(self, t_ms: float) -> float | None:
        start, self._start, self.away = self._start, t_ms, False
        return start if t_ms - start >= self.min_rep_ms else None

    def _thresholds(self, value: float, t_ms: float) -> float | None:
        if value >= self.top:
            self.phase = "up"
        elif value <= self.bottom:
            self.phase = "down"
        else:
            self.phase = "transition"
        if not self.away:
            if value >= self.top:
                self._start = t_ms  # a rep starts when the body leaves the top
            elif value < self.bottom:
                self.away = True
            return None
        return self._finish(t_ms) if value > self.top else None

    def _peaks(self, value: float, t_ms: float) -> float | None:
        if not self._direction:  # which way the first big movement goes
            self._low = value if self._low is None else min(self._low, value)
            self._high = value if self._high is None else max(self._high, value)
            if value - self._low >= GENERIC_EXCURSION:
                self._direction, self._low = 1, self._low
            elif self._high - value >= GENERIC_EXCURSION:
                self._direction, self._low = -1, -self._high
            else:
                self.phase = "up"
                return None
            self.away, self._peak, self.phase = True, self._direction * value, "down"
            return None
        signed = self._direction * value
        if not self.away:
            if signed <= self._low:
                self._low, self._start = signed, t_ms
            elif signed - self._low >= GENERIC_EXCURSION:
                self.away, self._peak = True, signed
        else:
            self._peak = max(self._peak, signed)
            if self._peak - signed >= GENERIC_EXCURSION:
                self._low, self.phase = signed, "up"
                return self._finish(t_ms)
        self.phase = "down" if self.away else "up"
        return None
