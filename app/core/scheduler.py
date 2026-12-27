"""Starts the scheduled jobs inside the API process. Not used in tests."""

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.db.session import session_factory
from app.services import jobs

logger = logging.getLogger(__name__)


async def run(job) -> None:
    """One job with its own database session. A failure is logged and does not stop the rest."""
    try:
        async with session_factory() as db:
            await job(db)
    except Exception:
        logger.exception("Scheduled job %s failed", job.__name__)


def create_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(run, "interval", minutes=5, args=[jobs.finalize_stale])
    scheduler.add_job(run, "cron", second=0, args=[jobs.send_reminders])
    scheduler.add_job(run, "cron", hour=21, minute=0, args=[jobs.nightly])
    # One UTC time for everyone: Monday 08:00 UTC.
    scheduler.add_job(run, "cron", day_of_week="mon", hour=8, args=[jobs.weekly_reports])
    return scheduler
