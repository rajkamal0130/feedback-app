"""DB-free unit tests for the analytics service helpers and query builders."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy.dialects import postgresql
from sqlalchemy.sql import Select

from app.exceptions import BadRequestError
from app.schemas.admin import AdminUserUpdate
from app.services.analytics_service import (
    DateRange,
    bucket_start,
    build_breakdown_query,
    build_signups_query,
    build_top_tags_query,
    build_trend_query,
    next_bucket,
    pct_change,
    resolve_date_range,
    zero_fill,
)
from app.services.query_utils import escape_like


def _sql(stmt: Select) -> str:
    """Compile a statement against the PostgreSQL dialect with literal binds."""
    return str(stmt.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}))


# --- date range -----------------------------------------------------------------


def test_default_range_is_last_30_days() -> None:
    rng = resolve_date_range(None, None, today=date(2026, 3, 31))
    assert rng == DateRange(date(2026, 3, 2), date(2026, 3, 31))
    assert rng.days == 30


def test_only_to_given_defaults_from_30_days_back() -> None:
    rng = resolve_date_range(None, date(2026, 1, 30))
    assert rng.start == date(2026, 1, 1)


def test_only_from_given_ends_today() -> None:
    rng = resolve_date_range(date(2026, 1, 1), None, today=date(2026, 1, 10))
    assert rng == DateRange(date(2026, 1, 1), date(2026, 1, 10))


def test_from_after_to_rejected() -> None:
    with pytest.raises(BadRequestError):
        resolve_date_range(date(2026, 2, 1), date(2026, 1, 1))


def test_range_over_366_days_rejected() -> None:
    resolve_date_range(date(2024, 1, 1), date(2024, 12, 31))  # 366 days (leap year): ok
    with pytest.raises(BadRequestError):
        resolve_date_range(date(2024, 1, 1), date(2025, 1, 1))  # 367 days


def test_range_bounds_are_utc_and_to_inclusive() -> None:
    rng = DateRange(date(2026, 1, 1), date(2026, 1, 31))
    assert rng.start_dt == datetime(2026, 1, 1, tzinfo=UTC)
    assert rng.end_dt == datetime(2026, 2, 1, tzinfo=UTC)


def test_previous_period_has_equal_length() -> None:
    rng = DateRange(date(2026, 3, 1), date(2026, 3, 10))
    prev = rng.previous()
    assert prev == DateRange(date(2026, 2, 19), date(2026, 2, 28))
    assert prev.days == rng.days


# --- buckets / zero fill ----------------------------------------------------------


def test_bucket_start_alignment() -> None:
    wednesday = date(2026, 12, 9)
    assert bucket_start(wednesday, "day") == wednesday
    assert bucket_start(wednesday, "week") == date(2026, 12, 7)  # Monday
    assert bucket_start(wednesday, "month") == date(2026, 12, 1)


def test_next_bucket_month_rolls_year() -> None:
    assert next_bucket(date(2026, 12, 1), "month") == date(2027, 1, 1)
    assert next_bucket(date(2026, 1, 31), "day") == date(2026, 2, 1)
    assert next_bucket(date(2026, 12, 7), "week") == date(2026, 12, 14)


def test_zero_fill_days() -> None:
    rng = DateRange(date(2026, 1, 1), date(2026, 1, 5))
    points = zero_fill({date(2026, 1, 2): 3, date(2026, 1, 5): 1}, rng, "day")
    assert [(p.date, p.count) for p in points] == [
        (date(2026, 1, 1), 0),
        (date(2026, 1, 2), 3),
        (date(2026, 1, 3), 0),
        (date(2026, 1, 4), 0),
        (date(2026, 1, 5), 1),
    ]


def test_zero_fill_weeks_start_monday() -> None:
    rng = DateRange(date(2026, 12, 9), date(2026, 12, 23))  # Wed -> Wed
    points = zero_fill({date(2026, 12, 14): 4}, rng, "week")
    assert [p.date for p in points] == [date(2026, 12, 7), date(2026, 12, 14), date(2026, 12, 21)]
    assert [p.count for p in points] == [0, 4, 0]


def test_zero_fill_months() -> None:
    rng = DateRange(date(2026, 11, 15), date(2027, 2, 1))
    points = zero_fill({}, rng, "month")
    assert [p.date for p in points] == [
        date(2026, 11, 1),
        date(2026, 12, 1),
        date(2027, 1, 1),
        date(2027, 2, 1),
    ]
    assert all(p.count == 0 for p in points)


def test_trend_point_serialises_as_iso_date() -> None:
    points = zero_fill({}, DateRange(date(2026, 1, 1), date(2026, 1, 1)), "day")
    assert points[0].model_dump(mode="json") == {"date": "2026-01-01", "count": 0}


# --- percent change ----------------------------------------------------------------


@pytest.mark.parametrize(
    ("current", "previous", "expected"),
    [
        (15, 10, 50.0),
        (5, 10, -50.0),
        (10, 10, 0.0),
        (4.5, 4.0, 12.5),
        (1, 3, -66.7),
        (10, 0, None),
        (10, None, None),
        (None, 4.0, None),
        (0, 5, -100.0),
    ],
)
def test_pct_change(current: float | None, previous: float | None, expected: float | None) -> None:
    assert pct_change(current, previous) == expected


# --- escape_like -------------------------------------------------------------------


def test_escape_like() -> None:
    assert escape_like("50%_off\\x") == "50\\%\\_off\\\\x"
    assert escape_like("plain") == "plain"


# --- admin schema ------------------------------------------------------------------


def test_admin_user_update_partial() -> None:
    assert AdminUserUpdate().model_dump(exclude_unset=True) == {}
    assert AdminUserUpdate(is_active=False).is_admin is None


# --- compiled SQL ------------------------------------------------------------------

RNG = DateRange(date(2026, 1, 1), date(2026, 1, 31))


@pytest.mark.parametrize("interval", ["day", "week", "month"])
def test_trend_query_uses_date_trunc_and_group_by(interval: str) -> None:
    sql = _sql(build_trend_query(1, RNG, interval))  # type: ignore[arg-type]
    assert f"date_trunc('{interval}', timezone('UTC', feedback.created_at))" in sql
    assert "GROUP BY" in sql
    assert "count(feedback.id)" in sql
    # SELECT and GROUP BY must use the identical bucket expression.
    group_by = sql.split("GROUP BY", 1)[1]
    assert f"date_trunc('{interval}'" in group_by
    assert "feedback.project_id = 1" in sql


def test_trend_query_rejects_unknown_interval() -> None:
    with pytest.raises(ValueError):
        build_trend_query(1, RNG, "year")  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("by", "column"),
    [
        ("category", "feedback.category"),
        ("status", "feedback.status"),
        ("rating", "feedback.rating"),
    ],
)
def test_breakdown_query_groups_by_column(by: str, column: str) -> None:
    sql = _sql(build_breakdown_query(1, RNG, by))  # type: ignore[arg-type]
    assert f"GROUP BY {column}" in sql
    assert "count(feedback.id)" in sql
    assert ("feedback.rating IS NOT NULL" in sql) == (by == "rating")


def test_top_tags_query_groups_orders_and_limits() -> None:
    sql = _sql(build_top_tags_query(1, RNG))
    assert "GROUP BY tags.id, tags.name" in sql
    assert "ORDER BY count DESC" in sql
    assert "LIMIT 10" in sql


def test_signups_query_groups_by_day() -> None:
    sql = _sql(build_signups_query(RNG))
    assert "date_trunc('day', timezone('UTC', users.created_at))" in sql
    assert "GROUP BY" in sql
