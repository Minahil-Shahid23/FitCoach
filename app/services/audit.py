"""Write audit rows (spec section 11)."""

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.ops import AuditLog


def record(
    db: AsyncSession,
    action: str,
    user_id: int | None = None,
    ip: str | None = None,
    target_table: str | None = None,
    target_id: int | None = None,
    details: dict | None = None,
) -> None:
    """Add a row to the current transaction, so the log and the action commit together."""
    db.add(
        AuditLog(
            user_id=user_id,
            action=action,
            ip=ip,
            target_table=target_table,
            target_id=target_id,
            details=details,
        )
    )
