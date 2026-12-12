"""Response schemas for the analytics and dashboard modules."""

from pydantic import BaseModel

from app.schemas.feedback import FeedbackRead


class AnalyticsSummary(BaseModel):
    """Headline numbers for one project over a date range.

    ``*_change`` fields are percent changes versus the previous period of equal
    length, or ``None`` when the previous value is zero/unknown.
    """

    total: int
    new_in_period: int
    avg_rating: float | None
    resolved_pct: float
    new_in_period_change: float | None
    avg_rating_change: float | None
    resolved_pct_change: float | None


class DashboardOverview(BaseModel):
    """Cross-project totals for the signed-in user plus the newest feedback."""

    total_projects: int
    total_feedback: int
    new_feedback: int
    avg_rating: float | None
    recent_feedback: list[FeedbackRead]
