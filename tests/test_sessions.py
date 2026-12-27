"""Session lifecycle, finalization, ownership and idempotent saving."""

from datetime import timedelta

from sqlalchemy import func, select, update

from app.core.clock import utcnow
from app.db.models.workout import FeedbackEvent, RepRecord, WorkoutSession
from app.services import sessions as service
from tests.conftest import add_reps, run_db, start_session
from tests.helpers import KNEE_CUE, rep_event

API = "/api/v1"


def go_silent(session_id: int, minutes: int) -> None:
    async def work(db):
        when = utcnow() - timedelta(minutes=minutes)
        await db.execute(
            update(WorkoutSession)
            .where(WorkoutSession.id == session_id)
            .values(last_heartbeat_at=when)
        )
        await db.commit()

    run_db(work)


def count(model) -> int:
    return run_db(lambda db: db.scalar(select(func.count(model.id))))


def test_start_creates_session_and_first_set(client, user, catalog):
    body = start_session(client, user)
    assert body["session"]["status"] == "active" and body["set"]["set_number"] == 1
    assert body["ws_url"].endswith(f"/ws/workout?session_id={body['session']['id']}")
    again = client.post(
        f"{API}/sessions/start",
        json={"exercise_slug": "lunge", "target_reps": 5},
        headers=user["headers"],
    )
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "session_already_active"
    assert again.json()["error"]["details"]["session_id"] == body["session"]["id"]


def test_start_rejects_bad_input(client, user, catalog):
    url = f"{API}/sessions/start"
    for body, status in [
        ({"exercise_slug": "nope", "target_reps": 5}, 404),
        ({"exercise_slug": "squat", "target_reps": 0}, 422),
        ({"exercise_slug": "squat", "target_reps": 101}, 422),
        ({"exercise_slug": "squat", "target_reps": 5, "plan_id": 99}, 404),
    ]:
        assert client.post(url, json=body, headers=user["headers"]).status_code == status
    assert client.post(url, json={"exercise_slug": "squat", "target_reps": 5}).status_code == 401


def test_stale_session_is_finalized_when_a_new_one_starts(client, user, catalog):
    old = start_session(client, user)["session"]["id"]
    go_silent(old, minutes=60)
    start_session(client, user)
    shown = client.get(f"{API}/sessions/{old}", headers=user["headers"]).json()
    assert shown["status"] == "completed"


def test_stop_computes_the_summary_and_is_idempotent(client, user, catalog):
    client.patch(f"{API}/users/me", json={"weight_kg": 80}, headers=user["headers"])
    body = start_session(client, user)
    session_id = body["session"]["id"]
    add_reps(session_id, body["set"]["id"], [90, 90, 85, 80, 72, 72], cues=[KNEE_CUE])
    second = client.post(
        f"{API}/sessions/{session_id}/sets",
        json={"exercise_slug": "pushup", "target_reps": 8},
        headers=user["headers"],
    ).json()
    assert second["set_number"] == 2 and second["exercise"] == "pushup"
    add_reps(session_id, second["id"], [60, 100], left_right_asymmetry_deg=30)

    url = f"{API}/sessions/{session_id}/stop"
    summary = client.post(url, headers=user["headers"]).json()
    assert summary["session"]["status"] == "completed"
    assert summary["session"]["total_reps"] == 8
    # Rep-weighted mean of all eight scores, not the mean of the two set means.
    assert summary["session"]["avg_quality_score"] == 81.12
    first_set = summary["sets"][0]
    assert first_set["avg_score"] == 81.5 and first_set["fatigue_index"] == -20
    assert first_set["fatigued"] is True and summary["sets"][1]["fatigue_index"] is None
    assert summary["top_errors"] == [{"joint": "right_knee", "phase": "bottom", "count": 6}]
    assert summary["best_rep"]["score"] == 100 and summary["worst_rep"]["score"] == 60
    assert summary["average_asymmetry_deg"] == 10.5 and summary["asymmetric"] is True
    # squat: 5 MET x 80 kg x 18 s, push-up: 3.8 MET x 80 kg x 6 s
    assert summary["calories_est"] == 2.51
    assert client.post(url, headers=user["headers"]).json() == summary
    shown = client.get(f"{API}/sessions/{session_id}/summary", headers=user["headers"])
    assert shown.json() == summary


def test_zero_reps_completes_with_null_score(client, user, catalog):
    session_id = start_session(client, user)["session"]["id"]
    summary = client.post(f"{API}/sessions/{session_id}/stop", headers=user["headers"]).json()
    assert summary["session"]["status"] == "completed"
    assert summary["session"]["avg_quality_score"] is None and summary["best_rep"] is None


def test_saving_a_rep_twice_or_after_stop_changes_nothing(client, user, catalog):
    body = start_session(client, user)
    ids = (body["session"]["id"], body["set"]["id"])

    def save(number):
        return run_db(
            lambda db: service.save_rep(db, *ids, rep_event(number, 80, [KNEE_CUE]), {}, 1)
        )

    assert save(1) is True and save(1) is False
    assert count(RepRecord) == 1 and count(FeedbackEvent) == 1
    client.post(f"{API}/sessions/{ids[0]}/stop", headers=user["headers"])
    assert save(2) is False


def test_pause_resume_and_sets_respect_the_state(client, user, catalog):
    session_id = start_session(client, user)["session"]["id"]
    h = user["headers"]
    base = f"{API}/sessions/{session_id}"
    assert client.post(f"{base}/pause", headers=h).json()["status"] == "paused"
    assert client.post(f"{base}/resume", headers=h).json()["status"] == "active"
    client.post(f"{base}/stop", headers=h)
    for action in ("pause", "resume"):
        assert client.post(f"{base}/{action}", headers=h).status_code == 409
    assert client.post(f"{base}/sets", json={}, headers=h).status_code == 409


def test_resume_is_refused_after_the_window(client, user, catalog):
    session_id = start_session(client, user)["session"]["id"]
    go_silent(session_id, minutes=11)
    response = client.post(f"{API}/sessions/{session_id}/resume", headers=user["headers"])
    assert response.status_code == 409


def test_other_users_get_404_everywhere(client, user, other_user, catalog):
    body = start_session(client, user)
    session_id = body["session"]["id"]
    add_reps(session_id, body["set"]["id"], [80])
    detail = client.get(f"{API}/sessions/{session_id}", headers=user["headers"]).json()
    rep_id = detail["sets"][0]["reps"][0]["id"]
    h = other_user["headers"]
    base = f"{API}/sessions/{session_id}"
    calls = [
        ("get", base, None),
        ("get", f"{base}/summary", None),
        ("patch", base, {"notes": "x"}),
        ("delete", base, None),
        ("post", f"{base}/pause", None),
        ("post", f"{base}/resume", None),
        ("post", f"{base}/stop", None),
        ("post", f"{base}/sets", {}),
        ("get", f"{API}/reps/{rep_id}/replay", None),
    ]
    for method, url, json in calls:
        kwargs = {"json": json} if json is not None else {}
        response = client.request(method, url, headers=h, **kwargs)
        assert response.status_code == 404, (method, url)
    assert client.get(f"{API}/sessions", headers=h).json()["total"] == 0


def test_list_filters_notes_replay_and_delete(client, user, catalog):
    h = user["headers"]
    body = start_session(client, user)
    session_id = body["session"]["id"]
    add_reps(session_id, body["set"]["id"], [80])
    client.post(f"{API}/sessions/{session_id}/stop", headers=h)
    start_session(client, user, slug="pushup")

    def total(query):
        return client.get(f"{API}/sessions?{query}", headers=h).json()["total"]

    assert total("") == 2
    assert total("status=completed") == 1
    assert total("exercise_slug=pushup") == 1
    assert total("date_from=2020-01-01") == 2
    assert total("date_to=2020-01-01") == 0
    assert client.get(f"{API}/sessions?status=bad", headers=h).status_code == 422

    base = f"{API}/sessions/{session_id}"
    assert client.patch(base, json={"notes": "good"}, headers=h).json()["notes"] == "good"
    assert client.patch(base, json={"status": "active"}, headers=h).status_code == 422
    rep = client.get(base, headers=h).json()["sets"][0]["reps"][0]
    assert "angle_trajectory" not in rep
    replay = client.get(f"{API}/reps/{rep['id']}/replay", headers=h).json()
    assert replay["angle_trajectory"]["right_knee"] == [170, 90, 170]
    assert client.delete(base, headers=h).status_code == 200
    assert client.get(base, headers=h).status_code == 404
    assert count(RepRecord) == 0
