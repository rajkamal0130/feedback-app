"""User response schemas."""

from datetime import datetime

from app.schemas.common import ORMModel


class UserRead(ORMModel):
    """Public representation of a user (never includes the password hash)."""

    id: int
    email: str
    full_name: str
    is_active: bool
    is_verified: bool
    is_admin: bool
    created_at: datetime
    updated_at: datetime
