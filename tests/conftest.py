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

import asyncio  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app.db.base import Base  # noqa: E402
from app.db.session import dispose_engine, session_factory  # noqa: E402
from app.main import create_app  # noqa: E402

PASSWORD = "Str0ng-passw0rd"


def run_db(work):
    """Run `async work(session)` from a synchronous test and commit."""

    async def go():
        async with session_factory() as db:
            result = await work(db)
            await db.commit()
        await dispose_engine()
        return result

    return asyncio.run(go())


@pytest.fixture(scope="session", autouse=True)
def schema():
    """Build the test schema with the real migrations, which also tests the migrations."""

    async def wipe(db):
        await db.execute(text("DROP SCHEMA public CASCADE"))
        await db.execute(text("CREATE SCHEMA public"))

    run_db(wipe)
    subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)


@pytest.fixture(autouse=True)
def clean_tables(schema):
    """Every test starts with an empty database."""

    async def truncate(db):
        names = ", ".join(Base.metadata.tables)
        await db.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))

    run_db(truncate)


@pytest.fixture
def app():
    """A fresh application per test."""
    return create_app()


@pytest.fixture
def client(app):
    """HTTP client that also runs the start-up and shutdown hooks."""
    with TestClient(app) as test_client:
        yield test_client


def make_user(client, email="ali@example.com", name="Ali Khan", role="exerciser") -> dict:
    """Create a user directly (no rate limit) and sign in. Returns tokens, user and headers."""
    from app.services import auth as auth_service

    async def create(db):
        await auth_service.register(db, name, email, PASSWORD, role)

    run_db(create)

    async def sign_in(db):
        login = await auth_service.login(db, email, PASSWORD, "test", None)
        return {
            "access_token": login.access_token,
            "refresh_token": login.refresh_token,
            "id": login.user.id,
            "email": email,
            "headers": {"Authorization": f"Bearer {login.access_token}"},
        }

    return run_db(sign_in)


@pytest.fixture
def user(client):
    """A signed-in exerciser."""
    return make_user(client)


@pytest.fixture
def other_user(client):
    """A second exerciser, to test that users cannot see each other's data."""
    return make_user(client, "sara@example.com", "Sara Malik")


@pytest.fixture
def admin(client):
    """A signed-in administrator."""
    return make_user(client, "admin@example.com", "Admin", "admin")


@pytest.fixture
def catalog(client):
    """Seed the ten exercises."""
    from scripts.seed_exercises import seed

    run_db(lambda db: seed(db, references={}))


def add_reps(session_id: int, set_id: int, scores, cues=None, **extra) -> None:
    """Save reps the way the WebSocket writer does."""
    from app.services import sessions as service
    from tests.helpers import rep_event

    async def work(db):
        for number, score in enumerate(scores, start=1):
            rep = rep_event(number, score, cues, **extra)
            await service.save_rep(db, session_id, set_id, rep, {}, number * 45)

    run_db(work)


def start_session(client, who, slug="squat", reps=10) -> dict:
    """Start a workout and return the response body."""
    response = client.post(
        "/api/v1/sessions/start",
        json={"exercise_slug": slug, "target_reps": reps},
        headers=who["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()
