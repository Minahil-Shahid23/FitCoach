"""Health, readiness and version routes."""

from app.api import system


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ready_when_database_answers(client):
    assert client.get("/ready").status_code == 200


def test_ready_fails_without_database(client, monkeypatch):
    async def down() -> bool:
        return False

    monkeypatch.setattr(system, "ping_database", down)
    assert client.get("/ready").status_code == 503


def test_version_and_docs(client):
    assert client.get("/version").json() == {"version": "1.0.0", "analyzer": "dummy"}
    assert client.get("/docs").status_code == 200
