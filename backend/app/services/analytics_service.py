"""Analytics, dashboard and admin-stats aggregation (admin user management: admin_service).

All aggregation happens in SQL (``COUNT``, ``AVG``, ``GROUP BY``, ``date_trunc``); Python
only zero-fills the (small) grouped result sets. Pure helpers (date-range resolution,
bucket zero-fill, percent change) are standalone functions so they can be
unit-tested without a database.
"""

import logging
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any, Literal

from sqlalchemy import ColumnElement, Select, func, literal_column, select
from sqlalchemy.orm import Session, selectinload

from app.exceptions import BadRequestError, ForbiddenError
from app.models import (
    Feedback,
    FeedbackCategory,
    FeedbackStatus,
    Project,
    Tag,
    User,
    feedback_tags,
)
from app.schemas.admin import AdminStats
from app.schemas.analytics import AnalyticsSummary, DashboardOverview
from app.schemas.common import ChartPoint, TrendPoint
from app.schemas.feedback import FeedbackRead

logger = logging.getLogger(__name__)

TrendInterval = Literal["day", "week", "month"]
BreakdownBy = Literal["category", "status", "rating"]
OverviewScope = Literal["mine", "all"]

DEFAULT_RANGE_DAYS = 30
MAX_RANGE_DAYS = 366
TOP_TAGS_LIMIT = 10
RECENT_FEEDBACK_LIMIT = 10
RESOLVED_STATUSES = (FeedbackStatus.done, FeedbackStatus.closed)
_VALID_INTERVALS: frozenset[str] = frozenset({"day", "week", "month"})


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class DateRange:
    """An inclusive range of UTC calendar dates."""

    start: date
    end: date

    @property
    def days(self) -> int:
        """Number of calendar days in the range (inclusive)."""
        return (self.end - self.start).days + 1

    @property
    def start_dt(self) -> datetime:
        """Inclusive lower bound as an aware UTC datetime (start of ``start``)."""
        return datetime.combine(self.start, time.min, tzinfo=UTC)

    @property
    def end_dt(self) -> datetime:
        """Exclusive upper bound as an aware UTC datetime (start of the day after ``end``)."""
        return datetime.combine(self.end + timedelta(days=1), time.min, tzinfo=UTC)

    def previous(self) -> "DateRange":
        """The period of equal length immediately preceding this one."""
        prev_end = self.start - timedelta(days=1)
        return DateRange(start=prev_end - timedelta(days=self.days - 1), end=prev_end)


def utc_today() -> date:
    """Today's date in UTC."""
    return datetime.now(UTC).date()


def resolve_date_range(
    date_from: date | None, date_to: date | None, today: date | None = None
) -> DateRange:
    """Resolve optional ``from``/``to`` query params into a validated :class:`DateRange`.

    Defaults to the last 30 days ending today (UTC); ``to`` is inclusive.

    Raises:
        BadRequestError: if ``from`` > ``to`` or the range spans more than 366 days.
    """
    end = date_to or today or utc_today()
    start = date_from or end - timedelta(days=DEFAULT_RANGE_DAYS - 1)
    if start > end:
        raise BadRequestError("'from' must be on or before 'to'")
    rng = DateRange(start=start, end=end)
    if rng.days > MAX_RANGE_DAYS:
        raise BadRequestError(f"Date range cannot exceed {MAX_RANGE_DAYS} days")
    return rng


def bucket_start(day: date, interval: TrendInterval) -> date:
    """Align ``day`` to the start of its bucket, matching Postgres ``date_trunc``.

    Weeks start on Monday (ISO), months on the 1st.
    """
    if interval == "day":
        return day
    if interval == "week":
        return day - timedelta(days=day.weekday())
    return day.replace(day=1)


def next_bucket(day: date, interval: TrendInterval) -> date:
    """Return the start of the bucket following the one starting at ``day``."""
    if interval == "day":
        return day + timedelta(days=1)
    if interval == "week":
        return day + timedelta(days=7)
    if day.month == 12:
        return date(day.year + 1, 1, 1)
    return date(day.year, day.month + 1, 1)


def zero_fill(counts: dict[date, int], rng: DateRange, interval: TrendInterval) -> list[TrendPoint]:
    """Produce one point per bucket across ``rng`` (in order), using 0 for missing buckets."""
    points: list[TrendPoint] = []
    current = bucket_start(rng.start, interval)
    while current <= rng.end:
        points.append(TrendPoint(date=current, count=counts.get(current, 0)))
        current = next_bucket(current, interval)
    return points


def pct_change(current: float | None, previous: float | None) -> float | None:
    """Percent change from ``previous`` to ``current`` rounded to 1dp.

    Returns ``None`` when either value is missing or ``previous`` is 0.
    """
    if current is None or previous is None or previous == 0:
        return None
    return round((current - previous) / previous * 100, 1)


def _to_date(value: Any) -> date:
    """Normalise a ``date_trunc`` result (datetime or date) to a ``date``."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raise TypeError(f"Unexpected bucket value: {value!r}")


# ---------------------------------------------------------------------------
# Query builders (pure: build SQL, don't execute)
# ---------------------------------------------------------------------------


def utc_bucket(column: Any, interval: TrendInterval) -> ColumnElement[Any]:
    """``date_trunc('<interval>', timezone('UTC', column))`` for a timestamptz column.

    The interval is rendered as a SQL literal (it is validated against a fixed set) so the
    SELECT and GROUP BY expressions are textually identical for Postgres.
    """
    if interval not in _VALID_INTERVALS:
        raise ValueError(f"Invalid interval: {interval}")
    return func.date_trunc(literal_column(f"'{interval}'"), func.timezone("UTC", column))


def _in_range(rng: DateRange) -> list[ColumnElement[bool]]:
    """WHERE clauses restricting feedback to ``rng``."""
    return [Feedback.created_at >= rng.start_dt, Feedback.created_at < rng.end_dt]


def build_trend_query(project_id: int, rng: DateRange, interval: TrendInterval) -> Select:
    """Grouped count of a project's feedback per time bucket within ``rng``."""
    bucket = utc_bucket(Feedback.created_at, interval).label("bucket")
    return (
        select(bucket, func.count(Feedback.id).label("count"))
        .where(Feedback.project_id == project_id, *_in_range(rng))
        .group_by(bucket)
        .order_by(bucket)
    )


def build_breakdown_query(project_id: int, rng: DateRange, by: BreakdownBy) -> Select:
    """Grouped count of a project's feedback by category, status or rating within ``rng``."""
    column: Any = {
        "category": Feedback.category,
        "status": Feedback.status,
        "rating": Feedback.rating,
    }[by]
    stmt = select(column, func.count(Feedback.id).label("count")).where(
        Feedback.project_id == project_id, *_in_range(rng)
    )
    if by == "rating":
        stmt = stmt.where(Feedback.rating.is_not(None))
    return stmt.group_by(column)


def build_top_tags_query(project_id: int, rng: DateRange) -> Select:
    """Top tags by number of feedback items in ``rng``."""
    count = func.count(feedback_tags.c.feedback_id).label("count")
    return (
        select(Tag.name, count)
        .join(feedback_tags, feedback_tags.c.tag_id == Tag.id)
        .join(Feedback, Feedback.id == feedback_tags.c.feedback_id)
        .where(Tag.project_id == project_id, Feedback.project_id == project_id, *_in_range(rng))
        .group_by(Tag.id, Tag.name)
        .order_by(count.desc(), Tag.name)
        .limit(TOP_TAGS_LIMIT)
    )


# ---------------------------------------------------------------------------
# Project analytics
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _PeriodStats:
    count: int
    avg_rating: float | None
    resolved_pct: float


def _period_stats(db: Session, project_id: int, rng: DateRange) -> _PeriodStats:
    """Count, average rating and resolved share for one period (single SQL query)."""
    stmt = select(
        func.count(Feedback.id),
        func.avg(Feedback.rating),
        func.count(Feedback.id).filter(Feedback.status.in_(RESOLVED_STATUSES)),
    ).where(Feedback.project_id == project_id, *_in_range(rng))
    count, avg, resolved = db.execute(stmt).one()
    count = int(count or 0)
    resolved_pct = round(int(resolved or 0) / count * 100, 1) if count else 0.0
    avg_rating = round(float(avg), 2) if avg is not None else None
    return _PeriodStats(count=count, avg_rating=avg_rating, resolved_pct=resolved_pct)


def get_summary(db: Session, project_id: int, rng: DateRange) -> AnalyticsSummary:
    """Headline numbers for a project with percent change vs the previous period."""
    total = db.scalar(select(func.count(Feedback.id)).where(Feedback.project_id == project_id))
    current = _period_stats(db, project_id, rng)
    previous = _period_stats(db, project_id, rng.previous())
    return AnalyticsSummary(
        total=int(total or 0),
        new_in_period=current.count,
        avg_rating=current.avg_rating,
        resolved_pct=current.resolved_pct,
        new_in_period_change=pct_change(current.count, previous.count),
        avg_rating_change=pct_change(current.avg_rating, previous.avg_rating),
        resolved_pct_change=pct_change(current.resolved_pct, previous.resolved_pct),
    )


def get_trend(
    db: Session, project_id: int, rng: DateRange, interval: TrendInterval
) -> list[TrendPoint]:
    """Zero-filled feedback counts per day/week/month across ``rng``."""
    rows = db.execute(build_trend_query(project_id, rng, interval)).all()
    counts = {_to_date(bucket): int(count) for bucket, count in rows}
    return zero_fill(counts, rng, interval)


def _labelled(labels: Iterable[str], counts: dict[str, int]) -> list[ChartPoint]:
    """ChartPoints for ``labels`` in order, with 0 for missing labels."""
    return [ChartPoint(label=label, value=counts.get(label, 0)) for label in labels]


def get_breakdown(
    db: Session, project_id: int, rng: DateRange, by: BreakdownBy
) -> list[ChartPoint]:
    """Counts by category/status (every enum value, in enum order) or rating ("1".."5")."""
    rows = db.execute(build_breakdown_query(project_id, rng, by)).all()
    counts = {str(getattr(key, "value", key)): int(count) for key, count in rows}
    if by == "category":
        return _labelled((c.value for c in FeedbackCategory), counts)
    if by == "status":
        return _labelled((s.value for s in FeedbackStatus), counts)
    return _labelled((str(r) for r in range(1, 6)), counts)


def get_top_tags(db: Session, project_id: int, rng: DateRange) -> list[ChartPoint]:
    """Top 10 tags by feedback count within ``rng``."""
    rows = db.execute(build_top_tags_query(project_id, rng)).all()
    return [ChartPoint(label=name, value=int(count)) for name, count in rows]


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


def get_overview(db: Session, user: User, scope: OverviewScope = "mine") -> DashboardOverview:
    """
    Cross-project totals plus the 10 newest feedback items.

    Args:
        db: Database session
        user: The authenticated caller
        scope: ``"mine"`` (only ``user``'s projects) or ``"all"`` (every project; admins only)

    Raises:
        ForbiddenError: ``scope="all"`` requested by a non-admin.
    """
    if scope == "all" and not user.is_admin:
        raise ForbiddenError("Only admins can view all projects")
    project_filter: list[ColumnElement[bool]] = []
    feedback_filter: list[ColumnElement[bool]] = []
    if scope == "mine":
        owned_ids = select(Project.id).where(Project.user_id == user.id).scalar_subquery()
        project_filter.append(Project.user_id == user.id)
        feedback_filter.append(Feedback.project_id.in_(owned_ids))
    total_projects = db.scalar(select(func.count(Project.id)).where(*project_filter))
    since = datetime.now(UTC) - timedelta(days=DEFAULT_RANGE_DAYS)
    total_feedback, new_feedback, avg = db.execute(
        select(
            func.count(Feedback.id),
            func.count(Feedback.id).filter(Feedback.created_at >= since),
            func.avg(Feedback.rating),
        ).where(*feedback_filter)
    ).one()
    recent = db.scalars(
        select(Feedback)
        .where(*feedback_filter)
        .options(selectinload(Feedback.tags))
        .order_by(Feedback.created_at.desc(), Feedback.id.desc())
        .limit(RECENT_FEEDBACK_LIMIT)
    ).all()
    return DashboardOverview(
        total_projects=int(total_projects or 0),
        total_feedback=int(total_feedback or 0),
        new_feedback=int(new_feedback or 0),
        avg_rating=round(float(avg), 2) if avg is not None else None,
        recent_feedback=[FeedbackRead.model_validate(fb) for fb in recent],
    )


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------


def build_signups_query(rng: DateRange) -> Select:
    """Grouped count of user signups per UTC day within ``rng``."""
    bucket = utc_bucket(User.created_at, "day").label("bucket")
    return (
        select(bucket, func.count(User.id).label("count"))
        .where(User.created_at >= rng.start_dt, User.created_at < rng.end_dt)
        .group_by(bucket)
        .order_by(bucket)
    )


def get_admin_stats(db: Session, today: date | None = None) -> AdminStats:
    """Platform totals plus signups per day over the last 30 days (zero-filled)."""
    rng = resolve_date_range(None, None, today=today)
    rows = db.execute(build_signups_query(rng)).all()
    counts = {_to_date(bucket): int(count) for bucket, count in rows}
    return AdminStats(
        total_users=int(db.scalar(select(func.count(User.id))) or 0),
        total_projects=int(db.scalar(select(func.count(Project.id))) or 0),
        total_feedback=int(db.scalar(select(func.count(Feedback.id))) or 0),
        signups_per_day=zero_fill(counts, rng, "day"),
    )
