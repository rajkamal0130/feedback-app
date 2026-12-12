"""Tag request/response schemas."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

from app.schemas.common import ORMModel

DEFAULT_TAG_COLOR = "#6366f1"


class TagCreate(BaseModel):
    """Body for ``POST /projects/{project_id}/tags``."""

    name: str = Field(..., min_length=1, max_length=50)
    color: str = Field(DEFAULT_TAG_COLOR, pattern=r"^#[0-9a-fA-F]{6}$")

    @field_validator("name", mode="before")
    @classmethod
    def _clean_name(cls, value: object) -> object:
        """Strip NUL characters and surrounding whitespace from the name."""
        if isinstance(value, str):
            return value.replace("\x00", "").strip()
        return value

    @field_validator("color", mode="before")
    @classmethod
    def _clean_color(cls, value: object) -> object:
        """Trim the colour and treat an empty value as the default colour."""
        if value is None:
            return DEFAULT_TAG_COLOR
        if isinstance(value, str):
            stripped = value.strip()
            return stripped or DEFAULT_TAG_COLOR
        return value

    @field_validator("color")
    @classmethod
    def _lower_color(cls, value: str) -> str:
        """Normalise hex colours to lowercase."""
        return value.lower()


class TagRead(ORMModel):
    """A project-scoped tag."""

    id: int
    project_id: int
    name: str
    color: str
    created_at: datetime
    updated_at: datetime
