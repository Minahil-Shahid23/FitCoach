"""WebSocket protocol (spec 9): every rule, driven through the real app with the dummy analyzer."""

import logging
import time

import pytest
from sqlalchemy import func, select
from starlette.websockets import WebSocketDisconnect

from app.core.config import get_settings
from app.db.models.workout import RepRecord, WorkoutSession
from app.ws import connection as ws_connection
from app.ws.manager import manager
from tests.conftest import run_db, start_session
from tests.helpers import frame_data

API = "/api/v1"


@pytest.fixture(autouse=True)
def fast_frames(monkeypatch):
    """Tests send frames as fast as they can, so the rate cap is lifted."""
    monkeypatch.setattr(get_settings(), "WS_MAX_FPS", 100_000)


@pytest.fixture
def workout(client, user, catalog):
    body = start_session(client, user)
    return {"id": body["session"]["id"], "set_id": body["set"]["id"], "token": user["access_token"]}


def connect(client, workout, token=None):
    """Context manager that returns the socket after sending auth."""
    socket = client.websocket_connect(f"/ws/workout?session_id={workout['id']}")
    ws = socket.__enter__()
    ws.send_json({"type": "auth", "token": token or workout["token"]})
    return socket, ws


class Live:
    def __init__(self, client, workout):
        self.client, self.workout = client, workout

    def __enter__(self):
        self.context, self.ws = connect(self.client, self.workout)
        self.ready = self.ws.receive_json()
        assert self.ready["type"] == "ready", self.ready
        return self

    def __exit__(self, *exc):
        self.ws.close()
        # Let the server finish saving before the test client tears its event loop down.
        deadline = time.monotonic() + 5
        while manager.count and time.monotonic() < deadline:
            time.sleep(0.01)
        self.context.__exit__(*exc)

    def until(self, kind: str) -> dict:
        for _ in range(500):
            message = self.ws.receive_json()
            if message["type"] == kind:
                return message
        raise AssertionError(f"no {kind} message")

    def frames(self, start: int, count: int, **kwargs) -> list[dict]:
        results = []
        for index in range(start, start + count):
            self.ws.send_json({"type": "frame", "data": frame_data(index, **kwargs)})
            results.append(self.until("result")["data"])
        return results

    def control(self, kind: str, **extra) -> None:
        self.ws.send_json({"type": kind, **extra})


def close_code(ws) -> int:
    """Read until the server closes, and return the code."""
    try:
        for _ in range(500):
            ws.receive_json()
    except WebSocketDisconnect as closed:
        return closed.code
    raise AssertionError("socket stayed open")


def session_row(session_id: int) -> WorkoutSession:
    return run_db(lambda db: db.get(WorkoutSession, session_id))


def rep_count() -> int:
    return run_db(lambda db: db.scalar(select(func.count(RepRecord.id))))


def test_full_workout_saves_reps_and_sends_summary(client, workout, caplog):
    caplog.set_level(logging.INFO, logger="app.ws")
    with Live(client, workout) as live:
        assert live.ready["set_number"] == 1 and live.ready["resumed"] is False
        results = live.frames(0, 90)
        assert results[-1]["rep_count"] == 2
        live.control("stop")
        summary = live.until("summary")["data"]
        assert live.until("state")["status"] == "completed"
        assert close_code(live.ws) == 1000
    assert summary["session"]["total_reps"] == 2 and rep_count() == 2
    assert summary["session"]["avg_quality_score"] is not None
    row = session_row(workout["id"])
    assert row.status == "completed" and row.latency_p95_ms is not None
    assert "processing_ms p50=" in caplog.text


def test_ping_pong_and_pause_ignores_frames(client, workout):
    with Live(client, workout) as live:
        live.control("ping")
        assert live.until("pong")
        live.frames(0, 10)
        live.control("pause")
        assert live.until("state")["status"] == "paused"
        for index in range(10, 60):
            live.ws.send_json({"type": "frame", "data": frame_data(index)})
        live.control("resume")
        # Nothing but the state message: no results were produced while paused.
        assert live.ws.receive_json() == {"type": "state", "status": "active"}
        assert live.frames(60, 35)[-1]["rep_count"] == 1


def test_disconnect_interrupts_and_reconnect_resumes_without_duplicates(client, workout):
    with Live(client, workout) as live:
        live.frames(0, 50)
    assert session_row(workout["id"]).status == "interrupted"
    assert rep_count() == 1
    with Live(client, workout) as live:
        assert live.ready["resumed"] is True and live.ready["last_rep_number"] == 1
        assert live.frames(50, 45)[-1]["rep_count"] == 2
    assert rep_count() == 2


def test_new_connection_replaces_the_old_one(client, workout):
    with Live(client, workout) as first:
        first.frames(0, 45)
        with Live(client, workout) as second:
            assert close_code(first.ws) == 4409
            assert second.ready["last_rep_number"] == 1
            assert second.frames(0, 3)
            assert session_row(workout["id"]).status == "active"


def test_rest_stop_closes_the_live_connection_after_saving(client, user, workout):
    with Live(client, workout) as live:
        live.frames(0, 45)
        summary = client.post(f"{API}/sessions/{workout['id']}/stop", headers=user["headers"])
        assert summary.json()["session"]["total_reps"] == 1
        assert close_code(live.ws) == 4409


def test_next_set_over_the_socket_and_over_rest(client, user, workout):
    with Live(client, workout) as live:
        live.frames(0, 45)
        live.control("next_set", exercise_slug="pushup", target_reps=5)
        ready = live.until("ready")
        assert ready["set_number"] == 2 and ready["exercise"] == "pushup"
        assert live.frames(45, 45)[-1]["rep_count"] == 1  # numbering restarts per set
        client.post(f"{API}/sessions/{workout['id']}/sets", json={}, headers=user["headers"])
        assert live.until("ready")["set_number"] == 3
        live.control("next_set", exercise_slug="nope")
        assert live.until("error")["code"] == "not_found"


@pytest.mark.parametrize(
    "first", [{"type": "ping"}, {"type": "auth", "token": "nonsense"}, {"type": "auth"}]
)
def test_bad_auth_closes_4401(client, workout, first):
    with client.websocket_connect(f"/ws/workout?session_id={workout['id']}") as ws:
        ws.send_json(first)
        assert close_code(ws) == 4401


def test_auth_timeout_closes_4408(client, workout, monkeypatch):
    monkeypatch.setattr(ws_connection, "AUTH_TIMEOUT_S", 0.1)
    with client.websocket_connect(f"/ws/workout?session_id={workout['id']}") as ws:
        assert close_code(ws) == 4408


def test_someone_elses_session_closes_4404(client, workout, other_user):
    context, ws = connect(client, workout, token=other_user["access_token"])
    assert close_code(ws) == 4404
    context.__exit__(None, None, None)


def test_finished_session_closes_4409(client, user, workout):
    client.post(f"{API}/sessions/{workout['id']}/stop", headers=user["headers"])
    context, ws = connect(client, workout)
    assert close_code(ws) == 4409
    context.__exit__(None, None, None)


def test_invalid_messages_are_reported_then_close_1011(client, workout):
    bad_frame = frame_data(0) | {"landmarks": []}
    with Live(client, workout) as live:
        live.ws.send_text("not json")
        assert live.until("error")["code"] == "invalid_message"
        live.ws.send_json({"type": "frame", "data": bad_frame})
        live.until("error")
        assert live.frames(0, 1)  # a good message resets the counter
        live.ws.send_text("x" * 20_000)
        live.until("error")
        for _ in range(19):
            live.ws.send_text("{}")
        assert close_code(live.ws) == 1011


def test_idle_connection_is_interrupted(client, workout, monkeypatch):
    monkeypatch.setattr(get_settings(), "WS_IDLE_TIMEOUT_S", 0.2)
    with Live(client, workout) as live:
        assert close_code(live.ws) == 1000
    assert session_row(workout["id"]).status == "interrupted"


def test_frame_rate_cap_drops_extra_frames_silently(client, workout, monkeypatch):
    monkeypatch.setattr(get_settings(), "WS_MAX_FPS", 5)
    with Live(client, workout) as live:
        live.frames(0, 5)
        for index in range(5, 20):
            live.ws.send_json({"type": "frame", "data": frame_data(index)})
        live.control("ping")
        assert live.ws.receive_json() == {"type": "pong"}


def test_no_person_warning_is_throttled(client, workout):
    with Live(client, workout) as live:
        kinds = []
        for index in range(40):
            live.ws.send_json({"type": "frame", "data": frame_data(index, visibility=0.0)})
        live.control("ping")
        while (message := live.ws.receive_json())["type"] != "pong":
            kinds.append(message.get("code"))
        live.frames(40, 1, visibility=0.0)
        assert kinds.count("no_person") <= 1


def test_exercise_mismatch_is_warned_once_after_30_frames(client, workout, monkeypatch):
    from app.analyzers.dummy import DummyAnalyzer

    monkeypatch.setattr(
        ws_connection, "get_analyzer", lambda seed: DummyAnalyzer(seed, force_mismatch=True)
    )
    with Live(client, workout) as live:
        warnings = []
        for index in range(70):
            live.ws.send_json({"type": "frame", "data": frame_data(index)})
            while (message := live.ws.receive_json())["type"] != "result":
                warnings.append((index, message["code"]))
        live.control("ping")
        while (message := live.ws.receive_json())["type"] != "pong":
            warnings.append((70, message["code"]))
    assert [code for _, code in warnings] == ["exercise_mismatch"]


def test_replaying_a_recorded_style_sequence(client, user, workout):
    """A fixed sequence of synthetic squat frames goes through the socket and is stored."""
    import math

    from scripts.synthetic import squat_frame

    with Live(client, workout) as live:
        for index in range(135):
            depth = (1 - math.cos(2 * math.pi * index / 45)) / 2
            live.ws.send_json({"type": "frame", "data": squat_frame(index, index * 67, depth)})
            live.until("result")
        live.control("stop")
        summary = live.until("summary")["data"]
    assert summary["session"]["total_reps"] == 3
    detail = client.get(f"{API}/sessions/{workout['id']}", headers=user["headers"]).json()
    assert [r["rep_number"] for r in detail["sets"][0]["reps"]] == [1, 2, 3]
