#!/bin/sh
# Container entry point: migrate, seed in development, then serve.
set -e
alembic upgrade head
if [ "${ENV:-dev}" = "dev" ] && [ -f scripts/seed_exercises.py ]; then
  python -m scripts.seed_exercises
fi
# --ws-max-size protects memory; the app itself rejects messages over 16 KB.
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --ws-max-size 65536
