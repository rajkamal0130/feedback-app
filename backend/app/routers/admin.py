"""Admin endpoints: user management and platform stats (admins only)."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.dependencies import CurrentAdmin, DbSession, PaginationParams
from app.schemas.admin import AdminStats, AdminUserUpdate
from app.schemas.common import Page
from app.schemas.user import UserRead
from app.services import admin_service, analytics_service

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=Page[UserRead])
def list_users(
    db: DbSession,
    admin: CurrentAdmin,
    pagination: PaginationParams,
    q: Annotated[str | None, Query(max_length=255, description="Search email/name")] = None,
) -> Page[UserRead]:
    """List users, newest first, optionally filtered by email/full name."""
    users, total = admin_service.list_users(db, q, pagination.offset, pagination.limit)
    return Page[UserRead](
        items=[UserRead.model_validate(u) for u in users],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


@router.put("/users/{user_id}", response_model=UserRead)
def update_user(
    user_id: int, data: AdminUserUpdate, db: DbSession, admin: CurrentAdmin
) -> UserRead:
    """Activate/deactivate or promote/demote a user (not yourself)."""
    user = admin_service.update_user(db, admin, user_id, data)
    return UserRead.model_validate(user)


@router.get("/stats", response_model=AdminStats)
def get_stats(db: DbSession, admin: CurrentAdmin) -> AdminStats:
    """Platform totals and signups per day for the last 30 days."""
    return analytics_service.get_admin_stats(db)
