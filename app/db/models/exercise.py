"""Exercise knowledge base (spec 7.2). Exercise behaviour is data, not code."""

from sqlalchemy import CheckConstraint, ForeignKey, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, CreatedMixin, IdMixin, TimestampMixin


class ExerciseType(IdMixin, TimestampMixin, Base):
    """One supported exercise and everything the analyzer needs to know about it."""

    __tablename__ = "exercise_types"
    __table_args__ = (
        CheckConstraint(
            "difficulty in ('beginner', 'intermediate', 'advanced')", name="difficulty"
        ),
    )

    slug: Mapped[str] = mapped_column(String(60), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text, server_default="")
    target_muscles: Mapped[list] = mapped_column(JSONB, default=list)
    difficulty: Mapped[str] = mapped_column(String(20), server_default="beginner")
    met_value: Mapped[float]
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
    joints: Mapped[list] = mapped_column(JSONB, default=list)
    reference_angles: Mapped[dict] = mapped_column(JSONB, default=dict)
    phase_thresholds: Mapped[dict] = mapped_column(JSONB, default=dict)
    rep_config: Mapped[dict] = mapped_column(JSONB, default=dict)
    ml_config: Mapped[dict] = mapped_column(JSONB, default=dict)

    cues: Mapped[list["CueDef"]] = relationship(
        lazy="selectin",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="CueDef.id",
    )


class CueDef(IdMixin, CreatedMixin, Base):
    """A corrective message. Named CueDef to keep it apart from the analyzer's Cue."""

    __tablename__ = "cues"
    __table_args__ = (
        UniqueConstraint("exercise_id", "joint", "phase", "code"),
        CheckConstraint("severity in ('info', 'warning', 'error')", name="severity"),
    )

    exercise_id: Mapped[int] = mapped_column(
        ForeignKey("exercise_types.id", ondelete="CASCADE"), index=True
    )
    code: Mapped[str] = mapped_column(String(60))
    joint: Mapped[str] = mapped_column(String(40))
    phase: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(String(300))
    severity: Mapped[str] = mapped_column(String(10), server_default="warning")
    measurable: Mapped[bool] = mapped_column(server_default=text("false"))
    is_active: Mapped[bool] = mapped_column(server_default=text("true"))
