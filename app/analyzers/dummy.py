"""A fake but realistic analyzer (spec 6.1).

It ignores the coordinates and simulates a repetition every 45 frames, so the frontend and the
whole backend can be built and tested without any machine learning. Its output is invented:
it says nothing about how the person actually moved.
"""

import math
import random
import time

from app.analyzers.base import ExerciseConfig
from app.analyzers.schemas import Cue, FrameIn, FrameResult, Phase, RepEvent

REP_PERIOD_FRAMES = 45
DOWN_END = 0.40  # first 40 % of the cycle is the way down
TRANSITION_END = 0.50  # the next 10 % is the turn-around, the rest is the way up
FLAWED_SHARE = 0.30
MIN_VISIBILITY = 0.5
MISMATCH_CONFIDENCE = 0.9


class DummyAnalyzer:
    """Deterministic for a given seed, so tests are repeatable."""

    name = "dummy"

    def __init__(
        self, seed: int = 0, correct_threshold: float = 70, force_mismatch: bool = False
    ) -> None:
        self.seed = seed
        self.threshold = correct_threshold
        self.force_mismatch = force_mismatch
        self.config: ExerciseConfig | None = None
        self.reset()

    def reset(self) -> None:
        """Forget the current set."""
        self.rep_count = 0
        self._position = 0  # frames of the current cycle already processed
        self._cycle_start_ms = 0
        self._plan: dict = {}

    def start(self, config: ExerciseConfig, starting_rep_count: int = 0) -> None:
        """Begin a set."""
        self.reset()
        self.config = config
        self.rep_count = starting_rep_count

    def _plan_rep(self, number: int) -> dict:
        """Decide score and mistakes before the rep starts, so the live cue matches the result.

        Seeding with the rep number means a resumed session gets the same reps as before.
        """
        assert self.config is not None
        rng = random.Random(f"{self.seed}:{number}")
        flawed = rng.random() < FLAWED_SHARE
        low, high = (55, self.threshold - 0.1) if flawed else (self.threshold, 98)
        score = round(rng.uniform(min(low, high), max(low, high)), 1)
        cues: list[Cue] = []
        library = [c for c in self.config.cues if c.severity != "info"]
        if flawed and library:
            for cue in rng.sample(library, min(rng.randint(1, 2), len(library))):
                side = rng.choice(["left", "right"])
                joint = f"{side}_{cue.joint}" if "{side}" in cue.message else cue.joint
                message = cue.message.replace("{side}", side)
                cues.append(cue.model_copy(update={"joint": joint, "message": message}))
        return {"rng": rng, "score": score, "correct": not flawed, "cues": cues}

    def _phase(self, position: int) -> Phase:
        fraction = (position - 1) / REP_PERIOD_FRAMES
        if fraction < DOWN_END:
            return "down"
        return "transition" if fraction < TRANSITION_END else "up"

    def _rep_event(self, duration_ms: int) -> RepEvent:
        assert self.config is not None
        rng: random.Random = self._plan["rng"]
        eccentric = round(duration_ms * rng.uniform(0.4, 0.6))
        samples = rng.randint(30, 60)
        bottom = rng.uniform(70, 105)
        top = rng.uniform(160, 176)
        trajectory = {}
        for joint in self.config.joints:
            offset = rng.uniform(-4, 4)
            # One smooth dip from the top angle to the bottom angle and back.
            trajectory[joint] = [
                round(top - (top - bottom) * math.sin(math.pi * i / (samples - 1)) + offset, 2)
                for i in range(samples)
            ]
        weights = [rng.random() + 0.05 for _ in range(7)]
        total = sum(weights)
        return RepEvent(
            rep_number=self.rep_count,
            quality_score=self._plan["score"],
            is_correct=self._plan["correct"],
            duration_ms=duration_ms,
            eccentric_ms=eccentric,
            concentric_ms=duration_ms - eccentric,
            range_of_motion_deg=round(top - bottom, 1),
            left_right_asymmetry_deg=round(rng.uniform(0, 15), 1),
            angle_trajectory=trajectory,
            attention_weights=[w / total for w in weights],
            cues=self._plan["cues"],
        )

    def process_frame(self, frame: FrameIn) -> FrameResult:
        """Advance the simulated cycle by one frame."""
        if self.config is None:
            raise RuntimeError("start() must be called before process_frame()")
        started = time.perf_counter()
        visibility = sum(mark.visibility for mark in frame.landmarks) / len(frame.landmarks)
        if visibility < MIN_VISIBILITY:
            return FrameResult(
                frame_index=frame.frame_index,
                person_detected=False,
                rep_count=self.rep_count,
                processing_ms=(time.perf_counter() - started) * 1000,
            )

        self._position += 1
        if self._position == 1:
            self._cycle_start_ms = frame.timestamp_ms
            self._plan = self._plan_rep(self.rep_count + 1)
        phase = self._phase(self._position)

        live_cue = None
        middle_of_down = int(REP_PERIOD_FRAMES * DOWN_END / 2)
        if self._position == middle_of_down and self._plan["cues"]:
            live_cue = self._plan["cues"][0]

        rep_event = None
        if self._position >= REP_PERIOD_FRAMES:
            self.rep_count += 1
            rep_event = self._rep_event(max(1, frame.timestamp_ms - self._cycle_start_ms))
            self._position = 0

        exercise, matches = self.config.slug, True
        confidence = 0.85 + random.Random(f"{self.seed}:c:{frame.frame_index}").random() * 0.13
        if self.force_mismatch:
            exercise = "lunge" if self.config.slug != "lunge" else "squat"
            matches, confidence = False, MISMATCH_CONFIDENCE
        return FrameResult(
            frame_index=frame.frame_index,
            person_detected=True,
            exercise=exercise,
            exercise_confidence=round(confidence, 3),
            exercise_matches_selection=matches,
            phase=phase,
            rep_count=self.rep_count,
            live_cue=live_cue,
            rep_event=rep_event,
            processing_ms=(time.perf_counter() - started) * 1000,
        )
