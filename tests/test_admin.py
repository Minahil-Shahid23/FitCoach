"""Admin routes: access control, audit trail, statistics, models and datasets."""

import pytest
from sqlalchemy import select

from app.core.config import get_settings
from app.db.models.ops import AuditLog
from tests.conftest import add_reps, run_db, start_session
from tests.helpers import KNEE_CUE

API = "/api/v1/admin"

GETS = ["users", "audit-logs", "stats", "models", "sessions/1"]


@pytest.fixture(autouse=True)
def upload_folders(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "MODELS_DIR", str(tmp_path / "models"))
    monkeypatch.setattr(get_settings(), "DATASETS_DIR", str(tmp_path / "data"))


@pytest.mark.parametrize("path", GETS)
def test_admin_only(client, user, path):
    assert client.get(f"{API}/{path}").status_code == 401
    assert client.get(f"{API}/{path}", headers=user["headers"]).status_code == 403


def test_search_and_change_users(client, admin, user):
    h = admin["headers"]
    found = client.get(f"{API}/users?search=ali@", headers=h).json()
    assert [u["id"] for u in found["items"]] == [user["id"]]
    assert client.get(f"{API}/users?search=%25", headers=h).json()["total"] == 0
    assert client.get(f"{API}/users?role=admin", headers=h).json()["total"] == 1
    url = f"{API}/users/{user['id']}"
    changed = client.patch(url, json={"is_active": False}, headers=h)
    assert changed.status_code == 200 and changed.json()["is_active"] is False, changed.text
    # Deactivation takes effect at once, although the access token has not expired.
    assert client.get("/api/v1/users/me", headers=user["headers"]).status_code == 401
    assert client.patch(url, json={"role": "boss"}, headers=h).status_code == 422
    assert client.patch(f"{API}/users/999", json={}, headers=h).status_code == 404
    own = client.patch(f"{API}/users/{admin['id']}", json={"role": "exerciser"}, headers=h)
    assert own.status_code == 409


def test_reading_a_users_session_is_audited(client, admin, user, catalog):
    body = start_session(client, user)
    add_reps(body["session"]["id"], body["set"]["id"], [80])
    url = f"{API}/sessions/{body['session']['id']}"
    shown = client.get(url, headers=admin["headers"]).json()
    assert shown["user_id"] == user["id"] and len(shown["sets"][0]["reps"]) == 1
    assert client.get(f"{API}/sessions/999", headers=admin["headers"]).status_code == 404
    row = run_db(lambda db: db.scalar(select(AuditLog).where(
        AuditLog.action == "admin_read_session")))  # fmt: skip
    assert row.user_id == admin["id"] and row.details == {"owner_user_id": user["id"]}
    logs = client.get(f"{API}/audit-logs?action=admin_read_session", headers=admin["headers"])
    assert logs.json()["total"] == 1
    mine = client.get(
        f"{API}/audit-logs?user_id={admin['id']}&date_from=2020-01-01&date_to=2099-01-01",
        headers=admin["headers"],
    )
    assert mine.json()["total"] >= 3


def test_stats(client, admin, user, catalog):
    body = start_session(client, user)
    add_reps(body["session"]["id"], body["set"]["id"], [80, 90], cues=[KNEE_CUE])
    detail = client.get(f"/api/v1/sessions/{body['session']['id']}", headers=user["headers"])
    feedback_id = detail.json()["sets"][0]["reps"][0]["feedback"][0]["id"]
    client.put(
        f"/api/v1/feedback/{feedback_id}/rating", json={"helpful": True}, headers=user["headers"]
    )
    stats = client.get(f"{API}/stats", headers=admin["headers"]).json()
    assert stats["users"] == 2 and stats["sessions"] == 1 and stats["reps"] == 2
    assert stats["average_score"] == 85 and stats["thumbs_up_rate"] == 1
    assert stats["sessions_per_day"][0]["sessions"] == 1


def upload(client, admin, **data):
    name = data.pop("filename", "model.h5")
    return client.post(
        f"{API}/models",
        data={"kind": "form", "version": "v1", "exercise_slug": "squat"} | data,
        files={"file": (name, b"not really a model", "application/octet-stream")},
        headers=admin["headers"],
    )


def test_model_registry_keeps_one_active_version(client, admin, catalog):
    h = admin["headers"]
    first = upload(client, admin)
    assert first.status_code == 201 and len(first.json()["sha256"]) == 64
    second = upload(client, admin, version="v2", filename="../../evil name.h5").json()
    assert "/uploads/" in second["file_path"] and ".." not in second["file_path"]
    for model in (first.json(), second):
        client.post(f"{API}/models/{model['id']}/activate", headers=h)
    listed = client.get(f"{API}/models", headers=h).json()["items"]
    assert [m["is_active"] for m in listed] == [True, False]
    assert client.post(f"{API}/models/999/activate", headers=h).status_code == 404
    assert upload(client, admin, filename="model.exe").status_code == 422
    assert upload(client, admin, kind="classifier").status_code == 422
    assert upload(client, admin, exercise_slug="nope").status_code == 404


def test_classifier_activation(client, admin):
    model = client.post(
        f"{API}/models",
        data={"kind": "classifier", "version": "v1"},
        files={"file": ("c.keras", b"x", "application/octet-stream")},
        headers=admin["headers"],
    ).json()
    url = f"{API}/models/{model['id']}/activate"
    for _ in range(2):
        assert client.post(url, headers=admin["headers"]).json()["is_active"] is True


def test_dataset_and_retrain(client, admin, user):
    files = {"file": ("angles.csv", b"a,b\n1,2\n", "text/csv")}
    made = client.post(f"{API}/datasets", files=files, headers=admin["headers"])
    assert made.status_code == 201 and made.json()["size_bytes"] == 8
    empty = {"file": ("empty.csv", b"", "text/csv")}
    assert client.post(f"{API}/datasets", files=empty, headers=admin["headers"]).status_code == 422
    assert client.post(f"{API}/datasets", files=files, headers=user["headers"]).status_code == 403
    job = client.post(f"{API}/retrain", json={"params": {"epochs": 5}}, headers=admin["headers"])
    assert job.status_code == 202 and job.json()["status"] == "queued"
    assert client.post(f"{API}/retrain", json={}, headers=user["headers"]).status_code == 403
