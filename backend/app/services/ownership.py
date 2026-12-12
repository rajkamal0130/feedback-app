"""Shared ownership helpers used by every project-scoped module.

Access rules (``access`` keyword on every helper):

* the project owner may read and write;
* an admin who is not the owner may only **read** (``access="read"``); a write attempt
  raises :class:`ForbiddenError` (403) with :data:`ADMIN_READ_ONLY_DETAIL`;
* anyone else gets :class:`NotFoundError` (404) so the resource's existence is not leaked.
"""

from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.exceptions import ForbiddenError, NotFoundError
from app.models import Feedback, Project, Tag, User

Access = Literal["read", "write"]

ADMIN_READ_ONLY_DETAIL = "Admins have read-only access to other users' projects"


def check_access(owner_id: int, user: User, access: Access, not_found_detail: str) -> None:
    """
    Enforce the owner / read-only-admin rules for a resource owned by ``owner_id``.

    Args:
        owner_id: ``user_id`` of the project that owns the resource
        user: The authenticated caller
        access: ``"read"`` or ``"write"``
        not_found_detail: Message of the 404 raised for non-owner non-admins

    Raises:
        ForbiddenError: a non-owner admin attempts a write.
        NotFoundError: a non-owner non-admin attempts any access.
    """
    if owner_id == user.id:
        return
    if user.is_admin:
        if access == "read":
            return
        raise ForbiddenError(ADMIN_READ_ONLY_DETAIL)
    raise NotFoundError(not_found_detail)


def get_owned_project(
    db: Session, project_id: int, user: User, *, access: Access = "write"
) -> Project:
    """
    Return the project if ``user`` may access it with the requested ``access`` level.

    Raises:
        NotFoundError: missing, or not owned and the caller is not an admin.
        ForbiddenError: a non-owner admin requested ``"write"`` access.
    """
    project = db.scalar(select(Project).where(Project.id == project_id))
    if project is None:
        raise NotFoundError("Project not found")
    check_access(project.user_id, user, access, "Project not found")
    return project


def get_owned_feedback(
    db: Session, feedback_id: int, user: User, *, access: Access = "write"
) -> Feedback:
    """
    Return the feedback item if ``user`` may access its project with ``access``.

    Raises:
        NotFoundError: missing, or not owned and the caller is not an admin.
        ForbiddenError: a non-owner admin requested ``"write"`` access.
    """
    row = db.execute(
        select(Feedback, Project.user_id)
        .join(Project, Feedback.project_id == Project.id)
        .where(Feedback.id == feedback_id)
    ).first()
    if row is None:
        raise NotFoundError("Feedback not found")
    feedback, owner_id = row
    check_access(owner_id, user, access, "Feedback not found")
    return feedback


def get_owned_tag(db: Session, tag_id: int, user: User, *, access: Access = "write") -> Tag:
    """
    Return the tag if ``user`` may access its project with ``access``.

    Raises:
        NotFoundError: missing, or not owned and the caller is not an admin.
        ForbiddenError: a non-owner admin requested ``"write"`` access.
    """
    row = db.execute(
        select(Tag, Project.user_id)
        .join(Project, Tag.project_id == Project.id)
        .where(Tag.id == tag_id)
    ).first()
    if row is None:
        raise NotFoundError("Tag not found")
    tag, owner_id = row
    check_access(owner_id, user, access, "Tag not found")
    return tag
