"""Shared response schemas."""

from datetime import date

from pydantic import BaseModel, ConfigDict


class Page[T](BaseModel):
    """Paginated list response."""

    items: list[T]
    total: int
    page: int
    page_size: int


class ChartPoint(BaseModel):
    """A labelled value for bar/pie charts."""

    label: str
    value: float


class TrendPoint(BaseModel):
    """A daily count for time-series charts."""

    date: date
    count: int


class MessageResponse(BaseModel):
    """Simple message envelope, e.g. ``{"message": "Logged out"}``."""

    message: str


class ORMModel(BaseModel):
    """Base for response schemas built from SQLAlchemy objects."""

    model_config = ConfigDict(from_attributes=True)
