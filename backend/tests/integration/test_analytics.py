"""Analytics: summary (+ *_change), zero-filled trend, breakdowns, top tags, validation.

Fixture data (range under test: 2026-03-01 .. 2026-03-10, previous: 02-19 .. 02-28)::

    current  A 03-01 10:00 bug             done    5  [ui]
             B 03-01 23:30 bug             new     3  [ui, billing]
             C 03-04 12:00 praise          closed  4  [ui]
             D 03-10 23:59 feature_request new     -
    previous E 02-20 12:00 bug             done    2
             F 02-28 23:00 other           new     4
    outside  G 03-11 00:00 bug             new     1  [mobile]   (first instant after range)
             H 2025-12-01  bug             new     1
"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from tests.helpers import assert_matches_ts

API = "/api/v1/projects"
RANGE = {"from": "2026-03-01", "to": "2026-03-10"}


def at(month: int, day: int, hour: int = 12, minute: int = 0, year: int = 2026) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=UTC)


@pytest.fixture
def dataset(factory: Any, project: Any, tags: list[Any]) -> dict[str, Any]:
    ui, billing, mobile = tags
    factory.feedback_batch(
        project,
        [
            {"category": "bug", "status": "done", "rating": 5, "created_at": at(3, 1, 10),
             "tags": [ui]},
            {"category": "bug", "status": "new", "rating": 3, "created_at": at(3, 1, 23, 30),
             "tags": [ui, billing]},
            {"category": "praise", "status": "closed", "rating": 4, "created_at": at(3, 4),
             "tags": [ui]},
            {"category": "feature_request", "status": "new", "created_at": at(3, 10, 23, 59)},
            {"category": "bug", "status": "done", "rating": 2, "created_at": at(2, 20)},
            {"category": "other", "status": "new", "rating": 4, "created_at": at(2, 28, 23)},
            {"category": "bug", "status": "new", "rating": 1, "created_at": at(3, 11, 0),
             "tags": [mobile]},
            {"category": "bug", "status": "new", "rating": 1, "created_at": at(12, 1, year=2025)},
        ],
    )  # fmt: skip
    return {"ui": ui, "billing": billing, "mobile": mobile}


def _get(client: Any, project: Any, headers: dict[str, str], path: str, **params: Any) -> Any:
    return client.get(f"{API}/{project.id}/analytics/{path}", params=params, headers=headers)


# ---------------------------------------------------------------------------
# Summary
# ---------------------------------------------------------------------------


def test_summary_numbers_and_changes(
    client: Any, project: Any, headers: dict[str, str], dataset: Any
) -> None:
    response = _get(client, project, headers, "summary", **RANGE)
    assert response.status_code == 200
    body = response.json()
    assert_matches_ts(body, "AnalyticsSummary")
    assert body == {
        "total": 8,  # all-time
        "new_in_period": 4,
        "avg_rating": 4.0,  # (5+3+4)/3, NULL ratings ignored
        "resolved_pct": 50.0,  # done + closed = 2 of 4
        "new_in_period_change": 100.0,  # 4 vs 2
        "avg_rating_change": 33.3,  # 4.0 vs 3.0
        "resolved_pct_change": 0.0,  # 50% vs 50%
    }


def test_summary_empty_project(client: Any, project: Any, headers: dict[str, str]) -> None:
    body = _get(client, project, headers, "summary", **RANGE).json()
    assert body == {
        "total": 0,
        "new_in_period": 0,
        "avg_rating": None,
        "resolved_pct": 0.0,
        "new_in_period_change": None,
        "avg_rating_change": None,
        "resolved_pct_change": None,
    }


def test_summary_drop_to_zero_is_minus_100(
    client: Any, factory: Any, project: Any, headers: dict[str, str]
) -> None:
    factory.feedback(project, rating=4, status="done", created_at=at(2, 25))
    body = _get(client, project, headers, "summary", **RANGE).json()
    assert body["new_in_period"] == 0
    assert body["new_in_period_change"] == -100.0
    assert body["avg_rating"] is None and body["avg_rating_change"] is None
    assert body["resolved_pct_change"] == -100.0


def test_summary_default_range_is_last_30_days(
    client: Any, factory: Any, project: Any, headers: dict[str, str]
) -> None:
    now = datetime.now(UTC)
    factory.feedback(project, created_at=now - timedelta(hours=1))
    factory.feedback(project, created_at=now - timedelta(days=45))
    body = _get(client, project, headers, "summary").json()
    assert body["total"] == 2
    assert body["new_in_period"] == 1


# ---------------------------------------------------------------------------
# Trend (zero-filled)
# ---------------------------------------------------------------------------


def test_trend_day_is_zero_filled(
    client: Any, project: Any, headers: dict[str, str], dataset: Any
) -> None:
    response = _get(client, project, headers, "trend", interval="day", **RANGE)
    assert response.status_code == 200
    points = response.json()
    for point in points:
        assert_matches_ts(point, "TrendPoint")
    expected = {f"2026-03-{d:02d}": 0 for d in range(1, 11)}
    expected.update({"2026-03-01": 2, "2026-03-04": 1, "2026-03-10": 1})
    assert points == [{"date": d, "count": c} for d, c in expected.items()]


def test_trend_default_interval_is_day(
    client: Any, project: Any, headers: dict[str, str], dataset: Any
) -> None:
    assert len(_get(client, project, headers, "trend", **RANGE).json()) == 10


def test_trend_week_buckets_start_monday(
    client: Any, project: Any, headers: dict[str, str], dataset: Any
) -> None:
    points = _get(client, project, headers, "trend", interval="week", **RANGE).json()
    # 2026-03-01 is a Sunday -> its ISO week starts Monday 2026-02-23.
    assert points == [
        {"date": "2026-02-23", "count": 2},
        {"date": "2026-03-02", "count": 1},
        {"date": "2026-03-09", "count": 1},
    ]


def test_trend_month_zero_fills_empty_months(
    client: Any, project: Any, headers: dict[str, str], dataset: Any
) -> None:
    points = _get(
        client,
        project,
        headers,
        "trend",
        interval="month",
        **{"from": "2026-01-15", "to": "2026-03-10"},
    ).json()
    assert points == [
        {"date": "2026-01-01", "count": 0},
        {"date": "2026-02-01", "count": 2},
        {"date": "2026-03-01", "count": 4},
    ]


def test_trend_default_range_ends_today(client: Any, project: Any, headers: dict[str, str]) -> None:
    points = _get(client, project, headers, "trend").json()
    assert len(points) == 30
    assert points[-1]["date"] == datetime.now(UTC).date().isoformat()
    assert all(p["count"] == 0 for p in points)


# ---------------------------------------------------------------------------
# Breakdowns (zero buckets included, fixed order)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("by", "expected"),
    [
        (
            "category",
            [("bug", 2), ("feature_request", 1), ("improvement", 0), ("praise", 1), ("other", 0)],
        ),
        (
            "status",
            [
                ("new", 2),
                ("under_review", 0),
                ("planned", 0),
                ("in_progress", 0),
                ("done", 1),
                ("closed", 1),
            ],
        ),
        ("rating", [("1", 0), ("2", 0), ("3", 1), ("4", 1), ("5", 1)]),
    ],
)
def test_breakdowns(
    client: Any,
    project: Any,
    headers: dict[str, str],
    dataset: Any,
    by: str,
    expected: list[tuple[str, int]],
) -> None:
    response = _get(client, project, headers, "breakdown", by=by, **RANGE)
    assert response.status_code == 200
    points = response.json()
    for point in points:
        assert_matches_ts(point, "ChartPoint")
    assert [(p["label"], p["value"]) for p in points] == expected


@pytest.mark.parametrize("by", ["category", "status", "rating"])
def test_breakdowns_empty_project_all_zero(
    client: Any, project: Any, headers: dict[str, str], by: str
) -> None:
    points = _get(client, project, headers, "breakdown", by=by, **RANGE).json()
    assert points and all(p["value"] == 0 for p in points)


# ---------------------------------------------------------------------------
# Top tags
# ---------------------------------------------------------------------------


def test_top_tags_in_range_only(
    client: Any, factory: Any, other_user: Any, project: Any, headers: dict[str, str], dataset: Any
) -> None:
    # Another project's tag with the same name must not leak in.
    foreign_project = factory.project(other_user)
    foreign_ui = factory.tag(foreign_project, "ui")
    factory.feedback(foreign_project, created_at=at(3, 2), tags=[foreign_ui])
    response = _get(client, project, headers, "top-tags", **RANGE)
    assert response.status_code == 200
    for point in response.json():
        assert_matches_ts(point, "ChartPoint")
    assert response.json() == [{"label": "ui", "value": 3}, {"label": "billing", "value": 1}]


def test_top_tags_limited_to_10_ordered_by_count_then_name(
    client: Any, factory: Any, project: Any, headers: dict[str, str]
) -> None:
    many = [factory.tag(project, f"t{i:02d}") for i in range(12)]
    factory.feedback(project, created_at=at(3, 2), tags=many)
    factory.feedback(project, created_at=at(3, 3), tags=[many[11]])
    points = _get(client, project, headers, "top-tags", **RANGE).json()
    assert len(points) == 10
    assert points[0] == {"label": "t11", "value": 2}
    assert [p["label"] for p in points[1:]] == [f"t{i:02d}" for i in range(9)]


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "extra"),
    [("summary", {}), ("trend", {}), ("breakdown", {"by": "status"}), ("top-tags", {})],
)
def test_from_after_to_is_400(
    client: Any, project: Any, headers: dict[str, str], path: str, extra: dict[str, str]
) -> None:
    response = _get(
        client, project, headers, path, **{"from": "2026-03-10", "to": "2026-03-01"}, **extra
    )
    assert response.status_code == 400
    assert response.json() == {"detail": "'from' must be on or before 'to'"}


def test_range_over_366_days_is_400(client: Any, project: Any, headers: dict[str, str]) -> None:
    start = date(2025, 1, 1)
    ok = _get(client, project, headers, "summary", **{"from": start.isoformat(),
              "to": (start + timedelta(days=365)).isoformat()})  # fmt: skip
    assert ok.status_code == 200
    too_long = _get(client, project, headers, "summary", **{"from": start.isoformat(),
                    "to": (start + timedelta(days=366)).isoformat()})  # fmt: skip
    assert too_long.status_code == 400


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("trend", {"interval": "year"}),
        ("breakdown", {}),
        ("breakdown", {"by": "submitter"}),
        ("summary", {"from": "not-a-date"}),
    ],
)
def test_invalid_params_422(
    client: Any, project: Any, headers: dict[str, str], path: str, params: dict[str, str]
) -> None:
    assert _get(client, project, headers, path, **params).status_code == 422


def test_analytics_requires_auth(client: Any, project: Any) -> None:
    assert client.get(f"{API}/{project.id}/analytics/summary").status_code == 401
