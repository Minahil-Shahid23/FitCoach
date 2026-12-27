# FitCoach Backend: Product and Technical Specification

Version 1.0 | Project: FitCoach, AI-Based Real-Time Fitness Trainer | University of the Punjab, FYDP

---

## 0. Instructions for the AI coding agent (read this first)

You are building the complete backend of FitCoach from an empty repository. This document is the single source of truth.

**Working rules**

1. Build in the phases listed in section 16, in order, **continuously and autonomously**. Do not stop between phases and do not wait for approval. At the end of every phase: run `ruff check`, `ruff format --check` and `pytest`; fix every failure; make a git commit named `phase N: <title>` (initialize git in phase 0 if needed); append a short entry to `docs/PROGRESS.md` (phase, what was built, test result, how a human can check it, open issues); then start the next phase immediately.
   - **Stop only for a real blocker:** something that cannot be solved with the information in this document or in the repository after two honest attempts (for example a missing file that is required, or credentials). When blocked, write the problem and the options to `docs/BLOCKERS.md`, skip that item, continue with everything that does not depend on it, and mention it in the final report.
   - Never ask the user questions during the build. Questions go into `docs/BLOCKERS.md` or `docs/DECISIONS.md`.
   - If a session is interrupted, `docs/PROGRESS.md` and the git log are the memory: on restart, read them, work out the first unfinished phase, and continue from there.
   - When all phases are finished, write `docs/FINAL_REPORT.md`: what exists, how to run it, how to run the tests, the demo command, known limits, and everything in `docs/BLOCKERS.md`.
2. The decisions in this document are final. If something is missing or ambiguous, choose the simplest option that is consistent with this document, record the choice in `docs/DECISIONS.md` (one line each), and keep going. Do not stop to ask about minor details.
3. **ML is isolated.** In phases 0 to 9 do not install TensorFlow, Keras, MediaPipe or OpenCV; build everything against the `DummyAnalyzer` through the `WorkoutAnalyzer` interface (section 6). The trained models were supplied in `ml_assets/` and `models_store/` (section 17.1). They are connected in **phase 10**, which is part of this job and is specified in section 17. TensorFlow is declared as an optional dependency group `[ml]` in `pyproject.toml` so that phases 0 to 9 stay light and fast.
4. Priority labels: **P0** = must build. **P1** = build after every P0 item of the phase list is done. **P2** = do NOT build unless the user explicitly asks.
5. **Privacy rule (absolute):** never receive, store, log or return raw video frames or images. The backend only ever handles landmark coordinates and numbers derived from them.
6. All secrets come from environment variables. Never commit a real `.env`. Always keep `.env.example` current.
7. Every endpoint needs: Pydantic request and response schemas, the correct auth dependency, an OpenAPI summary, and tests for one success case and at least one failure case.
8. Code style: Python 3.11, type hints everywhere, async I/O everywhere, `ruff` clean, small functions, and a docstring on every module and public function that explains **why**, not just what. The owners are students and must be able to read and defend this code.
9. Never hard-code exercise-specific behavior in the code. Exercise behavior lives in the database (`exercise_types`, `cues`) and in the registry seed (section 15).

---

## 1. Product overview

### 1.1 What FitCoach is

FitCoach is a web application that watches a person exercise through an ordinary webcam and acts as a virtual trainer. It recognizes the exercise, counts repetitions, gives each repetition a quality score from 0 to 100, and tells the user which joint and which phase of the movement caused a mistake. A dashboard shows progress over time.

### 1.2 Architecture in one paragraph

The **browser** captures the webcam and runs MediaPipe BlazePose locally. It sends only the 33 landmark coordinates per frame to this backend over a WebSocket. Raw video never leaves the browser. The **backend** (this project) authenticates users, runs an analyzer on each frame, returns live feedback, stores every completed repetition and its feedback in PostgreSQL, and serves the dashboard, goals, plans, chatbot and admin features. The analyzer is swappable: a `DummyAnalyzer` (fake but realistic output) is built first so the whole system works end to end; a `RealAnalyzer` wrapping the trained CNN-LSTM models replaces it later.

### 1.3 User roles

| Role | Description |
|---|---|
| Exerciser (default) | Exercises at home. Uses the live workout, history, dashboard, goals, plans, chatbot. |
| Admin | Manages users, exercises, cues, datasets, model versions, audit logs. |

(A Trainer role is P2 and must not be built.)

### 1.4 Core product requirements (from the approved SRS)

| ID | Requirement |
|---|---|
| FR-1 | Receive per-frame body landmarks in real time and derive joint angles (done inside the analyzer). |
| FR-2 | Recognize the exercise from a window of frames (at least 10 exercises supported by the registry). |
| FR-3 | Count repetitions automatically and give each repetition a continuous 0 to 100 quality score. |
| FR-4 | For a flawed repetition, report the joint and movement phase responsible, and send a corrective message in real time. |
| FR-5 | Store sessions and show a progress dashboard with trends. |

Non-functional targets the backend must support and be able to demonstrate: per-frame server processing under 100 ms on a CPU-only machine; at least 15 frames per second accepted per connection; at least 10 simultaneous workout sessions; no raw video stored; passwords hashed; TLS in production; data-access audit log.

### 1.5 Out of scope

Native mobile apps, group workouts, medical or clinical use, payment, video storage, any P2 item.

---

## 2. Technology stack (fixed)

| Concern | Choice |
|---|---|
| Language | Python 3.11 |
| Web framework | FastAPI + Uvicorn (ASGI) |
| Validation / settings | Pydantic v2, pydantic-settings |
| Database | PostgreSQL 16 |
| ORM and migrations | SQLAlchemy 2.0 (async, `asyncpg` driver) + Alembic |
| Auth | JWT via `PyJWT`; password hashing with `bcrypt` directly (do not use passlib) |
| Rate limiting | `slowapi` (in-memory store; Redis is P2) |
| Background work | FastAPI `BackgroundTasks` and `APScheduler` (in-process); no Celery |
| Email | `EmailSender` abstraction: `ConsoleEmailSender` (default, prints to log) and `SmtpEmailSender` |
| Tests | `pytest`, `pytest-asyncio`, `httpx`, Starlette `TestClient` for WebSocket |
| Lint / format | `ruff` (lint + format) |
| Packaging | `pyproject.toml` with pinned dependency versions |
| Containers | Docker + `docker-compose.yml` (services: `api`, `db`) |
| CI | GitHub Actions: lint + tests on every push |

---

## 3. Repository layout

```
fitcoach-backend/
├── CLAUDE.md                     # short agent instructions, points to this file
├── FITCOACH_BACKEND_SPEC.md      # this document
├── pyproject.toml
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── alembic.ini
├── alembic/                      # migrations
├── docs/DECISIONS.md             # one line per decision you made
├── docs/PROGRESS.md              # one entry per finished phase (memory across sessions)
├── docs/BLOCKERS.md              # anything that could not be solved
├── docs/FINAL_REPORT.md          # written at the very end
├── app/
│   ├── main.py                   # app factory, routers, middleware, lifespan
│   ├── core/                     # config.py, security.py, logging.py, errors.py, ratelimit.py
│   ├── db/                       # base.py, session.py, models/ (one file per area)
│   ├── schemas/                  # Pydantic models per area
│   ├── repositories/             # DB queries only, no business rules
│   ├── services/                 # business rules, orchestration (auth, sessions, dashboard, goals, ...)
│   ├── api/v1/                   # routers: auth, users, exercises, sessions, dashboard, goals,
│   │                             #   achievements, plans, chat, notifications, admin, system
│   ├── ws/                       # workout websocket handler + connection manager
│   ├── analyzers/                # schemas.py, base.py, dummy.py, factory.py, real/ (phase 10, section 17)
│   ├── integrations/             # email.py, chat_provider.py
│   └── jobs/                     # scheduler.py, reminders.py, retention.py
├── scripts/
│   ├── seed_exercises.py         # exercises, cues, achievements (idempotent)
│   ├── seed_demo.py              # demo users + realistic sessions
│   └── demo_client.py            # end-to-end WebSocket demo client
├── models_store/                 # supplied trained .h5 files (small, commit them)
├── ml_assets/                    # supplied notebooks, label logs, sample CSVs (section 17.1)
└── tests/                        # mirrors app/ structure
```

Dependency direction is strictly: `api / ws` -> `services` -> `repositories` -> `db`. Routers contain no business logic. Services never import FastAPI. Repositories never contain business rules.

---

## 4. Configuration (environment variables)

All read through one `Settings` class in `app/core/config.py`. Every variable has a safe development default except secrets.

| Variable | Default | Meaning |
|---|---|---|
| `ENV` | `dev` | `dev`, `test` or `prod` |
| `DATABASE_URL` | none (required) | `postgresql+asyncpg://...` |
| `JWT_SECRET` | none (required) | at least 32 chars; app refuses to start in prod if weak |
| `ACCESS_TOKEN_MINUTES` | `15` | access token lifetime |
| `REFRESH_TOKEN_DAYS` | `14` | refresh token lifetime |
| `CORS_ORIGINS` | `http://localhost:3000` | comma-separated |
| `ANALYZER` | `dummy` | `dummy` or `real` |
| `MODELS_DIR` | `./models_store` | used only by the real analyzer |
| `CORRECT_SCORE_THRESHOLD` | `70` | rep is correct when score is at or above this (dummy and fallback) |
| `RESUME_WINDOW_MINUTES` | `10` | how long a dropped session can be resumed |
| `WS_MAX_FPS` | `30` | frames per second accepted per connection |
| `WS_IDLE_TIMEOUT_S` | `30` | close connection after this silence |
| `REP_DETAIL_RETENTION_DAYS` | `90` | angle trajectories and attention arrays are nulled after this |
| `LLM_PROVIDER` | `mock` | `mock` or `http` |
| `LLM_API_KEY`, `LLM_BASE_URL`, `LLM_MODEL` | empty | used when provider is `http` |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `EMAIL_FROM` | empty | empty host means console email |
| `FRONTEND_URL` | `http://localhost:3000` | used to build email links |
| `LOG_LEVEL` | `INFO` | |

---

## 5. Architecture conventions

- **Versioning:** all REST routes are under `/api/v1`. The WebSocket is `/ws/workout`. Health routes are unversioned.
- **IDs and time:** integer primary keys. All timestamps are timezone-aware UTC (`timestamptz`). Every table has `created_at`; mutable tables also have `updated_at`.
- **Soft delete:** `users` use `deleted_at`. Everything else is hard-deleted with cascades as specified.
- **Error format** (every error, including validation and auth errors):
  `{ "error": { "code": "string_snake_case", "message": "human readable", "details": optional } }`
  Use these status codes: 400 bad input, 401 unauthenticated, 403 forbidden, 404 not found, 409 conflict, 422 validation, 429 rate limited, 500 unexpected. Never leak stack traces or SQL.
- **Pagination:** query params `page` (default 1) and `page_size` (default 20, max 100). Response: `{ "items": [...], "page": n, "page_size": n, "total": n }`.
- **Request tracing:** middleware sets an `X-Request-ID` (accept incoming, else generate), includes it in every log line and in the response header.
- **Logging:** structured JSON logs in `prod`, readable logs in `dev`. Never log passwords, tokens, landmark arrays or chat contents.
- **Transactions:** one transaction per service operation. A repetition and its feedback events are always saved in one transaction.
- **CORS:** allow only `CORS_ORIGINS`. Security headers middleware: `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`.
- **CPU-bound work** (analyzer calls) runs in a worker thread (`anyio.to_thread.run_sync`) so the event loop is never blocked.

---

## 6. The Analyzer contract (most important section)

All machine learning is hidden behind one interface. The rest of the backend (WebSocket, database, dashboard) only ever sees these types. File: `app/analyzers/schemas.py`.

```python
from typing import Literal, Optional
from pydantic import BaseModel, Field

Severity = Literal["info", "warning", "error"]
Phase = Literal["up", "down", "transition", "unknown"]


class Landmark(BaseModel):
    x: float  # normalized 0..1 by frame width
    y: float  # normalized 0..1 by frame height
    z: float  # MediaPipe relative depth
    visibility: float = Field(ge=0, le=1)


class FrameIn(BaseModel):
    frame_index: int = Field(ge=0)
    timestamp_ms: int = Field(ge=0)
    frame_width: int = Field(gt=0)  # needed to correct angles for aspect ratio
    frame_height: int = Field(gt=0)
    landmarks: list[Landmark] = Field(min_length=33, max_length=33)


class Cue(BaseModel):
    joint: str  # e.g. 'right_knee'
    phase: str  # e.g. 'descent'
    message: str  # e.g. 'Right knee bends inward'
    severity: Severity
    attention_weight: Optional[float] = Field(default=None, ge=0, le=1)


class RepEvent(BaseModel):
    rep_number: int = Field(ge=1)
    quality_score: float = Field(ge=0, le=100)
    is_correct: bool
    duration_ms: int
    eccentric_ms: Optional[int] = None
    concentric_ms: Optional[int] = None
    range_of_motion_deg: Optional[float] = None
    left_right_asymmetry_deg: Optional[float] = None
    # joint name -> angles over the rep, downsampled to at most 120 samples per joint
    angle_trajectory: dict[str, list[float]] = {}
    attention_weights: list[float] = []  # temporal attention over the rep, may be empty
    cues: list[Cue] = []


class FrameResult(BaseModel):
    frame_index: int
    person_detected: bool
    exercise: Optional[str] = None  # detected exercise slug
    exercise_confidence: Optional[float] = None
    exercise_matches_selection: Optional[bool] = None
    phase: Phase = "unknown"
    rep_count: int = 0
    live_cue: Optional[Cue] = None  # shown immediately on screen
    rep_event: Optional[RepEvent] = None  # present only on the frame a rep completes
    processing_ms: float = 0.0
```

```python
# app/analyzers/base.py
from typing import Protocol
from pydantic import BaseModel


class ExerciseConfig(BaseModel):
    slug: str
    name: str
    joints: list[str]  # trackable joints for this exercise
    reference_angles: dict  # from exercise_types.reference_angles
    rep_config: dict  # from exercise_types.rep_config
    ml_config: dict  # from exercise_types.ml_config
    cues: list[Cue]  # the cue library for this exercise


class WorkoutAnalyzer(Protocol):
    name: str  # 'dummy' or 'real'

    def start(self, config: ExerciseConfig, starting_rep_count: int = 0) -> None:
        """Begin a set. starting_rep_count lets numbering continue after a reconnect."""

    def process_frame(self, frame: FrameIn) -> FrameResult:
        """Synchronous and CPU-bound. Called from a worker thread. One analyzer per connection."""

    def reset(self) -> None:
        """Clear all internal state (buffers, phase, counters)."""
```

`app/analyzers/factory.py` exposes `get_analyzer() -> WorkoutAnalyzer` which reads `settings.ANALYZER`. One analyzer **instance** is created per WebSocket connection because analyzers are stateful. In phases 0 to 9 the factory raises a clear error if `ANALYZER=real`; phase 10 adds the `app/analyzers/real/` package described in section 17.

### 6.1 DummyAnalyzer behavior (build exactly this)

The dummy must be good enough that the frontend developers can build the entire UI against it, and that the backend can be tested end to end without any ML.

1. **Deterministic:** accept an optional `seed` (default: derived from the session id) so tests are repeatable.
2. **Person detection:** if the mean `visibility` of the 33 landmarks is below 0.5, return `person_detected=False`, `phase='unknown'`, and do not advance any state. Otherwise `person_detected=True`. This lets tests simulate a user stepping out of frame.
3. **Rep simulation:** a repetition takes `REP_PERIOD_FRAMES = 45` processed frames (about 3 seconds at 15 FPS). The phase goes `up` -> `down` -> `up` along a smooth cycle: first 40% of frames `down`, next 10% `transition`, last 50% `up`. When the cycle completes, increment `rep_count` and emit a `RepEvent`.
4. **Scores:** each rep gets `quality_score` drawn from a seeded distribution between 55 and 98. About 30% of reps are flawed: score below `CORRECT_SCORE_THRESHOLD`, `is_correct=False`, with 1 or 2 `Cue` entries chosen at random from the exercise cue library (so messages are the real ones). Correct reps carry no cues.
5. **Live cue:** on flawed reps, also set `live_cue` on the frame at the middle of the `down` phase, so the UI can show it during the movement.
6. **Exercise recognition:** return the selected exercise slug with `exercise_confidence` between 0.85 and 0.98, `exercise_matches_selection=True`. Provide a test hook (`force_mismatch=True`) that returns a different slug with `exercise_matches_selection=False`.
7. **Detail data:** for each rep produce a synthetic `angle_trajectory` (a smooth curve of 30 to 60 samples per joint in `config.joints`, plausible degrees), `range_of_motion_deg`, `eccentric_ms`, `concentric_ms` that sum to `duration_ms`, and `left_right_asymmetry_deg` between 0 and 15. Produce `attention_weights` as 7 non-negative numbers summing to 1.
8. **Timing:** `processing_ms` is the measured time of the call (it will be tiny). The dummy must never sleep.
9. **Ignored inputs:** the dummy validates the landmark count but otherwise ignores coordinates and ignores `rep_config`.

---

## 7. Data model (PostgreSQL)

Create with SQLAlchemy 2.0 models and Alembic migrations (one initial migration per phase that adds tables is acceptable). Use `CHECK` constraints, `UNIQUE` constraints and foreign keys exactly as listed. `FK -> X (CASCADE)` means `ON DELETE CASCADE`.

### 7.1 Identity

- **users**: `id`, `email` (unique, stored lowercase), `password_hash`, `name`, `role` (`exerciser` | `admin`, check), `is_active` (default true), `email_verified_at` (nullable), `created_at`, `updated_at`, `deleted_at` (nullable).
- **user_profiles** (one to one with users, PK = `user_id`, FK -> users CASCADE): `date_of_birth` (nullable), `sex` (nullable), `height_cm`, `weight_kg` (nullable), `fitness_level` (`beginner` | `intermediate` | `advanced`), `timezone` (default `Asia/Karachi`), `reminder_enabled` (default false), `reminder_time` (nullable time), `units` (`metric` | `imperial`, default `metric`).
- **refresh_tokens**: `id`, `user_id` (FK CASCADE), `token_hash` (unique), `expires_at`, `revoked_at` (nullable), `user_agent`, `created_at`.
- **password_reset_tokens** and **email_verification_tokens**: `id`, `user_id` (FK CASCADE), `token_hash` (unique), `expires_at`, `used_at` (nullable), `created_at`.

### 7.2 Exercise knowledge base

- **exercise_types**: `id`, `slug` (unique), `name`, `description`, `target_muscles` (JSONB list), `difficulty` (`beginner` | `intermediate` | `advanced`), `met_value` (numeric), `is_active`, `joints` (JSONB list of trackable joint names), `reference_angles` (JSONB), `phase_thresholds` (JSONB), `rep_config` (JSONB, see 15), `ml_config` (JSONB, see 15), `created_at`, `updated_at`.
- **cues** (the cue library): `id`, `exercise_id` (FK CASCADE), `code`, `joint`, `phase`, `message`, `severity` (`info` | `warning` | `error`), `measurable` (bool: true if the real analyzer can actually detect this problem from joint angles; the dummy uses all cues, the real analyzer only measurable ones), `is_active`. Unique on (`exercise_id`, `joint`, `phase`, `code`). Messages may contain the placeholder `{side}` (replaced by `left` or `right`).

### 7.3 Workouts

- **workout_plans** (P1): `id`, `user_id` (FK CASCADE), `name`, `notes`, `created_at`, `updated_at`.
- **workout_plan_items** (P1): `id`, `plan_id` (FK CASCADE), `exercise_id`, `position`, `target_sets`, `target_reps`, `rest_seconds`. Unique on (`plan_id`, `position`).
- **workout_sessions**: `id`, `user_id` (FK CASCADE), `plan_id` (nullable, FK SET NULL), `status` (`active` | `paused` | `completed` | `interrupted`, check), `started_at`, `ended_at` (nullable), `last_heartbeat_at`, `total_reps` (default 0), `avg_quality_score` (nullable), `duration_s` (nullable), `calories_est` (nullable), `notes` (nullable), `analyzer_name`, `model_version_id` (nullable, FK SET NULL), `created_at`.
- **exercise_sets**: `id`, `session_id` (FK CASCADE), `exercise_id` (FK), `set_number`, `target_reps`, `reps_done` (default 0), `avg_score` (nullable), `fatigue_index` (nullable), `started_at`, `ended_at` (nullable). Unique on (`session_id`, `set_number`).
- **rep_records**: `id`, `set_id` (FK CASCADE), `rep_number`, `quality_score` (check 0 to 100), `is_correct`, `duration_ms`, `eccentric_ms`, `concentric_ms`, `range_of_motion_deg`, `left_right_asymmetry_deg`, `angle_trajectory` (JSONB nullable), `attention_weights` (JSONB nullable), `recorded_at`. **Unique on (`set_id`, `rep_number`)** (this makes reconnects idempotent).
- **feedback_events**: `id`, `rep_id` (FK CASCADE), `cue_id` (nullable FK SET NULL), `joint`, `phase`, `frame_index` (nullable), `attention_weight` (nullable, check 0 to 1), `message`, `severity`, `created_at`.
- **feedback_ratings** (P1): `id`, `feedback_id` (FK CASCADE), `user_id` (FK CASCADE), `helpful` (bool), `created_at`. Unique on (`feedback_id`, `user_id`).

### 7.4 Engagement

- **goals** (P1): `id`, `user_id` (FK CASCADE), `type` (`sessions_per_period` | `avg_score` | `total_reps` | `streak_days`), `target_value`, `period` (`week` | `month` | `none`), `exercise_id` (nullable), `start_date`, `end_date` (nullable), `status` (`active` | `achieved` | `expired` | `cancelled`), `achieved_at`, `created_at`. Current progress is computed on read, never stored.
- **achievements** (P1): `id`, `code` (unique), `name`, `description`, `icon`. **user_achievements**: `id`, `user_id` (FK CASCADE), `achievement_id`, `session_id` (nullable), `earned_at`. Unique on (`user_id`, `achievement_id`).
- **notifications** (P1): `id`, `user_id` (FK CASCADE), `type`, `title`, `body`, `is_read` (default false), `created_at`.
- **chat_messages**: `id`, `user_id` (FK CASCADE), `session_id` (nullable FK SET NULL), `role` (`user` | `assistant`), `content`, `created_at`.

### 7.5 Operations

- **audit_logs**: `id`, `user_id` (nullable), `action`, `target_table`, `target_id` (nullable), `ip`, `metadata` (JSONB), `created_at`.
- **model_versions** (P1): `id`, `kind` (`classifier` | `form`), `exercise_id` (nullable, null for classifier), `version`, `file_path`, `sha256`, `metrics` (JSONB), `is_active`, `uploaded_by`, `created_at`. Partial unique index: only one active row per (`kind`, `exercise_id`).
- **dataset_uploads** and **retrain_jobs** (P1, stubs): `dataset_uploads(id, filename, path, size_bytes, uploaded_by, created_at)`; `retrain_jobs(id, status [queued|running|done|failed], params JSONB, log TEXT, requested_by, started_at, finished_at, created_at)`.

### 7.6 Indexes

At minimum: `workout_sessions(user_id, started_at DESC)`, `exercise_sets(session_id)`, `rep_records(set_id)`, `feedback_events(rep_id)`, `feedback_events(joint)`, `goals(user_id, status)`, `notifications(user_id, is_read)`, `audit_logs(created_at)`.

---

## 8. REST API (all under `/api/v1`)

Auth column: **Public**, **User** (valid access token), **Admin**. Unless stated, list endpoints are paginated (section 5). Priority is P0 unless marked P1.

### 8.1 Auth

| Method | Path | Auth | Behavior |
|---|---|---|---|
| POST | `/auth/register` | Public | name, email, password (min 8 chars, at least one letter and one digit). 201 with user. 409 `email_exists`. Sends verification email (P1). |
| POST | `/auth/login` | Public | email + password. Returns `access_token`, `refresh_token`, `token_type`, user. 401 `invalid_credentials` (same message for unknown email and wrong password). Rate limit 5 per minute per IP. |
| POST | `/auth/refresh` | Public | Exchange refresh token for a new pair. **Rotate**: the old refresh token is revoked. Reuse of a revoked token revokes all of that user’s refresh tokens. |
| POST | `/auth/logout` | User | Revoke the given refresh token. |
| POST | `/auth/forgot-password` | Public | Always returns 200 (never reveal whether the email exists). Creates a one-hour token and sends an email with `FRONTEND_URL/reset-password?token=...`. Rate limit 3 per hour per IP. |
| POST | `/auth/reset-password` | Public | token + new password. 400 `invalid_token` for unknown, expired or used tokens. Revokes all refresh tokens. |
| POST | `/auth/verify-email` | Public | (P1) token. Sets `email_verified_at`. |
| POST | `/auth/resend-verification` | User | (P1) |
| POST | `/auth/change-password` | User | current + new password. Revokes other refresh tokens. |

Access tokens carry `sub` (user id), `role`, `exp`, `iat`, `type=access`. Tokens are stored hashed (SHA-256) in the database; the raw refresh token is returned once.

### 8.2 Users

| Method | Path | Auth | Behavior |
|---|---|---|---|
| GET | `/users/me` | User | user plus profile |
| PATCH | `/users/me` | User | update name and profile fields; validate ranges (height 100 to 250 cm, weight 25 to 300 kg) |
| DELETE | `/users/me` | User | requires password in body; soft-deletes user, revokes tokens, schedules hard delete of their data after 30 days (P1: implement the job; P0: soft delete only) |
| GET | `/users/me/export` | User | (P1) JSON with profile, sessions, sets, reps, feedback, goals, chat. Contains no tokens. |

### 8.3 Exercises

| Method | Path | Auth | Behavior |
|---|---|---|---|
| GET | `/exercises` | User | active exercises (id, slug, name, difficulty, target muscles, `supports_recognition` flag, `experimental` flag from `ml_config`) |
| GET | `/exercises/{slug}` | User | detail including cue library and common mistakes |

### 8.4 Workout sessions

| Method | Path | Auth | Behavior |
|---|---|---|---|
| POST | `/sessions/start` | User | body: `exercise_slug`, `target_reps` (1 to 100), optional `plan_id`. Creates session (`active`) and set 1. Returns session, set and the WebSocket URL. 409 `session_already_active` if the user already has an active or paused session younger than the resume window (return its id so the client can resume). |
| POST | `/sessions/{id}/sets` | User | start the next set (optionally a different exercise). Only on active or paused sessions. |
| POST | `/sessions/{id}/pause` | User | status `paused` |
| POST | `/sessions/{id}/resume` | User | status `active` |
| POST | `/sessions/{id}/stop` | User | finalize (section 10.1). Idempotent: stopping a completed session returns the same summary. |
| GET | `/sessions` | User | filters: `date_from`, `date_to`, `exercise_slug`, `status`; sorted newest first |
| GET | `/sessions/{id}` | User | session with sets, reps (without trajectories) and feedback |
| GET | `/sessions/{id}/summary` | User | computed summary (10.1) |
| PATCH | `/sessions/{id}` | User | edit `notes` only |
| DELETE | `/sessions/{id}` | User | hard delete with cascade |
| GET | `/reps/{id}/replay` | User | (P1) trajectories and attention weights of one rep so the frontend can animate it |
| GET | `/sessions/export.csv` | User | (P1) one row per rep for a date range |

A user can only ever access their own sessions; another user’s id returns **404**, not 403 (do not reveal existence). Admins can read any session through admin routes only.

### 8.5 Feedback ratings (P1)

| Method | Path | Auth | Behavior |
|---|---|---|---|
| PUT | `/feedback/{feedback_id}/rating` | User | `helpful: bool`; upsert. Only for feedback in the user’s own sessions. |

### 8.6 Dashboard (definitions in section 10)

All accept optional `date_from`, `date_to`, `exercise_slug` and operate on the current user’s completed sessions only.

| Method | Path | Returns |
|---|---|---|
| GET | `/dashboard/summary` | total sessions, total reps, average score, total active minutes, estimated calories |
| GET | `/dashboard/trend` | average score per day (or per week when range over 60 days) |
| GET | `/dashboard/errors` | most common errors grouped by exercise, joint, phase with counts and percent |
| GET | `/dashboard/personal-bests` | (P1) |
| GET | `/dashboard/streak` | (P1) current and longest streak |
| GET | `/dashboard/insights` | (P1) fatigue, asymmetry and tempo insights per exercise |
| GET | `/dashboard/weekly-report` | (P1) last 7 days versus the 7 before |

### 8.7 Goals, achievements, notifications (P1)

| Method | Path | Behavior |
|---|---|---|
| POST, GET | `/goals` | create; list with live progress and percent |
| PATCH, DELETE | `/goals/{id}` | change target or cancel; delete |
| GET | `/achievements` | all achievements with earned flag and date |
| GET | `/notifications` | list; filter `unread_only` |
| PATCH | `/notifications/{id}/read` and `/notifications/read-all` | mark read |

### 8.8 Plans (P1)

| Method | Path | Behavior |
|---|---|---|
| POST, GET | `/plans` | create plan with items; list own |
| GET, PUT, DELETE | `/plans/{id}` | read, replace items, delete |
| POST | `/plans/{id}/start` | creates a session from the plan, with the first item as set 1 |

### 8.9 Chatbot

| Method | Path | Behavior |
|---|---|---|
| POST | `/chat` | body: `message` (1 to 500 chars), optional `session_id`. Rate limit 20 per hour per user. Behavior in 10.6. |
| GET | `/chat/history` | paginated |
| DELETE | `/chat/history` | delete own chat messages |

### 8.10 Admin

| Method | Path | Behavior |
|---|---|---|
| GET | `/admin/users` | search by email or name; filters role and active |
| PATCH | `/admin/users/{id}` | change role, activate or deactivate |
| POST, PATCH, DELETE | `/admin/exercises`, `/admin/exercises/{id}` | manage exercises (DELETE sets `is_active=false`) |
| POST, PATCH, DELETE | `/admin/exercises/{id}/cues`, `/admin/cues/{id}` | manage cue library |
| GET | `/admin/audit-logs` | filters user, action, date |
| GET | `/admin/stats` | users, sessions per day, reps, average score, average latency, thumbs up rate |
| GET | `/admin/models` and POST `/admin/models` | (P1) list and register model versions (stores metadata and file path; file upload is a multipart endpoint that saves to `MODELS_DIR` and records `sha256`) |
| POST | `/admin/models/{id}/activate` | (P1) makes this version the active one for its kind and exercise |
| POST | `/admin/datasets` | (P1) upload a dataset file, record it |
| POST | `/admin/retrain` | (P1) creates a `retrain_jobs` row with status `queued`; actual training is not implemented in the backend (return 202) |

Every admin action writes an `audit_logs` row.

### 8.11 System (unversioned)

`GET /health` (always 200, no DB), `GET /ready` (200 only if the database answers `SELECT 1`), `GET /version` (app version, analyzer name).

---

## 9. WebSocket protocol: `/ws/workout`

### 9.1 Connection flow

1. The client creates a session through `POST /api/v1/sessions/start`, then opens `ws://host/ws/workout?session_id=<id>`.
2. The **first** message must be `auth` within 5 seconds. The token is never put in the URL. If it is late, missing or invalid, close with code 4401 or 4408.
3. The server verifies that the session belongs to the user (else 4404) and is resumable (else 4409), builds the analyzer through `get_analyzer()`, calls `analyzer.start(config, starting_rep_count=<reps already saved in the current set>)`, and sends `ready`.
4. The client then streams `frame` messages. The server answers each processed frame with a `result`.

### 9.2 Messages (Pydantic, discriminated by `type`)

Client to server:

```python
class AuthMsg(BaseModel):
    type: Literal["auth"]
    token: str


class FrameMsg(BaseModel):
    type: Literal["frame"]
    data: FrameIn


class ControlMsg(BaseModel):
    type: Literal["pause", "resume", "stop", "next_set", "ping"]
    exercise_slug: Optional[str] = None  # only for next_set
    target_reps: Optional[int] = None  # only for next_set
```

Server to client:

```python
class ReadyMsg(BaseModel):
    type: Literal["ready"]
    session_id: int
    set_id: int
    set_number: int
    exercise: str
    resumed: bool
    last_rep_number: int


class ResultMsg(BaseModel):
    type: Literal["result"]
    data: FrameResult


class WarningMsg(BaseModel):
    type: Literal["warning"]
    code: Literal["no_person", "low_visibility", "server_busy", "exercise_mismatch"]
    message: str


class StateMsg(BaseModel):
    type: Literal["state"]
    status: Literal["active", "paused", "completed"]


class SummaryMsg(BaseModel):
    type: Literal["summary"]
    data: dict  # same content as GET /sessions/{id}/summary


class ErrorMsg(BaseModel):
    type: Literal["error"]
    code: str
    message: str


class PongMsg(BaseModel):
    type: Literal["pong"]
```

Close codes: 4401 unauthorized, 4403 forbidden, 4404 session not found, 4408 auth timeout, 4409 session finished or connection replaced, 1011 internal error.

### 9.3 Rules

- **Pause:** while paused, frames are ignored (no analysis, no saving) and the server replies only to `ping` and `resume`.
- **Back-pressure:** keep a queue of at most 2 unprocessed frames per connection. If it is full, drop the oldest frame and send `server_busy` at most once every 5 seconds. Latency must never accumulate.
- **Frame rate cap:** frames arriving faster than `WS_MAX_FPS` are dropped silently.
- **Bad frames:** an invalid frame is counted and skipped with an `error` message. After 20 consecutive invalid frames, close with 1011.
- **Single connection per session:** a new connection for the same session replaces the old one, which is closed with 4409.
- **Heartbeat:** the client sends `ping` every 10 seconds. Every message updates `last_heartbeat_at` (throttle the database write to once every 5 seconds). If nothing arrives for `WS_IDLE_TIMEOUT_S` and the session is not paused, close the socket and set the session to `interrupted`.
- **Resume:** a session in `active`, `paused` or `interrupted` status whose `last_heartbeat_at` is within `RESUME_WINDOW_MINUTES` can be reconnected. Reps already saved are kept; the analyzer starts with `starting_rep_count`; the response `ready.resumed` is true.
- **Persistence:** when a result contains `rep_event`, enqueue a save on a per-connection ordered writer task (the frame loop must not wait for the database). The save inserts the `rep_records` row (with `ON CONFLICT (set_id, rep_number) DO NOTHING`), its `feedback_events`, and updates `exercise_sets.reps_done`, `exercise_sets.avg_score` and `workout_sessions.total_reps`, all in one transaction. Trajectories and attention weights are stored in the JSONB columns.
- **Exercise mismatch:** when the analyzer reports `exercise_matches_selection=False` for 30 consecutive recognized frames, send `exercise_mismatch` once and keep running with the user’s selected exercise.
- **Stop:** on `stop`, drain the writer queue, run finalization (10.1), send `summary` then `state(completed)`, close normally.
- **Latency log:** record `processing_ms` of every frame in memory and write the p50 and p95 to the log when the connection closes (needed to prove the 100 ms target).

---

## 10. Business rules and metric definitions

### 10.1 Session finalization (called by `/stop` and by the WebSocket `stop`)

In one transaction:

1. Close open sets (`ended_at`), set session `ended_at`, status `completed`, `duration_s`.
2. For each set: `reps_done`, `avg_score` (mean of rep scores), `fatigue_index` (10.2).
3. Session: `total_reps`, `avg_quality_score` = mean of **all rep scores** (rep-weighted, not the mean of set means). If there are zero reps, store null and status `completed` anyway.
4. `calories_est` (10.2).
5. After commit: evaluate goals, award achievements, create notifications (10.3, 10.4). Failures here must be logged and must not fail the stop request.

Summary payload: session fields, per set (exercise, reps, avg score, fatigue index), score per rep (for a chart), top 3 errors (joint, phase, count), best and worst rep, average tempo, average asymmetry, calories, newly earned achievements, goals that reached 100%.

A session that stays `interrupted` beyond the resume window is finalized by a scheduled job (every 5 minutes) using the same routine, keeping its saved reps.

### 10.2 Metric definitions (implement exactly)

- **Correct rep:** `is_correct` as provided by the analyzer. Fallback rule when the analyzer gives none: `quality_score >= CORRECT_SCORE_THRESHOLD`.
- **Average score:** arithmetic mean of `quality_score`.
- **Fatigue index (per set, only if the set has at least 6 reps):** split reps into first third and last third by rep number. `fatigue_index = (mean_last_third - mean_first_third) / mean_first_third * 100`. A value at or below -15 is reported as `fatigued`. Otherwise null.
- **Asymmetry:** per rep, `left_right_asymmetry_deg` is supplied by the analyzer. Session asymmetry is the mean over reps that have a value. Above 10 degrees is reported as `asymmetric`.
- **Tempo:** average `eccentric_ms`, `concentric_ms` and `duration_ms` per exercise.
- **Range of motion:** average `range_of_motion_deg` per exercise, plus the trend over sessions.
- **Calories (estimate only, label it as an estimate everywhere):** `MET * weight_kg * active_hours`, where `active_hours` = sum of set durations (not including pauses or rest). Use weight 70 kg when the profile has none. MET comes from `exercise_types.met_value`.
- **Streak:** consecutive calendar days, in the user’s profile timezone, each with at least one completed session that has at least one rep. The current streak is still alive if the last active day is today or yesterday.
- **Personal bests:** per exercise: best set average score (sets of at least 5 reps), most reps in a single set, best single rep score; global: longest streak.
- **Trend:** one point per day of the mean rep score for that day; weekly buckets when the range is longer than 60 days.
- **Most common errors:** group `feedback_events` by exercise, joint, phase; count; percent of all feedback events in the range.
- **Weekly report:** last 7 days versus the previous 7 days for sessions, reps, average score, active minutes, with the change, the most common error, and the best day.

### 10.3 Goals (P1)

| Type | Progress is |
|---|---|
| `sessions_per_period` | completed sessions in the current week or month, versus `target_value` |
| `avg_score` | average rep score in the period (optionally for one exercise), versus target |
| `total_reps` | total reps in the period, versus target |
| `streak_days` | current streak, versus target |

Progress percent is capped at 100. When it first reaches 100 during finalization, set `status=achieved`, `achieved_at`, and create a notification. Goals with a passed `end_date` and not achieved become `expired` (checked on read and by the nightly job).

### 10.4 Achievements (P1, seeded, idempotent)

`first_session`, `ten_sessions`, `fifty_sessions`, `hundred_reps`, `thousand_reps`, `perfect_rep` (a rep with score at least 95), `streak_3`, `streak_7`, `consistent_week` (at least 3 sessions in 7 days with average score at least 85), `form_master` (a set of at least 10 reps where every rep is correct). Evaluate after every finalization; never award twice; create a notification on award.

### 10.5 Notifications and scheduled jobs (P1)

APScheduler started in the app lifespan (disabled when `ENV=test`):

- every 5 minutes: finalize stale interrupted sessions;
- every minute: send workout reminders to users whose `reminder_enabled` is true and `reminder_time` matches the current minute in their timezone (once per day per user); delivered as an in-app notification and an email;
- nightly: expire goals; null out `angle_trajectory` and `attention_weights` older than `REP_DETAIL_RETENTION_DAYS`; hard-delete users whose `deleted_at` is older than 30 days;
- weekly (Monday 08:00 per user timezone is acceptable to approximate with a single UTC time): create the weekly report notification.

### 10.6 Chatbot

- Provider abstraction `ChatProvider.reply(messages, context) -> str`. `mock` returns a short canned, exercise-aware answer so the feature works with no key. `http` calls a generic chat-completions-style HTTP API using `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`, with a 15-second timeout.
- **Sanitize before any external call:** remove emails, phone numbers, URLs and the user’s own name from the text; send no user id, no email; send only the sanitized message, the last 6 messages, and a context block of numbers from the latest session (exercise, reps, average score, top error). Never send trajectories or landmarks.
- System prompt: coaching on exercise technique only; no medical diagnosis; for pain or injury, advise seeing a professional; short answers.
- On provider failure or timeout return 503 `assistant_unavailable` with a friendly message; never raise a 500.
- Persist both the user message and the reply. Respect the 500 character limit and the 20 per hour rate limit.

---

## 11. Security requirements

- Passwords: bcrypt, cost 12, never logged; reject passwords shorter than 8 characters or in a small built-in list of common passwords.
- Tokens: JWT access (short), opaque random refresh tokens stored only as SHA-256 hashes, rotation with reuse detection (8.1).
- Authorization is checked in the service layer on every resource: ownership for user data, role for admin routes. Test it.
- Rate limits: login 5 per minute per IP, forgot-password 3 per hour per IP, chat 20 per hour per user, register 10 per hour per IP.
- Input: all bodies validated by Pydantic with explicit length limits. Parameterized queries only (SQLAlchemy). No raw SQL string concatenation.
- WebSocket: token in the first message (never in the URL), ownership check, frame size limit of 16 KB per message, max 1 connection per session.
- No raw frames: reject any WebSocket message larger than 16 KB and any message containing fields not in the schema (`extra='forbid'` on frame models).
- Audit log: write a row for login success and failure, password change and reset, account deletion, data export, every admin action, and every read of another user’s data by an admin.
- Production: refuse to start with the default or a short `JWT_SECRET`; `docs` and `openapi` routes may be disabled by a setting; HTTPS is terminated by the reverse proxy and the app trusts `X-Forwarded-*` only when configured.

---

## 12. Non-functional requirements

| Area | Requirement |
|---|---|
| Latency | Backend overhead per frame, excluding analyzer time, under 10 ms. Analyzer plus overhead under 100 ms on a 4 vCPU CPU-only machine. |
| Throughput | At least 10 simultaneous WebSocket sessions at 15 FPS each without exceeding the latency limit (prove with the load test in section 13). |
| Reliability | A dropped connection never loses a saved rep; a reconnect never duplicates a rep. |
| Observability | Request IDs, JSON logs in prod, `/ready` checks the database, per-connection latency p50 and p95 logged. |
| Portability | `docker compose up` starts the API and the database and applies migrations automatically. |
| Docs | OpenAPI (Swagger) complete with summaries and examples; a Postman collection exported to `docs/postman_collection.json` (P1). |

---

## 13. Testing requirements

- Test database: a separate PostgreSQL database (compose service or testcontainers); each test runs in a transaction that is rolled back, or the schema is recreated per session.
- **Unit tests:** security helpers, metric functions (10.2) with hand-computed expected values, goal evaluation, achievement rules, chat sanitizer, DummyAnalyzer determinism and the 45-frame rep cycle.
- **API tests:** every endpoint, success and failure, including authorization (user A cannot see user B’s session and gets 404), validation errors and the error format.
- **WebSocket tests:** auth timeout, wrong owner, normal workout of 5 reps persisted correctly, pause and resume, reconnect with resume (rep numbering continues, no duplicates), back-pressure drop, stop returns a summary.
- **Replay test:** feed a recorded list of synthetic landmark frames (fixture file) through the pipeline and assert the saved reps.
- **Load test:** `scripts/loadtest_locustfile.py` (Locust) or an asyncio script that runs 10 simulated clients at 15 FPS for 60 seconds and reports p50 and p95 per-frame round-trip time. Put the result in `docs/LOAD_TEST.md`.
- Coverage target: at least 80 percent for `services/` and `analyzers/`.
- CI must pass `ruff check`, `ruff format --check` and `pytest`.

---

## 14. Scripts

- `scripts/seed_exercises.py`: idempotent upsert of the exercises (section 15), their cues and the achievements. Runs automatically on container start in `dev`.
- `scripts/seed_demo.py`: creates an admin (`admin@fitcoach.test`) and 5 demo users with 20 to 40 completed sessions each across the last 90 days, with realistic score trends (improving over time), a few errors that repeat, some fatigue and asymmetry data, goals and earned achievements. Printed credentials are for development only.
- `scripts/demo_client.py`: registers or logs in a user, starts a session, opens the WebSocket, streams synthetic landmark frames at 15 FPS for 10 reps, prints live cues and the final summary. This is the proof that the system works end to end.

---

## 15. Exercise registry seed (source of truth for `scripts/seed_exercises.py`)

The classifier and the form models were trained in notebooks and use the names below. Store the values in the `ml_config` JSONB so the real analyzer can read them later. The dummy ignores them.

| slug | name | notebook name | classifier index | form model file | features | decisive joint / mode | 3D | MET (approx.) |
|---|---|---|---|---|---|---|---|---|
| `squat` | Bodyweight Squat | BodyWeightSquats | 0 | `BodyWeightSquats_form_model.h5` | 12 | knee / min | no | 5.0 |
| `jumping_jack` | Jumping Jack | JumpingJack | 1 | `JumpingJack_form_model.h5` | 13 | elbow / max | no | 8.0 |
| `lunge` | Lunge | Lunges | 2 | `Lunges_form_model.h5` | 12 | knee / min | no | 4.0 |
| `pushup` | Push-up | PushUps | 3 | `PushUps_form_model.h5` | 12 | elbow / min | no | 3.8 |
| `bench_press` | Bench Press | BenchPress | none | `BenchPress_form_model.h5` | 13 | elbow / min | yes | 3.5 |
| `pull_up` | Pull-up | PullUps | none | `PullUps_form_model.h5` | 13 | elbow / min | yes | 3.8 |
| `wall_pushup` | Wall Push-up | WallPushups | none | `WallPushups_form_model.h5` | 12 | elbow / min | no | 2.8 |
| `handstand_pushup` | Handstand Push-up | HandstandPushups | none | `HandstandPushups_form_model.h5` | 12 | elbow / min | no | 4.0 |
| `jump_rope` | Jump Rope | JumpRope | none | `JumpRope_form_model.h5` | 12 | knee / min | no | 11.0 |
| `clean_and_jerk` | Clean and Jerk | CleanAndJerk | none | `CleanAndJerk_form_model.h5` | 12 | elbow / min | no | 6.0 |

`ml_config` JSON shape: `{ "classifier_index": int|null, "form_model_file": str, "n_features": 12|13, "decisive_joint": "knee"|"elbow", "decisive_mode": "min"|"max", "uses_3d": bool, "model_test_accuracy": number, "model_weight": number, "reference": object|null, "experimental": bool }`.

`model_test_accuracy` (from the training notebook outputs) and the derived `model_weight` (used by the scorer in 17.5; rule: accuracy below 0.60 gives 0.2, 0.60 to 0.75 gives 0.5, above 0.75 gives 0.7):

| slug | test accuracy | model_weight |
|---|---|---|
| `squat` | 0.5217 | 0.2 |
| `jumping_jack` | 0.5556 | 0.2 |
| `lunge` | 0.7692 | 0.7 |
| `pushup` | 0.9500 | 0.7 |
| `bench_press` | 0.6154 | 0.5 |
| `pull_up` | 0.8000 | 0.7 |
| `wall_pushup` | 0.9231 | 0.7 |
| `handstand_pushup` | 0.8462 | 0.7 |
| `jump_rope` | 0.7200 | 0.5 |
| `clean_and_jerk` | 0.5909 | 0.2 |

`reference` is filled by `scripts/derive_reference_angles.py` (17.2): `{ "threshold": number, "direction": "correct_lower"|"correct_higher", "scale": number, "balanced_accuracy": number, "n_correct": int, "n_incorrect": int, "rule_reliable": bool }`. `experimental` is true when `model_test_accuracy < 0.65` and `rule_reliable` is false.

`rep_config` JSON shape: `{ "signal": "angle" | "wrist_above_shoulder" | "generic", "primary_joint": "knee"|"elbow"|null, "bottom_below": number|null, "top_above": number|null, "smoothing_window": int, "min_rep_ms": int, "calibrated": bool }`. Only the squat is calibrated: `{ "signal": "angle", "primary_joint": "knee", "bottom_below": 110, "top_above": 160, "smoothing_window": 5, "min_rep_ms": 800, "calibrated": true }`. Provisional (`"calibrated": false`): push-up and wall push-up `elbow` 100 and 150; lunge `knee` 110 and 160; bench press and handstand push-up `elbow` 90 and 150; jumping jack `signal: wrist_above_shoulder` (17.4). Pull-up, jump rope and clean and jerk use `signal: generic` (peak-valley detector, 17.4).

**Cue library.** Seed, for every exercise, these cues in plain English with sensible per-exercise wording (use `{side}`):

| code | joint | phase | measurable | meaning |
|---|---|---|---|---|
| `range_short` | decisive joint | `bottom` (or `top` for max-mode) | yes | the movement was not deep or high enough, for example "Go deeper: bend your {side} knee more" |
| `range_excess` | decisive joint | same | yes | the movement went too far, for example "Ease up, you are going too low on the {side} side" |
| `asymmetry` | decisive joint | same | yes | one side lags, for example "Your {side} side is lagging, match both sides" |
| `all_good` | none | none | yes | info cue "Good form" |

Also seed descriptive cues that the current features **cannot detect** (`measurable=false`), used only by the dummy and kept for future models: squat "Right knee is caving inward" and "Keep your chest up, back is rounding"; push-up "Elbows are flaring out" and "Hips are sagging, tighten your core"; lunge "Front knee goes past your toes"; pull-up "Avoid swinging, keep your body still". Write equivalents for the rest.

---

## 16. Phased build plan

Each phase ends with passing tests and lint, a git commit and an entry in `docs/PROGRESS.md`. Then the next phase starts automatically (section 0, rule 1).

| Phase | Build | Done when |
|---|---|---|
| 0 | Repo bootstrap: `pyproject.toml` (with optional group `[ml]`), ruff, pytest, Dockerfile, `docker-compose.yml` (api + db), `.env.example`, GitHub Actions, `/health`, `/ready`, `/version`. Verify that `ml_assets/` and `models_store/` exist and match the manifest (17.1); if anything is missing, list it and continue. | `docker compose up` serves `/docs`; CI is green |
| 1 | Core infrastructure: settings, logging with request ID, error handlers and error format, async DB session, Alembic initialized, base model mixins, pagination helper, rate limiter, security headers, CORS | a deliberately failing route returns the standard error format with a request ID |
| 2 | Auth and users (8.1, 8.2): register, login, refresh with rotation, logout, forgot and reset, change password, profile, console email, audit rows | auth test suite passes, including token reuse detection and the 404 ownership rule for later phases |
| 3 | Exercise catalog (7.2, 8.3, 15): models, seed script, list and detail endpoints, admin exercise and cue CRUD | `GET /exercises` returns 10 exercises with cues |
| 4 | Analyzer package (6): schemas, protocol, `DummyAnalyzer`, factory, `real.py` stub | unit tests prove determinism and the 45-frame cycle |
| 5 | Sessions REST and persistence service (7.3, 8.4): start, sets, pause, resume, stop, list, detail, finalization (10.1), notes, delete, summary | a session created by test code can be finalized and summarized |
| 6 | WebSocket (section 9) with the dummy analyzer, writer queue, resume, back-pressure, idle handling; `scripts/demo_client.py` | demo client completes 10 reps; reconnect test shows no duplicate reps |
| 7 (P0 part) | Dashboard summary, trend, errors (8.6) | numbers match hand-calculated test data |
| 7 (P1 part) | Personal bests, streak, insights (fatigue, asymmetry, tempo, range of motion), weekly report, goals, achievements, notifications, CSV export, rep replay endpoint | each metric has a unit test with expected values |
| 8 | Chatbot with mock provider and sanitizer, feedback ratings, plans (P1), data export and account deletion job | chat sanitizer tests pass; mock chat works without a key |
| 9 | Admin area, audit-log viewer, model registry and dataset/retrain stubs (P1), scheduled jobs (10.5), retention job, `seed_demo.py`, load test, Postman collection, README with setup and architecture diagram | `docs/LOAD_TEST.md` shows 10 sessions within the latency limit; README lets a new student run the project in 10 minutes |
| 10 | **RealAnalyzer** (section 17): geometry, resampler, model store, exercise recognition, rep counter, form scoring, cue generation, `scripts/derive_reference_angles.py`, `scripts/replay_landmarks.py`, `[ml]` dependencies, model registry rows | all parity and unit tests in 17.8 pass with `ANALYZER=real`; `demo_client.py` works unchanged with `ANALYZER=real` |
| 11 | Validation: per-frame latency benchmark with the real analyzer, 10-session load test with the real analyzer, optional `scripts/replay_video.py` (17.9), `docs/ML_INTEGRATION.md` listing known limits | `docs/LOAD_TEST.md` updated with real-analyzer numbers |

## 17. RealAnalyzer specification (phase 10)

Goal: implement `WorkoutAnalyzer` with the supplied trained models, selected by `ANALYZER=real`. Nothing outside `app/analyzers/` may change except registry rows and the `[ml]` dependency group. The design below is final; where the training notebooks do not give enough information it says so and defines the behavior.

### 17.1 Inputs supplied by the project owner

The repository must contain the following. Phase 0 checks for them and writes `ml_assets/MANIFEST.md` summarizing what is present.

```
models_store/
├── classifier/fitcoach_cnn_lstm_attention_model.h5
└── form/                       # 10 files, names exactly as in section 15
    ├── BodyWeightSquats_form_model.h5
    ├── JumpingJack_form_model.h5
    ├── Lunges_form_model.h5
    ├── PushUps_form_model.h5
    ├── BenchPress_form_model.h5
    ├── PullUps_form_model.h5
    ├── WallPushups_form_model.h5
    ├── HandstandPushups_form_model.h5
    ├── JumpRope_form_model.h5
    └── CleanAndJerk_form_model.h5
ml_assets/
├── notebooks/                  # model_training.ipynb, Individualmodeltraining.ipynb (read-only reference)
├── classification_logs/        # <Exercise>_classification_log.csv, one per exercise (columns include file, label, and one angle column)
├── samples/
│   ├── landmarks/              # 3 to 5 landmark CSVs (columns landmark_<i>_x|y|z|visibility, plus frame)
│   ├── angles/                 # the matching angle CSVs produced by the notebook
│   └── videos/                 # optional: 2 to 3 short exercise videos
└── MANIFEST.md                 # tensorflow and keras versions used in Colab, anything unusual
```

If a model file is missing, the registry marks that exercise `ml_available=false`; the real analyzer then runs it with the generic counter and rule-based scoring only (17.5), never crashes.

### 17.2 Package layout and startup

```
app/analyzers/real/
├── geometry.py      # landmarks -> 6 angles (2D, aspect-corrected) and 3D elbow/knee angle
├── resampler.py     # irregular client frames -> fixed 25 Hz feature stream
├── features.py      # window builders for the classifier and form models
├── attention_layer.py  # AttentionLayer copied from the notebook
├── model_store.py   # loads and caches all models once
├── recognizer.py    # exercise recognition
├── rep_counter.py   # phase detection and repetition counting
├── scorer.py        # quality score and cue generation
└── analyzer.py      # RealAnalyzer: wires everything, implements the protocol
scripts/derive_reference_angles.py
scripts/replay_landmarks.py
```

**ModelStore** is created once in the FastAPI lifespan when `ANALYZER=real`, is read-only and thread-safe, and is shared by all connections. Analyzer instances hold only per-connection state. On startup it loads all models, runs one warm-up prediction per model, registers each file in `model_versions` (sha256, active) if absent, and logs load time. Use `model(x, training=False)` for inference, not `model.predict`, because it is much faster for single samples.

**Loading:** the notebooks saved full models in legacy `.h5` with Keras 3. `AttentionLayer` must be defined in code exactly as in the notebook (trainable weights `attention_weight` of shape (features, 1) and `attention_bias` of shape (time_steps, 1); tanh score, softmax over time, returns `(context, alpha)`). Try in this order and record the winner in `docs/DECISIONS.md`: (1) rebuild the architecture in code using the notebook’s `build_model` function (Conv1D 64, pool 2, Conv1D 128, pool 2, LSTM 64 with sequences, attention, dropout 0.3, dense 32, dropout 0.2, softmax) and call `load_weights(path)`; this also yields the attention sub-model for free; (2) `load_model(path, custom_objects={'AttentionLayer': AttentionLayer}, compile=False)`; do **not** register the layer under a new name, because the file expects the class name `AttentionLayer`. For each model also build `attention_model = Model(inputs, attention_alpha_output)`.

### 17.3 Geometry, resampling and features

1. **Validity:** a frame is usable if all landmarks needed for the exercise’s joints have visibility at least 0.5. Otherwise return `person_detected=False` and do not feed the buffers.
2. **Angles (6, fixed order):** `right_knee, left_knee, right_hip, left_hip, right_elbow, left_elbow`, computed exactly as in Appendix A from 2D coordinates after `x_eq = x * frame_width / 320`, `y_eq = y * frame_height / 240` (constants `TRAIN_W=320`, `TRAIN_H=240` in config). Verify against `ml_assets/samples` that angles from a landmark CSV match the angle CSV within 0.01 degrees when the frame size is 320 by 240.
3. **3D angle** (only for `uses_3d` exercises): same formula on (x, y, z) from raw landmarks, using only joints with visibility at least 0.6, taking the more extreme of left and right.
4. **Resampler:** training clips are believed to be 25 frames per second (constant `TRAIN_FPS=25`, verify and record). Velocity features depend on the frame rate, so incoming frames (any rate from 10 to 30 FPS) are linearly interpolated on their `timestamp_ms` onto a fixed 40 ms grid. All downstream logic runs on this grid. If the measured client rate stays below 10 FPS for 3 seconds, emit warning `low_visibility`-style info through `live_cue` with code `low_fps` (an info cue, not stored).
5. **Classifier window:** the last 30 grid frames: 6 angles plus 6 velocities (frame difference, first row 0 inside the window) giving shape (30, 12), raw degrees, no scaling.
6. **Form window:** 30 grid frames centered on the decisive frame of the finished rep, clamped to the buffered range, 12 features as above; for 13-feature models append a constant column with the decisive value (2D maximum elbow angle for jumping jack; 3D minimum elbow angle for bench press and pull-up).

### 17.4 Exercise recognition and rep counting

**Recognition (`recognizer.py`):** every 10 grid frames, once the buffer holds 30 frames, run the classifier. Keep the last 3 predictions and take the majority; report `exercise` (slug from `classifier_index`), `exercise_confidence` (mean probability of the winning class). If the selected exercise has `classifier_index=null`, or confidence is below 0.6, set `exercise_matches_selection=None`. Otherwise it is true when the winner equals the selection.

**Rep counter (`rep_counter.py`), per exercise from `rep_config`, on the 25 Hz grid:**

- Signal `angle`: the mean of left and right `primary_joint` angle (use the visible side if only one is). Causal smoothing: mean of the last `smoothing_window` samples (never a centered window).
- State machine with hysteresis: phase `up` until the smoothed value goes below `bottom_below` (phase `down`), then a repetition completes when it rises above `top_above`. Ignore a completion if the rep lasted less than `min_rep_ms`. Phases reported: `up`, `down`, `transition` while between thresholds.
- Signal `wrist_above_shoulder` (jumping jack): `value = (mean shoulder y - mean wrist y) / torso_length` where torso length is the shoulder-to-hip distance in the same frame; positive means hands above shoulders. Defaults: top when value above 0.15, bottom when value below -0.35, `min_rep_ms` 500.
- Signal `generic` (peak-valley): on the decisive joint angle (smoothed), a repetition is one excursion of at least 30 degrees away from the previous extreme followed by a return of at least 30 degrees. Provisional and clearly labeled in logs; used for exercises without a calibrated config.
- On each completed repetition emit a `RepEvent` (17.5). The rep’s frames are buffered from the moment the previous rep ended; keep also a rolling buffer of the last 90 grid frames before the rep for window padding. Discard a rep (no event) if more than 20 percent of its frames were invalid.
- `eccentric_ms` is the time from rep start to the decisive frame, `concentric_ms` from there to rep end. `range_of_motion_deg` is max minus min of the decisive joint during the rep. `angle_trajectory` contains the six angles of the rep, downsampled to at most 120 samples.

### 17.5 Scoring and cue generation (`scorer.py`)

For each completed rep:

1. Find the decisive frame (min or max of the decisive joint, taking the more extreme of left and right; the 3D angle for `uses_3d`).
2. Build the form window (17.3), run the form model: `p_correct = probs[0]`. Read the attention weights (7 values) from the attention sub-model.
3. **Rule score** (only if `reference.rule_reliable`): let `d` be the decisive value, `t` the threshold, `s` the scale from `reference`; `margin = (t - d)/s` for `correct_lower`, `(d - t)/s` for `correct_higher`; `rule_score = 100 / (1 + exp(-2 * margin))`.
4. **Quality score:** `w = model_weight`; if the rule score is available, `quality_score = w * (100 * p_correct) + (1 - w) * rule_score`; otherwise `100 * p_correct`. Clip to 0 to 100 and round to one decimal. `is_correct = quality_score >= CORRECT_SCORE_THRESHOLD`. The model is binary and over-confident, which is why the rule score is blended in and why weak models get a small weight.
5. **Asymmetry:** `left_right_asymmetry_deg = abs(left decisive value - right decisive value)`.
6. **Cues (only when `is_correct` is false, or asymmetry above 10 degrees):**
   - *Phase* (time localization): take the attention step with the highest weight; step `i` of 7 covers window frames `[round(i*30/7), round((i+1)*30/7))`. If that interval lies before the decisive frame the phase is the entry phase (`descent`, or `ascent` for max-mode exercises), if it contains the decisive frame it is `bottom` (or `top` for max-mode), after it the exit phase. Report `attention_weight` as that step’s weight.
   - *Joint* (side localization): the side whose decisive value is farther on the wrong side of `reference.threshold`. If both sides are on the correct side but asymmetry exceeds 10 degrees, the lagging side.
   - *Message:* pick the cue with code `range_short` if the value is on the wrong side in the "not far enough" direction (derived from `reference.direction`), otherwise `range_excess`; use `asymmetry` when that was the trigger. Fill `{side}`. Severity `error` if score below 50, else `warning`.
   - Only cues with `measurable=true` may be emitted. Never claim anything the angles cannot show (for example knee valgus or back rounding).
7. For a correct rep emit no cue; the frontend may show the `all_good` text.
8. `live_cue`: when the user is in the `down` phase and the current decisive joint value is already on the wrong side by more than one scale unit, set a live cue once per rep (so feedback appears during the movement). Optional if time is short.

### 17.6 `scripts/derive_reference_angles.py`

For each exercise, read `ml_assets/classification_logs/<Exercise>_classification_log.csv`, take the angle column (the one whose name contains `angle`) and the `label` column (`correct` or `incorrect`). Compute: `direction` (which class has the lower median), `threshold` (the candidate cut maximizing balanced accuracy over midpoints of sorted unique values), `scale` (pooled standard deviation), `balanced_accuracy`, class counts, and `rule_reliable = balanced_accuracy >= 0.65`. Write `app/analyzers/real/reference_angles.json` and print a table. `seed_exercises.py` merges it into `ml_config.reference`. If a log is missing, set `reference=null` for that exercise and continue. The script is deterministic and has unit tests with a small synthetic log.

### 17.7 `scripts/replay_landmarks.py`

Takes a landmark CSV (notebook format) and an exercise slug, converts each row to a `FrameIn` (frame size 320 by 240, timestamps from the row index at 25 FPS) and runs it through `RealAnalyzer`, printing detected exercise, phase changes, each rep with score and cues. This lets the team test the real analyzer without a browser or a camera.

### 17.8 Required tests (marked `@pytest.mark.ml`, run in CI with `pip install .[ml]`)

- **Geometry parity:** angles computed by `geometry.py` from each sample landmark CSV equal the notebook angle CSV within 0.01 degrees.
- **Feature parity:** classifier windows built by `features.py` from the sample angle CSV equal windows produced by a copy of the notebook function `create_sequences_from_csv` (put the copy in `tests/reference_impl.py`, copied verbatim and marked as reference).
- **Model smoke:** every model loads; classifier output sums to 1 over 4 classes; each form model outputs 2 classes for a (30, 12) or (30, 13) input as appropriate; attention output has 7 values summing to 1.
- **Recognition:** on sample squat, jumping jack, lunge and push-up landmark CSVs the majority prediction is the right class (report the result; if a sample fails, do not hide it, log it in `docs/ML_INTEGRATION.md`).
- **Rep counter:** synthetic sinusoid angle signals at 15, 25 and 30 FPS produce the expected rep count for the squat config; a noisy sine does not double count; jitter near a threshold does not double count.
- **Resampler:** a 15 FPS stream and a 30 FPS stream of the same motion produce nearly identical grid features.
- **Scorer:** hand-built cases covering both directions, both sides, asymmetry-only trigger, a missing `reference`, a missing model file.
- **Contract:** `RealAnalyzer` passes the same contract test file as `DummyAnalyzer` (same schema validation, `reset`, `starting_rep_count`).
- **Latency:** the 95th percentile of `process_frame` on a CPU-only machine is under 100 ms including model calls (report the numbers; do not weaken the test).

### 17.9 Optional: `scripts/replay_video.py` (P1)

Runs MediaPipe Pose Landmarker (lite, downloaded once to `models_store/pose_landmarker_lite.task`) on a video file with OpenCV, builds `FrameIn` objects with real timestamps and frame size, and streams them through `RealAnalyzer`. Dependencies go in a separate optional group `[video]`, never in the main or `[ml]` groups. Never write frames to disk.

### 17.10 Known limits that must be written down

`docs/ML_INTEGRATION.md` must state plainly: only 4 exercises have a recognizer; only the squat rep rule is calibrated; per-exercise form-model test accuracy (table in section 15), including the squat at about 52 percent; that the 13-feature models receive the value their labels were derived from; that joint localization is side-level plus time-level (attention), not per-joint attention; that cues cover range of motion and symmetry only; that the training data are UCF101 clips and live webcam accuracy has not been measured; and what must be done to improve each (more labeled data, subject-level splits, trainer-scored labels).

---

## Appendix A: Facts extracted from the training notebooks

These facts are the ground truth that section 17 builds on. If a notebook in `ml_assets/notebooks/` contradicts this appendix, the notebook wins and the difference must be recorded in `docs/DECISIONS.md`. Do not act on them before phase 10.

**Pose:** MediaPipe Pose Landmarker (lite model) was used for training data. The browser must use the same lite variant. Landmark indices: shoulders 11 (L) and 12 (R); elbows 13 and 14; wrists 15 and 16; hips 23 and 24; knees 25 and 26; ankles 27 and 28.

**Angles (6 per frame), in this exact order:** `right_knee`, `left_knee`, `right_hip`, `left_hip`, `right_elbow`, `left_elbow`. Knee = hip, knee, ankle. Hip = shoulder, hip, knee. Elbow = shoulder, elbow, wrist. Angle at the middle point `b` between `a` and `c` is `degrees(arccos(clip(dot(a-b, c-b) / (norm(a-b)*norm(c-b) + 1e-8), -1, 1)))`, computed from **2D x and y only**, in degrees, no normalization.

**Aspect ratio:** training used normalized coordinates from UCF101 clips (believed 320 by 240; verify). To reproduce the same geometry from a live frame, convert `x_eq = x_norm * frame_width / 320` and `y_eq = y_norm * frame_height / 240` before computing angles. This is why `FrameIn` carries the frame size.

**Exercise classifier:** input window of 30 frames by 12 features: the 6 angles, then 6 velocities where velocity is the frame-to-frame difference of each angle (`np.diff` with the first row prepended, giving 0 for the first frame). Output: softmax over 4 classes with indices `0 BodyWeightSquats, 1 JumpingJack, 2 Lunges, 3 PushUps`. File `fitcoach_cnn_lstm_attention_model.h5`, Keras 3 format. It needs the custom layer `AttentionLayer` (a trainable tanh score over time steps with softmax, returning `(context, alpha)`) registered through `custom_objects`. Only the main model was saved: to read attention weights, rebuild a second `Model(inputs, outputs=<second output of the attention layer>)` from the loaded model. Attention is over **7 pooled time steps** (30 frames halved twice), so it localizes time, not joints.

**Form models (binary):** one per exercise (section 15). Input: one window of 30 frames centered on the "decisive frame" of the rep (the frame with the minimum or maximum angle of the decisive joint, taking whichever of left or right is more extreme; edges are clamped). Features are the 6 angles plus 6 velocities (velocity computed inside the window, first row 0). The 13-feature models append one constant channel holding the decisive angle value: for JumpingJack it is the 2D maximum elbow angle; for BenchPress and PullUps it is the 3D minimum elbow angle (x, y and z, only landmarks with visibility at least 0.6). Output index 0 = correct, 1 = incorrect.

**Rep counter proof of concept (squat):** right knee angle, rolling mean over 5 frames (the notebook uses a centered window; the live version must use a causal window), phase `down` when below 110, a repetition completes when it rises above 160 after being down.

**Known weaknesses to keep in mind (do not hide them in the report):** form-model test sets are tiny (about 20 to 26 samples); the squat form model scored 52 percent (chance level); the 13-feature models receive the very number their labels were derived from.

## Appendix B: Decisions that override the earlier design documents

- Database is **PostgreSQL** everywhere. The Firebase mention in the D3 architecture chapter is dropped.
- REST routes are versioned under `/api/v1`; names otherwise follow the D3 API table. The D3 endpoint `/api/sessions/start` becomes `/api/v1/sessions/start`.
- The browser sends **landmarks** (not angles) so the server computes angles with exactly the same code used in training. No raw frames are ever sent.
- The user chooses the exercise on the setup screen; the classifier acts as a consistency check, not as the gatekeeper (only 4 of the 10 exercises have a classifier class).
- Chatbot is built with a mock provider first and is the lowest priority.
- The trained models are integrated in this same job (phase 10), with the dummy kept permanently as the default for tests and demos.
