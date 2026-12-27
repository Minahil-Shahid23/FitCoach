"""Goals, achievements, notifications and the CSV export."""

from datetime import date

import pytest
from sqlalchemy import select

from app.db.models.engagement import Goal
from app.services import goals as goal_service
from tests.conftest import add_reps, run_db, start_session
from tests.helpers import KNEE_CUE

API = "/api/v1"


def workout(client, who, scores, slug="squat", **extra) -> dict:
    body = start_session(client, who, slug=slug)
    session_id = body["session"]["id"]
    add_reps(session_id, body["set"]["id"], scores, **extra)
    return client.post(f"{API}/sessions/{session_id}/stop", headers=who["headers"]).json()


def test_goal_progress_achievement_and_notification(client, user, catalog):
    h = user["headers"]
    body = {"type": "total_reps", "target_value": 10, "period": "week"}
    goal = client.post(f"{API}/goals", json=body, headers=h).json()
    assert goal["percent"] == 0
    summary = workout(client, user, [80] * 4)
    assert summary["goals_completed"] == []
    assert client.get(f"{API}/goals", headers=h).json()["items"][0]["percent"] == 40
    summary = workout(client, user, [80] * 8)
    assert summary["goals_completed"] == [goal["id"]]
    shown = client.get(f"{API}/goals", headers=h).json()["items"][0]
    assert shown["status"] == "achieved" and shown["percent"] == 100
    notes = client.get(f"{API}/notifications", headers=h).json()["items"]
    assert [n["type"] for n in notes].count("goal_achieved") == 1
    patch = client.patch(f"{API}/goals/{goal['id']}", json={"target_value": 50}, headers=h)
    assert patch.status_code == 409


def test_achievements_are_awarded_once(client, user, catalog):
    h = user["headers"]
    first = workout(client, user, [96] * 10)
    assert first["new_achievements"] == ["First workout", "Perfect rep", "Form master"]
    second = workout(client, user, [96] * 10)
    assert second["new_achievements"] == []
    listing = client.get(f"{API}/achievements", headers=h).json()
    assert len(listing) == 10 and sum(a["earned"] for a in listing) == 3
    notes = client.get(f"{API}/notifications", headers=h).json()
    assert notes["total"] == 3


def test_consistent_week_needs_three_good_sessions(client, user, catalog):
    for _ in range(2):
        workout(client, user, [90])
    assert "Consistent week" in workout(client, user, [88])["new_achievements"]


def test_notifications_read_and_ownership(client, user, other_user, catalog):
    h = user["headers"]
    workout(client, user, [96])
    notes = client.get(f"{API}/notifications?unread_only=true", headers=h).json()["items"]
    url = f"{API}/notifications/{notes[0]['id']}/read"
    assert client.patch(url, headers=other_user["headers"]).status_code == 404
    assert client.patch(url, headers=h).json()["is_read"] is True
    assert client.patch(f"{API}/notifications/read-all", headers=h).status_code == 200
    assert client.get(f"{API}/notifications?unread_only=true", headers=h).json()["total"] == 0
    assert client.get(f"{API}/notifications").status_code == 401
    assert client.get(f"{API}/achievements").status_code == 401


def test_goal_validation_cancel_delete_and_ownership(client, user, other_user, catalog):
    h = user["headers"]
    for body, status in [
        ({"type": "avg_score", "target_value": 101}, 422),
        ({"type": "total_reps", "target_value": 0}, 422),
        ({"type": "total_reps", "target_value": 5, "exercise_slug": "nope"}, 404),
        ({"type": "total_reps", "target_value": 5, "end_date": "2020-01-01"}, 422),
    ]:
        assert client.post(f"{API}/goals", json=body, headers=h).status_code == status
    body = {"type": "avg_score", "target_value": 90, "exercise_slug": "squat"}
    goal_id = client.post(f"{API}/goals", json=body, headers=h).json()["id"]
    url = f"{API}/goals/{goal_id}"
    assert (
        client.patch(url, json={"target_value": 5}, headers=other_user["headers"]).status_code
        == 404
    )
    assert client.delete(url, headers=other_user["headers"]).status_code == 404
    assert (
        client.patch(url, json={"status": "cancelled"}, headers=h).json()["status"] == "cancelled"
    )
    assert client.delete(url, headers=h).status_code == 200
    assert client.delete(url, headers=h).status_code == 404


def test_past_end_date_expires_on_read(client, user, catalog):
    body = {"type": "total_reps", "target_value": 5, "start_date": "2020-01-01",
            "end_date": "2020-02-01"}  # fmt: skip
    client.post(f"{API}/goals", json=body, headers=user["headers"])
    items = client.get(f"{API}/goals", headers=user["headers"]).json()["items"]
    assert items[0]["status"] == "expired"
    assert run_db(lambda db: db.scalar(select(Goal.status))) == "expired"


@pytest.mark.parametrize(
    ("period", "expected"),
    [
        ("week", (date(2026, 2, 9), date(2026, 2, 15))),
        ("month", (date(2026, 2, 1), date(2026, 2, 28))),
        ("none", (date(2026, 1, 5), date(2026, 2, 11))),
    ],
)
def test_period_windows(period, expected):
    goal = Goal(period=period, start_date=date(2026, 1, 5))
    assert goal_service.period_window(goal, date(2026, 2, 11)) == expected


def test_csv_export(client, user, other_user, catalog):
    workout(client, user, [80, 70], cues=[KNEE_CUE])
    response = client.get(f"{API}/sessions/export.csv", headers=user["headers"])
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/csv")
    lines = response.text.strip().splitlines()
    assert len(lines) == 3 and lines[0].startswith("session_id,")
    assert KNEE_CUE.message in lines[1]
    other = client.get(f"{API}/sessions/export.csv", headers=other_user["headers"])
    assert len(other.text.strip().splitlines()) == 1
    assert client.get(f"{API}/sessions/export.csv").status_code == 401
