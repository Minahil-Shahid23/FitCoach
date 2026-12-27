"""Operational tables: audit log, dataset uploads and retrain requests (spec 7.5)."""

from datetime import datetime

from sqlalchemy import BigInteger, CheckConstraint, ForeignKey, Index, String, Text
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


class DatasetUpload(IdMixin, CreatedMixin, Base):
    __tablename__ = "dataset_uploads"

    filename: Mapped[str] = mapped_column(String(200))
    path: Mapped[str] = mapped_column(String(500))
    size_bytes: Mapped[int] = mapped_column(BigInteger)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class RetrainJob(IdMixin, CreatedMixin, Base):
    """A request to retrain. Training itself happens outside the backend."""

    __tablename__ = "retrain_jobs"
    __table_args__ = (
        CheckConstraint("status in ('queued', 'running', 'done', 'failed')", name="status"),
    )

    status: Mapped[str] = mapped_column(String(10), server_default="queued")
    params: Mapped[dict] = mapped_column(JSONB, default=dict)
    log: Mapped[str | None] = mapped_column(Text)
    requested_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]
