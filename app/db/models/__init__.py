"""Importing this package registers every table with SQLAlchemy."""

from app.db.models import identity, ops  # noqa: F401
