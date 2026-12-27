# Progress

One entry per finished phase. A new session reads this file and `git log` to resume.

## Phase 0: repository bootstrap
- Built: packaging with `[ml]` group, ruff, pytest, Dockerfile, compose, CI, `.env.example`, health routes, ML manifest.
- Tests: 4 passed, ruff clean.
- Check: `uvicorn app.main:app` then open `/docs`.
- Open: Docker Hub is blocked in the build environment, so the image was never built; only `docker compose config` was validated. CI has not run on GitHub. Model files missing (see BLOCKERS).

## Phase 1: core infrastructure
- Built: settings, request-id logging, standard error format, async session, Alembic, model mixins, pagination, rate limiter, security headers, CORS.
- Tests: 12 passed, ruff clean.
- Check: request an unknown route and look for `X-Request-ID` and the error body.

## Phase 2: auth and users
- Built: register, login, refresh rotation with reuse detection, logout, forgot/reset, verify email, change password, profile, soft delete, console/SMTP email, audit rows.
- Tests: 27 passed, ruff clean.
- Check: register and log in from `/docs`; the reset link is printed in the server log.

## Phase 3: exercise catalog
- Built: exercise and cue models, idempotent seed (10 exercises, 60 cues), list/detail, admin CRUD with audit.
- Tests: 32 passed, ruff clean.
- Check: `python -m scripts.seed_exercises`, then `GET /api/v1/exercises`.
- Open: no label logs, so every exercise has `reference = null`; squat, jumping jack, bench press and clean and jerk show as experimental.

## Phase 4: analyzer contract and dummy
- Built: shared analyzer types, `WorkoutAnalyzer` protocol, `DummyAnalyzer`, factory.
- Tests: 44 passed, ruff clean.
- Check: `pytest tests/analyzers`.
- Open: `ANALYZER=real` raises a clear error until phase 10. Dummy output is invented data.

## Phase 5: workout sessions
- Built: session, set, rep, feedback, plan and model-version tables; start/sets/pause/resume/stop, history, summary, notes, delete, rep replay; metric functions.
- Tests: 58 passed, ruff clean.
- Check: start a session from `/docs`, stop it, read the summary.
- Open: achievements and goals in the summary stay empty until phase 7.

## Phase 6: live WebSocket
- Built: `/ws/workout` (auth, resume, pause, back-pressure, FPS cap, heartbeat, idle timeout, single connection, ordered writer, latency log), demo client with a synthetic squatting figure.
- Tests: 78 passed, ruff clean. The demo ran 3 reps against a local server.
- Check: start the server, then `python -m scripts.demo_client --reps 10`.
- Open: results are the dummy analyzer's. Connections are tracked in memory, so run one server process.

## Phase 7 (P0): dashboard
- Built: summary, trend, common errors, and (P1) personal bests, streak, insights, weekly report.
- Tests: 85 passed, ruff clean.
- Check: `GET /api/v1/dashboard/summary` after a few demo runs.

## Phase 7 (P1): engagement
- Built: goals with live progress, 10 achievements, notifications, CSV export; finalization now evaluates them.
- Tests: 95 passed, ruff clean.
- Check: stop a session, then `GET /api/v1/achievements` and `/notifications`.

## Phase 8: assistant, ratings, plans, data rights
- Built: chatbot (mock and HTTP providers, sanitizer), cue ratings, plans, data export, hard-delete routine.
- Tests: 107 passed, ruff clean.
- Check: `POST /api/v1/chat`, `GET /api/v1/users/me/export`.
- Open: the HTTP chat provider has not been run against a real service (no key available).

## Phase 9: admin, jobs, demo data, load test

Done: admin API with audit trail, scheduler with four jobs, demo seeder, load test (docs/LOAD_TEST.md, dummy analyzer, 2 cores: p95 8.6 ms round trip, 8995 of 9000 frames answered), Postman export, README. 124 tests pass.

## Phase 10: real analyzer

Done: app/analyzers/real/, model registry rows at start-up, derive_reference_angles.py, replay_landmarks.py, ML tests. 171 passed, 1 skipped (sample files not supplied). Without [ml]: 123 passed, 5 skipped. NOT verified: the trained models (not supplied; loading tested on random-weight stand-ins), angle parity on real sample files, recognition accuracy.

## Phase 11: validation

Done: benchmark, 10-session load test with the real analyzer (stand-in weights, 2 cores: p95 59 ms, 8986 of 9000 frames), replay_video.py (not run with MediaPipe), docs/ML_INTEGRATION.md.

## Verification

Fresh database: migrations up, down and up again; server and demo client ran. Fixed: settings errors no longer print secret values; README health paths. 181 passed, 1 skipped; coverage 98 % for services and analyzers.
