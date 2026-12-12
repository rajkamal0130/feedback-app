"""Admin user management: search/list users and change their active/admin flags."""

import logging

from sqlalchemy import ColumnElement, func, select, update
from sqlalchemy.orm import Session

from app.exceptions import BadRequestError, NotFoundError
from app.models import RefreshToken, User
from app.schemas.admin import AdminUserUpdate
from app.services.query_utils import LIKE_ESCAPE_CHAR, escape_like

logger = logging.getLogger(__name__)

LAST_ADMIN_MESSAGE = "Cannot remove the last active admin"


def list_users(db: Session, q: str | None, offset: int, limit: int) -> tuple[list[User], int]:
    """
    Users matching ``q`` (email/full_name ILIKE, wildcards escaped), newest first.

    Args:
        db: Database session
        q: Optional search term
        offset: Rows to skip
        limit: Page size

    Returns:
        ``(users, total)`` where ``total`` counts all matches.
    """
    conditions: list[ColumnElement[bool]] = []
    if q and q.strip():
        pattern = f"%{escape_like(q.strip())}%"
        conditions.append(
            User.email.ilike(pattern, escape=LIKE_ESCAPE_CHAR)
            | User.full_name.ilike(pattern, escape=LIKE_ESCAPE_CHAR)
        )
    total = db.scalar(select(func.count(User.id)).where(*conditions)) or 0
    users = db.scalars(
        select(User)
        .where(*conditions)
        .order_by(User.created_at.desc(), User.id.desc())
        .offset(offset)
        .limit(limit)
    ).all()
    return list(users), int(total)


def _ensure_other_active_admin(db: Session, user: User) -> None:
    """
    Refuse to demote/deactivate ``user`` if no other active admin would remain.

    The active admin rows are locked (``SELECT ... FOR UPDATE``, in id order) so two
    concurrent requests cannot each remove "one of two" admins and leave none.

    Raises:
        BadRequestError: if ``user`` is the last active admin.
    """
    active_admin_ids = db.scalars(
        select(User.id)
        .where(User.is_admin.is_(True), User.is_active.is_(True))
        .order_by(User.id)
        .with_for_update()
    ).all()
    if not set(active_admin_ids) - {user.id}:
        raise BadRequestError(LAST_ADMIN_MESSAGE)


def update_user(db: Session, admin: User, user_id: int, data: AdminUserUpdate) -> User:
    """Set ``is_active`` / ``is_admin`` on a user.

    Deactivating a user revokes all of their refresh tokens.

    Raises:
        NotFoundError: if the user does not exist.
        BadRequestError: if an admin tries to deactivate or demote themselves, or the change
            would leave no active admin.
    """
    user = db.get(User, user_id)
    if user is None:
        raise NotFoundError("User not found")
    if user.id == admin.id and (data.is_active is False or data.is_admin is False):
        raise BadRequestError("You cannot deactivate or demote yourself")
    removes_admin = (
        user.is_admin and user.is_active and (data.is_admin is False or data.is_active is False)
    )
    if removes_admin:
        try:
            _ensure_other_active_admin(db, user)
        except BadRequestError:
            db.rollback()  # release the row locks
            raise
    if data.is_admin is not None:
        user.is_admin = data.is_admin
    if data.is_active is not None:
        user.is_active = data.is_active
        if not data.is_active:
            db.execute(
                update(RefreshToken)
                .where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))
                .values(revoked=True)
            )
    db.commit()
    db.refresh(user)
    logger.info(
        "Admin %s updated user %s (is_active=%s, is_admin=%s)",
        admin.id,
        user.id,
        user.is_active,
        user.is_admin,
    )
    return user
