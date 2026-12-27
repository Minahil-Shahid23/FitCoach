"""Turn a finished repetition into a score and, when justified, one corrective message."""

import math
from dataclasses import dataclass

import numpy as np

from app.analyzers.real import features
from app.analyzers.schemas import Cue

ASYMMETRY_DEG = 10.0
ATTENTION_STEPS = 7


@dataclass
class Score:
    quality: float | None  # None when there is neither a model nor a reliable rule
    rule: float | None
    is_correct: bool | None
    asymmetry: float | None
    cues: list[Cue]


def reliable(reference: dict | None) -> dict | None:
    return reference if reference and reference.get("rule_reliable") else None


def extreme(values: np.ndarray, mode: str) -> float:
    """The smaller (mode "min") or larger of the values that are known."""
    return float(np.nanmin(values) if mode == "min" else np.nanmax(values))


def margin(value: float, reference: dict) -> float:
    """Distance from the threshold in scale units. Positive is the correct side."""
    sign = 1 if reference["direction"] == "correct_lower" else -1
    return sign * (reference["threshold"] - value) / (reference["scale"] or 1.0)


def rule_score(value: float, reference: dict) -> float:
    exponent = max(-50.0, min(50.0, -2 * margin(value, reference)))
    return 100 / (1 + math.exp(exponent))


def range_code(mode: str, direction: str) -> str:
    """Which message fits a value on the wrong side: moved too little, or too far."""
    short = (mode, direction) in (("min", "correct_lower"), ("max", "correct_higher"))
    return "range_short" if short else "range_excess"


def attention_phase(weights, decisive: int, mode: str) -> tuple[str, float | None]:
    """Where in the movement the model looked hardest."""
    at_decisive = "bottom" if mode == "min" else "top"
    if weights is None or len(weights) != ATTENTION_STEPS:
        return at_decisive, None
    step = int(np.argmax(weights))
    size = features.WINDOW / ATTENTION_STEPS
    first, end = round(step * size), round((step + 1) * size)
    weight = round(min(1.0, float(weights[step])), 4)
    if end <= decisive:
        return "descent" if mode == "min" else "ascent", weight
    if first > decisive:
        return "ascent" if mode == "min" else "descent", weight
    return at_decisive, weight


def score(
    ml: dict,
    sides: np.ndarray,
    p_correct: float | None,
    weights,
    decisive_in_window: int,
    threshold: float,
) -> Score:
    """sides holds the right and left decisive values, NaN for a side that was not seen."""
    reference, mode = reliable(ml.get("reference")), ml["decisive_mode"]
    known = not np.isnan(sides).all()
    value = extreme(sides, mode) if known else None
    rule = rule_score(value, reference) if reference and known else None
    if p_correct is None:
        quality = rule
    elif rule is None:
        quality = 100 * p_correct
    else:
        share = ml["model_weight"]
        quality = share * 100 * p_correct + (1 - share) * rule
    if quality is not None:
        quality = round(max(0.0, min(100.0, quality)), 1)
    correct = None if quality is None else quality >= threshold
    both = not np.isnan(sides).any()
    asymmetry = round(float(abs(sides[0] - sides[1])), 1) if both else None

    lopsided = asymmetry is not None and asymmetry > ASYMMETRY_DEG
    code = None
    if correct is False and reference and known and margin(value, reference) < 0:
        code = range_code(mode, reference["direction"])
    elif lopsided:
        code = "asymmetry"
    template = ml.get("measurable_cues", {}).get(code) if code else None
    cues = []
    if template:
        # The side that is farther on the wrong side. Without a rule, the one that moved less.
        if reference:
            worst = int(np.nanargmin([margin(v, reference) for v in sides]))
        else:
            worst = int(np.nanargmax(sides) if mode == "min" else np.nanargmin(sides))
        side = ("right", "left")[worst]
        phase, weight = attention_phase(weights, decisive_in_window, mode)
        cues.append(
            Cue(
                joint=f"{side}_{ml['decisive_joint']}",
                phase=phase,
                message=template["message"].replace("{side}", side),
                severity="error" if quality is not None and quality < 50 else "warning",
                attention_weight=weight,
            )
        )
    return Score(quality, None if rule is None else round(rule, 1), correct, asymmetry, cues)


def live_cue(ml: dict, sides: np.ndarray) -> Cue | None:
    """A warning during the movement.

    Only for "too far": "not far enough" cannot be judged until the movement is over.
    """
    reference, mode = reliable(ml.get("reference")), ml["decisive_mode"]
    if not reference or np.isnan(sides).all():
        return None
    code = range_code(mode, reference["direction"])
    template = ml.get("measurable_cues", {}).get(code)
    if code != "range_excess" or not template:
        return None
    margins = [margin(v, reference) if not np.isnan(v) else np.inf for v in sides]
    if min(margins) >= -1:
        return None
    side = ("right", "left")[int(np.argmin(margins))]
    return Cue(
        joint=f"{side}_{ml['decisive_joint']}",
        phase="bottom" if mode == "min" else "top",
        message=template["message"].replace("{side}", side),
        severity="warning",
    )
