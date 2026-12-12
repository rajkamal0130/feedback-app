"""Tag model (project-scoped labels for feedback)."""

from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin
from app.models.feedback import feedback_tags

if TYPE_CHECKING:
    from app.models.feedback import Feedback
    from app.models.project import Project


class Tag(TimestampMixin, Base):
    """A label that can be attached to many feedback items within one project."""

    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("project_id", "name", name="uq_tags_project_id_name"),)

    project_id: Mapped[int] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    color: Mapped[str] = mapped_column(
        String(7), default="#6366f1", server_default="#6366f1", nullable=False
    )

    project: Mapped["Project"] = relationship(back_populates="tags")
    feedback: Mapped[list["Feedback"]] = relationship(
        secondary=feedback_tags, back_populates="tags"
    )

    def __repr__(self) -> str:
        return f"<Tag id={self.id} project_id={self.project_id} name={self.name!r}>"
