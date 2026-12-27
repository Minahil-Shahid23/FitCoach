"""The refusal side of the endpoints not covered elsewhere."""

import pytest


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/goals"),
        ("PATCH", "/notifications/read-all"),
        ("GET", "/chat/history"),
        ("DELETE", "/chat/history"),
        ("GET", "/plans"),
    ],
)
def test_needs_a_login(client, method, path):
    assert client.request(method, f"/api/v1{path}").status_code == 401


def test_resend_verification_needs_a_login(client):
    assert client.post("/api/v1/auth/resend-verification").status_code == 401


@pytest.mark.parametrize("path", ["/health", "/version"])
def test_probes_are_read_only(client, path):
    assert client.post(path).status_code == 405
