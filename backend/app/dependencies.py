"""Shared FastAPI dependencies: DB session, current user, admin guard, pagination."""

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.auth.security import decode_access_token
from app.database import get_db
from app.exceptions import ForbiddenError, UnauthorizedError
from app.models.user import User

__all__ = [
    "get_db",
    "get_current_user",
    "get_current_admin",
    "Pagination",
    "DbSession",
    "CurrentUser",
    "CurrentAdmin",
    "PaginationParams",
]

# auto_error=False so we raise our own 401 (FastAPI's default is 403 for a missing header).
bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resolve the authenticated, active user from the ``Authorization: Bearer`` header.

    Raises:
        UnauthorizedError: missing/invalid/expired token, unknown or inactive user.
    """
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Not authenticated")
    payload = decode_access_token(credentials.credentials)
    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError) as exc:
        raise UnauthorizedError("Invalid token subject") from exc
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive")
    return user


def get_current_admin(current_user: User = Depends(get_current_user)) -> User:
    """Require the current user to be an admin.

    Raises:
        ForbiddenError: if the user is not an admin.
    """
    if not current_user.is_admin:
        raise ForbiddenError("Admin privileges required")
    return current_user


@dataclass(frozen=True)
class Pagination:
    """Page-number pagination parameters (``?page=1&page_size=20``)."""

    page: int
    page_size: int

    @property
    def offset(self) -> int:
        """Row offset for SQL ``OFFSET``."""
        return (self.page - 1) * self.page_size

    @property
    def limit(self) -> int:
        """Row count for SQL ``LIMIT``."""
        return self.page_size


def get_pagination(
    page: int = Query(1, ge=1, description="1-based page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page (1-100)"),
) -> Pagination:
    """Parse and validate pagination query parameters."""
    return Pagination(page=page, page_size=page_size)


# Annotated shortcuts for router signatures.
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[User, Depends(get_current_user)]
CurrentAdmin = Annotated[User, Depends(get_current_admin)]
PaginationParams = Annotated[Pagination, Depends(get_pagination)]
