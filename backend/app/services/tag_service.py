"""Business logic for project-scoped tags."""

import logging

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import ConflictError
from app.models import Project, Tag
from app.schemas.tag import TagCreate

logger = logging.getLogger(__name__)


def list_tags(db: Session, project: Project) -> list[Tag]:
    """Return all tags of ``project`` ordered by name."""
    return list(db.scalars(select(Tag).where(Tag.project_id == project.id).order_by(Tag.name)))


def create_tag(db: Session, project: Project, data: TagCreate) -> Tag:
    """Create a tag in ``project``.

    Raises:
        ConflictError: a tag with the same name already exists in the project.
    """
    existing = db.scalar(select(Tag.id).where(Tag.project_id == project.id, Tag.name == data.name))
    if existing is not None:
        raise ConflictError("A tag with this name already exists in this project")
    tag = Tag(project_id=project.id, name=data.name, color=data.color)
    db.add(tag)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("A tag with this name already exists in this project") from exc
    db.refresh(tag)
    logger.info("Created tag id=%s in project id=%s", tag.id, project.id)
    return tag


def delete_tag(db: Session, tag: Tag) -> None:
    """Delete ``tag`` (association rows cascade at the DB level)."""
    tag_id = tag.id
    db.delete(tag)
    db.commit()
    logger.info("Deleted tag id=%s", tag_id)
