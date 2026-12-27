"""In-app notifications."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import not_found
from app.db.models.engagement import Notification
from app.repositories import engagement as repo


def notify(db: AsyncSession, user_id: int, kind: str, title: str, body: str) -> None:
    """Add a notification to the current transaction."""
    db.add(Notification(user_id=user_id, type=kind, title=title, body=body))


async def mark_read(db: AsyncSession, user_id: int, notification_id: int) -> Notification:
    row = await repo.get_notification(db, notification_id, user_id)
    if row is None:
        raise not_found("Notification")
    row.is_read = True
    await db.commit()
    return row


async def mark_all_read(db: AsyncSession, user_id: int) -> None:
    await repo.mark_all_read(db, user_id)
    await db.commit()
