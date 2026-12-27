"""One place to read the current time, always timezone-aware UTC."""

from datetime import UTC, date, datetime, time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def utcnow() -> datetime:
    """Aware UTC now. Naive datetimes are a classic source of off-by-hours bugs."""
    return datetime.now(UTC)


def zone(name: str | None) -> ZoneInfo:
    """The user's time zone, falling back to the product default."""
    try:
        return ZoneInfo(name or "Asia/Karachi")
    except (ZoneInfoNotFoundError, ValueError):
        return ZoneInfo("Asia/Karachi")


def day_start(day: date, tz: ZoneInfo) -> datetime:
    """The moment a calendar day begins in that time zone."""
    return datetime.combine(day, time.min, tzinfo=tz)


def local_day(moment: datetime, tz: ZoneInfo) -> date:
    """Which calendar day a moment falls on for the user."""
    return moment.astimezone(tz).date()
