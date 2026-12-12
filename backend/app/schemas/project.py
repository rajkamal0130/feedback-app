"""Project request/response schemas."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints

from app.schemas.common import ORMModel

ProjectName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
ProjectDescription = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
# Format (``^[a-z0-9]+(?:-[a-z0-9]+)*$``) is checked in the service so it can return 400.
ProjectSlug = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=120)
]


class ProjectCreate(BaseModel):
    """Payload for ``POST /projects``. ``slug`` is auto-generated from ``name`` when omitted."""

    name: ProjectName
    description: ProjectDescription | None = None
    slug: ProjectSlug | None = None


class ProjectUpdate(BaseModel):
    """Payload for ``PUT /projects/{id}``. Only fields that are sent are changed."""

    name: ProjectName | None = None
    description: ProjectDescription | None = None
    slug: ProjectSlug | None = None
    is_active: bool | None = None


class ProjectRead(ORMModel):
    """A project as returned to its owner (or, read-only, to an admin)."""

    id: int
    user_id: int
    owner_name: str
    owner_email: str
    name: str
    slug: str
    description: str | None
    is_active: bool
    feedback_count: int = 0
    created_at: datetime
    updated_at: datetime


class PublicProjectRead(ORMModel):
    """Minimal public project info used by the public feedback form."""

    name: str
    slug: str
    description: str | None
