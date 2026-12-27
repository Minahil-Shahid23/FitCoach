"""RealAnalyzer on a computed squat, with no models or with fake ones."""

from app.analyzers.real.model_store import CLASSIFIER, ModelStore
from app.analyzers.schemas import FrameIn
from tests.helpers import frame_data
from tests.real.motion import FakeModel, reference, run, squat_analyzer, squat_frames

FORM = "BodyWeightSquats_form_model.h5"


def test_counts_squats_without_any_model_and_invents_no_score():
    results, reps = run(squat_analyzer(), squat_frames(4))
    assert [r.rep_number for r in reps] == [1, 2, 3, 4]
    assert results[-1].rep_count == 4 and results[-1].exercise is None
    assert {"up", "down"} <= {r.phase for r in results}
    rep = reps[1]
    assert rep.quality_score is None and rep.cues == [] and rep.attention_weights == []
    assert 1500 < rep.duration_ms < 3000 and rep.eccentric_ms + rep.concentric_ms == rep.duration_ms
    assert rep.range_of_motion_deg > 50
    assert set(rep.angle_trajectory) >= {"right_knee", "left_knee"}
    assert len(rep.angle_trajectory["right_knee"]) <= 120


def test_scores_with_model_and_rule():
    form = FakeModel([0.2, 0.8], [0.02, 0.02, 0.02, 0.88, 0.02, 0.02, 0.02])
    classifier = FakeModel([0.9, 0.05, 0.03, 0.02])
    store = ModelStore({FORM: form, CLASSIFIER: classifier})
    # A deep squat reaches about 80 degrees; demanding 40 makes it "not deep enough".
    results, reps = run(squat_analyzer(store, reference(40)), squat_frames(2))
    assert len(reps) == 2 and reps[0].is_correct is False
    assert reps[0].cues[0].message.startswith("Go deeper")
    assert reps[0].cues[0].phase == "bottom" and len(reps[0].attention_weights) == 7
    assert form.windows[0].shape == (30, 12)
    last = results[-1]
    assert last.exercise == "squat" and last.exercise_matches_selection is True


def test_wrong_exercise_is_noticed_and_low_confidence_is_not():
    lunge = ModelStore({CLASSIFIER: FakeModel([0.05, 0.05, 0.85, 0.05])})
    results, _ = run(squat_analyzer(lunge), squat_frames(1))
    assert results[-1].exercise == "lunge" and results[-1].exercise_matches_selection is False
    unsure = ModelStore({CLASSIFIER: FakeModel([0.3, 0.3, 0.2, 0.2])})
    results, _ = run(squat_analyzer(unsure), squat_frames(1))
    assert results[-1].exercise_matches_selection is None


def test_thirteen_feature_model_gets_the_decisive_value():
    form = FakeModel([0.9, 0.1])
    analyzer = squat_analyzer(ModelStore({FORM: form}), n_features=13, uses_3d=True)
    _, reps = run(analyzer, squat_frames(1))
    assert reps[0].quality_score == 90
    assert form.windows[0].shape == (30, 13) and 60 < form.windows[0][0, 12] < 110


def test_live_cue_while_going_too_deep():
    analyzer = squat_analyzer(ref=reference(130, "correct_higher"))
    results, _ = run(analyzer, squat_frames(1))
    cues = [r.live_cue for r in results if r.live_cue]
    assert len(cues) == 1 and cues[0].message.startswith("Ease up")


def test_rep_with_too_many_unseen_frames_is_dropped():
    frames = list(squat_frames(1))
    for i in range(8, 30, 2):
        frames[i] = FrameIn.model_validate(
            frame_data(i, visibility=0.1) | {"timestamp_ms": frames[i].timestamp_ms}
        )
    results, reps = run(squat_analyzer(), frames)
    assert reps == [] and results[-1].rep_count == 0


def test_low_frame_rate_is_reported():
    results, _ = run(squat_analyzer(), squat_frames(3, fps=5))
    assert any(r.live_cue and "too few frames" in r.live_cue.message for r in results)


def test_latency_with_fake_models():
    store = ModelStore({FORM: FakeModel([0.9, 0.1]), CLASSIFIER: FakeModel([1, 0, 0, 0])})
    results, _ = run(squat_analyzer(store), squat_frames(5))
    times = sorted(r.processing_ms for r in results)
    assert times[int(len(times) * 0.95)] < 100
