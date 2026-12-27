"""Test set-up shared by all tests.

Environment variables are set before the app is imported, because Settings reads them once.
"""

import os

os.environ["ENV"] = "test"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql+asyncpg://fitcoach:fitcoach@localhost:5432/fitcoach_test"
)
os.environ["JWT_SECRET"] = "test-secret-that-is-long-enough-for-hs256-signing"
os.environ["BCRYPT_ROUNDS"] = "4"
os.environ["ANALYZER"] = "dummy"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["SMTP_HOST"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402


@pytest.fixture
def app():
    """A fresh application per test."""
    return create_app()


@pytest.fixture
def client(app):
    """HTTP client that also runs the start-up and shutdown hooks."""
    with TestClient(app) as test_client:
        yield test_client
