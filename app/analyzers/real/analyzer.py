"""RealAnalyzer: frames in, repetitions, scores and cues out."""

import logging
import time
from collections import deque

import numpy as np

from app.analyzers.base import ExerciseConfig
from app.analyzers.real import features, geometry, scorer
from app.analyzers.real.model_store import CLASSIFIER, ModelStore
from app.analyzers.real.recognizer import Recognizer
from app.analyzers.real.rep_counter import RepCounter
from app.analyzers.real.resampler import Resampler, Sample
from app.analyzers.schemas import Cue, FrameIn, FrameResult, RepEvent
from app.core.config import get_settings

logger = logging.getLogger(__name__)

PRE_ROLL = 90  # grid frames kept from before a repetition, for window padding
HISTORY = 1500  # one minute; a longer "repetition" is cut off
MAX_INVALID = 0.2
TRAJECTORY_SAMPLES = 120
LOW_FPS = 10
LOW_FPS_SPAN_MS = 3000
LOW_FPS_CUE = Cue(
    joint="none",
    phase="none",
    message="The camera is sending too few frames; counting may be inaccurate",
    severity="info",
)


class RealAnalyzer:
    """One instance per connection. The models in the store are shared and read-only."""

    name = "real"

    def __init__(self, store: ModelStore) -> None:
        self.store = store
        self.config: ExerciseConfig | None = None
        self.reset()

    def reset(self) -> None:
        self.rep_count = 0
        self._resampler = Resampler()
        self._history: deque[Sample] = deque(maxlen=HISTORY)
        self._times: deque[int] = deque()
        self._first_time: int | None = None
        self._last_low_fps = 0
        self._warned = False  # one live cue per repetition

    def start(self, config: ExerciseConfig, starting_rep_count: int = 0) -> None:
        self.reset()
        self.config = config
        self.rep_count = starting_rep_count
        ml = config.ml_config
        self.kind = ml["decisive_joint"]
        self.counter = RepCounter(config.rep_config)
        self.recognizer = Recognizer(self.store.get(CLASSIFIER), ml.get("classifier_index"))
        self.form_model = self.store.get(ml["form_model_file"])
        if not config.rep_config.get("calibrated"):
            logger.info("Rep counting for %s is provisional (not calibrated)", config.slug)

    def _sample(self, frame: FrameIn) -> Sample | None:
        points = geometry.to_array(frame)
        visible = geometry.visible_joints(points)
        if not geometry.usable(visible, self.config.joints):
            return None
        size = frame.frame_width, frame.frame_height
        return Sample(
            frame.timestamp_ms,
            geometry.angles_2d(points, *size),
            visible,
            geometry.angles_3d(points, self.kind),
            geometry.wrist_height(points, *size),
        )

    def _sides(self, sample: Sample, three_d: bool = False) -> np.ndarray:
        """Right and left angle of the decisive joint, NaN where not visible."""
        if three_d:
            return sample.angles_3d
        first = 2 * geometry.KINDS.index(self.kind)
        return np.where(sample.visible[first : first + 2], sample.angles[first : first + 2], np.nan)

    def _signal(self, sample: Sample) -> float:
        if self.counter.kind == "wrist_above_shoulder":
            return sample.wrist
        joint = self.config.rep_config.get("primary_joint") or self.kind
        first = 2 * geometry.KINDS.index(joint)
        seen = sample.angles[first : first + 2][sample.visible[first : first + 2]]
        return float(seen.mean()) if len(seen) else np.nan

    def _rep(self, start_ms: float) -> RepEvent | None:
        history = list(self._history)
        first = next((i for i, s in enumerate(history) if s.t_ms >= start_ms), 0)
        rep = history[first:]
        buffered = history[max(0, first - PRE_ROLL) :]
        self._history.clear()
        self._history.extend(history[-PRE_ROLL:])
        self._warned = False
        if sum(not s.valid for s in rep) > MAX_INVALID * len(rep):
            return None

        ml = self.config.ml_config
        mode, three_d = ml["decisive_mode"], bool(ml.get("uses_3d"))
        table = np.array([self._sides(s, three_d) if s.valid else (np.nan, np.nan) for s in rep])
        if np.isnan(table).all():
            sides, decisive = np.array([np.nan, np.nan]), len(rep) // 2
        else:
            worst = np.inf if mode == "min" else -np.inf
            filled = np.where(np.isnan(table), worst, table)
            best = filled.min(axis=0) if mode == "min" else filled.max(axis=0)
            sides = np.where(np.isinf(best), np.nan, best)
            value = scorer.extreme(sides, mode)
            column = 0 if sides[0] == value else 1
            decisive = int(np.flatnonzero(table[:, column] == value)[0])

        angles = np.array([s.angles for s in buffered])
        in_buffer = len(buffered) - len(rep) + decisive
        p_correct = weights = None
        known = not np.isnan(sides).all()
        if self.form_model and (ml["n_features"] == 12 or known):
            extra = scorer.extreme(sides, mode) if ml["n_features"] == 13 else None
            window = features.form_window(angles, in_buffer, extra)
            probabilities, weights = self.form_model.predict(window)
            p_correct = float(probabilities[0])
        result = scorer.score(
            ml,
            sides,
            p_correct,
            weights,
            in_buffer - features.window_start(len(angles), in_buffer),
            get_settings().CORRECT_SCORE_THRESHOLD,
        )

        self.rep_count += 1
        duration = int(rep[-1].t_ms - rep[0].t_ms)
        eccentric = int(rep[decisive].t_ms - rep[0].t_ms)
        keep = np.linspace(0, len(rep) - 1, min(len(rep), TRAJECTORY_SAMPLES)).round().astype(int)
        moved = table[~np.isnan(table).all(axis=1)]
        rom = None
        if len(moved):
            per_frame = np.nanmean(moved, axis=1)
            rom = round(float(per_frame.max() - per_frame.min()), 1)
        return RepEvent(
            rep_number=self.rep_count,
            quality_score=result.quality,
            is_correct=result.is_correct,
            duration_ms=duration,
            eccentric_ms=eccentric,
            concentric_ms=duration - eccentric,
            range_of_motion_deg=rom,
            left_right_asymmetry_deg=result.asymmetry,
            angle_trajectory={
                name: [round(float(rep[i].angles[column]), 2) for i in keep]
                for column, name in enumerate(geometry.ANGLE_NAMES)
            },
            attention_weights=[] if weights is None else [float(w) for w in weights],
            cues=result.cues,
        )

    def _low_fps(self, t_ms: int) -> bool:
        """True (at most every 3 s) while the client sends fewer than 10 frames a second."""
        if self._first_time is None or (self._times and t_ms - self._times[-1] > 2000):
            self._first_time = t_ms
            self._times.clear()
        self._times.append(t_ms)
        while self._times[0] <= t_ms - LOW_FPS_SPAN_MS:
            self._times.popleft()
        slow = (
            t_ms - self._first_time >= LOW_FPS_SPAN_MS
            and len(self._times) < LOW_FPS * LOW_FPS_SPAN_MS / 1000
        )
        if slow and t_ms - self._last_low_fps >= LOW_FPS_SPAN_MS:
            self._last_low_fps = t_ms
            return True
        return False

    def process_frame(self, frame: FrameIn) -> FrameResult:
        if self.config is None:
            raise RuntimeError("start() must be called before process_frame()")
        started = time.perf_counter()
        sample = self._sample(frame)
        live, rep_event = None, None
        for grid in self._resampler.push(frame.timestamp_ms, sample):
            self._history.append(grid)
            if not grid.valid:
                continue
            self.recognizer.push(grid.angles)
            finished = self.counter.update(self._signal(grid), grid.t_ms)
            if finished is not None:
                rep_event = self._rep(finished) or rep_event
            elif self.counter.away and not self._warned:
                sides = self._sides(grid, bool(self.config.ml_config.get("uses_3d")))
                live = scorer.live_cue(self.config.ml_config, sides)
                self._warned = live is not None
        if self._low_fps(frame.timestamp_ms):
            live = live or LOW_FPS_CUE
        exercise, confidence, matches = self.recognizer.result()
        phase = self.counter.phase if sample is not None else "unknown"
        if self.counter.kind == "wrist_above_shoulder":
            phase = {"up": "down", "down": "up"}.get(phase, phase)  # the signal is negated
        return FrameResult(
            frame_index=frame.frame_index,
            person_detected=sample is not None,
            exercise=exercise,
            exercise_confidence=confidence,
            exercise_matches_selection=matches,
            phase=phase,
            rep_count=self.rep_count,
            live_cue=live,
            rep_event=rep_event,
            processing_ms=(time.perf_counter() - started) * 1000,
        )
