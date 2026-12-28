"""Wraps aiml/live_analyzer.py in the backend's WorkoutAnalyzer interface.

Who does what:
* squat, push-up, wall push-up, pull-up, jumping jack: the module counts and scores.
* the other five: the module cannot count them, so the backend's RepCounter finds the
  repetition and the module scores that segment.
"""

import time
from collections import deque

import numpy as np
from live_analyzer import VIS_IDX, LiveAnalyzer
from rep_counter import COLS, PARAMS, angles8

from app.analyzers.base import ExerciseConfig
from app.analyzers.real.rep_counter import RepCounter
from app.analyzers.schemas import Cue, FrameIn, FrameResult, RepEvent

FPS = 25  # the module's windows and frame gaps assume UCF101 video speed
STEP_MS = 1000 / FPS
MAX_GAP_MS = 500  # do not invent movement across a longer pause
HISTORY = FPS * 10  # same length as the module's own buffer
TRAJECTORY_SAMPLES = 120
JOINTS = ["right_knee", "left_knee", "right_hip", "left_hip", "right_elbow", "left_elbow"]
# The team's guide: form results of these models are not reliable, so they are not shown.
UNRELIABLE = {"BenchPress", "CleanAndJerk", "JumpingJack", "PullUps", "JumpRope"}
UNRELIABLE_CUE = Cue(
    joint="none",
    phase="none",
    message="Form feedback for this exercise is experimental and is not scored",
    severity="info",
)


class AimlAnalyzer:
    """One instance per connection. The models in the engine are shared and read-only."""

    name = "aiml"

    def __init__(self, engine) -> None:
        self.engine = engine
        self.config: ExerciseConfig | None = None
        self.reset()

    def reset(self) -> None:
        self.rep_count = 0
        self._previous: tuple[int, np.ndarray] | None = None
        self._next_t = 0.0
        self._records: deque = deque(maxlen=HISTORY)  # (frame number, t_ms, 8 angles)
        self._pending: deque[RepEvent] = deque()
        if self.config is not None:
            self._live = LiveAnalyzer(self.engine, self.exercise, fps=FPS)
            self._counter = RepCounter(self.config.rep_config)

    def start(self, config: ExerciseConfig, starting_rep_count: int = 0) -> None:
        self.config = config
        # "PushUps_form_model.h5" -> "PushUps", the module's name for the exercise
        self.exercise = config.ml_config["form_model_file"].removesuffix("_form_model.h5")
        self.reset()
        self.rep_count = starting_rep_count

    # --- input ---------------------------------------------------------------

    def _resample(self, t_ms: int, points: np.ndarray):
        """Yield (t, landmarks) at a steady 25 fps, whatever rate the browser sends."""
        previous, self._previous = self._previous, (t_ms, points)
        if previous is None or not 0 < t_ms - previous[0] <= MAX_GAP_MS:
            self._next_t = t_ms + STEP_MS
            yield t_ms, points
            return
        while self._next_t <= t_ms:
            share = (self._next_t - previous[0]) / (t_ms - previous[0])
            yield self._next_t, previous[1] + share * (points - previous[1])
            self._next_t += STEP_MS

    def _signal(self, angles: np.ndarray) -> float:
        joint = self.config.rep_config.get("primary_joint") or self.config.ml_config[
            "decisive_joint"
        ]
        right = JOINTS.index(f"right_{joint}")
        return float(angles[right : right + 2].mean())

    def _push(self, t_ms: float, points: np.ndarray) -> None:
        before = self._live.n
        output = self._live.push(points)
        if self._live.n == before:
            return  # not fully visible: the module ignored the frame
        angles = angles8(points[None, :, :2])[0]
        self._records.append((self._live.n - 1, t_ms, angles))
        finished = None
        if self.config.rep_config["signal"] != "wrist_above_shoulder":
            finished = self._counter.update(self._signal(angles), t_ms)
        if self.exercise in PARAMS:
            self._collect(output["new_reps"])
        elif finished is not None:
            self._score_segment(finished)

    # --- repetitions ---------------------------------------------------------

    def _collect(self, new_reps: list[dict]) -> None:
        """Turn repetitions confirmed by the module into events."""
        cols = list(COLS[self.exercise])
        sign = -1 if PARAMS[self.exercise][0] == "peak" else 1  # make the rep a valley
        for item in new_reps:
            number = item["rep"] - 1
            centre = self._live.counted[number]
            previous = self._live.counted[number - 1] if number else -1
            records = [r for r in self._records if r[0] > previous]
            if not records:
                continue
            signal = sign * np.array([r[2][cols].mean() for r in records])
            c = int(np.argmin([abs(r[0] - centre) for r in records]))
            start = self._edge(signal, c, -1)
            end = self._edge(signal, c, 1)
            self._emit(records[start : end + 1], c - start, item)

    @staticmethod
    def _edge(signal: np.ndarray, centre: int, step: int) -> int:
        """First frame outward from the turning point that is back at rest."""
        side = signal[: centre + 1] if step < 0 else signal[centre : centre + FPS * 3]
        rest = side.max() - 0.1 * (side.max() - signal[centre])
        hits = np.flatnonzero(side >= rest)
        return int(hits[-1]) if step < 0 else centre + int(hits[0])

    def _score_segment(self, start_ms: float) -> None:
        records = [r for r in self._records if r[1] >= start_ms]
        if len(records) < 5:
            return
        angles = np.stack([r[2] for r in records])
        per_rep = self.engine.analyze_angles(angles, self.exercise)["per_rep"]
        signal = [self._signal(a) for a in angles]
        turn = np.argmax if self.config.ml_config["decisive_mode"] == "max" else np.argmin
        self._emit(records, int(turn(signal)), per_rep[0])

    def _emit(self, records: list, turn: int, verdict: dict) -> None:
        angles = np.stack([r[2] for r in records])[:, :6]
        ml = self.config.ml_config
        right = JOINTS.index(f"right_{ml['decisive_joint']}")
        sides = angles[:, right : right + 2]
        extremes = sides.max(0) if ml["decisive_mode"] == "max" else sides.min(0)
        both = sides.mean(axis=1)

        score, correct, cues = verdict["score"], verdict["correct"], []
        if self.exercise in UNRELIABLE:
            score, correct, cues = None, None, [UNRELIABLE_CUE]
        elif not correct:
            joint = verdict["joint"]
            cues = [
                Cue(
                    joint=joint.replace(" ", "_") if joint else "none",
                    phase=verdict["phase"] or "none",
                    message=verdict["feedback"],
                    severity="warning",
                )
            ]

        self.rep_count += 1
        duration = int(records[-1][1] - records[0][1])
        eccentric = int(records[turn][1] - records[0][1])
        keep = np.linspace(0, len(records) - 1, min(len(records), TRAJECTORY_SAMPLES))
        keep = keep.round().astype(int)
        self._pending.append(
            RepEvent(
                rep_number=self.rep_count,
                quality_score=score,
                is_correct=correct,
                duration_ms=duration,
                eccentric_ms=eccentric,
                concentric_ms=duration - eccentric,
                range_of_motion_deg=round(float(both.max() - both.min()), 1),
                left_right_asymmetry_deg=round(float(abs(extremes[0] - extremes[1])), 1),
                angle_trajectory={
                    name: [round(float(angles[i, column]), 2) for i in keep]
                    for column, name in enumerate(JOINTS)
                },
                cues=cues,  # attention_weights stays empty: the module does not return any
            )
        )

    # --- interface -----------------------------------------------------------

    def process_frame(self, frame: FrameIn) -> FrameResult:
        if self.config is None:
            raise RuntimeError("start() must be called before process_frame()")
        started = time.perf_counter()
        points = np.array(
            [(p.x, p.y, p.z, p.visibility) for p in frame.landmarks], dtype="float32"
        )
        # The module measures angles on raw normalized x, y and was trained on 4:3 video
        # (UCF101, 320x240). Stretch x so that a 16:9 camera looks the same to it.
        points[:, 0] *= (frame.frame_width / frame.frame_height) / (4 / 3)
        detected = bool(points[VIS_IDX, 3].mean() >= 0.5)
        if detected:
            for t_ms, sample in self._resample(frame.timestamp_ms, points):
                self._push(t_ms, sample)
        else:
            self._previous = None
        # The protocol carries one repetition per frame; any others wait for the next one.
        event = self._pending.popleft() if self._pending else None
        return FrameResult(
            frame_index=frame.frame_index,
            person_detected=detected,
            phase=self._counter.phase if detected else "unknown",
            # repetitions still waiting to be sent are not shown yet
            rep_count=self.rep_count - len(self._pending),
            live_cue=event.cues[0] if event and event.cues else None,
            rep_event=event,
            processing_ms=(time.perf_counter() - started) * 1000,
        )

    def finish(self) -> list[RepEvent]:
        """End of the set: confirm a last repetition still waiting and hand over the rest."""
        if self.config is None:
            return []
        if self.exercise in PARAMS:
            self._collect(self._live.flush()["new_reps"])
        events = list(self._pending)
        self._pending.clear()
        return events
