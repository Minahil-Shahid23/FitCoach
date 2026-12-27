"""Users, their profile and the tokens that prove who they are (spec 7.1)."""

from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, ForeignKey, String, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedMixin, IdMixin, TimestampMixin


class User(IdMixin, TimestampMixin, Base):
    """An account. Deleting sets deleted_at; the row is removed 30 days later."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role in ('exerciser', 'admin')", name="role"),)

    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(100))
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20), server_default="exerciser")
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    email_verified_at: Mapped[datetime | None]
    deleted_at: Mapped[datetime | None]

    profile: Mapped["UserProfile"] = relationship(
        lazy="selectin", cascade="all, delete-orphan", passive_deletes=True
    )


class UserProfile(TimestampMixin, Base):
    """Optional details used for calories, reminders and time zones."""

    __tablename__ = "user_profiles"
    __table_args__ = (
        CheckConstraint(
            "fitness_level in ('beginner', 'intermediate', 'advanced')", name="fitness_level"
        ),
        CheckConstraint("units in ('metric', 'imperial')", name="units"),
    )

    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    date_of_birth: Mapped[date | None]
    sex: Mapped[str | None] = mapped_column(String(20))
    height_cm: Mapped[float | None]
    weight_kg: Mapped[float | None]
    fitness_level: Mapped[str] = mapped_column(String(20), server_default="beginner")
    timezone: Mapped[str] = mapped_column(String(64), server_default="Asia/Karachi")
    reminder_enabled: Mapped[bool] = mapped_column(server_default=text("false"))
    reminder_time: Mapped[time | None]
    units: Mapped[str] = mapped_column(String(10), server_default="metric")


class TokenMixin(IdMixin, CreatedMixin):
    """Secret tokens are stored only as SHA-256 hashes, so a database leak cannot be replayed."""

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime]


class RefreshToken(TokenMixin, Base):
    """Long-lived login token, replaced on every use."""

    __tablename__ = "refresh_tokens"

    revoked_at: Mapped[datetime | None]
    user_agent: Mapped[str | None] = mapped_column(String(200))


class PasswordResetToken(TokenMixin, Base):
    """One-hour, single-use link sent by email."""

    __tablename__ = "password_reset_tokens"

    used_at: Mapped[datetime | None]


class EmailVerificationToken(TokenMixin, Base):
    """Single-use link that proves the user owns the address."""

    __tablename__ = "email_verification_tokens"

    used_at: Mapped[datetime | None]
