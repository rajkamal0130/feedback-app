"""Feedback module: inbox filters, search escaping, pagination, CRUD and tag assignment."""

from typing import Any

import pytest

from app.models import Feedback, FeedbackStatus
from tests.helpers import assert_matches_ts, utc

API = "/api/v1"


def _titles(response: Any) -> list[str]:
    assert response.status_code == 200, response.text
    return [item["title"] for item in response.json()["items"]]


def _list(client: Any, project: Any, headers: dict[str, str], **params: Any) -> Any:
    return client.get(f"{API}/projects/{project.id}/feedback", params=params, headers=headers)


@pytest.fixture
def inbox(factory: Any, project: Any, tags: list[Any]) -> dict[str, Any]:
    """Five feedback items with distinct attributes and controlled timestamps."""
    ui, billing, mobile = tags
    items = factory.feedback_batch(
        project,
        [
            {
                "title": "Login button broken",
                "message": "Clicking LOGIN does nothing",
                "category": "bug",
                "status": "new",
                "rating": 1,
                "created_at": utc(2026, 3, 1, 9),
                "tags": [ui],
            },
            {
                "title": "Dark mode please",
                "message": "My eyes hurt",
                "category": "feature_request",
                "status": "planned",
                "rating": 4,
                "created_at": utc(2026, 3, 2, 0),
                "tags": [ui, mobile],
            },
            {
                "title": "Invoice total wrong",
                "message": "Discount of 100% not applied",
                "category": "bug",
                "status": "in_progress",
                "rating": 2,
                "created_at": utc(2026, 3, 3, 23),
                "tags": [billing],
            },
            {
                "title": "Love it",
                "message": "Great product, 1000 stars",
                "category": "praise",
                "status": "done",
                "rating": 5,
                "created_at": utc(2026, 3, 5, 12),
            },
            {
                "title": "snake_case naming",
                "message": "Use under_scores consistently",
                "category": "improvement",
                "status": "closed",
                "rating": None,
                "created_at": utc(2026, 3, 7, 12),
            },
        ],
    )
    return {"items": items, "ui": ui, "billing": billing, "mobile": mobile}


# ---------------------------------------------------------------------------
# Listing, pagination, shape
# ---------------------------------------------------------------------------


def test_list_shape_and_newest_first(
    client: Any, project: Any, headers: dict[str, str], inbox: dict[str, Any]
) -> None:
    response = _list(client, project, headers)
    assert response.status_code == 200
    body = response.json()
    assert_matches_ts(body, "Page")
    assert body["total"] == 5 and body["page"] == 1 and body["page_size"] == 20
    for item in body["items"]:
        assert_matches_ts(item, "Feedback")
        for tag in item["tags"]:
            assert_matches_ts(tag, "Tag")
    assert [i["title"] for i in body["items"]] == [
        "snake_case naming",
        "Love it",
        "Invoice total wrong",
        "Dark mode please",
        "Login button broken",
    ]


def test_pagination(
    client: Any, project: Any, headers: dict[str, str], inbox: dict[str, Any]
) -> None:
    page1 = _list(client, project, headers, page=1, page_size=2).json()
    page3 = _list(client, project, headers, page=3, page_size=2).json()
    beyond = _list(client, project, headers, page=9, page_size=2).json()
    assert [i["title"] for i in page1["items"]] == ["snake_case naming", "Love it"]
    assert [i["title"] for i in page3["items"]] == ["Login button broken"]
    assert page1["total"] == page3["total"] == beyond["total"] == 5
    assert beyond["items"] == []
    assert page3["page"] == 3 and page3["page_size"] == 2


@pytest.mark.parametrize(
    "params",
    [{"page": 0}, {"page_size": 0}, {"page_size": 101}, {"rating": 6}, {"status": "bogus"}],
)
def test_invalid_list_params_422(
    client: Any, project: Any, headers: dict[str, str], params: dict[str, Any]
) -> None:
    assert _list(client, project, headers, **params).status_code == 422


def test_page_size_100_allowed(client: Any, project: Any, headers: dict[str, str]) -> None:
    assert _list(client, project, headers, page_size=100).status_code == 200


# ---------------------------------------------------------------------------
# Filters
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("params", "expected"),
    [
        ({"status": "new"}, ["Login button broken"]),
        ({"status": "done"}, ["Love it"]),
        ({"category": "bug"}, ["Invoice total wrong", "Login button broken"]),
        ({"rating": 4}, ["Dark mode please"]),
        ({"from": "2026-03-02", "to": "2026-03-03"}, ["Invoice total wrong", "Dark mode please"]),
        ({"from": "2026-03-05"}, ["snake_case naming", "Love it"]),
        ({"to": "2026-03-01"}, ["Login button broken"]),
        ({"q": "login"}, ["Login button broken"]),  # case-insensitive, title
        ({"q": "EYES"}, ["Dark mode please"]),  # message match
        ({"q": "  invoice  "}, ["Invoice total wrong"]),  # trimmed
        ({"q": "nothing-matches"}, []),
        ({"category": "bug", "rating": 2}, ["Invoice total wrong"]),
        ({"category": "bug", "status": "done"}, []),
    ],
)
def test_filters(
    client: Any,
    project: Any,
    headers: dict[str, str],
    inbox: dict[str, Any],
    params: dict[str, Any],
    expected: list[str],
) -> None:
    response = _list(client, project, headers, **params)
    assert _titles(response) == expected
    assert response.json()["total"] == len(expected)


def test_tag_filter(
    client: Any, project: Any, headers: dict[str, str], inbox: dict[str, Any]
) -> None:
    ui = _list(client, project, headers, tag_id=inbox["ui"].id)
    assert _titles(ui) == ["Dark mode please", "Login button broken"]
    billing = _list(client, project, headers, tag_id=inbox["billing"].id, category="bug")
    assert _titles(billing) == ["Invoice total wrong"]


def test_tag_filter_with_foreign_tag_returns_nothing(
    client: Any, factory: Any, other_user: Any, project: Any, headers: dict[str, str], inbox: Any
) -> None:
    foreign = factory.tag(factory.project(other_user), "ui")
    assert _titles(_list(client, project, headers, tag_id=foreign.id)) == []


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("100%", ["Invoice total wrong"]),  # literal %, must NOT match "1000"
        ("%", ["Invoice total wrong"]),
        ("_", ["snake_case naming"]),  # literal _, not "any single char"
        ("e_c", ["snake_case naming"]),
        ("10_0", []),
        ("\\", []),
    ],
)
def test_search_escapes_like_wildcards(
    client: Any,
    project: Any,
    headers: dict[str, str],
    inbox: dict[str, Any],
    q: str,
    expected: list[str],
) -> None:
    assert _titles(_list(client, project, headers, q=q)) == expected


def test_search_backslash_is_literal(
    client: Any, factory: Any, project: Any, headers: dict[str, str]
) -> None:
    factory.feedback(project, title="Path C:\\temp fails")
    factory.feedback(project, title="Path C:temp fails")
    assert _titles(_list(client, project, headers, q="C:\\temp")) == ["Path C:\\temp fails"]


def test_filters_are_scoped_to_project(
    client: Any, factory: Any, user: Any, project: Any, headers: dict[str, str]
) -> None:
    sibling = factory.project(user, "Sibling")
    factory.feedback(sibling, title="Sibling item", category="bug")
    factory.feedback(project, title="Mine", category="bug")
    assert _titles(_list(client, project, headers, category="bug")) == ["Mine"]


# ---------------------------------------------------------------------------
# Manual create
# ---------------------------------------------------------------------------


def test_manual_create(client: Any, project: Any, headers: dict[str, str]) -> None:
    response = client.post(
        f"{API}/projects/{project.id}/feedback",
        json={
            "title": "  Phone call  ",
            "message": "Customer\x00 called",
            "category": "improvement",
            "rating": 3,
            "submitter_name": "  ",
            "submitter_email": "Cust@Example.com",
        },
        headers=headers,
    )
    assert response.status_code == 201
    body = response.json()
    assert_matches_ts(body, "Feedback")
    assert body["title"] == "Phone call"
    assert body["message"] == "Customer called"
    assert body["source"] == "manual"
    assert body["status"] == "new"
    assert body["category"] == "improvement"
    assert body["submitter_name"] is None
    assert body["submitter_email"] is not None
    assert body["tags"] == []


def test_manual_create_defaults_category_other(
    client: Any, project: Any, headers: dict[str, str]
) -> None:
    response = client.post(
        f"{API}/projects/{project.id}/feedback",
        json={"title": "t", "message": "m", "category": None},
        headers=headers,
    )
    assert response.status_code == 201
    assert response.json()["category"] == "other"
    assert response.json()["rating"] is None


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "", "message": "m"},
        {"title": "   ", "message": "m"},
        {"title": "t", "message": "m" * 5001},
        {"title": "t" * 201, "message": "m"},
        {"title": "t", "message": "m", "rating": 0},
        {"title": "t", "message": "m", "rating": 6},
        {"title": "t", "message": "m", "category": "nope"},
        {"title": "t", "message": "m", "submitter_email": "not-email"},
    ],
)
def test_manual_create_validation_422(
    client: Any, project: Any, headers: dict[str, str], payload: dict[str, Any]
) -> None:
    response = client.post(f"{API}/projects/{project.id}/feedback", json=payload, headers=headers)
    assert response.status_code == 422


def test_html_is_stored_and_returned_verbatim_as_json_text(
    client: Any, project: Any, headers: dict[str, str]
) -> None:
    """Text is stored as plain text; rendering safety is the frontend's job (React escapes)."""
    payload = "<img src=x onerror=alert(1)><script>alert('x')</script>"
    created = client.post(
        f"{API}/projects/{project.id}/feedback",
        json={"title": payload, "message": payload},
        headers=headers,
    )
    assert created.status_code == 201
    detail = client.get(f"{API}/feedback/{created.json()['id']}", headers=headers)
    assert detail.headers["content-type"].startswith("application/json")
    assert detail.json()["message"] == payload


# ---------------------------------------------------------------------------
# Detail / update / delete
# ---------------------------------------------------------------------------


def test_detail_includes_tags(client: Any, headers: dict[str, str], inbox: dict[str, Any]) -> None:
    item = inbox["items"][1]
    response = client.get(f"{API}/feedback/{item.id}", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert_matches_ts(body, "Feedback")
    assert sorted(t["name"] for t in body["tags"]) == ["mobile", "ui"]
    assert client.get(f"{API}/feedback/999999", headers=headers).status_code == 404


def test_update_status_and_category(
    client: Any, headers: dict[str, str], inbox: dict[str, Any]
) -> None:
    item = inbox["items"][0]
    response = client.put(
        f"{API}/feedback/{item.id}",
        json={"status": "under_review", "category": "improvement"},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "under_review"
    assert body["category"] == "improvement"
    assert [t["name"] for t in body["tags"]] == ["ui"]  # tag_ids omitted -> unchanged


def test_update_null_fields_are_ignored(
    client: Any, headers: dict[str, str], inbox: dict[str, Any]
) -> None:
    item = inbox["items"][1]
    response = client.put(
        f"{API}/feedback/{item.id}",
        json={"status": None, "category": None, "tag_ids": None},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["status"] == "planned"
    assert len(response.json()["tags"]) == 2


def test_tag_ids_replace_the_tag_set(
    client: Any, headers: dict[str, str], inbox: dict[str, Any]
) -> None:
    item = inbox["items"][1]  # ui + mobile
    url = f"{API}/feedback/{item.id}"
    replaced = client.put(url, json={"tag_ids": [inbox["billing"].id]}, headers=headers)
    assert replaced.status_code == 200
    assert [t["name"] for t in replaced.json()["tags"]] == ["billing"]
    dupes = client.put(
        url, json={"tag_ids": [inbox["ui"].id, inbox["ui"].id, inbox["mobile"].id]}, headers=headers
    )
    assert sorted(t["name"] for t in dupes.json()["tags"]) == ["mobile", "ui"]
    cleared = client.put(url, json={"tag_ids": []}, headers=headers)
    assert cleared.json()["tags"] == []


def test_cross_project_tag_is_rejected_400_without_partial_update(
    client: Any,
    factory: Any,
    user: Any,
    headers: dict[str, str],
    inbox: dict[str, Any],
    db: Any,
) -> None:
    sibling_tag = factory.tag(factory.project(user, "Sibling"), "foreign")
    item = inbox["items"][0]
    response = client.put(
        f"{API}/feedback/{item.id}",
        json={"status": "done", "tag_ids": [inbox["ui"].id, sibling_tag.id]},
        headers=headers,
    )
    assert response.status_code == 400
    assert response.json() == {"detail": "One or more tags do not exist in this project"}
    db.expire_all()
    fresh = db.get(Feedback, item.id)
    assert fresh.status == FeedbackStatus.new
    assert [t.name for t in fresh.tags] == ["ui"]


def test_unknown_tag_id_400(client: Any, headers: dict[str, str], inbox: dict[str, Any]) -> None:
    response = client.put(
        f"{API}/feedback/{inbox['items'][0].id}", json={"tag_ids": [987654]}, headers=headers
    )
    assert response.status_code == 400


def test_update_invalid_status_422(
    client: Any, headers: dict[str, str], inbox: dict[str, Any]
) -> None:
    response = client.put(
        f"{API}/feedback/{inbox['items'][0].id}", json={"status": "archived"}, headers=headers
    )
    assert response.status_code == 422


def test_delete_feedback(
    client: Any, headers: dict[str, str], inbox: dict[str, Any], db: Any
) -> None:
    item_id, project_id = inbox["items"][0].id, inbox["items"][0].project_id
    assert client.delete(f"{API}/feedback/{item_id}", headers=headers).status_code == 204
    assert client.get(f"{API}/feedback/{item_id}", headers=headers).status_code == 404
    db.expire_all()
    assert db.get(Feedback, item_id) is None
    # Tags themselves survive; only the association rows are gone.
    assert len(client.get(f"{API}/projects/{project_id}/tags", headers=headers).json()) == 3


def test_feedback_endpoints_require_auth(client: Any, inbox: dict[str, Any]) -> None:
    item = inbox["items"][0]
    assert client.get(f"{API}/feedback/{item.id}").status_code == 401
    assert client.put(f"{API}/feedback/{item.id}", json={}).status_code == 401
    assert client.delete(f"{API}/feedback/{item.id}").status_code == 401
    assert client.get(f"{API}/projects/{item.project_id}/feedback").status_code == 401
