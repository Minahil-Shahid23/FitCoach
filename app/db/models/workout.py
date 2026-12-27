"""Plans, sessions, sets, reps and the feedback given on them (spec 7.3)."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedMixin, IdMixin, TimestampMixin
from app.db.models.exercise import ExerciseType

OPEN_STATUSES = ("active", "paused", "interrupted")


class WorkoutPlan(IdMixin, TimestampMixin, Base):
    """A saved routine."""

    __tablename__ = "workout_plans"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    notes: Mapped[str | None] = mapped_column(String(1000))
    items: Mapped[list["WorkoutPlanItem"]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="WorkoutPlanItem.position",
    )


class WorkoutPlanItem(IdMixin, Base):
    """One exercise within a plan."""

    __tablename__ = "workout_plan_items"
    __table_args__ = (UniqueConstraint("plan_id", "position"),)

    plan_id: Mapped[int] = mapped_column(ForeignKey("workout_plans.id", ondelete="CASCADE"))
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercise_types.id"))
    position: Mapped[int]
    target_sets: Mapped[int]
    target_reps: Mapped[int]
    rest_seconds: Mapped[int]
    exercise: Mapped[ExerciseType] = relationship(lazy="joined")


class ModelVersion(IdMixin, CreatedMixin, Base):
    """A model file that has been used or uploaded."""

    __tablename__ = "model_versions"
    __table_args__ = (
        CheckConstraint("kind in ('classifier', 'form')", name="kind"),
        # One active model per (kind, exercise). coalesce makes the NULL classifier row unique.
        Index(
            "uq_model_versions_active",
            "kind",
            func.coalesce(text("exercise_id"), 0),
            unique=True,
            postgresql_where=text("is_active"),
        ),
    )

    kind: Mapped[str] = mapped_column(String(20))
    exercise_id: Mapped[int | None] = mapped_column(ForeignKey("exercise_types.id"))
    version: Mapped[str] = mapped_column(String(50))
    file_path: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str] = mapped_column(String(64))
    metrics: Mapped[dict] = mapped_column(JSONB, default=dict)
    is_active: Mapped[bool] = mapped_column(server_default=text("false"))
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class WorkoutSession(IdMixin, CreatedMixin, Base):
    """One workout from start to finish."""

    __tablename__ = "workout_sessions"
    __table_args__ = (
        CheckConstraint(
            "status in ('active', 'paused', 'completed', 'interrupted')", name="status"
        ),
        Index("ix_workout_sessions_user_started", "user_id", text("started_at DESC")),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    plan_id: Mapped[int | None] = mapped_column(ForeignKey("workout_plans.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]
    last_heartbeat_at: Mapped[datetime]
    total_reps: Mapped[int] = mapped_column(server_default=text("0"))
    avg_quality_score: Mapped[float | None]
    duration_s: Mapped[int | None]
    calories_est: Mapped[float | None]
    notes: Mapped[str | None] = mapped_column(String(1000))
    analyzer_name: Mapped[str] = mapped_column(String(20))
    model_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("model_versions.id", ondelete="SET NULL")
    )
    latency_p50_ms: Mapped[float | None]
    latency_p95_ms: Mapped[float | None]

    sets: Mapped[list["ExerciseSet"]] = relationship(
        lazy="raise",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExerciseSet.set_number",
    )


class ExerciseSet(IdMixin, Base):
    """A block of reps of one exercise."""

    __tablename__ = "exercise_sets"
    __table_args__ = (UniqueConstraint("session_id", "set_number"),)

    session_id: Mapped[int] = mapped_column(
        ForeignKey("workout_sessions.id", ondelete="CASCADE"), index=True
    )
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercise_types.id"))
    set_number: Mapped[int]
    target_reps: Mapped[int]
    reps_done: Mapped[int] = mapped_column(server_default=text("0"))
    avg_score: Mapped[float | None]
    fatigue_index: Mapped[float | None]
    started_at: Mapped[datetime]
    ended_at: Mapped[datetime | None]

    exercise: Mapped[ExerciseType] = relationship(lazy="joined")
    reps: Mapped[list["RepRecord"]] = relationship(
        lazy="raise",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="RepRecord.rep_number",
    )


class RepRecord(IdMixin, Base):
    """One repetition. The unique key makes saving after a reconnect harmless."""

    __tablename__ = "rep_records"
    __table_args__ = (
        UniqueConstraint("set_id", "rep_number"),
        CheckConstraint("quality_score between 0 and 100", name="quality_score"),
    )

    set_id: Mapped[int] = mapped_column(
        ForeignKey("exercise_sets.id", ondelete="CASCADE"), index=True
    )
    rep_number: Mapped[int]
    quality_score: Mapped[float | None]
    is_correct: Mapped[bool | None]
    duration_ms: Mapped[int]
    eccentric_ms: Mapped[int | None]
    concentric_ms: Mapped[int | None]
    range_of_motion_deg: Mapped[float | None]
    left_right_asymmetry_deg: Mapped[float | None]
    angle_trajectory: Mapped[dict | None] = mapped_column(JSONB(none_as_null=True), deferred=True)
    attention_weights: Mapped[list | None] = mapped_column(JSONB(none_as_null=True), deferred=True)
    recorded_at: Mapped[datetime]

    feedback: Mapped[list["FeedbackEvent"]] = relationship(
        lazy="raise",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="FeedbackEvent.id",
    )


class FeedbackEvent(IdMixin, CreatedMixin, Base):
    """A cue shown for a rep. The text is copied so later library edits keep history intact."""

    __tablename__ = "feedback_events"
    __table_args__ = (CheckConstraint("attention_weight between 0 and 1", name="attention_weight"),)

    rep_id: Mapped[int] = mapped_column(
        ForeignKey("rep_records.id", ondelete="CASCADE"), index=True
    )
    cue_id: Mapped[int | None] = mapped_column(ForeignKey("cues.id", ondelete="SET NULL"))
    joint: Mapped[str] = mapped_column(String(40), index=True)
    phase: Mapped[str] = mapped_column(String(20))
    frame_index: Mapped[int | None]
    attention_weight: Mapped[float | None]
    message: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(String(10))
