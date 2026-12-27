"""Rules every analyzer must follow. Phase 10 runs the same file against RealAnalyzer."""

import pytest

from app.analyzers.dummy import DummyAnalyzer
from app.analyzers.schemas import FrameResult
from tests.helpers import exercise_config, frame


@pytest.fixture(params=["dummy", pytest.param("real", marks=pytest.mark.ml)])
def analyzer(request):
    if request.param == "dummy":
        return DummyAnalyzer(seed=1)
    pytest.importorskip("numpy")
    from app.analyzers.real.analyzer import RealAnalyzer
    from app.analyzers.real.model_store import ModelStore

    return RealAnalyzer(ModelStore())  # no models: the rules of the contract still hold


def test_result_matches_schema(analyzer):
    analyzer.start(exercise_config())
    result = analyzer.process_frame(frame(0))
    assert FrameResult.model_validate(result.model_dump()) == result
    assert result.frame_index == 0 and result.processing_ms >= 0


def test_starting_rep_count_is_kept(analyzer):
    analyzer.start(exercise_config(), starting_rep_count=4)
    assert analyzer.process_frame(frame(0)).rep_count == 4


def test_reset_clears_the_count(analyzer):
    analyzer.start(exercise_config(), starting_rep_count=4)
    analyzer.reset()
    analyzer.start(exercise_config())
    assert analyzer.process_frame(frame(0)).rep_count == 0


def test_invisible_person_is_reported(analyzer):
    analyzer.start(exercise_config())
    result = analyzer.process_frame(frame(0, visibility=0.1))
    assert result.person_detected is False and result.phase == "unknown"
