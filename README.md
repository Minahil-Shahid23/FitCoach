# FitCoach backend

FastAPI backend for an AI fitness coach. The browser finds body landmarks with MediaPipe and
sends only those numbers over a WebSocket. **Video frames never reach the server.**

## Architecture

```
 Browser (camera + MediaPipe)
     |  REST /api/v1            |  WebSocket /ws/workout (landmarks only)
     v                          v
 +---------------------------------------------+
 | api/ (routers)        ws/ (live protocol)   |  checks input, no business logic
 +---------------------------------------------+
 | services/             rules of the app      |----> analyzers/  dummy | real (TensorFlow)
 +---------------------------------------------+
 | repositories/         database queries      |----> integrations/  email, chat model
 +---------------------------------------------+
 | db/ (SQLAlchemy models, Alembic)            |----> PostgreSQL 16
 +---------------------------------------------+
   core/: settings, security, errors, logging, rate limits, scheduler
```

## Run it (about 10 minutes)

With Docker:

```bash
docker compose up --build          # migrates, seeds the exercises, serves on :8000
docker compose exec api python -m scripts.seed_demo    # optional demo accounts
```

Without Docker (Python 3.11 and a PostgreSQL 16 database):

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env               # set DATABASE_URL and a real JWT_SECRET
alembic upgrade head
python -m scripts.seed_exercises   # exercise catalog; needed in production too
python -m scripts.seed_demo        # optional, development only
uvicorn app.main:app --reload --ws-max-size 65536
```

API documentation: <http://localhost:8000/docs>. Health: `/health/live`, `/health/ready`.

## Try the live workout

```bash
python -m scripts.demo_client --url http://localhost:8000 --reps 10
```

It streams a computed stick figure doing squats. With `ANALYZER=dummy` the scores are invented;
they show that the system works, not how good the models are.

## Tests

The tests need their own empty database, named in `TEST_DATABASE_URL`
(default `postgresql+asyncpg://fitcoach:fitcoach@localhost:5432/fitcoach_test`).

```bash
ruff check . && ruff format --check .
pytest
python -m scripts.load_test        # needs a running server; writes docs/LOAD_TEST.md
python -m scripts.export_postman   # writes docs/postman_collection.json
```

## Things to know

- Run **one** server process. Open WebSockets and the scheduler live in its memory.
- Settings come from environment variables; see `.env.example`. Production refuses a weak
  `JWT_SECRET`.
- Decisions: `docs/DECISIONS.md`. Open problems: `docs/BLOCKERS.md`.
