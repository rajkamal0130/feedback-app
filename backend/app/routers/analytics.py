"""Per-project analytics endpoints (summary, trend, breakdown, top tags)."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.dependencies import CurrentUser, DbSession
from app.schemas.analytics import AnalyticsSummary
from app.schemas.common import ChartPoint, TrendPoint
from app.services import analytics_service
from app.services.analytics_service import BreakdownBy, DateRange, TrendInterval
from app.services.ownership import get_owned_project

router = APIRouter(prefix="", tags=["analytics"])

FromQuery = Annotated[
    date | None, Query(alias="from", description="Start date (inclusive, YYYY-MM-DD)")
]
ToQuery = Annotated[date | None, Query(alias="to", description="End date (inclusive, YYYY-MM-DD)")]


def _range(date_from: date | None, date_to: date | None) -> DateRange:
    """Validate the optional ``from``/``to`` params (defaults: last 30 days)."""
    return analytics_service.resolve_date_range(date_from, date_to)


@router.get("/projects/{project_id}/analytics/summary", response_model=AnalyticsSummary)
def get_summary(
    project_id: int,
    db: DbSession,
    current_user: CurrentUser,
    date_from: FromQuery = None,
    date_to: ToQuery = None,
) -> AnalyticsSummary:
    """Total, new in period, average rating and resolved % with change vs previous period."""
    rng = _range(date_from, date_to)
    project = get_owned_project(db, project_id, current_user, access="read")
    return analytics_service.get_summary(db, project.id, rng)


@router.get("/projects/{project_id}/analytics/trend", response_model=list[TrendPoint])
def get_trend(
    project_id: int,
    db: DbSession,
    current_user: CurrentUser,
    interval: TrendInterval = "day",
    date_from: FromQuery = None,
    date_to: ToQuery = None,
) -> list[TrendPoint]:
    """Zero-filled feedback volume per day/week/month."""
    rng = _range(date_from, date_to)
    project = get_owned_project(db, project_id, current_user, access="read")
    return analytics_service.get_trend(db, project.id, rng, interval)


@router.get("/projects/{project_id}/analytics/breakdown", response_model=list[ChartPoint])
def get_breakdown(
    project_id: int,
    db: DbSession,
    current_user: CurrentUser,
    by: BreakdownBy,
    date_from: FromQuery = None,
    date_to: ToQuery = None,
) -> list[ChartPoint]:
    """Feedback counts by category, status or rating."""
    rng = _range(date_from, date_to)
    project = get_owned_project(db, project_id, current_user, access="read")
    return analytics_service.get_breakdown(db, project.id, rng, by)


@router.get("/projects/{project_id}/analytics/top-tags", response_model=list[ChartPoint])
def get_top_tags(
    project_id: int,
    db: DbSession,
    current_user: CurrentUser,
    date_from: FromQuery = None,
    date_to: ToQuery = None,
) -> list[ChartPoint]:
    """Top 10 tags by number of feedback items in the range."""
    rng = _range(date_from, date_to)
    project = get_owned_project(db, project_id, current_user, access="read")
    return analytics_service.get_top_tags(db, project.id, rng)
