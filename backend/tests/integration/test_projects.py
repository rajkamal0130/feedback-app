"""Projects module: CRUD, slug generation/uniqueness, owner scoping, cascade delete."""

from typing import Any

from sqlalchemy import func, select

from app.models import Feedback, Project, Tag
from tests.helpers import assert_matches_ts

API = "/api/v1/projects"


def test_requires_authentication(client: Any) -> None:
    assert client.get(API).status_code == 401
    assert client.post(API, json={"name": "X"}).status_code == 401


def test_create_project_generates_slug(client: Any, user: Any, headers: dict[str, str]) -> None:
    response = client.post(
        API, json={"name": "  My Cool App!  ", "description": " desc "}, headers=headers
    )
    assert response.status_code == 201
    body = response.json()
    assert_matches_ts(body, "Project")
    assert body["name"] == "My Cool App!"
    assert body["slug"] == "my-cool-app"
    assert body["description"] == "desc"
    assert body["is_active"] is True
    assert body["feedback_count"] == 0
    assert body["user_id"] == user.id


def test_duplicate_names_get_unique_slugs(client: Any, headers: dict[str, str]) -> None:
    slugs = [
        client.post(API, json={"name": "Same Name"}, headers=headers).json()["slug"]
        for _ in range(3)
    ]
    assert slugs == ["same-name", "same-name-2", "same-name-3"]


def test_slugs_are_globally_unique_across_users(
    client: Any, factory: Any, other_user: Any, headers: dict[str, str]
) -> None:
    factory.project(other_user, "Taken", slug="taken")
    auto = client.post(API, json={"name": "Taken"}, headers=headers)
    assert auto.json()["slug"] == "taken-2"
    explicit = client.post(API, json={"name": "Mine", "slug": "taken"}, headers=headers)
    assert explicit.status_code == 409
    assert explicit.json() == {"detail": "Slug is already taken"}


def test_custom_slug_is_normalised_and_validated(client: Any, headers: dict[str, str]) -> None:
    ok = client.post(API, json={"name": "A", "slug": "  My-Slug  "}, headers=headers)
    assert ok.status_code == 201
    assert ok.json()["slug"] == "my-slug"
    for bad in ("has space", "double--dash", "-lead", "trail-", "under_score", "ünï"):
        response = client.post(API, json={"name": "A", "slug": bad}, headers=headers)
        assert response.status_code == 400, bad
    empty = client.post(API, json={"name": "Empty Slug", "slug": ""}, headers=headers)
    assert empty.status_code == 201
    assert empty.json()["slug"] == "empty-slug"


def test_create_validation_422(client: Any, headers: dict[str, str]) -> None:
    assert client.post(API, json={"name": ""}, headers=headers).status_code == 422
    assert client.post(API, json={"name": "x" * 101}, headers=headers).status_code == 422
    assert client.post(API, json={}, headers=headers).status_code == 422


def test_list_only_own_projects_newest_first_with_counts(
    client: Any, factory: Any, user: Any, other_user: Any, headers: dict[str, str]
) -> None:
    first = factory.project(user, "First")
    second = factory.project(user, "Second")
    factory.project(other_user, "Not Mine")
    factory.feedback_batch(second, [{}, {}, {}])
    factory.feedback(first)
    response = client.get(API, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert [p["name"] for p in body] == ["Second", "First"]
    assert [p["feedback_count"] for p in body] == [3, 1]
    for item in body:
        assert_matches_ts(item, "Project")


def test_get_project_includes_feedback_count(
    client: Any, factory: Any, project: Any, headers: dict[str, str]
) -> None:
    factory.feedback_batch(project, [{}, {}])
    response = client.get(f"{API}/{project.id}", headers=headers)
    assert response.status_code == 200
    assert response.json()["feedback_count"] == 2
    assert response.json()["slug"] == "acme-app"


def test_get_missing_project_404(client: Any, headers: dict[str, str]) -> None:
    response = client.get(f"{API}/999999", headers=headers)
    assert response.status_code == 404
    assert response.json() == {"detail": "Project not found"}


def test_update_project_fields(client: Any, project: Any, headers: dict[str, str]) -> None:
    response = client.put(
        f"{API}/{project.id}",
        json={"name": "Renamed", "description": "", "slug": "new-slug", "is_active": False},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Renamed"
    assert body["description"] is None
    assert body["slug"] == "new-slug"
    assert body["is_active"] is False


def test_partial_update_leaves_other_fields(
    client: Any, project: Any, headers: dict[str, str]
) -> None:
    response = client.put(f"{API}/{project.id}", json={"is_active": False}, headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["name"] == "Acme App"
    assert body["slug"] == "acme-app"
    assert body["description"] == "Acme's product"


def test_update_slug_clash_409_and_same_slug_ok(
    client: Any, factory: Any, user: Any, project: Any, headers: dict[str, str]
) -> None:
    factory.project(user, "Other", slug="other-slug")
    clash = client.put(f"{API}/{project.id}", json={"slug": "other-slug"}, headers=headers)
    assert clash.status_code == 409
    same = client.put(f"{API}/{project.id}", json={"slug": "acme-app"}, headers=headers)
    assert same.status_code == 200
    bad = client.put(f"{API}/{project.id}", json={"slug": "Bad Slug!"}, headers=headers)
    assert bad.status_code == 400


def test_delete_project_cascades_feedback_and_tags(
    client: Any, factory: Any, project: Any, headers: dict[str, str], db: Any
) -> None:
    tag = factory.tag(project, "ui")
    factory.feedback(project, tags=[tag])
    factory.feedback(project)
    project_id = project.id
    response = client.delete(f"{API}/{project_id}", headers=headers)
    assert response.status_code == 204
    assert response.content == b""
    db.expire_all()
    assert db.get(Project, project_id) is None
    assert db.scalar(select(func.count(Feedback.id)).where(Feedback.project_id == project_id)) == 0
    assert db.scalar(select(func.count(Tag.id)).where(Tag.project_id == project_id)) == 0
    assert client.get(f"{API}/{project_id}", headers=headers).status_code == 404
