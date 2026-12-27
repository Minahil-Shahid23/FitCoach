"""Error format, request ids, security headers, CORS, pagination and settings."""

import logging

import pytest
from fastapi import Depends
from pydantic import ValidationError

from app.api.deps import page_params
from app.core.config import Settings
from app.core.errors import ApiError
from app.schemas.common import Page, PageParams


@pytest.fixture
def client_with_failures(app, client):
    """Routes that fail on purpose, to check what the client would see."""

    @app.get("/boom")
    async def boom():
        raise RuntimeError("secret SQL: SELECT * FROM users")

    @app.get("/teapot")
    async def teapot():
        raise ApiError(409, "already_exists", "Already there", {"id": 7})

    @app.get("/paged", response_model=Page[int])
    async def paged(p: PageParams = Depends(page_params)):
        return Page(items=[p.offset], page=p.page, page_size=p.page_size, total=1)

    return client


def test_crash_returns_standard_error_with_request_id(client_with_failures, caplog):
    with caplog.at_level(logging.ERROR):
        response = client_with_failures.get("/boom", headers={"X-Request-ID": "abc-123"})
    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "internal_error", "message": "Something went wrong"}
    }
    assert response.headers["X-Request-ID"] == "abc-123"
    assert "SELECT" not in response.text


def test_expected_error_keeps_details(client_with_failures):
    body = client_with_failures.get("/teapot").json()
    assert body["error"] == {
        "code": "already_exists",
        "message": "Already there",
        "details": {"id": 7},
    }


def test_unknown_route_uses_same_format(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_validation_error_format(client_with_failures):
    response = client_with_failures.get("/paged?page_size=500")
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_pagination_offset(client_with_failures):
    assert client_with_failures.get("/paged?page=3&page_size=10").json()["items"] == [20]


def test_unsafe_request_id_is_replaced_and_headers_set(client):
    response = client.get("/health", headers={"X-Request-ID": "bad id with spaces"})
    assert response.headers["X-Request-ID"] != "bad id with spaces"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"


def test_cors_allows_only_configured_origin(client):
    ok = client.get("/health", headers={"Origin": "http://localhost:3000"})
    bad = client.get("/health", headers={"Origin": "http://evil.example"})
    assert ok.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "access-control-allow-origin" not in bad.headers


def test_production_refuses_weak_secret():
    with pytest.raises(ValidationError):
        Settings(ENV="prod", JWT_SECRET="short", DATABASE_URL="x", BCRYPT_ROUNDS=12)
    Settings(ENV="prod", JWT_SECRET="k" * 40, DATABASE_URL="x", BCRYPT_ROUNDS=12)


def test_a_bad_setting_does_not_print_secrets():
    from pydantic import ValidationError

    from app.core.config import Settings

    with pytest.raises(ValidationError) as caught:
        Settings(ENV="prod", JWT_SECRET="hunter2", DATABASE_URL="postgresql+asyncpg://u:pw9@h/d")
    assert "hunter2" not in str(caught.value) and "pw9" not in str(caught.value)
