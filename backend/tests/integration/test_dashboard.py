"""Dashboard overview: cross-project totals scoped to the current user."""

from datetime import UTC, datetime, timedelta
from typing import Any

from tests.helpers import assert_matches_ts

URL = "/api/v1/dashboard/overview"


def test_overview_empty_user(client: Any, headers: dict[str, str]) -> None:
    response = client.get(URL, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert_matches_ts(body, "DashboardOverview")
    assert body == {
        "total_projects": 0,
        "total_feedback": 0,
        "new_feedback": 0,
        "avg_rating": None,
        "recent_feedback": [],
    }


def test_overview_totals_are_scoped_and_recent_is_newest_10(
    client: Any, factory: Any, user: Any, other_user: Any, headers: dict[str, str]
) -> None:
    now = datetime.now(UTC)
    p1 = factory.project(user, "One")
    p2 = factory.project(user, "Two")
    tag = factory.tag(p1, "ui")
    # 12 recent items across both projects, one old item, plus someone else's feedback.
    for i in range(12):
        factory.feedback(
            p1 if i % 2 else p2,
            title=f"recent-{i:02d}",
            rating=(i % 5) + 1,
            created_at=now - timedelta(hours=i + 1),
            tags=[tag] if i % 2 else None,
        )
    factory.feedback(p1, title="old", rating=None, created_at=now - timedelta(days=40))
    foreign = factory.project(other_user, "Theirs")
    factory.feedback(foreign, title="foreign", rating=1, created_at=now)

    body = client.get(URL, headers=headers).json()
    assert body["total_projects"] == 2
    assert body["total_feedback"] == 13
    assert body["new_feedback"] == 12
    ratings = [(i % 5) + 1 for i in range(12)]
    assert body["avg_rating"] == round(sum(ratings) / len(ratings), 2)
    recent = body["recent_feedback"]
    assert [f["title"] for f in recent] == [f"recent-{i:02d}" for i in range(10)]
    for item in recent:
        assert_matches_ts(item, "Feedback")
    assert recent[1]["tags"][0]["name"] == "ui"


def test_overview_requires_auth(client: Any) -> None:
    assert client.get(URL).status_code == 401
