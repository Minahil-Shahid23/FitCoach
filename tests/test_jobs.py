"""Scheduled jobs, called directly."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update

from app.core import scheduler
from app.core.clock import utcnow
from app.db.models.engagement import Goal, Notification
from app.db.models.workout import RepRecord, WorkoutSession
from app.services import jobs
from scripts import seed_demo
from tests.conftest import add_reps, run_db, start_session

API = "/api/v1"


def count(where) -> int:
    return run_db(lambda db: db.scalar(select(func.count()).where(where)))


def age(model, **values):
    async def work(db):
        await db.execute(update(model).values(**values))
        await db.commit()

    run_db(work)


def test_stale_sessions_are_finalized(client, user, catalog):
    body = start_session(client, user)
    add_reps(body["session"]["id"], body["set"]["id"], [80])
    assert run_db(jobs.finalize_stale) == 0
    age(WorkoutSession, last_heartbeat_at=utcnow() - timedelta(minutes=30))
    assert run_db(jobs.finalize_stale) == 1
    assert count(WorkoutSession.status == "completed") == 1


def test_reminder_is_sent_once_at_the_local_time(client, user):
    profile = {"reminder_enabled": True, "reminder_time": "18:30", "timezone": "Asia/Karachi"}
    client.patch(f"{API}/users/me", json=profile, headers=user["headers"])
    due = datetime(2030, 1, 7, 13, 30, tzinfo=UTC)  # 18:30 in Karachi
    assert run_db(lambda db: jobs.send_reminders(db, due - timedelta(minutes=1))) == 0
    assert run_db(lambda db: jobs.send_reminders(db, due)) == 1
    age(Notification, created_at=due)
    assert run_db(lambda db: jobs.send_reminders(db, due)) == 0


def test_nightly_expires_goals_and_drops_old_detail(client, user, catalog):
    goal = {"type": "total_reps", "target_value": 5}
    client.post(f"{API}/goals", json=goal, headers=user["headers"])
    age(Goal, start_date=datetime(2020, 1, 1), end_date=datetime(2020, 2, 1))
    body = start_session(client, user)
    add_reps(body["session"]["id"], body["set"]["id"], [80, 90])
    age(RepRecord, recorded_at=utcnow() - timedelta(days=91))
    run_db(jobs.nightly)
    assert count(Goal.status == "expired") == 1
    assert count(RepRecord.angle_trajectory.is_(None)) == 2
    assert count(RepRecord.quality_score.is_not(None)) == 2
    assert run_db(jobs.drop_old_rep_detail) == 0


def test_weekly_report_is_created_once(client, user, other_user, catalog):
    session_id = start_session(client, user)["session"]["id"]
    client.post(f"{API}/sessions/{session_id}/stop", headers=user["headers"])
    assert run_db(jobs.weekly_reports) == 1
    assert run_db(jobs.weekly_reports) == 0


def test_scheduler_has_the_four_jobs_and_survives_a_failing_one():
    assert len(scheduler.create_scheduler().get_jobs()) == 4

    async def broken(db):
        raise RuntimeError("boom")

    run_db(lambda db: scheduler.run(broken))


def test_demo_data(client, monkeypatch):
    monkeypatch.setattr(seed_demo, "NAMES", ["Ayesha"])
    assert run_db(seed_demo.seed_demo) == 2
    assert run_db(seed_demo.seed_demo) == 0
    assert 20 <= count(WorkoutSession.status == "completed") <= 40
    login = {"email": "ayesha@fitcoach.test", "password": seed_demo.PASSWORD}
    token = client.post(f"{API}/auth/login", json=login).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get(f"{API}/dashboard/errors", headers=headers).status_code == 200
    assert client.get(f"{API}/achievements", headers=headers).status_code == 200
