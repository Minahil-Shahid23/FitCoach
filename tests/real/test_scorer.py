"""Scoring and cue rules, built by hand."""

import numpy as np
import pytest

from app.analyzers.real import scorer
from tests.real.motion import reference

CUES = {
    code: {"message": f"{code} {{side}}"} for code in ("range_short", "range_excess", "asymmetry")
}


def ml(ref=None, mode="min", weight=0.5) -> dict:
    return {
        "reference": ref,
        "decisive_mode": mode,
        "decisive_joint": "knee",
        "model_weight": weight,
        "measurable_cues": CUES,
    }


def score(config, sides, p=None, weights=None, at=15):
    return scorer.score(config, np.array(sides, dtype=float), p, weights, at, 70)


def test_blend_of_model_and_rule():
    result = score(ml(reference(100)), [100, 100], p=0.9)
    assert result.rule == 50 and result.quality == 70 and result.is_correct
    assert score(ml(None), [100, 100], p=0.9).quality == 90


def test_without_model_and_rule_nothing_is_invented():
    result = score(ml(reference(100, reliable=False)), [150, 150])
    assert result.quality is None and result.is_correct is None and result.cues == []


@pytest.mark.parametrize(
    ("mode", "direction", "value", "code"),
    [
        ("min", "correct_lower", 140, "range_short"),
        ("min", "correct_higher", 60, "range_excess"),
        ("max", "correct_higher", 60, "range_short"),
        ("max", "correct_lower", 140, "range_excess"),
    ],
)
def test_message_follows_the_direction(mode, direction, value, code):
    result = score(ml(reference(100, direction), mode), [value, value])
    assert result.cues[0].message.startswith(code)
    assert result.cues[0].severity == "error" and result.is_correct is False


def test_worse_side_is_named():
    assert score(ml(reference(100)), [105, 140]).cues[0].joint == "left_knee"
    assert score(ml(reference(100)), [140, 105]).cues[0].joint == "right_knee"


def test_asymmetry_alone():
    result = score(ml(reference(150)), [70, 95])
    assert result.is_correct and result.asymmetry == 25
    assert result.cues[0].message == "asymmetry left"
    assert score(ml(None, "max"), [150, 120]).cues[0].message == "asymmetry left"


def test_model_says_wrong_but_angles_look_fine_gives_no_range_cue():
    result = score(ml(reference(150)), [90, 92], p=0.0)
    assert result.is_correct is False and result.cues == []


def test_one_visible_side():
    result = score(ml(reference(100)), [np.nan, 140])
    assert result.asymmetry is None and result.cues[0].joint == "left_knee"
    assert score(ml(reference(100)), [np.nan, np.nan], p=0.8).quality == 80


def test_attention_step_gives_the_phase():
    def phase(step, mode="min"):
        weights = [0.05] * 7
        weights[step] = 0.7
        return scorer.attention_phase(weights, 15, mode)[0]

    assert [phase(0), phase(3), phase(6)] == ["descent", "bottom", "ascent"]
    assert [phase(0, "max"), phase(3, "max"), phase(6, "max")] == ["ascent", "top", "descent"]
    assert scorer.attention_phase(None, 15, "min") == ("bottom", None)


def test_live_cue_only_for_going_too_far():
    too_deep = ml(reference(100, "correct_higher"))
    assert scorer.live_cue(too_deep, np.array([60.0, 95.0])).joint == "right_knee"
    assert scorer.live_cue(too_deep, np.array([95.0, 95.0])) is None
    assert scorer.live_cue(ml(reference(100)), np.array([170.0, 170.0])) is None
    assert scorer.live_cue(ml(None), np.array([1.0, 1.0])) is None
