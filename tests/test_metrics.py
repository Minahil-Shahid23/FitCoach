"""Metric definitions of spec 10.2, worked out by hand."""

from app.services import metrics


def test_mean_skips_missing_values():
    assert metrics.mean([80, None, 90]) == 85
    assert metrics.mean([None]) is None


def test_correct_falls_back_to_the_threshold():
    assert metrics.is_correct(False, 99, 70) is False
    assert metrics.is_correct(None, 70, 70) is True
    assert metrics.is_correct(None, 69.9, 70) is False
    assert metrics.is_correct(None, None, 70) is None


def test_fatigue_index():
    assert metrics.fatigue_index([90, 90, 90, 90, 90]) is None  # fewer than 6 reps
    # first third (90, 90) = 90, last third (72, 72) = 72 -> -20 %
    assert metrics.fatigue_index([90, 90, 85, 80, 72, 72]) == -20
    assert metrics.is_fatigued(-15) and not metrics.is_fatigued(-14.9)


def test_asymmetry_and_calories():
    assert metrics.is_asymmetric(10.1) and not metrics.is_asymmetric(10)
    # MET 5 x 80 kg x 0.1 h
    assert metrics.calories(5, 80, 360_000) == 40
    assert metrics.calories(5, None, 3_600_000) == 350
