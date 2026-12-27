"""Importing this package registers every table with SQLAlchemy."""

from app.db.models import exercise, identity, ops, workout  # noqa: F401
