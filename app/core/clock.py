"""One place to read the current time, always timezone-aware UTC."""

from datetime import UTC, datetime


def utcnow() -> datetime:
    """Aware UTC now. Naive datetimes are a classic source of off-by-hours bugs."""
    return datetime.now(UTC)
