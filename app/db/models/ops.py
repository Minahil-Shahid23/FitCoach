"""Operational tables: the audit log (spec 7.5)."""

from sqlalchemy import Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedMixin, IdMixin


class AuditLog(IdMixin, CreatedMixin, Base):
    """Who did what to which data. user_id has no foreign key so history survives deletion."""

    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_created_at", "created_at"),)

    user_id: Mapped[int | None]
    action: Mapped[str] = mapped_column(String(120))
    target_table: Mapped[str | None] = mapped_column(String(60))
    target_id: Mapped[int | None]
    ip: Mapped[str | None] = mapped_column(String(64))
    details: Mapped[dict | None] = mapped_column("metadata", JSONB)
