# Decisions

One line per choice the specification did not fully cover.

- Python 3.11 runs from a local virtualenv; dependency versions are pinned to the newest releases available at build time.
- Secrets in the supplied notebooks are redacted before committing them to `ml_assets/notebooks/`.
- Tests create the schema with Alembic once per run and truncate all tables between tests (simpler than nested transactions across WebSocket threads).
- change-password accepts an optional `refresh_token`; that one stays valid and all others are revoked.
- Passwords longer than 72 bytes are rejected, because bcrypt silently ignores the rest.
- The console email sender does not print message bodies (they contain secret links) when `ENV=prod`.
- `BCRYPT_ROUNDS` (default 12), `DOCS_ENABLED`, `TRUST_PROXY_HEADERS` and `DATASETS_DIR` were added to the settings; prod refuses fewer than 12 rounds.
- `RepEvent.quality_score` and `is_correct` may be null: a real rep with neither a model nor a reference rule is counted but not scored, never given an invented score.
- Frames and landmarks reject unknown fields and non-finite numbers, so no image data can be sent along.
- Descriptive cues that are about one side (for example knee valgus) are stored with a side-specific joint; the measurable ones use `knee`/`elbow` with `{side}` in the message.
- A set's active time (used for calories and active minutes) is the sum of its rep durations, so pauses and rest are excluded.
- A session finalized after being abandoned ends at its last heartbeat, not when the cleanup ran.
- Starting a new session is allowed when the old one is only `interrupted`; unresumable ones are finalized at that moment.
- `workout_sessions` has two extra columns, `latency_p50_ms` and `latency_p95_ms`, so admin stats can report latency.
- Email addresses on `.test` domains are accepted outside production, because the spec's demo accounts use them.
- The live-connection registry is in memory, so the API runs as a single worker process.
- A REST `pause`, `resume`, `sets`, `stop` or `delete` is passed on to the live WebSocket connection.
- While paused the idle timeout does not apply.
- Streak and weekly report use the exercise filter; the weekly report ends on `date_to` (default today) and ignores `date_from`.
- `goals` has an extra `achieved_session_id` column so a session summary can list the goals it completed.
- Week and month goals count the current calendar week (from Monday) or month in the user's time zone; `none` counts from `start_date`.
- `consistent_week` means three sessions, each averaging 85 or more, within 7 calendar days. Achievements count only sessions with at least one rep.
- Achievements are inserted by `scripts/seed_exercises.py`, which must be run in production too.
- Chat messages are stored as typed; only the copy sent to a provider (question and history) is sanitized.
- The data export includes rep trajectories and attention weights, because they are the user's data.
- Phase 9: added `GET /admin/sessions/{id}` so the required "admin reads another user's data" audit has a concrete route.
- Phase 9: model and dataset uploads are limited to 200 MB and stored under new names, never overwriting.
- Phase 9: the nightly job runs at 21:00 UTC and the weekly report on Monday 08:00 UTC (one time for everyone).
- Phase 9: the load test creates its accounts directly in the database, because the login rate limits would block it.
