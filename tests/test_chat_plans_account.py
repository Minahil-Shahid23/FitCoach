"""Chatbot, cue ratings, plans, data export and hard delete."""

from datetime import timedelta

import pytest
from sqlalchemy import func, select, update

from app.core.clock import utcnow
from app.db.models.engagement import ChatMessage, FeedbackRating
from app.db.models.identity import User
from app.db.models.ops import AuditLog
from app.db.models.workout import RepRecord, WorkoutSession
from app.integrations import llm
from app.services import account
from app.services import chat as chat_service
from tests.conftest import PASSWORD, add_reps, run_db, start_session
from tests.helpers import KNEE_CUE

API = "/api/v1"
PLAN = {
    "name": "Leg day",
    "items": [
        {"exercise_slug": "lunge", "target_sets": 3, "target_reps": 8},
        {"exercise_slug": "squat", "target_sets": 2, "target_reps": 10, "rest_seconds": 90},
    ],
}


def count(model) -> int:
    return run_db(lambda db: db.scalar(select(func.count(model.id))))


def test_sanitize_removes_personal_details():
    text = (
        "Ali Khan here, mail ali.khan@example.com, call +92 300 1234567 or see "
        "https://example.com/me. ALI's knees hurt after 12 reps."
    )
    clean = chat_service.sanitize(text, "Ali Khan")
    for secret in ("Ali", "Khan", "ALI", "example.com", "1234567", "@"):
        assert secret not in clean
    assert "12 reps" in clean  # ordinary numbers stay


def test_chat_persists_both_messages_and_history(client, user, catalog):
    h = user["headers"]
    reply = client.post(f"{API}/chat", json={"message": "How do I squat?"}, headers=h)
    assert reply.status_code == 200 and "knees" in reply.json()["reply"]
    page = client.get(f"{API}/chat/history", headers=h).json()
    assert page["total"] == 2 and page["items"][0]["role"] == "assistant"
    assert client.delete(f"{API}/chat/history", headers=h).status_code == 200
    assert count(ChatMessage) == 0


def test_only_sanitized_text_and_numbers_reach_the_provider(client, user, catalog, monkeypatch):
    seen = {}

    async def capture(self, messages, context):
        seen.update(messages=messages, context=context)
        return "ok"

    monkeypatch.setattr(llm.MockProvider, "reply", capture)
    body = start_session(client, user)
    add_reps(body["session"]["id"], body["set"]["id"], [80, 90], cues=[KNEE_CUE])
    client.post(f"{API}/sessions/{body['session']['id']}/stop", headers=user["headers"])
    client.post(f"{API}/chat", json={"message": "mail me at a@b.com"}, headers=user["headers"])
    assert seen["messages"][-1]["content"] == "mail me at [email]"
    assert "reps 2" in seen["context"] and "average score 85" in seen["context"]
    assert KNEE_CUE.message in seen["context"]
    assert user["email"] not in str(seen)


def test_provider_failure_is_503_and_stores_nothing(client, user, monkeypatch):
    async def fail(self, messages, context):
        raise llm.ProviderError("timeout")

    monkeypatch.setattr(llm.MockProvider, "reply", fail)
    response = client.post(f"{API}/chat", json={"message": "hi"}, headers=user["headers"])
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "assistant_unavailable"
    assert count(ChatMessage) == 0


def test_chat_validation_ownership_and_rate_limit(client, user, other_user, catalog):
    theirs = start_session(client, other_user)["session"]["id"]
    h = user["headers"]
    url = f"{API}/chat"
    assert client.post(url, json={"message": "x" * 501}, headers=h).status_code == 422
    assert client.post(url, json={"message": "  "}, headers=h).status_code == 422
    assert client.post(url, json={"message": "hi"}).status_code == 401
    other = client.post(url, json={"message": "hi", "session_id": theirs}, headers=h)
    assert other.status_code == 404
    codes = [client.post(url, json={"message": "hi"}, headers=h).status_code for _ in range(21)]
    assert codes[-1] == 429
    # The limit is per user, not per address.
    assert (
        client.post(url, json={"message": "hi"}, headers=other_user["headers"]).status_code == 200
    )


def test_rating_is_upserted_and_owned(client, user, other_user, catalog):
    body = start_session(client, user)
    add_reps(body["session"]["id"], body["set"]["id"], [60], cues=[KNEE_CUE])
    session = client.get(f"{API}/sessions/{body['session']['id']}", headers=user["headers"]).json()
    url = f"{API}/feedback/{session['sets'][0]['reps'][0]['feedback'][0]['id']}/rating"
    for helpful in (True, False):
        assert (
            client.put(url, json={"helpful": helpful}, headers=user["headers"]).status_code == 200
        )
    assert count(FeedbackRating) == 1
    assert run_db(lambda db: db.scalar(select(FeedbackRating.helpful))) is False
    denied = client.put(url, json={"helpful": True}, headers=other_user["headers"])
    assert denied.status_code == 404


def test_plan_crud_and_start(client, user, other_user, catalog):
    h = user["headers"]
    plan = client.post(f"{API}/plans", json=PLAN, headers=h).json()
    assert [i["position"] for i in plan["items"]] == [1, 2]
    url = f"{API}/plans/{plan['id']}"
    assert client.get(url, headers=h).json() == plan
    assert client.get(f"{API}/plans", headers=h).json()["total"] == 1
    changed = PLAN | {"name": "New", "items": PLAN["items"][::-1]}
    replaced = client.put(url, json=changed, headers=h).json()
    assert replaced["name"] == "New" and replaced["items"][0]["exercise_slug"] == "squat"
    started = client.post(f"{url}/start", headers=h).json()
    assert started["set"]["exercise"] == "squat" and started["session"]["plan_id"] == plan["id"]
    for method in ("get", "delete"):
        assert client.request(method, url, headers=other_user["headers"]).status_code == 404
    assert client.put(url, json=PLAN, headers=other_user["headers"]).status_code == 404
    assert client.post(f"{url}/start", headers=other_user["headers"]).status_code == 404
    assert client.delete(url, headers=h).status_code == 200
    assert client.get(url, headers=h).status_code == 404


@pytest.mark.parametrize(
    ("change", "status"),
    [
        ({"items": []}, 422),
        ({"name": ""}, 422),
        ({"items": [{"exercise_slug": "nope", "target_sets": 1, "target_reps": 1}]}, 404),
    ],
)
def test_plan_validation(client, user, catalog, change, status):
    response = client.post(f"{API}/plans", json=PLAN | change, headers=user["headers"])
    assert response.status_code == status


def test_export_contains_the_data_and_no_secrets(client, user, catalog):
    h = user["headers"]
    body = start_session(client, user)
    add_reps(body["session"]["id"], body["set"]["id"], [80], cues=[KNEE_CUE])
    client.post(f"{API}/chat", json={"message": "hello"}, headers=h)
    client.post(f"{API}/plans", json=PLAN, headers=h)
    response = client.get(f"{API}/users/me/export", headers=h)
    data = response.json()
    assert data["user"]["email"] == user["email"] and len(data["chat"]) == 2
    rep = data["sessions"][0]["sets"][0]["reps"][0]
    assert rep["feedback"][0]["message"] == KNEE_CUE.message
    assert "password" not in response.text and "token" not in response.text
    actions = run_db(lambda db: db.scalar(select(func.count(AuditLog.id)).where(
        AuditLog.action == "data_export")))  # fmt: skip
    assert actions == 1
    assert client.get(f"{API}/users/me/export").status_code == 401


def test_hard_delete_removes_everything_after_30_days(client, user, other_user, catalog):
    body = start_session(client, user)
    add_reps(body["session"]["id"], body["set"]["id"], [80])
    client.request("DELETE", f"{API}/users/me", json={"password": PASSWORD},
                   headers=user["headers"])  # fmt: skip
    assert run_db(account.hard_delete_expired) == 0  # still inside the 30 days

    async def age(db):
        when = utcnow() - timedelta(days=31)
        await db.execute(update(User).where(User.id == user["id"]).values(deleted_at=when))
        await db.commit()

    run_db(age)
    assert run_db(account.hard_delete_expired) == 1
    assert count(WorkoutSession) == 0 and count(RepRecord) == 0 and count(User) == 1
