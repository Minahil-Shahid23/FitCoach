"""The aiml analyzer: stick-figure movements through the team's real module and models."""

import math
from importlib.util import find_spec
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    not (find_spec("tensorflow") and find_spec("scipy")), reason="needs the [ml] packages"
)

from sqlalchemy import func, select  # noqa: E402

from app.analyzers.aiml import create_aiml_analyzer, load_engine  # noqa: E402
from app.analyzers.schemas import FrameIn  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.models.workout import RepRecord  # noqa: E402
from tests.conftest import run_db, start_session  # noqa: E402

AIML = Path(__file__).parents[2] / "aiml"


@pytest.fixture(scope="module")
def engine():
    return load_engine(str(AIML))


def frames(reps, fps=25, period_s=2.4, tail_s=2.0):
    from scripts.synthetic import squat_frame

    for index in range(int((1 + reps * period_s + tail_s) * fps)):
        t = index / fps - 1  # one second standing first
        depth = 0.0
        if 0 <= t < reps * period_s:
            depth = (1 - math.cos(2 * math.pi * t / period_s)) / 2
        yield FrameIn.model_validate(squat_frame(index, round(index * 1000 / fps), depth))


def analyzer_for(slug):
    from scripts.replay_landmarks import config_for

    analyzer = create_aiml_analyzer()
    analyzer.start(config_for(slug))
    return analyzer


def run(analyzer, stream):
    return [r.rep_event for f in stream if (r := analyzer.process_frame(f)).rep_event]


@pytest.mark.parametrize("fps", [15, 25, 30])
def test_squats_are_counted_at_any_frame_rate(engine, fps):
    analyzer = analyzer_for("squat")
    reps = run(analyzer, frames(4, fps)) + analyzer.finish()
    assert [r.rep_number for r in reps] == [1, 2, 3, 4]
    for rep in reps:
        assert 0 <= rep.quality_score <= 100
        assert 1200 <= rep.duration_ms <= 3000
        assert rep.range_of_motion_deg > 60


def test_finish_keeps_the_last_rep(engine):
    analyzer = analyzer_for("squat")
    # stop 0.8 s after the bottom of the last squat, sooner than the module confirms a rep
    reps = run(analyzer, list(frames(2, tail_s=0))[:-10])
    assert len(reps) == 1
    assert len(analyzer.finish()) == 1
    assert analyzer.finish() == []


def test_lunge_is_counted_by_the_backend_and_scored_by_the_module(engine):
    # the stick figure squats; for the knee counter that is the same signal as a lunge
    reps = run(analyzer_for("lunge"), frames(3))
    assert len(reps) == 3
    assert all(r.quality_score is not None for r in reps)


def test_live_workout_saves_reps_including_the_last(engine, catalog, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.conftest import make_user

    monkeypatch.setattr(get_settings(), "ANALYZER", "aiml")
    monkeypatch.setattr(get_settings(), "AIML_DIR", str(AIML))
    monkeypatch.setattr(get_settings(), "WS_MAX_FPS", 100_000)
    with TestClient(create_app()) as client:
        user = make_user(client)
        body = start_session(client, user)
        url = f"/ws/workout?session_id={body['session']['id']}"
        with client.websocket_connect(url) as ws:
            ws.send_json({"type": "auth", "token": user["access_token"]})
            assert ws.receive_json()["type"] == "ready"
            for frame in list(frames(3, tail_s=0))[:-10]:
                ws.send_json({"type": "frame", "data": frame.model_dump()})
                while ws.receive_json()["type"] != "result":
                    pass
            ws.send_json({"type": "stop"})
            while (message := ws.receive_json())["type"] != "summary":
                pass
    assert message["data"]
    assert run_db(lambda db: db.scalar(select(func.count()).select_from(RepRecord))) == 3
