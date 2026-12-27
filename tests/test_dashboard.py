"""Dashboard numbers, checked by hand against a small fixed history."""

from datetime import date, timedelta

import pytest
from sqlalchemy import update

from app.core import clock
from app.db.models.workout import WorkoutSession
from app.services.dashboard import streaks
from tests.conftest import add_reps, run_db, start_session
from tests.helpers import KNEE_CUE

API = "/api/v1/dashboard"
ENDPOINTS = [
    "summary", "trend", "errors", "personal-bests", "streak", "insights", "weekly-report",
]  # fmt: skip


def workout(client, who, days_ago: int, scores, slug="squat", **extra) -> int:
    """A finished session dated at noon Pakistan time, some days back."""
    body = start_session(client, who, slug=slug)
    session_id = body["session"]["id"]
    add_reps(session_id, body["set"]["id"], scores, **extra)
    client.post(f"/api/v1/sessions/{session_id}/stop", headers=who["headers"])
    tz = clock.zone("Asia/Karachi")
    day = clock.local_day(clock.utcnow(), tz) - timedelta(days=days_ago)
    when = clock.day_start(day, tz) + timedelta(hours=12)

    async def move(db):
        await db.execute(
            update(WorkoutSession).where(WorkoutSession.id == session_id).values(started_at=when)
        )
        await db.commit()

    run_db(move)
    return session_id


@pytest.fixture
def history(client, user, catalog):
    workout(client, user, 10, [60, 60, 60, 60, 60])
    workout(client, user, 1, [80, 80, 80, 80, 80, 80], cues=[KNEE_CUE])
    workout(client, user, 0, [90, 100], slug="pushup")
    return user


def get(client, who, path):
    response = client.get(f"{API}/{path}", headers=who["headers"])
    assert response.status_code == 200, response.text
    return response.json()


def test_summary_and_filters(client, history):
    totals = get(client, history, "summary")
    assert totals["total_sessions"] == 3 and totals["total_reps"] == 13
    # (5 x 60 + 6 x 80 + 90 + 100) / 13
    assert totals["average_score"] == 74.62
    assert totals["active_minutes"] == 0.65  # 13 reps of 3 s
    squat = get(client, history, "summary?exercise_slug=squat")
    assert squat["total_sessions"] == 2 and squat["total_reps"] == 11
    today = clock.local_day(clock.utcnow(), clock.zone("Asia/Karachi"))
    assert get(client, history, f"summary?date_from={today}")["total_reps"] == 2
    assert get(client, history, "summary?date_to=2020-01-01")["total_reps"] == 0


def test_trend_is_daily_or_weekly(client, history):
    daily = get(client, history, "trend")
    assert daily["bucket"] == "day"
    assert [p["average_score"] for p in daily["points"]] == [60, 80, 95]
    weekly = get(client, history, "trend?date_from=2020-01-01")
    assert weekly["bucket"] == "week"
    assert all(date.fromisoformat(p["date"]).weekday() == 0 for p in weekly["points"])


def test_errors_bests_streak_and_insights(client, history):
    assert get(client, history, "errors") == [
        {"exercise": "squat", "joint": "right_knee", "phase": "bottom", "count": 6,
         "percent": 100.0}
    ]  # fmt: skip
    bests = get(client, history, "personal-bests")
    squat = next(e for e in bests["exercises"] if e["exercise"] == "squat")
    assert squat == {"exercise": "squat", "best_set_avg_score": 80, "most_reps_in_set": 6,
                     "best_rep_score": 80}  # fmt: skip
    pushup = next(e for e in bests["exercises"] if e["exercise"] == "pushup")
    assert pushup["best_set_avg_score"] is None  # fewer than 5 reps
    assert bests["longest_streak"] == 2
    assert get(client, history, "streak")["current"] == 2
    insight = next(i for i in get(client, history, "insights") if i["exercise"] == "squat")
    assert insight["asymmetry_deg"] == 4 and insight["asymmetric"] is False
    assert insight["duration_ms"] == 3000 and len(insight["range_of_motion_trend"]) == 2


def test_weekly_report_compares_two_weeks(client, history):
    report = get(client, history, "weekly-report")
    assert report["current"]["sessions"] == 2 and report["previous"]["sessions"] == 1
    assert report["current"]["reps"] == 8 and report["change"]["reps"] == 3
    assert report["current"]["average_score"] == 83.75
    assert report["change"]["average_score"] == 23.75
    assert report["most_common_error"]["joint"] == "right_knee"
    assert report["best_day"] == report["end"]


def test_streak_rules():
    today = date(2026, 3, 10)

    def days(*back):
        return {today - timedelta(days=n) for n in back}

    assert streaks(days(), today)["current"] == 0
    assert streaks(days(1, 2, 3), today)["current"] == 3  # still alive from yesterday
    assert streaks(days(2, 3), today)["current"] == 0
    assert streaks(days(0, 5, 6, 7, 8), today) == {
        "current": 1, "longest": 4, "last_active_day": today,
    }  # fmt: skip


def test_empty_history_and_auth(client, user):
    for path in ENDPOINTS:
        get(client, user, path)
        assert client.get(f"{API}/{path}").status_code == 401
    assert get(client, user, "trend")["points"] == []
    assert client.get(f"{API}/summary?date_from=x", headers=user["headers"]).status_code == 422


def test_other_users_workouts_are_not_counted(client, history, other_user):
    assert get(client, other_user, "summary")["total_reps"] == 0
