"""Goals, achievements and notifications (spec 7.4)."""

from datetime import date, datetime

from sqlalchemy import CheckConstraint, ForeignKey, Index, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedMixin, IdMixin
from app.db.models.exercise import ExerciseType


class Goal(IdMixin, CreatedMixin, Base):
    """A target. Progress is always computed from the workouts, never stored."""

    __tablename__ = "goals"
    __table_args__ = (
        CheckConstraint(
            "type in ('sessions_per_period', 'avg_score', 'total_reps', 'streak_days')", name="type"
        ),
        CheckConstraint("period in ('week', 'month', 'none')", name="period"),
        CheckConstraint("status in ('active', 'achieved', 'expired', 'cancelled')", name="status"),
        Index("ix_goals_user_status", "user_id", "status"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(30))
    target_value: Mapped[float]
    period: Mapped[str] = mapped_column(String(10))
    exercise_id: Mapped[int | None] = mapped_column(ForeignKey("exercise_types.id"))
    start_date: Mapped[date]
    end_date: Mapped[date | None]
    status: Mapped[str] = mapped_column(String(10), server_default="active")
    achieved_at: Mapped[datetime | None]
    achieved_session_id: Mapped[int | None] = mapped_column(
        ForeignKey("workout_sessions.id", ondelete="SET NULL")
    )
    exercise: Mapped[ExerciseType | None] = relationship(lazy="joined")


class Achievement(IdMixin, Base):
    """A badge that can be earned once."""

    __tablename__ = "achievements"

    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(String(300))
    icon: Mapped[str] = mapped_column(String(40))


class UserAchievement(IdMixin, Base):
    __tablename__ = "user_achievements"
    __table_args__ = (UniqueConstraint("user_id", "achievement_id"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    achievement_id: Mapped[int] = mapped_column(ForeignKey("achievements.id", ondelete="CASCADE"))
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("workout_sessions.id", ondelete="SET NULL")
    )
    earned_at: Mapped[datetime]
    achievement: Mapped[Achievement] = relationship(lazy="joined")


class Notification(IdMixin, CreatedMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (Index("ix_notifications_user_read", "user_id", "is_read"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    type: Mapped[str] = mapped_column(String(30))
    title: Mapped[str] = mapped_column(String(150))
    body: Mapped[str] = mapped_column(String(1000))
    is_read: Mapped[bool] = mapped_column(server_default=text("false"))


class ChatMessage(IdMixin, CreatedMixin, Base):
    __tablename__ = "chat_messages"
    __table_args__ = (CheckConstraint("role in ('user', 'assistant')", name="role"),)

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    session_id: Mapped[int | None] = mapped_column(
        ForeignKey("workout_sessions.id", ondelete="SET NULL")
    )
    role: Mapped[str] = mapped_column(String(10))
    content: Mapped[str] = mapped_column(Text)


class FeedbackRating(IdMixin, CreatedMixin, Base):
    """Was a cue helpful?"""

    __tablename__ = "feedback_ratings"
    __table_args__ = (UniqueConstraint("feedback_id", "user_id"),)

    feedback_id: Mapped[int] = mapped_column(ForeignKey("feedback_events.id", ondelete="CASCADE"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    helpful: Mapped[bool]
