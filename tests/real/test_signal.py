"""Resampler and repetition counter."""

import math

import numpy as np
import pytest

from app.analyzers.real.rep_counter import RepCounter
from app.analyzers.real.resampler import Resampler, Sample

SQUAT = {
    "signal": "angle",
    "bottom_below": 110,
    "top_above": 160,
    "smoothing_window": 5,
    "min_rep_ms": 800,
}


def sample(t_ms: float, value: float) -> Sample:
    return Sample(t_ms, np.full(6, value), np.ones(6, dtype=bool), np.full(2, value), value / 100)


def motion(t_ms: float) -> float:
    return 120 + 55 * math.cos(2 * math.pi * t_ms / 2500)


def resample(fps: float, seconds: float = 10) -> list[Sample]:
    resampler = Resampler()
    out = []
    for i in range(int(fps * seconds) + 1):
        t = round(i * 1000 / fps)
        out += resampler.push(t, sample(t, motion(t)))
    return out


def test_different_frame_rates_give_the_same_grid():
    slow, fast = resample(15), resample(30)
    assert [s.t_ms for s in slow] == [s.t_ms for s in fast]
    assert [s.t_ms for s in slow][:3] == [0, 40, 80]
    difference = [abs(a.angles[0] - b.angles[0]) for a, b in zip(slow, fast, strict=True)]
    assert max(difference) < 1.0


def test_gaps_old_timestamps_and_restart():
    resampler = Resampler()
    assert resampler.push(0, None) == []
    assert len(resampler.push(0 + 1, sample(1, 100))) == 1
    assert resampler.push(1, sample(1, 100)) == []  # not newer
    assert not any(s.valid for s in resampler.push(201, None))
    assert not any(s.valid for s in resampler.push(401, sample(401, 120)))
    assert all(s.valid for s in resampler.push(601, sample(601, 120)))
    assert [s.t_ms for s in resampler.push(9000, sample(9000, 90))] == [9000]


def count(values: list[float], fps: float, config: dict = SQUAT) -> int:
    counter = RepCounter(config)
    return sum(counter.update(v, i * 1000 / fps) is not None for i, v in enumerate(values))


def sine(fps: float, reps: int, noise: float = 0) -> list[float]:
    rng = np.random.default_rng(0)
    return [
        float(122 + 52 * math.cos(2 * math.pi * i / (fps * 2.5)) + rng.normal(0, noise))
        for i in range(int(reps * 2.5 * fps) + 5)
    ]


@pytest.mark.parametrize("fps", [15, 25, 30])
def test_counts_the_expected_repetitions(fps):
    assert count(sine(fps, 6), fps) == 6
    assert count(sine(fps, 6, noise=4), fps) == 6


def test_jitter_and_bounces_do_not_count():
    assert count([170] * 10 + [108, 112, 109, 111] * 20, 25) == 0  # never comes back up
    assert count([170] * 10 + [161, 159] * 30, 25) == 0  # never goes down
    assert count([170] * 5 + [80] * 5 + [175] * 5, 25) == 0  # faster than min_rep_ms
    assert count([170, float("nan"), 170], 25) == 0


@pytest.mark.parametrize("sign", [1, -1])
def test_generic_peak_and_valley(sign):
    config = {"signal": "generic", "smoothing_window": 3, "min_rep_ms": 500}
    values = [100 + sign * 40 * (1 - math.cos(2 * math.pi * i / 50)) for i in range(205)]
    assert count(values, 25, config) == 4
    assert count([100 + 10 * math.sin(i / 5) for i in range(200)], 25, config) == 0


def test_hands_above_shoulders_counts_one_jack_each_time():
    config = {"signal": "wrist_above_shoulder", "smoothing_window": 3, "min_rep_ms": 500}
    values = [-0.3 - 0.6 * math.cos(2 * math.pi * i / 25) for i in range(130)]
    assert count(values, 25, config) == 5
