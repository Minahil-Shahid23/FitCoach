"""Metric definitions from spec 10.2, as pure functions so they are easy to check by hand."""

from collections.abc import Iterable

FATIGUE_MIN_REPS = 6
FATIGUED_AT = -15.0
ASYMMETRIC_ABOVE_DEG = 10.0
DEFAULT_WEIGHT_KG = 70.0


def mean(values: Iterable[float | None]) -> float | None:
    """Average of the values that exist, rounded to 2 decimals. None if there are none."""
    present = [v for v in values if v is not None]
    return round(sum(present) / len(present), 2) if present else None


def is_correct(analyzer_says: bool | None, score: float | None, threshold: float) -> bool | None:
    """The analyzer's verdict, else the score against the threshold."""
    if analyzer_says is not None:
        return analyzer_says
    return None if score is None else score >= threshold


def fatigue_index(scores_in_rep_order: list[float | None]) -> float | None:
    """Percent change from the first third of a set to the last third."""
    if len(scores_in_rep_order) < FATIGUE_MIN_REPS:
        return None
    third = len(scores_in_rep_order) // 3
    first = mean(scores_in_rep_order[:third])
    last = mean(scores_in_rep_order[-third:])
    if not first or last is None:
        return None
    return round((last - first) / first * 100, 2)


def is_fatigued(index: float | None) -> bool:
    return index is not None and index <= FATIGUED_AT


def is_asymmetric(mean_asymmetry: float | None) -> bool:
    return mean_asymmetry is not None and mean_asymmetry > ASYMMETRIC_ABOVE_DEG


def calories(met: float, weight_kg: float | None, active_ms: int) -> float:
    """An estimate: MET x body weight x active hours."""
    return met * (weight_kg or DEFAULT_WEIGHT_KG) * active_ms / 3_600_000
