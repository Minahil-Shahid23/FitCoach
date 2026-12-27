"""DummyAnalyzer: the 45-frame cycle, determinism and plausible detail data."""

import pytest
from pydantic import ValidationError

from app.analyzers.dummy import DummyAnalyzer
from app.analyzers.factory import get_analyzer
from app.analyzers.schemas import FrameIn
from app.core.config import get_settings
from tests.helpers import exercise_config, frame, frame_data


def run(analyzer, frames: int, start: int = 0):
    return [analyzer.process_frame(frame(i)) for i in range(start, start + frames)]


def reps(results):
    return [r.rep_event for r in results if r.rep_event]


def started(seed=7, slug="squat", **kwargs) -> DummyAnalyzer:
    analyzer = DummyAnalyzer(seed=seed, **kwargs)
    analyzer.start(exercise_config(slug))
    return analyzer


def test_one_rep_every_45_frames_with_phases():
    results = run(started(), 90)
    assert [i for i, r in enumerate(results) if r.rep_event] == [44, 89]
    phases = [r.phase for r in results[:45]]
    assert phases[0] == "down" and phases[17] == "down"
    assert phases[19] == "transition" and phases[-1] == "up"
    assert phases.count("down") == 18


def test_same_seed_same_reps_and_different_seed_differs():
    def scores(seed):
        return [r.quality_score for r in reps(run(started(seed), 450))]

    assert scores(3) == scores(3)
    assert scores(3) != scores(4)


def test_stepping_out_of_frame_does_not_advance():
    analyzer = started()
    run(analyzer, 30)
    for i in range(100):
        analyzer.process_frame(frame(30 + i, visibility=0.0))
    assert len(reps(run(analyzer, 15, start=130))) == 1


def test_scores_flaws_and_detail_data():
    events = reps(run(started(), 45 * 60))
    flawed = [e for e in events if not e.is_correct]
    assert 0.15 < len(flawed) / len(events) < 0.5
    library = {
        c.message.replace("{side}", s) for c in exercise_config().cues for s in ("left", "right")
    }
    for event in events:
        assert 55 <= event.quality_score <= 98
        assert event.is_correct == (event.quality_score >= 70)
        assert len(event.cues) in ((0,) if event.is_correct else (1, 2))
        assert {c.message for c in event.cues} <= library
        assert event.eccentric_ms + event.concentric_ms == event.duration_ms
        assert 0 <= event.left_right_asymmetry_deg <= 15
        assert set(event.angle_trajectory) == set(exercise_config().joints)
        assert all(30 <= len(v) <= 60 for v in event.angle_trajectory.values())
        assert len(event.attention_weights) == 7
        assert sum(event.attention_weights) == pytest.approx(1)


def test_live_cue_appears_during_the_movement_of_flawed_reps():
    results = run(started(), 45 * 20)
    for cycle in range(20):
        chunk = results[cycle * 45 : (cycle + 1) * 45]
        live = [r for r in chunk if r.live_cue]
        event = chunk[-1].rep_event
        assert len(live) == (0 if event.is_correct else 1)
        if live:
            assert live[0].phase == "down"


def test_recognition_and_mismatch_hook():
    normal = run(started(), 1)[0]
    assert normal.exercise == "squat" and normal.exercise_matches_selection is True
    assert 0.85 <= normal.exercise_confidence <= 0.98
    wrong = run(started(force_mismatch=True), 1)[0]
    assert wrong.exercise != "squat" and wrong.exercise_matches_selection is False


def test_frame_needs_33_landmarks_and_no_extra_fields():
    data = frame_data(0)
    for bad in (
        data | {"landmarks": data["landmarks"][:32]},
        data | {"image": "base64..."},
    ):
        with pytest.raises(ValidationError):
            FrameIn.model_validate(bad)


def test_factory(monkeypatch):
    assert get_analyzer(1).name == "dummy"
    monkeypatch.setattr(get_settings(), "ANALYZER", "real")
    pytest.importorskip("numpy", reason="needs pip install .[ml]")
    from app.analyzers.real import model_store

    monkeypatch.setattr(model_store, "_store", model_store.ModelStore())
    assert get_analyzer().name == "real"
