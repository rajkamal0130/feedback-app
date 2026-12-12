"""Ownership isolation: user B gets 404 on every one of user A's resources.

``ROUTES`` must cover every API route that takes a ``project_id``, ``feedback_id`` or
``tag_id`` path parameter; ``test_route_table_is_complete`` fails when a new route is added
without being listed here.
"""

from typing import Any

import pytest
from sqlalchemy import func, select

from app.models import Feedback, Project, Tag
from tests.helpers import make_auth_headers

OWNED_PARAMS = ("{project_id}", "{feedback_id}", "{tag_id}")

# (method, path template, json body)
ROUTES: list[tuple[str, str, Any]] = [
    ("GET", "/api/v1/projects/{project_id}", None),
    ("PUT", "/api/v1/projects/{project_id}", {"name": "Hijacked", "is_active": False}),
    ("DELETE", "/api/v1/projects/{project_id}", None),
    ("GET", "/api/v1/projects/{project_id}/feedback", None),
    ("POST", "/api/v1/projects/{project_id}/feedback", {"title": "x", "message": "y"}),
    ("GET", "/api/v1/projects/{project_id}/feedback/export", None),
    ("GET", "/api/v1/projects/{project_id}/tags", None),
    ("POST", "/api/v1/projects/{project_id}/tags", {"name": "evil"}),
    ("GET", "/api/v1/projects/{project_id}/analytics/summary", None),
    ("GET", "/api/v1/projects/{project_id}/analytics/trend", None),
    ("GET", "/api/v1/projects/{project_id}/analytics/breakdown?by=category", None),
    ("GET", "/api/v1/projects/{project_id}/analytics/top-tags", None),
    ("GET", "/api/v1/feedback/{feedback_id}", None),
    ("PUT", "/api/v1/feedback/{feedback_id}", {"status": "closed", "tag_ids": []}),
    ("DELETE", "/api/v1/feedback/{feedback_id}", None),
    ("DELETE", "/api/v1/tags/{tag_id}", None),
]


@pytest.fixture
def world_a(factory: Any, user: Any) -> dict[str, Any]:
    project = factory.project(user, "A's project", slug="a-project")
    tag = factory.tag(project, "a-tag")
    feedback = factory.feedback(project, title="A's feedback", status="new", tags=[tag])
    return {"project_id": project.id, "feedback_id": feedback.id, "tag_id": tag.id}


def _snapshot(db: Any, world: dict[str, Any]) -> tuple[Any, ...]:
    db.expire_all()
    project = db.get(Project, world["project_id"])
    feedback = db.get(Feedback, world["feedback_id"])
    return (
        project.name if project else None,
        project.is_active if project else None,
        feedback.status if feedback else None,
        sorted(t.name for t in feedback.tags) if feedback else None,
        db.get(Tag, world["tag_id"]) is not None,
        db.scalar(select(func.count(Feedback.id)).where(Feedback.project_id == project.id))
        if project
        else None,
        db.scalar(select(func.count(Tag.id)).where(Tag.project_id == project.id))
        if project
        else None,
    )


@pytest.mark.parametrize(
    ("method", "template", "body"), ROUTES, ids=[f"{m} {p}" for m, p, _ in ROUTES]
)
def test_other_user_gets_404_and_nothing_changes(
    client: Any,
    db: Any,
    other_user: Any,
    world_a: dict[str, Any],
    method: str,
    template: str,
    body: Any,
) -> None:
    before = _snapshot(db, world_a)
    url = template.format(**world_a)
    response = client.request(method, url, json=body, headers=make_auth_headers(other_user))
    assert response.status_code == 404, f"{method} {url} -> {response.status_code}"
    assert response.json()["detail"].endswith("not found")
    assert _snapshot(db, world_a) == before


@pytest.mark.parametrize(
    ("method", "template", "body"), ROUTES, ids=[f"{m} {p}" for m, p, _ in ROUTES]
)
def test_owner_can_access_every_route(
    client: Any,
    user: Any,
    world_a: dict[str, Any],
    method: str,
    template: str,
    body: Any,
) -> None:
    """Sanity check that the 404s above are about ownership, not broken URLs."""
    url = template.format(**world_a)
    response = client.request(method, url, json=body, headers=make_auth_headers(user))
    assert response.status_code in (200, 201, 204), f"{method} {url} -> {response.status_code}"


def test_other_users_project_not_listed(
    client: Any, other_user: Any, world_a: dict[str, Any]
) -> None:
    response = client.get("/api/v1/projects", headers=make_auth_headers(other_user))
    assert response.json() == []
    overview = client.get("/api/v1/dashboard/overview", headers=make_auth_headers(other_user))
    assert overview.json()["total_feedback"] == 0


def test_cannot_attach_another_users_tag(
    client: Any, factory: Any, other_user: Any, world_a: dict[str, Any]
) -> None:
    b_project = factory.project(other_user, "B's project")
    b_feedback = factory.feedback(b_project)
    response = client.put(
        f"/api/v1/feedback/{b_feedback.id}",
        json={"tag_ids": [world_a["tag_id"]]},
        headers=make_auth_headers(other_user),
    )
    assert response.status_code == 400


def test_route_table_is_complete(app_instance: Any) -> None:
    """Every route with an owned-resource path param must be in ROUTES."""
    from fastapi.routing import APIRoute

    listed = {(m, t.split("?")[0]) for m, t, _ in ROUTES}
    missing = []
    for route in app_instance.routes:
        if not isinstance(route, APIRoute) or not any(p in route.path for p in OWNED_PARAMS):
            continue
        if route.path.startswith("/api/v1/admin"):
            continue
        for method in route.methods - {"HEAD", "OPTIONS"}:
            if (method, route.path) not in listed:
                missing.append(f"{method} {route.path}")
    assert missing == []
