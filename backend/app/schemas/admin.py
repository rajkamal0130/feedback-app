"""Schemas for the admin module."""

from pydantic import BaseModel

from app.schemas.common import TrendPoint


class AdminStats(BaseModel):
    """Platform-wide totals and signups per day (last 30 days, zero-filled)."""

    total_users: int
    total_projects: int
    total_feedback: int
    signups_per_day: list[TrendPoint]


class AdminUserUpdate(BaseModel):
    """Partial update of a user's account flags by an admin."""

    is_active: bool | None = None
    is_admin: bool | None = None
