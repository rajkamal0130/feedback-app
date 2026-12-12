"""Business logic for feedback: filtering, CRUD, tag assignment and CSV export."""

import csv
import io
import logging
from collections.abc import Iterator, Sequence
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.exceptions import BadRequestError
from app.models import Feedback, FeedbackSource, Project, Tag, feedback_tags
from app.schemas.feedback import FeedbackCreate, FeedbackFilters, FeedbackUpdate
from app.services.query_utils import LIKE_ESCAPE_CHAR, escape_like

logger = logging.getLogger(__name__)

CSV_COLUMNS: tuple[str, ...] = (
    "id",
    "created_at",
    "title",
    "message",
    "category",
    "status",
    "rating",
    "submitter_name",
    "submitter_email",
    "source",
    "tags",
)
# Leading characters that spreadsheet apps may interpret as a formula.
CSV_FORMULA_PREFIXES: tuple[str, ...] = ("=", "+", "-", "@", "\t", "\r")


# ---------------------------------------------------------------------------
# Query building
# ---------------------------------------------------------------------------


def utcnow() -> datetime:
    """Current timezone-aware UTC time."""
    return datetime.now(UTC)


def _start_of_day(day: date) -> datetime:
    """Midnight UTC at the start of ``day``."""
    return datetime.combine(day, time.min, tzinfo=UTC)


def build_feedback_query(project_id: int, filters: FeedbackFilters) -> Select[Feedback]:
    """Build a filtered ``SELECT`` of feedback for one project (no ordering/pagination).

    ``from``/``to`` are inclusive whole days (UTC); ``q`` is a case-insensitive
    substring match on title or message with LIKE wildcards escaped.
    """
    stmt = select(Feedback).where(Feedback.project_id == project_id)
    if filters.status is not None:
        stmt = stmt.where(Feedback.status == filters.status)
    if filters.category is not None:
        stmt = stmt.where(Feedback.category == filters.category)
    if filters.rating is not None:
        stmt = stmt.where(Feedback.rating == filters.rating)
    if filters.tag_id is not None:
        tagged = select(feedback_tags.c.feedback_id).where(feedback_tags.c.tag_id == filters.tag_id)
        stmt = stmt.where(Feedback.id.in_(tagged))
    if filters.date_from is not None:
        stmt = stmt.where(Feedback.created_at >= _start_of_day(filters.date_from))
    if filters.date_to is not None:
        stmt = stmt.where(Feedback.created_at < _start_of_day(filters.date_to + timedelta(days=1)))
    if filters.q:
        pattern = f"%{escape_like(filters.q)}%"
        stmt = stmt.where(
            or_(
                Feedback.title.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
                Feedback.message.ilike(pattern, escape=LIKE_ESCAPE_CHAR),
            )
        )
    return stmt


def _ordered_with_tags(stmt: Select[Feedback]) -> Select[Feedback]:
    """Newest first, with tags eager-loaded in one extra query (no N+1)."""
    return stmt.options(selectinload(Feedback.tags)).order_by(
        Feedback.created_at.desc(), Feedback.id.desc()
    )


# ---------------------------------------------------------------------------
# CRUD
# ---------------------------------------------------------------------------


def list_feedback(
    db: Session, project: Project, filters: FeedbackFilters, offset: int, limit: int
) -> tuple[list[Feedback], int]:
    """Return one page of filtered feedback plus the total matching count."""
    base = build_feedback_query(project.id, filters)
    total = db.scalar(select(func.count()).select_from(base.order_by(None).subquery())) or 0
    items = list(db.scalars(_ordered_with_tags(base).offset(offset).limit(limit)))
    return items, int(total)


def create_feedback(
    db: Session, project: Project, data: FeedbackCreate, source: FeedbackSource
) -> Feedback:
    """Persist a new feedback item for ``project`` with the given ``source``."""
    feedback = Feedback(
        project_id=project.id,
        title=data.title,
        message=data.message,
        category=data.category,
        rating=data.rating,
        submitter_name=data.submitter_name,
        submitter_email=str(data.submitter_email) if data.submitter_email else None,
        source=source,
    )
    db.add(feedback)
    db.commit()
    db.refresh(feedback)
    logger.info(
        "Created feedback id=%s project id=%s source=%s", feedback.id, project.id, source.value
    )
    return feedback


def _resolve_tags(db: Session, project_id: int, tag_ids: Sequence[int]) -> list[Tag]:
    """Load tags by id, requiring every one to belong to ``project_id``.

    Raises:
        BadRequestError: any id is unknown or belongs to another project.
    """
    unique_ids = set(tag_ids)
    if not unique_ids:
        return []
    tags = list(db.scalars(select(Tag).where(Tag.id.in_(unique_ids), Tag.project_id == project_id)))
    if len(tags) != len(unique_ids):
        raise BadRequestError("One or more tags do not exist in this project")
    return tags


def update_feedback(db: Session, feedback: Feedback, data: FeedbackUpdate) -> Feedback:
    """Apply a partial update; ``tag_ids`` (when given) replaces the tag set."""
    fields = data.model_fields_set
    if "status" in fields and data.status is not None:
        feedback.status = data.status
    if "category" in fields and data.category is not None:
        feedback.category = data.category
    if "tag_ids" in fields and data.tag_ids is not None:
        feedback.tags = _resolve_tags(db, feedback.project_id, data.tag_ids)
    db.commit()
    db.refresh(feedback)
    logger.info("Updated feedback id=%s fields=%s", feedback.id, sorted(fields))
    return feedback


def delete_feedback(db: Session, feedback: Feedback) -> None:
    """Hard-delete a feedback item."""
    feedback_id = feedback.id
    db.delete(feedback)
    db.commit()
    logger.info("Deleted feedback id=%s", feedback_id)


# ---------------------------------------------------------------------------
# CSV export
# ---------------------------------------------------------------------------


def sanitize_csv_cell(value: Any) -> str:
    """Render a value as a CSV cell, neutralising spreadsheet formula injection."""
    if value is None:
        return ""
    if hasattr(value, "value") and isinstance(value.value, str):  # enums
        value = value.value
    text = value.isoformat() if isinstance(value, datetime | date) else str(value)
    if text.startswith(CSV_FORMULA_PREFIXES):
        return "'" + text
    return text


def feedback_to_csv_row(feedback: Feedback) -> list[str]:
    """Convert one feedback item into a list of sanitized CSV cells."""
    tag_names = ", ".join(sorted(tag.name for tag in feedback.tags))
    raw: list[Any] = [
        feedback.id,
        feedback.created_at,
        feedback.title,
        feedback.message,
        feedback.category,
        feedback.status,
        feedback.rating,
        feedback.submitter_name,
        feedback.submitter_email,
        feedback.source,
        tag_names,
    ]
    return [sanitize_csv_cell(cell) for cell in raw]


def iter_csv(rows: Sequence[Sequence[str]]) -> Iterator[str]:
    """Yield a CSV document (header first) one line at a time."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    for row in (CSV_COLUMNS, *rows):
        writer.writerow(row)
        yield buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)


def export_feedback_rows(
    db: Session, project: Project, filters: FeedbackFilters
) -> list[list[str]]:
    """Load all filtered feedback (newest first) as sanitized CSV rows.

    Rows are materialised before streaming so the DB session can be closed safely
    once the request handler returns.
    """
    stmt = _ordered_with_tags(build_feedback_query(project.id, filters))
    rows = [feedback_to_csv_row(item) for item in db.scalars(stmt)]
    logger.info("Exporting %d feedback rows for project id=%s", len(rows), project.id)
    return rows


def export_filename(project: Project, today: date | None = None) -> str:
    """``<slug>-feedback-<YYYY-MM-DD>.csv``."""
    day = today or datetime.now(UTC).date()
    return f"{project.slug}-feedback-{day.isoformat()}.csv"
