"""Tags: list/create/delete, per-project uniqueness, colour validation."""

from typing import Any

import pytest

from app.models import Feedback, Tag
from tests.helpers import assert_matches_ts

API = "/api/v1"


def test_list_tags_sorted_by_name(
    client: Any, project: Any, tags: list[Any], headers: dict[str, str]
) -> None:
    response = client.get(f"{API}/projects/{project.id}/tags", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert [t["name"] for t in body] == ["billing", "mobile", "ui"]
    for tag in body:
        assert_matches_ts(tag, "Tag")


def test_list_tags_empty(client: Any, project: Any, headers: dict[str, str]) -> None:
    assert client.get(f"{API}/projects/{project.id}/tags", headers=headers).json() == []


def test_create_tag(client: Any, project: Any, headers: dict[str, str]) -> None:
    response = client.post(
        f"{API}/projects/{project.id}/tags",
        json={"name": "  Urgent  ", "color": "#ABCDEF"},
        headers=headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert_matches_ts(body, "Tag")
    assert body["name"] == "Urgent"
    assert body["color"] == "#abcdef"
    assert body["project_id"] == project.id


@pytest.mark.parametrize("color", ["<omit>", None, "", "  "])
def test_create_tag_default_color(
    client: Any, project: Any, headers: dict[str, str], color: Any
) -> None:
    payload: dict[str, Any] = {"name": "x"}
    if color != "<omit>":
        payload["color"] = color
    response = client.post(f"{API}/projects/{project.id}/tags", json=payload, headers=headers)
    assert response.status_code == 201
    assert response.json()["color"] == "#6366f1"


def test_duplicate_name_in_same_project_409(
    client: Any, project: Any, tags: list[Any], headers: dict[str, str]
) -> None:
    response = client.post(
        f"{API}/projects/{project.id}/tags", json={"name": "ui"}, headers=headers
    )
    assert response.status_code == 409
    assert response.json() == {"detail": "A tag with this name already exists in this project"}


def test_same_name_allowed_in_another_project(
    client: Any, factory: Any, user: Any, tags: list[Any], headers: dict[str, str]
) -> None:
    other = factory.project(user, "Second")
    response = client.post(f"{API}/projects/{other.id}/tags", json={"name": "ui"}, headers=headers)
    assert response.status_code == 201


@pytest.mark.parametrize(
    "payload",
    [
        {"name": ""},
        {"name": "x" * 51},
        {"name": "a", "color": "red"},
        {"name": "a", "color": "#12"},
    ],
)
def test_create_tag_validation_422(
    client: Any, project: Any, headers: dict[str, str], payload: dict[str, Any]
) -> None:
    response = client.post(f"{API}/projects/{project.id}/tags", json=payload, headers=headers)
    assert response.status_code == 422


def test_delete_tag_detaches_from_feedback(
    client: Any, factory: Any, project: Any, tags: list[Any], headers: dict[str, str], db: Any
) -> None:
    ui_id = tags[0].id
    fb_id = factory.feedback(project, tags=[tags[0], tags[1]]).id
    assert client.delete(f"{API}/tags/{ui_id}", headers=headers).status_code == 204
    db.expire_all()
    assert db.get(Tag, ui_id) is None
    remaining = db.get(Feedback, fb_id)
    assert remaining is not None
    assert [t.name for t in remaining.tags] == ["billing"]
    assert client.delete(f"{API}/tags/{ui_id}", headers=headers).status_code == 404


def test_tags_require_auth(client: Any, project: Any, tags: list[Any]) -> None:
    assert client.get(f"{API}/projects/{project.id}/tags").status_code == 401
    assert client.post(f"{API}/projects/{project.id}/tags", json={"name": "a"}).status_code == 401
    assert client.delete(f"{API}/tags/{tags[0].id}").status_code == 401
