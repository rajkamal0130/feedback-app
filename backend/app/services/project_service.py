"""Project business logic: slug generation, CRUD and feedback counts."""

import logging
import re
from typing import Literal

from sqlalchemy import Subquery, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.exceptions import BadRequestError, ConflictError, ForbiddenError
from app.models import Feedback, Project, User
from app.schemas.project import ProjectCreate, ProjectRead, ProjectUpdate

logger = logging.getLogger(__name__)

SLUG_MAX_LENGTH = 120
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_NON_SLUG_CHARS = re.compile(r"[^a-z0-9]+")
DEFAULT_SLUG = "project"

ProjectScope = Literal["mine", "all"]


def slugify(value: str, max_length: int = SLUG_MAX_LENGTH) -> str:
    """
    Convert arbitrary text into a URL slug.

    Lowercases, replaces runs of characters outside ``[a-z0-9]`` with a single dash,
    strips leading/trailing dashes and truncates to ``max_length``. Returns
    ``"project"`` when nothing usable remains.
    """
    slug = _NON_SLUG_CHARS.sub("-", value.lower()).strip("-")
    slug = slug[:max_length].rstrip("-")
    return slug or DEFAULT_SLUG


def is_valid_slug(slug: str) -> bool:
    """True if ``slug`` matches ``^[a-z0-9]+(?:-[a-z0-9]+)*$`` and fits the column."""
    return len(slug) <= SLUG_MAX_LENGTH and SLUG_PATTERN.fullmatch(slug) is not None


def slug_with_suffix(base: str, n: int) -> str:
    """Return ``base-n`` truncated so the result never exceeds ``SLUG_MAX_LENGTH``."""
    suffix = f"-{n}"
    return base[: SLUG_MAX_LENGTH - len(suffix)].rstrip("-") + suffix


def generate_unique_slug(db: Session, text: str) -> str:
    """Slugify ``text`` and append ``-2``, ``-3``... until no project uses it."""
    base = slugify(text)
    taken = set(
        db.scalars(
            select(Project.slug).where((Project.slug == base) | (Project.slug.like(f"{base}-%")))
        )
    )
    if base not in taken:
        return base
    n = 2
    while True:
        candidate = slug_with_suffix(base, n)
        # A candidate built from a truncated base is not covered by the LIKE query above.
        covered = candidate.startswith(f"{base}-")
        if candidate not in taken and (covered or not _slug_exists(db, candidate)):
            return candidate
        n += 1


def _slug_exists(db: Session, slug: str, exclude_id: int | None = None) -> bool:
    """True if any project (other than ``exclude_id``) already uses ``slug``."""
    stmt = select(Project.id).where(Project.slug == slug)
    if exclude_id is not None:
        stmt = stmt.where(Project.id != exclude_id)
    return db.scalar(stmt.limit(1)) is not None


def _validate_custom_slug(db: Session, slug: str, exclude_id: int | None = None) -> str:
    """
    Validate a user-supplied slug.

    Raises:
        BadRequestError: invalid format.
        ConflictError: already used by another project.
    """
    if not is_valid_slug(slug):
        raise BadRequestError(
            "Invalid slug: use lowercase letters, digits and single dashes (e.g. 'my-app')"
        )
    if _slug_exists(db, slug, exclude_id):
        raise ConflictError("Slug is already taken")
    return slug


def _feedback_counts_subquery() -> Subquery:
    """Grouped feedback counts per project (one row per project with feedback)."""
    return (
        select(Feedback.project_id, func.count(Feedback.id).label("feedback_count"))
        .group_by(Feedback.project_id)
        .subquery()
    )


def count_feedback(db: Session, project_id: int) -> int:
    """Number of feedback items for one project."""
    return db.scalar(select(func.count(Feedback.id)).where(Feedback.project_id == project_id)) or 0


def to_read(
    project: Project,
    feedback_count: int = 0,
    owner_name: str | None = None,
    owner_email: str | None = None,
) -> ProjectRead:
    """
    Build a :class:`ProjectRead` from an ORM project plus its feedback count and owner.

    ``owner_name`` / ``owner_email`` are taken from ``project.user`` when not given (for the
    owner this is an identity-map hit, so no extra query; for an admin viewer it is one
    primary-key lookup). List queries pass them explicitly from a ``JOIN users``.
    """
    if owner_name is None or owner_email is None:
        owner = project.user
        owner_name = owner.full_name if owner_name is None else owner_name
        owner_email = owner.email if owner_email is None else owner_email
    return ProjectRead(
        id=project.id,
        user_id=project.user_id,
        owner_name=owner_name,
        owner_email=owner_email,
        name=project.name,
        slug=project.slug,
        description=project.description,
        is_active=project.is_active,
        feedback_count=feedback_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def list_projects(db: Session, user: User, scope: ProjectScope = "mine") -> list[ProjectRead]:
    """
    List projects (newest first) with feedback counts and owner info in a single query.

    Args:
        db: Database session
        user: The authenticated caller
        scope: ``"mine"`` (only ``user``'s projects) or ``"all"`` (every project; admins only)

    Raises:
        ForbiddenError: ``scope="all"`` requested by a non-admin.
    """
    if scope == "all" and not user.is_admin:
        raise ForbiddenError("Only admins can view all projects")
    counts = _feedback_counts_subquery()
    stmt = (
        select(Project, func.coalesce(counts.c.feedback_count, 0), User.full_name, User.email)
        .join(User, User.id == Project.user_id)
        .outerjoin(counts, counts.c.project_id == Project.id)
        .order_by(Project.created_at.desc(), Project.id.desc())
    )
    if scope == "mine":
        stmt = stmt.where(Project.user_id == user.id)
    rows = db.execute(stmt).all()
    return [
        to_read(project, int(count), owner_name, owner_email)
        for project, count, owner_name, owner_email in rows
    ]


def _commit_project(db: Session, project: Project) -> None:
    """Commit, mapping a unique-slug race to 409."""
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Slug is already taken") from exc
    db.refresh(project)


def create_project(db: Session, user: User, data: ProjectCreate) -> Project:
    """Create a project for ``user``; auto-generates a unique slug when none is given."""
    if data.slug:
        slug = _validate_custom_slug(db, data.slug)
    else:
        slug = generate_unique_slug(db, data.name)
    project = Project(
        user_id=user.id,
        name=data.name,
        slug=slug,
        description=data.description or None,
    )
    db.add(project)
    _commit_project(db, project)
    logger.info("User id=%s created project id=%s slug=%s", user.id, project.id, project.slug)
    return project


def update_project(db: Session, project: Project, data: ProjectUpdate) -> Project:
    """Apply the fields present in ``data`` to ``project`` and commit."""
    fields = data.model_dump(exclude_unset=True)
    if fields.get("name") is not None:
        project.name = fields["name"]
    if "description" in fields:
        project.description = fields["description"] or None
    if "slug" in fields and fields["slug"] is not None and fields["slug"] != project.slug:
        project.slug = _validate_custom_slug(db, fields["slug"], exclude_id=project.id)
    if fields.get("is_active") is not None:
        project.is_active = fields["is_active"]
    _commit_project(db, project)
    return project


def delete_project(db: Session, project: Project) -> None:
    """Hard-delete a project (feedback and tags cascade in the database)."""
    project_id = project.id
    db.delete(project)
    db.commit()
    logger.info("Deleted project id=%s", project_id)
