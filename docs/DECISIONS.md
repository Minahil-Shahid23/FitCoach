# Decisions

One line per choice the specification did not fully cover.

- Python 3.11 runs from a local virtualenv; dependency versions are pinned to the newest releases available at build time.
- Secrets in the supplied notebooks are redacted before committing them to `ml_assets/notebooks/`.
- Tests create the schema with Alembic once per run and truncate all tables between tests (simpler than nested transactions across WebSocket threads).
- change-password accepts an optional `refresh_token`; that one stays valid and all others are revoked.
- Passwords longer than 72 bytes are rejected, because bcrypt silently ignores the rest.
- The console email sender does not print message bodies (they contain secret links) when `ENV=prod`.
- `BCRYPT_ROUNDS` (default 12), `DOCS_ENABLED`, `TRUST_PROXY_HEADERS` and `DATASETS_DIR` were added to the settings; prod refuses fewer than 12 rounds.
