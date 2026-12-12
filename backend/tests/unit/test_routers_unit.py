"""HTTP-layer tests with services stubbed out (no database).

They check routing, status codes, auth dependencies, request validation and response
serialisation. Real SQL behaviour is covered by ``tests/integration``.
"""

import csv
import io
from collections.abc import Iterator
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.exceptions import BadRequestError, NotFoundError
from app.main import app
from app.models import FeedbackSource
from app.rate_limit import limiter
from app.routers import admin as admin_router
from app.routers import analytics as analytics_router
from app.routers import auth as auth_router
from app.routers import dashboard as dashboard_router
from app.routers import feedback as feedback_router
from app.routers import projects as projects_router
from app.routers import public as public_router
from app.routers import tags as tags_router
from app.schemas.admin import AdminStats
from app.schemas.analytics import AnalyticsSummary, DashboardOverview
from app.schemas.auth import TokenResponse
from app.schemas.common import ChartPoint, TrendPoint
from app.services.project_service import to_read
from tests.helpers import assert_matches_ts
from tests.unit.test_services_unit import make_feedback, make_project, make_tag, make_user

API = "/api/v1"


@pytest.fixture
def state() -> dict[str, Any]:
    return {"user": make_user(), "db": MagicMock()}


@pytest.fixture
def client(state: dict[str, Any]) -> Iterator[TestClient]:
    previous = limiter.enabled
    limiter.enabled = False
    app.dependency_overrides[get_db] = lambda: state["db"]
    app.dependency_overrides[get_current_user] = lambda: state["user"]
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
        limiter.enabled = previous


def _patch(monkeypatch: pytest.MonkeyPatch, module: Any, name: str, value: Any) -> MagicMock:
    mock = value if isinstance(value, MagicMock) else MagicMock(return_value=value)
    monkeypatch.setattr(module, name, mock)
    return mock


# ---------------------------------------------------------------------------
# Auth
# ---------------------------------------------------------------------------


def test_auth_routes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    svc = auth_router.auth_service
    tokens = TokenResponse(access_token="a", refresh_token="r")
    _patch(monkeypatch, svc, "register_user", make_user(id=5, email="n@example.com"))
    _patch(monkeypatch, svc, "login", tokens)
    _patch(monkeypatch, svc, "rotate_refresh_token", tokens)
    revoke = _patch(monkeypatch, svc, "revoke_refresh_token", None)
    _patch(monkeypatch, svc, "update_profile", make_user(full_name="New"))
    change = _patch(monkeypatch, svc, "change_password", None)

    reg = client.post(
        f"{API}/auth/register",
        json={"email": "n@example.com", "password": "password123", "full_name": "N"},
    )
    assert reg.status_code == 201
    assert_matches_ts(reg.json(), "User")
    login = client.post(f"{API}/auth/login", json={"email": "a@example.com", "password": "x"})
    assert login.json() == {"access_token": "a", "refresh_token": "r", "token_type": "bearer"}
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": "r"}).status_code == 200
    assert client.post(f"{API}/auth/logout", json={"refresh_token": "r"}).json() == {
        "message": "Logged out"
    }
    revoke.assert_called_once()
    assert client.get(f"{API}/auth/me").json()["email"] == "a@example.com"
    assert client.put(f"{API}/auth/me", json={"full_name": "New"}).json()["full_name"] == "New"
    pw = client.put(
        f"{API}/auth/me/password",
        json={"current_password": "password123", "new_password": "newpassword"},
    )
    assert pw.json() == {"message": "Password updated"}
    change.assert_called_once()


def test_protected_route_without_token_is_401(state: dict[str, Any]) -> None:
    app.dependency_overrides[get_db] = lambda: state["db"]
    try:
        with TestClient(app) as raw:
            response = raw.get(f"{API}/projects")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}


@pytest.fixture
def limited_client(state: dict[str, Any]) -> Iterator[TestClient]:
    """Like ``client`` but with the shared limiter ENABLED and fresh counters."""
    previous = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    app.dependency_overrides[get_db] = lambda: state["db"]
    app.dependency_overrides[get_current_user] = lambda: state["user"]
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)
        limiter.enabled = previous
        limiter.reset()


def _limit_count(limit: str) -> int:
    return int(limit.split("/")[0].split()[0])


def test_refresh_is_rate_limited_with_json_429(
    limited_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    tokens = TokenResponse(access_token="a", refresh_token="r")
    _patch(monkeypatch, auth_router.auth_service, "rotate_refresh_token", tokens)
    allowed = _limit_count(settings.REFRESH_RATE_LIMIT)
    url = f"{API}/auth/refresh"
    for _ in range(allowed):
        assert limited_client.post(url, json={"refresh_token": "r"}).status_code == 200
    blocked = limited_client.post(url, json={"refresh_token": "r"})
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "Too many requests, please try again later."}
    assert int(blocked.headers["retry-after"]) >= 1


def test_change_password_is_rate_limited(
    limited_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    _patch(monkeypatch, auth_router.auth_service, "change_password", None)
    body = {"current_password": "password123", "new_password": "newpassword"}
    allowed = _limit_count(settings.AUTH_RATE_LIMIT)
    url = f"{API}/auth/me/password"
    for _ in range(allowed):
        assert limited_client.put(url, json=body).status_code == 200
    assert limited_client.put(url, json=body).status_code == 429


# ---------------------------------------------------------------------------
# Projects
# ---------------------------------------------------------------------------


def test_project_routes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    svc = projects_router.project_service
    project = make_project()
    _patch(monkeypatch, svc, "list_projects", [to_read(project, 2)])
    _patch(monkeypatch, svc, "create_project", project)
    _patch(monkeypatch, svc, "update_project", project)
    _patch(monkeypatch, svc, "count_feedback", 4)
    delete = _patch(monkeypatch, svc, "delete_project", None)
    _patch(monkeypatch, projects_router, "get_owned_project", project)

    listed = client.get(f"{API}/projects")
    assert listed.json()[0]["feedback_count"] == 2
    created = client.post(f"{API}/projects", json={"name": "P"})
    assert created.status_code == 201 and created.json()["feedback_count"] == 0
    assert_matches_ts(created.json(), "Project")
    assert client.get(f"{API}/projects/10").json()["feedback_count"] == 4
    assert client.put(f"{API}/projects/10", json={"name": "Q"}).status_code == 200
    assert client.delete(f"{API}/projects/10").status_code == 204
    delete.assert_called_once()


def test_project_not_found_maps_to_404(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _patch(
        monkeypatch,
        projects_router,
        "get_owned_project",
        MagicMock(side_effect=NotFoundError("Project not found")),
    )
    response = client.get(f"{API}/projects/1")
    assert response.status_code == 404
    assert response.json() == {"detail": "Project not found"}


# ---------------------------------------------------------------------------
# Feedback + export
# ---------------------------------------------------------------------------


def test_feedback_routes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    svc = feedback_router.feedback_service
    fb = make_feedback()
    fb.tags = [make_tag(1, "ui")]
    _patch(monkeypatch, feedback_router, "get_owned_project", make_project())
    _patch(monkeypatch, feedback_router, "get_owned_feedback", fb)
    list_mock = _patch(monkeypatch, svc, "list_feedback", ([fb], 41))
    create = _patch(monkeypatch, svc, "create_feedback", fb)
    _patch(monkeypatch, svc, "update_feedback", fb)
    delete = _patch(monkeypatch, svc, "delete_feedback", None)

    page = client.get(
        f"{API}/projects/10/feedback",
        params={"page": 3, "page_size": 20, "status": "new", "q": "  hi  ", "from": "2026-03-01"},
    )
    assert page.status_code == 200
    body = page.json()
    assert_matches_ts(body, "Page")
    assert_matches_ts(body["items"][0], "Feedback")
    assert (body["total"], body["page"], body["page_size"]) == (41, 3, 20)
    kwargs = list_mock.call_args.kwargs
    assert (kwargs["offset"], kwargs["limit"]) == (40, 20)
    filters = list_mock.call_args.args[2]
    assert filters.q == "hi" and filters.status == "new" and str(filters.date_from) == "2026-03-01"

    created = client.post(f"{API}/projects/10/feedback", json={"title": "t", "message": "m"})
    assert created.status_code == 201
    assert create.call_args.args[3] == FeedbackSource.manual
    assert client.get(f"{API}/feedback/100").json()["tags"][0]["name"] == "ui"
    assert client.put(f"{API}/feedback/100", json={"status": "done"}).status_code == 200
    assert client.delete(f"{API}/feedback/100").status_code == 204
    delete.assert_called_once()


def test_feedback_update_bad_tags_400(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _patch(monkeypatch, feedback_router, "get_owned_feedback", make_feedback())
    _patch(
        monkeypatch,
        feedback_router.feedback_service,
        "update_feedback",
        MagicMock(side_effect=BadRequestError("One or more tags do not exist in this project")),
    )
    response = client.put(f"{API}/feedback/100", json={"tag_ids": [9]})
    assert response.status_code == 400


def test_export_route_streams_csv(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    _patch(monkeypatch, feedback_router, "get_owned_project", make_project(slug="acme"))
    rows = _patch(
        monkeypatch,
        feedback_router.feedback_service,
        "export_feedback_rows",
        [["1", "2026-03-01T00:00:00+00:00", "'=x", "m", "bug", "new", "", "", "", "form", ""]],
    )
    response = client.get(f"{API}/projects/10/feedback/export", params={"category": "bug"})
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.headers["content-disposition"].startswith(
        'attachment; filename="acme-feedback-'
    )
    parsed = list(csv.reader(io.StringIO(response.text)))
    assert parsed[0][0] == "id" and parsed[1][2] == "'=x"
    assert rows.call_args.args[2].category == "bug"


# ---------------------------------------------------------------------------
# Public
# ---------------------------------------------------------------------------


def test_public_routes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, state: dict[str, Any]
) -> None:
    project = make_project(slug="acme", description="d")
    state["db"].scalar.return_value = project
    fb = make_feedback()
    fb.tags = []
    create = _patch(monkeypatch, public_router.feedback_service, "create_feedback", fb)

    info = client.get(f"{API}/public/acme")
    assert info.json() == {"name": "P", "slug": "acme", "description": "d"}
    ok = client.post(f"{API}/public/acme/feedback", json={"title": "t", "message": "m"})
    # Minimal body: no internal ids/status/timestamps leak to anonymous submitters.
    assert ok.status_code == 201 and ok.json() == {"message": "Thanks for your feedback!"}
    assert create.call_args.args[3] == FeedbackSource.form

    create.reset_mock()
    trap = client.post(
        f"{API}/public/acme/feedback", json={"title": "t", "message": "m", "website": "spam"}
    )
    # Honeypot submissions are dropped but indistinguishable from real ones.
    assert trap.status_code == ok.status_code and trap.json() == ok.json()
    create.assert_not_called()

    state["db"].scalar.return_value = None
    assert client.get(f"{API}/public/missing").status_code == 404
    assert client.post(
        f"{API}/public/missing/feedback", json={"title": "t", "message": "m"}
    ).json() == {"detail": "Project not found"}


# ---------------------------------------------------------------------------
# Tags
# ---------------------------------------------------------------------------


def test_tag_routes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    svc = tags_router.tag_service
    tag = make_tag(1, "ui")
    _patch(monkeypatch, tags_router, "get_owned_project", make_project())
    _patch(monkeypatch, tags_router, "get_owned_tag", tag)
    _patch(monkeypatch, svc, "list_tags", [tag])
    _patch(monkeypatch, svc, "create_tag", tag)
    delete = _patch(monkeypatch, svc, "delete_tag", None)
    listed = client.get(f"{API}/projects/10/tags").json()
    assert_matches_ts(listed[0], "Tag")
    assert client.post(f"{API}/projects/10/tags", json={"name": "ui"}).status_code == 201
    assert client.delete(f"{API}/tags/1").status_code == 204
    delete.assert_called_once()
    assert delete.call_args.args[1] is tag


# ---------------------------------------------------------------------------
# Analytics / dashboard
# ---------------------------------------------------------------------------


def test_analytics_routes(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    svc = analytics_router.analytics_service
    summary = AnalyticsSummary(
        total=1,
        new_in_period=1,
        avg_rating=None,
        resolved_pct=0.0,
        new_in_period_change=None,
        avg_rating_change=None,
        resolved_pct_change=None,
    )
    _patch(monkeypatch, analytics_router, "get_owned_project", make_project())
    _patch(monkeypatch, svc, "get_summary", summary)
    trend = _patch(monkeypatch, svc, "get_trend", [TrendPoint(date="2026-03-01", count=2)])
    breakdown = _patch(monkeypatch, svc, "get_breakdown", [ChartPoint(label="bug", value=1)])
    _patch(monkeypatch, svc, "get_top_tags", [ChartPoint(label="ui", value=3)])

    rng = {"from": "2026-03-01", "to": "2026-03-10"}
    assert_matches_ts(client.get(f"{API}/projects/10/analytics/summary", params=rng).json(),
                      "AnalyticsSummary")  # fmt: skip
    t = client.get(f"{API}/projects/10/analytics/trend", params={**rng, "interval": "week"})
    assert t.json() == [{"date": "2026-03-01", "count": 2}]
    assert trend.call_args.args[3] == "week"
    assert trend.call_args.args[2].days == 10
    b = client.get(f"{API}/projects/10/analytics/breakdown", params={"by": "status"})
    assert b.json() == [{"label": "bug", "value": 1.0}]
    assert breakdown.call_args.args[3] == "status"
    tt = client.get(f"{API}/projects/10/analytics/top-tags").json()
    assert_matches_ts(tt[0], "ChartPoint")


@pytest.mark.parametrize(
    ("params", "status"),
    [
        ({"from": "2026-03-10", "to": "2026-03-01"}, 400),
        ({"from": "2024-01-01", "to": "2026-01-01"}, 400),
        ({"interval": "hour"}, 422),
        ({"from": "yesterday"}, 422),
    ],
)
def test_analytics_validation(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, params: dict[str, str], status: int
) -> None:
    owned = _patch(monkeypatch, analytics_router, "get_owned_project", make_project())
    response = client.get(f"{API}/projects/10/analytics/trend", params=params)
    assert response.status_code == status
    owned.assert_not_called()


def test_dashboard_route(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    overview = DashboardOverview(
        total_projects=0, total_feedback=0, new_feedback=0, avg_rating=None, recent_feedback=[]
    )
    _patch(monkeypatch, dashboard_router.analytics_service, "get_overview", overview)
    body = client.get(f"{API}/dashboard/overview").json()
    assert_matches_ts(body, "DashboardOverview")


def test_scope_query_param_is_passed_through(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    overview = DashboardOverview(
        total_projects=0, total_feedback=0, new_feedback=0, avg_rating=None, recent_feedback=[]
    )
    listed = _patch(monkeypatch, projects_router.project_service, "list_projects", [])
    ov = _patch(monkeypatch, dashboard_router.analytics_service, "get_overview", overview)
    client.get(f"{API}/projects")
    assert listed.call_args.args[2] == "mine"
    client.get(f"{API}/projects", params={"scope": "all"})
    assert listed.call_args.args[2] == "all"
    client.get(f"{API}/dashboard/overview")
    assert ov.call_args.args[2] == "mine"
    client.get(f"{API}/dashboard/overview", params={"scope": "all"})
    assert ov.call_args.args[2] == "all"
    assert client.get(f"{API}/projects", params={"scope": "everyone"}).status_code == 422
    assert client.get(f"{API}/dashboard/overview", params={"scope": "x"}).status_code == 422


def test_read_routes_request_read_access(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    svc = projects_router.project_service
    _patch(monkeypatch, svc, "count_feedback", 0)
    _patch(monkeypatch, svc, "update_project", make_project())
    owned = _patch(monkeypatch, projects_router, "get_owned_project", make_project())
    client.get(f"{API}/projects/10")
    assert owned.call_args.kwargs == {"access": "read"}
    client.put(f"{API}/projects/10", json={"name": "Q"})
    assert owned.call_args.kwargs == {}  # default = write


# ---------------------------------------------------------------------------
# Admin
# ---------------------------------------------------------------------------


def test_admin_routes_forbidden_for_non_admin(client: TestClient) -> None:
    for method, path in (("GET", "/users"), ("PUT", "/users/2"), ("GET", "/stats")):
        response = client.request(method, f"{API}/admin{path}", json={})
        assert response.status_code == 403, path


def test_admin_routes(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, state: dict[str, Any]
) -> None:
    state["user"] = make_user(is_admin=True)
    admin_svc = admin_router.admin_service
    list_users = _patch(monkeypatch, admin_svc, "list_users", ([make_user(id=3)], 21))
    _patch(monkeypatch, admin_svc, "update_user", make_user(id=3, is_active=False))
    _patch(
        monkeypatch,
        admin_router.analytics_service,
        "get_admin_stats",
        AdminStats(total_users=1, total_projects=0, total_feedback=0, signups_per_day=[]),
    )
    page = client.get(f"{API}/admin/users", params={"q": "bob", "page": 2, "page_size": 10})
    assert page.json()["total"] == 21 and page.json()["page"] == 2
    assert list_users.call_args.args[1:] == ("bob", 10, 10)
    updated = client.put(f"{API}/admin/users/3", json={"is_active": False})
    assert updated.json()["is_active"] is False
    assert_matches_ts(client.get(f"{API}/admin/stats").json(), "AdminStats")
