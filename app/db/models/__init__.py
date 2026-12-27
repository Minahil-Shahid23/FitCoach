"""Importing this package registers every table with SQLAlchemy."""

from app.db.models import engagement, exercise, identity, ops, workout  # noqa: F401
