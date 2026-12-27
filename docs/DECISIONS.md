# Decisions

One line per choice the specification did not fully cover.

- Python 3.11 runs from a local virtualenv; dependency versions are pinned to the newest releases available at build time.
- Secrets in the supplied notebooks are redacted before committing them to `ml_assets/notebooks/`.
- Tests create the schema with Alembic once per run and truncate all tables between tests (simpler than nested transactions across WebSocket threads).
