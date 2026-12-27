"""Auth and user routes: success, failure, token rotation and reuse detection."""

import logging
import re

import jwt
from sqlalchemy import select

from app.core.security import create_access_token, password_problem
from app.db.models.identity import PasswordResetToken, User
from app.db.models.ops import AuditLog
from tests.conftest import PASSWORD, run_db

API = "/api/v1"


def register(client, email="new@example.com", password=PASSWORD):
    body = {"name": "New User", "email": email, "password": password}
    return client.post(f"{API}/auth/register", json=body)


def login(client, email="ali@example.com", password=PASSWORD):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password})


def audit_actions() -> list[str]:
    async def read(db):
        return list(await db.scalars(select(AuditLog.action).order_by(AuditLog.id)))

    return run_db(read)


def test_password_rules():
    assert password_problem("abc1") is not None
    assert password_problem("onlyletters") is not None
    assert password_problem("12345678") is not None
    assert password_problem("password123") is not None
    assert password_problem("a1" * 40) is not None  # longer than bcrypt reads
    assert password_problem(PASSWORD) is None


def test_register_stores_lowercase_email_and_hash(client):
    response = register(client, "Mixed@Example.com")
    assert response.status_code == 201
    assert response.json()["email"] == "mixed@example.com"
    assert "password" not in response.text

    async def read(db):
        return await db.scalar(select(User.password_hash))

    assert run_db(read).startswith("$2b$")


def test_register_duplicate_and_weak(client):
    register(client)
    assert register(client).json()["error"]["code"] == "email_exists"
    weak = register(client, "w@example.com", "short")
    assert weak.status_code == 422
    assert "short" not in weak.text  # input is not echoed back


def test_login_success_and_same_error_for_unknown_and_wrong(client, user):
    ok = login(client)
    assert ok.status_code == 200 and ok.json()["token_type"] == "bearer"
    wrong = login(client, password="Wrong-pass1")
    unknown = login(client, email="ghost@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()
    assert {"login_success", "login_failure"} <= set(audit_actions())


def test_login_rate_limit(client):
    codes = [login(client, "x@example.com").status_code for _ in range(6)]
    assert codes == [401] * 5 + [429]


def test_register_and_forgot_rate_limits(client):
    codes = [register(client, f"u{i}@example.com").status_code for i in range(11)]
    assert codes[-1] == 429 and codes[:-1] == [201] * 10
    forgot = [
        client.post(f"{API}/auth/forgot-password", json={"email": "a@example.com"}).status_code
        for _ in range(4)
    ]
    assert forgot == [200, 200, 200, 429]


def test_refresh_rotates_and_reuse_revokes_everything(client, user):
    first = user["refresh_token"]
    second = client.post(f"{API}/auth/refresh", json={"refresh_token": first})
    assert second.status_code == 200
    new_token = second.json()["refresh_token"]
    assert new_token != first
    reused = client.post(f"{API}/auth/refresh", json={"refresh_token": first})
    assert reused.status_code == 401
    after = client.post(f"{API}/auth/refresh", json={"refresh_token": new_token})
    assert after.status_code == 401
    assert "refresh_token_reuse" in audit_actions()


def test_logout_revokes_token(client, user):
    body = {"refresh_token": user["refresh_token"]}
    assert client.post(f"{API}/auth/logout", json=body).status_code == 401  # needs auth
    assert client.post(f"{API}/auth/logout", json=body, headers=user["headers"]).status_code == 200
    assert client.post(f"{API}/auth/refresh", json=body).status_code == 401


def _reset_token_from_log(caplog) -> str:
    return re.search(r"reset-password\?token=([\w-]+)", caplog.text).group(1)


def test_forgot_and_reset_password(client, user, caplog):
    url = f"{API}/auth/forgot-password"
    with caplog.at_level(logging.INFO):
        known = client.post(url, json={"email": "ali@example.com"})
        token = _reset_token_from_log(caplog)
    unknown = client.post(url, json={"email": "ghost@example.com"})
    assert known.status_code == 200 and known.json() == unknown.json()

    body = {"token": token, "new_password": "Brand-new-pass9"}
    assert client.post(f"{API}/auth/reset-password", json=body).status_code == 200
    again = client.post(f"{API}/auth/reset-password", json=body)
    assert again.status_code == 400 and again.json()["error"]["code"] == "invalid_token"
    assert login(client, password="Brand-new-pass9").status_code == 200
    old = client.post(f"{API}/auth/refresh", json={"refresh_token": user["refresh_token"]})
    assert old.status_code == 401


def test_expired_reset_token_is_rejected(client, user, caplog):
    with caplog.at_level(logging.INFO):
        client.post(f"{API}/auth/forgot-password", json={"email": "ali@example.com"})
    token = _reset_token_from_log(caplog)

    async def expire(db):
        row = await db.scalar(select(PasswordResetToken))
        row.expires_at = row.created_at

    run_db(expire)
    body = {"token": token, "new_password": "Brand-new-pass9"}
    assert client.post(f"{API}/auth/reset-password", json=body).status_code == 400


def test_verify_email_and_resend(client, user, caplog):
    with caplog.at_level(logging.INFO):
        resent = client.post(f"{API}/auth/resend-verification", headers=user["headers"])
    assert resent.status_code == 200
    token = re.search(r"verify-email\?token=([\w-]+)", caplog.text).group(1)
    assert client.post(f"{API}/auth/verify-email", json={"token": "nope"}).status_code == 400
    assert client.post(f"{API}/auth/verify-email", json={"token": token}).status_code == 200
    me = client.get(f"{API}/users/me", headers=user["headers"]).json()
    assert me["email_verified_at"] is not None


def test_change_password_keeps_only_current_device(client, user):
    other_device = login(client).json()["refresh_token"]
    url = f"{API}/auth/change-password"
    bad = {"current_password": "Wrong-pass1", "new_password": "Brand-new-pass9"}
    assert client.post(url, json=bad, headers=user["headers"]).status_code == 400
    good = {
        "current_password": PASSWORD,
        "new_password": "Brand-new-pass9",
        "refresh_token": user["refresh_token"],
    }
    assert client.post(url, json=good, headers=user["headers"]).status_code == 200
    keep = {"refresh_token": user["refresh_token"]}
    assert client.post(f"{API}/auth/refresh", json=keep).status_code == 200
    drop = {"refresh_token": other_device}
    assert client.post(f"{API}/auth/refresh", json=drop).status_code == 401
    assert "password_change" in audit_actions()


def test_bad_tokens_are_rejected(client, user):
    forged = jwt.encode({"sub": str(user["id"]), "type": "access"}, "x" * 40, algorithm="HS256")
    for header in (None, {"Authorization": "Bearer junk"}, {"Authorization": f"Bearer {forged}"}):
        response = client.get(f"{API}/users/me", headers=header)
        assert response.status_code == 401
        assert response.json()["error"]["code"] == "unauthenticated"
    good = {"Authorization": f"Bearer {create_access_token(user['id'], 'exerciser')}"}
    assert client.get(f"{API}/users/me", headers=good).status_code == 200


def test_profile_update_and_validation(client, user):
    change = {"name": "Ali K", "height_cm": 175, "weight_kg": 72.5, "reminder_time": "07:30"}
    body = client.patch(f"{API}/users/me", json=change, headers=user["headers"]).json()
    assert body["name"] == "Ali K" and body["profile"]["weight_kg"] == 72.5
    assert body["profile"]["timezone"] == "Asia/Karachi"
    for bad in (
        {"height_cm": 99},
        {"weight_kg": 301},
        {"timezone": "Mars/Base"},
        {"name": None},
        {"role": "admin"},
    ):
        response = client.patch(f"{API}/users/me", json=bad, headers=user["headers"])
        assert response.status_code == 422, bad


def test_delete_account_needs_password_and_blocks_access(client, user):
    url = f"{API}/users/me"
    wrong = client.request("DELETE", url, json={"password": "nope"}, headers=user["headers"])
    assert wrong.status_code == 400
    done = client.request("DELETE", url, json={"password": PASSWORD}, headers=user["headers"])
    assert done.status_code == 200
    assert client.get(url, headers=user["headers"]).status_code == 401
    assert login(client).status_code == 401
    assert "account_deletion" in audit_actions()


def test_demo_domain_is_accepted_and_bad_addresses_are_not(client):
    body = {"name": "D", "password": "Str0ng-passw0rd"}
    url = "/api/v1/auth/register"
    assert client.post(url, json=body | {"email": "demo@fitcoach.test"}).status_code == 201
    assert client.post(url, json=body | {"email": "not-an-email"}).status_code == 422
