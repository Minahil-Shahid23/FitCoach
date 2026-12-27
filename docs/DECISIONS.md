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
