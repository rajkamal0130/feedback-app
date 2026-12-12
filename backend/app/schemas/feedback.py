"""Feedback request/response schemas and list-filter query parameters."""

from dataclasses import dataclass
from datetime import date, datetime
from typing import Annotated

from fastapi import Depends, Query
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.enums import FeedbackCategory, FeedbackSource, FeedbackStatus
from app.schemas.common import ORMModel
from app.schemas.tag import TagRead


def clean_text(value: object) -> object:
    """Strip NUL characters and surrounding whitespace from string input.

    Text is stored as plain text (React escapes on render), so no HTML escaping here.
    """
    if isinstance(value, str):
        return value.replace("\x00", "").strip()
    return value


def clean_optional_text(value: object) -> object:
    """Like :func:`clean_text` but maps blank strings to ``None``."""
    cleaned = clean_text(value)
    if isinstance(cleaned, str) and cleaned == "":
        return None
    return cleaned


class FeedbackCreate(BaseModel):
    """Body for public form submissions and manual feedback creation."""

    title: str = Field(..., min_length=1, max_length=200)
    message: str = Field(..., min_length=1, max_length=5000)
    category: FeedbackCategory = FeedbackCategory.other
    rating: int | None = Field(None, ge=1, le=5)
    submitter_name: str | None = Field(None, max_length=100)
    submitter_email: EmailStr | None = None

    @field_validator("title", "message", mode="before")
    @classmethod
    def _clean_required(cls, value: object) -> object:
        """Trim required text fields and drop NUL characters."""
        return clean_text(value)

    @field_validator("submitter_name", "submitter_email", mode="before")
    @classmethod
    def _clean_optional(cls, value: object) -> object:
        """Trim optional text fields; blank values become ``None``."""
        return clean_optional_text(value)

    @field_validator("category", mode="before")
    @classmethod
    def _default_category(cls, value: object) -> object:
        """Treat ``null`` category as the default ``other``."""
        return FeedbackCategory.other if value is None else value


class PublicFeedbackCreate(FeedbackCreate):
    """Public form body. ``website`` is a honeypot field that humans leave empty."""

    website: str | None = Field(None, max_length=500)


PUBLIC_FEEDBACK_THANKS = "Thanks for your feedback!"


class PublicFeedbackResponse(BaseModel):
    """Response of the public submit endpoint.

    Deliberately minimal: the anonymous submitter gets no internal ids, status or
    timestamps, and honeypot (dropped) submissions are indistinguishable from real ones.
    """

    message: str = PUBLIC_FEEDBACK_THANKS


class FeedbackUpdate(BaseModel):
    """Body for ``PUT /feedback/{feedback_id}``. Omitted fields are left unchanged."""

    status: FeedbackStatus | None = None
    category: FeedbackCategory | None = None
    tag_ids: list[int] | None = Field(None, max_length=100)


class FeedbackRead(ORMModel):
    """A feedback item with its tags."""

    id: int
    project_id: int
    title: str
    message: str
    category: FeedbackCategory
    rating: int | None
    status: FeedbackStatus
    submitter_name: str | None
    submitter_email: str | None
    source: FeedbackSource
    tags: list[TagRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class FeedbackFilters:
    """Parsed feedback list/export filters."""

    status: FeedbackStatus | None = None
    category: FeedbackCategory | None = None
    rating: int | None = None
    tag_id: int | None = None
    date_from: date | None = None
    date_to: date | None = None
    q: str | None = None


def get_feedback_filters(
    status: FeedbackStatus | None = Query(None, description="Filter by status"),
    category: FeedbackCategory | None = Query(None, description="Filter by category"),
    rating: int | None = Query(None, ge=1, le=5, description="Filter by exact rating"),
    tag_id: int | None = Query(None, ge=1, description="Only feedback with this tag"),
    date_from: date | None = Query(None, alias="from", description="Created on/after (date)"),
    date_to: date | None = Query(None, alias="to", description="Created on/before (date)"),
    q: str | None = Query(None, max_length=200, description="Search title/message"),
) -> FeedbackFilters:
    """FastAPI dependency parsing feedback filter query parameters."""
    search = clean_optional_text(q)
    return FeedbackFilters(
        status=status,
        category=category,
        rating=rating,
        tag_id=tag_id,
        date_from=date_from,
        date_to=date_to,
        q=search if isinstance(search, str) else None,
    )


# Annotated shortcut for router signatures (mirrors ``PaginationParams``).
FeedbackFilterParams = Annotated[FeedbackFilters, Depends(get_feedback_filters)]
