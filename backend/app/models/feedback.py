"""Feedback model and the feedback_tags association table."""

from enum import StrEnum
from typing import TYPE_CHECKING

from sqlalchemy import (
    CheckConstraint,
    Column,
    Enum,
    ForeignKey,
    Index,
    SmallInteger,
    String,
    Table,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.enums import FeedbackCategory, FeedbackSource, FeedbackStatus

if TYPE_CHECKING:
    from app.models.project import Project
    from app.models.tag import Tag


def _enum_values(enum_cls: type[StrEnum]) -> list[str]:
    """Persist enum *values* (not names) in the database."""
    return [member.value for member in enum_cls]


feedback_tags = Table(
    "feedback_tags",
    Base.metadata,
    Column(
        "feedback_id",
        ForeignKey("feedback.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column(
        "tag_id",
        ForeignKey("tags.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    # The composite PK (feedback_id, tag_id) cannot serve lookups by tag alone
    # (top-tags analytics, tag deletion cascades).
    Index("ix_feedback_tags_tag_id", "tag_id"),
)


class Feedback(TimestampMixin, Base):
    """A single piece of customer feedback for a project."""

    __tablename__ = "feedback"
    __table_args__ = (
        CheckConstraint("rating BETWEEN 1 AND 5", name="ck_feedback_rating_range"),
        Index("ix_feedback_project_id_created_at", "project_id", "created_at"),
        Index("ix_feedback_project_id_status", "project_id", "status"),
        Index("ix_feedback_project_id_category", "project_id", "category"),
    )

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[FeedbackCategory] = mapped_column(
        Enum(FeedbackCategory, name="feedback_category", values_callable=_enum_values),
        default=FeedbackCategory.other,
        server_default=FeedbackCategory.other.value,
        nullable=False,
    )
    rating: Mapped[int | None] = mapped_column(SmallInteger, nullable=True)
    status: Mapped[FeedbackStatus] = mapped_column(
        Enum(FeedbackStatus, name="feedback_status", values_callable=_enum_values),
        default=FeedbackStatus.new,
        server_default=FeedbackStatus.new.value,
        nullable=False,
    )
    submitter_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    submitter_email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[FeedbackSource] = mapped_column(
        Enum(FeedbackSource, name="feedback_source", values_callable=_enum_values),
        default=FeedbackSource.form,
        server_default=FeedbackSource.form.value,
        nullable=False,
    )

    project: Mapped["Project"] = relationship(back_populates="feedback")
    tags: Mapped[list["Tag"]] = relationship(secondary=feedback_tags, back_populates="feedback")

    def __repr__(self) -> str:
        return f"<Feedback id={self.id} project_id={self.project_id} status={self.status}>"
