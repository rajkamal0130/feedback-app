"""Admin read-only access to other users' projects.

* A non-owner admin may READ every project-scoped resource (project, feedback list/detail,
  CSV export, tags, all four analytics endpoints).
* Every WRITE on another user's data returns 403 with a fixed detail and changes nothing.
* ``GET /projects?scope=all`` and ``GET /dashboard/overview?scope=all`` are admin-only views
  across every owner. Non-admin non-owners keep getting 404 (see ``test_ownership.py``).
"""

from typing import Any

import pytest

from app.models import Feedback, Project, Tag
from tests.helpers import make_auth_headers
from tests.integration.test_ownership import ROUTES, _snapshot

ADMIN_READ_ONLY = "Admins have read-only access to other users' projects"
ONLY_ADMINS_ALL = "Only admins can view all projects"

READ_ROUTES = [(m, t, b) for m, t, b in ROUTES if m == "GET"]
WRITE_ROUTES = [(m, t, b) for m, t, b in ROUTES if m != "GET"]


@pytest.fixture
def world_a(factory: Any, user: Any) -> dict[str, Any]:
    project = factory.project(user, "A's project", slug="a-project")
    tag = factory.tag(project, "a-tag")
    feedback = factory.feedback(project, title="A's feedback", rating=4, tags=[tag])
    return {"project_id": project.id, "feedback_id": feedback.id, "tag_id": tag.id}


def test_route_split_covers_expected_endpoints() -> None:
    assert len(READ_ROUTES) == 9
    assert {(m, t) for m, t, _ in WRITE_ROUTES} == {
        ("PUT", "/api/v1/projects/{project_id}"),
        ("DELETE", "/api/v1/projects/{project_id}"),
        ("POST", "/api/v1/projects/{project_id}/feedback"),
        ("POST", "/api/v1/projects/{project_id}/tags"),
        ("PUT", "/api/v1/feedback/{feedback_id}"),
        ("DELETE", "/api/v1/feedback/{feedback_id}"),
        ("DELETE", "/api/v1/tags/{tag_id}"),
    }


# ---------------------------------------------------------------------------
# Per-resource read / write
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "template", "body"), READ_ROUTES, ids=[f"{m} {p}" for m, p, _ in READ_ROUTES]
)
def test_admin_can_read_other_users_resources(
    client: Any,
    db: Any,
    admin_headers: dict[str, str],
    world_a: dict[str, Any],
    method: str,
    template: str,
    body: Any,
) -> None:
    before = _snapshot(db, world_a)
    url = template.format(**world_a)
    response = client.request(method, url, json=body, headers=admin_headers)
    assert response.status_code == 200, f"{method} {url} -> {response.status_code}"
    assert _snapshot(db, world_a) == before


def test_admin_read_payloads(
    client: Any, admin_headers: dict[str, str], user: Any, world_a: dict[str, Any]
) -> None:
    pid, fid = world_a["project_id"], world_a["feedback_id"]
    project = client.get(f"/api/v1/projects/{pid}", headers=admin_headers).json()
    assert project["user_id"] == user.id
    assert (project["owner_name"], project["owner_email"]) == ("Owner One", "owner@example.com")
    assert project["feedback_count"] == 1

    page = client.get(f"/api/v1/projects/{pid}/feedback", headers=admin_headers).json()
    assert [item["id"] for item in page["items"]] == [fid]
    detail = client.get(f"/api/v1/feedback/{fid}", headers=admin_headers).json()
    assert detail["title"] == "A's feedback"
    assert [t["name"] for t in detail["tags"]] == ["a-tag"]

    export = client.get(f"/api/v1/projects/{pid}/feedback/export", headers=admin_headers)
    assert export.headers["content-type"].startswith("text/csv")
    assert "A's feedback" in export.text

    tags = client.get(f"/api/v1/projects/{pid}/tags", headers=admin_headers).json()
    assert [t["name"] for t in tags] == ["a-tag"]

    base = f"/api/v1/projects/{pid}/analytics"
    summary = client.get(f"{base}/summary", headers=admin_headers).json()
    assert summary["total"] == 1
    trend = client.get(f"{base}/trend", headers=admin_headers).json()
    assert sum(p["count"] for p in trend) == 1
    breakdown = client.get(f"{base}/breakdown?by=category", headers=admin_headers).json()
    assert {p["label"]: p["value"] for p in breakdown}["other"] == 1
    top = client.get(f"{base}/top-tags", headers=admin_headers).json()
    assert top == [{"label": "a-tag", "value": 1}]


@pytest.mark.parametrize(
    ("method", "template", "body"), WRITE_ROUTES, ids=[f"{m} {p}" for m, p, _ in WRITE_ROUTES]
)
def test_admin_cannot_write_other_users_resources(
    client: Any,
    db: Any,
    admin_headers: dict[str, str],
    world_a: dict[str, Any],
    method: str,
    template: str,
    body: Any,
) -> None:
    before = _snapshot(db, world_a)
    url = template.format(**world_a)
    response = client.request(method, url, json=body, headers=admin_headers)
    assert response.status_code == 403, f"{method} {url} -> {response.status_code}"
    assert response.json() == {"detail": ADMIN_READ_ONLY}
    assert _snapshot(db, world_a) == before


def test_admin_missing_resources_are_404(client: Any, admin_headers: dict[str, str]) -> None:
    for method, url in (
        ("GET", "/api/v1/projects/999999"),
        ("PUT", "/api/v1/projects/999999"),
        ("GET", "/api/v1/feedback/999999"),
        ("DELETE", "/api/v1/feedback/999999"),
        ("DELETE", "/api/v1/tags/999999"),
    ):
        body = {"name": "x"} if method == "PUT" else None
        response = client.request(method, url, json=body, headers=admin_headers)
        assert response.status_code == 404, f"{method} {url}"


def test_admin_keeps_full_access_to_own_project(
    client: Any, factory: Any, admin: Any, admin_headers: dict[str, str]
) -> None:
    own = factory.project(admin, "Admin's own", slug="admin-own")
    response = client.put(
        f"/api/v1/projects/{own.id}", json={"name": "Renamed"}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"
    created = client.post(
        f"/api/v1/projects/{own.id}/tags", json={"name": "t"}, headers=admin_headers
    )
    assert created.status_code == 201


# ---------------------------------------------------------------------------
# GET /projects?scope=
# ---------------------------------------------------------------------------


@pytest.fixture
def many_owners(factory: Any, user: Any, other_user: Any, admin: Any) -> dict[str, Any]:
    p_user = factory.project(user, "User project", slug="user-project")
    p_other = factory.project(other_user, "Other project", slug="other-project")
    p_admin = factory.project(admin, "Admin project", slug="admin-project")
    factory.feedback(p_user)
    factory.feedback(p_user)
    factory.feedback(p_other)
    return {"user": p_user, "other": p_other, "admin": p_admin}


def test_list_scope_all_as_admin_returns_every_owner(
    client: Any, admin_headers: dict[str, str], many_owners: dict[str, Any]
) -> None:
    response = client.get("/api/v1/projects", params={"scope": "all"}, headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    by_slug = {p["slug"]: p for p in body}
    assert set(by_slug) == {"user-project", "other-project", "admin-project"}
    assert (by_slug["user-project"]["owner_name"], by_slug["user-project"]["owner_email"]) == (
        "Owner One",
        "owner@example.com",
    )
    assert by_slug["other-project"]["owner_name"] == "Other Person"
    assert by_slug["other-project"]["owner_email"] == "intruder@example.com"
    assert by_slug["admin-project"]["owner_email"] == "admin@example.com"
    assert by_slug["user-project"]["feedback_count"] == 2
    assert by_slug["other-project"]["feedback_count"] == 1
    assert by_slug["admin-project"]["feedback_count"] == 0
    # newest first
    assert [p["slug"] for p in body] == ["admin-project", "other-project", "user-project"]


def test_list_default_scope_for_admin_is_mine(
    client: Any, admin_headers: dict[str, str], many_owners: dict[str, Any]
) -> None:
    response = client.get("/api/v1/projects", headers=admin_headers)
    assert [p["slug"] for p in response.json()] == ["admin-project"]
    mine = client.get("/api/v1/projects", params={"scope": "mine"}, headers=admin_headers)
    assert mine.json() == response.json()
    assert mine.json()[0]["owner_name"] == "Admin Person"


def test_list_scope_all_as_non_admin_is_403(
    client: Any, headers: dict[str, str], many_owners: dict[str, Any]
) -> None:
    response = client.get("/api/v1/projects", params={"scope": "all"}, headers=headers)
    assert response.status_code == 403
    assert response.json() == {"detail": ONLY_ADMINS_ALL}
    own = client.get("/api/v1/projects", headers=headers).json()
    assert [p["slug"] for p in own] == ["user-project"]
    assert own[0]["owner_email"] == "owner@example.com"


def test_list_invalid_scope_is_422(client: Any, admin_headers: dict[str, str]) -> None:
    response = client.get("/api/v1/projects", params={"scope": "everyone"}, headers=admin_headers)
    assert response.status_code == 422


def test_create_and_update_include_owner_fields(client: Any, headers: dict[str, str]) -> None:
    created = client.post("/api/v1/projects", json={"name": "Fresh"}, headers=headers)
    assert created.status_code == 201
    assert (created.json()["owner_name"], created.json()["owner_email"]) == (
        "Owner One",
        "owner@example.com",
    )
    updated = client.put(
        f"/api/v1/projects/{created.json()['id']}", json={"name": "Fresher"}, headers=headers
    )
    assert updated.json()["owner_email"] == "owner@example.com"


# ---------------------------------------------------------------------------
# GET /dashboard/overview?scope=
# ---------------------------------------------------------------------------


def test_overview_scope_all_aggregates_across_owners(
    client: Any,
    factory: Any,
    user: Any,
    other_user: Any,
    admin_headers: dict[str, str],
) -> None:
    p1 = factory.project(user, "One", slug="one")
    p2 = factory.project(other_user, "Two", slug="two")
    factory.feedback(p1, rating=5, title="first")
    factory.feedback(p2, rating=3, title="second")
    factory.feedback(p2, rating=None, title="third")

    body = client.get(
        "/api/v1/dashboard/overview", params={"scope": "all"}, headers=admin_headers
    ).json()
    assert body["total_projects"] == 2
    assert body["total_feedback"] == 3
    assert body["new_feedback"] == 3
    assert body["avg_rating"] == 4.0
    assert {f["title"] for f in body["recent_feedback"]} == {"first", "second", "third"}

    mine = client.get("/api/v1/dashboard/overview", headers=admin_headers).json()
    assert (mine["total_projects"], mine["total_feedback"]) == (0, 0)
    assert mine["recent_feedback"] == []


def test_overview_scope_all_limits_recent_to_10(
    client: Any, factory: Any, user: Any, other_user: Any, admin_headers: dict[str, str]
) -> None:
    for owner in (user, other_user):
        project = factory.project(owner)
        for _ in range(6):
            factory.feedback(project)
    body = client.get(
        "/api/v1/dashboard/overview", params={"scope": "all"}, headers=admin_headers
    ).json()
    assert body["total_feedback"] == 12
    assert len(body["recent_feedback"]) == 10


def test_overview_scope_all_as_non_admin_is_403(client: Any, headers: dict[str, str]) -> None:
    response = client.get("/api/v1/dashboard/overview", params={"scope": "all"}, headers=headers)
    assert response.status_code == 403
    assert response.json() == {"detail": ONLY_ADMINS_ALL}


def test_non_admin_non_owner_still_404(
    client: Any, other_user: Any, world_a: dict[str, Any]
) -> None:
    """Spot check (full matrix in test_ownership.py): admin rules don't leak to regular users."""
    other = make_auth_headers(other_user)
    pid = world_a["project_id"]
    assert client.get(f"/api/v1/projects/{pid}", headers=other).status_code == 404
    assert client.get(f"/api/v1/projects/{pid}/analytics/summary", headers=other).status_code == 404


def test_admin_write_attempt_leaves_rows_in_place(
    client: Any, db: Any, admin_headers: dict[str, str], world_a: dict[str, Any]
) -> None:
    client.delete(f"/api/v1/projects/{world_a['project_id']}", headers=admin_headers)
    client.delete(f"/api/v1/feedback/{world_a['feedback_id']}", headers=admin_headers)
    client.delete(f"/api/v1/tags/{world_a['tag_id']}", headers=admin_headers)
    db.expire_all()
    assert db.get(Project, world_a["project_id"]) is not None
    assert db.get(Feedback, world_a["feedback_id"]) is not None
    assert db.get(Tag, world_a["tag_id"]) is not None
