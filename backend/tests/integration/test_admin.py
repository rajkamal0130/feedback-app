"""Admin module: access control, user search/pagination, (de)activation, stats."""

from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select

from app.models import RefreshToken
from tests.helpers import assert_matches_ts

API = "/api/v1/admin"


# ---------------------------------------------------------------------------
# Access control
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("GET", "/users", None),
        ("PUT", "/users/1", {"is_active": False}),
        ("GET", "/stats", None),
    ],
)
def test_non_admin_gets_403_and_anonymous_401(
    client: Any, headers: dict[str, str], method: str, path: str, body: Any
) -> None:
    forbidden = client.request(method, f"{API}{path}", json=body, headers=headers)
    assert forbidden.status_code == 403
    assert forbidden.json() == {"detail": "Admin privileges required"}
    assert client.request(method, f"{API}{path}", json=body).status_code == 401


# ---------------------------------------------------------------------------
# List / search
# ---------------------------------------------------------------------------


def test_list_users_paginated_newest_first(
    client: Any, factory: Any, admin: Any, admin_headers: dict[str, str]
) -> None:
    created = [factory.user(f"u{i}@example.com") for i in range(3)]
    response = client.get(f"{API}/users", params={"page_size": 2}, headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert_matches_ts(body, "Page")
    for item in body["items"]:
        assert_matches_ts(item, "User")
    assert body["total"] == 4
    assert [u["email"] for u in body["items"]] == [created[2].email, created[1].email]
    page2 = client.get(
        f"{API}/users", params={"page": 2, "page_size": 2}, headers=admin_headers
    ).json()
    assert [u["email"] for u in page2["items"]] == [created[0].email, admin.email]


@pytest.mark.parametrize(
    ("q", "expected"),
    [
        ("ALICE", ["alice@example.com"]),  # case-insensitive email match
        ("smith", ["bob@example.com"]),  # full_name match
        ("  bob  ", ["bob@example.com"]),  # trimmed
        ("%", ["percent%@example.com"]),  # literal %
        ("_", ["under_score@example.com"]),  # literal _
        ("zzz", []),
    ],
)
def test_search_users(
    client: Any,
    factory: Any,
    admin_headers: dict[str, str],
    q: str,
    expected: list[str],
) -> None:
    factory.user("alice@example.com", full_name="Alice Jones")
    factory.user("bob@example.com", full_name="Bob Smith")
    factory.user("percent%@example.com", full_name="Pct")
    factory.user("under_score@example.com", full_name="Under")
    body = client.get(f"{API}/users", params={"q": q}, headers=admin_headers).json()
    assert sorted(u["email"] for u in body["items"]) == sorted(expected)
    assert body["total"] == len(expected)


# ---------------------------------------------------------------------------
# Update
# ---------------------------------------------------------------------------


def test_deactivation_revokes_tokens_and_blocks_login(
    client: Any, user: Any, admin_headers: dict[str, str], db: Any
) -> None:
    tokens = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": "password123"}
    ).json()
    access = {"Authorization": f"Bearer {tokens['access_token']}"}
    assert client.get("/api/v1/auth/me", headers=access).status_code == 200

    response = client.put(
        f"{API}/users/{user.id}", json={"is_active": False}, headers=admin_headers
    )
    assert response.status_code == 200
    assert_matches_ts(response.json(), "User")
    assert response.json()["is_active"] is False

    db.expire_all()
    active_tokens = db.scalars(
        select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))
    ).all()
    assert active_tokens == []
    assert client.get("/api/v1/auth/me", headers=access).status_code == 401
    refresh = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refresh.status_code == 401
    login = client.post("/api/v1/auth/login", json={"email": user.email, "password": "password123"})
    assert login.status_code == 401

    # Reactivation restores login.
    client.put(f"{API}/users/{user.id}", json={"is_active": True}, headers=admin_headers)
    login = client.post("/api/v1/auth/login", json={"email": user.email, "password": "password123"})
    assert login.status_code == 200


def test_promote_and_demote_other_user(
    client: Any, user: Any, admin_headers: dict[str, str], headers: dict[str, str]
) -> None:
    promoted = client.put(f"{API}/users/{user.id}", json={"is_admin": True}, headers=admin_headers)
    assert promoted.json()["is_admin"] is True
    assert client.get(f"{API}/stats", headers=headers).status_code == 200
    demoted = client.put(f"{API}/users/{user.id}", json={"is_admin": False}, headers=admin_headers)
    assert demoted.json()["is_admin"] is False
    assert client.get(f"{API}/stats", headers=headers).status_code == 403


@pytest.mark.parametrize("payload", [{"is_admin": False}, {"is_active": False}])
def test_admin_cannot_demote_or_deactivate_self(
    client: Any, admin: Any, admin_headers: dict[str, str], payload: dict[str, bool]
) -> None:
    response = client.put(f"{API}/users/{admin.id}", json=payload, headers=admin_headers)
    assert response.status_code == 400
    assert response.json() == {"detail": "You cannot deactivate or demote yourself"}
    me = client.get("/api/v1/auth/me", headers=admin_headers).json()
    assert me["is_admin"] is True and me["is_active"] is True


def test_admin_noop_self_update_allowed(
    client: Any, admin: Any, admin_headers: dict[str, str]
) -> None:
    response = client.put(
        f"{API}/users/{admin.id}", json={"is_active": True, "is_admin": True}, headers=admin_headers
    )
    assert response.status_code == 200


@pytest.mark.parametrize("payload", [{"is_admin": False}, {"is_active": False}])
def test_last_active_admin_cannot_be_removed(
    factory: Any, db: Any, payload: dict[str, bool]
) -> None:
    """Service-level guard (via HTTP the acting admin always remains, so call it directly).

    Simulates the race it protects against: the acting admin lost admin rights after the
    request was authenticated, leaving the target as the only active admin.
    """
    from app.exceptions import BadRequestError
    from app.schemas.admin import AdminUserUpdate
    from app.services import admin_service

    acting = factory.user("acting@example.com", is_admin=False)
    last = factory.user("last@example.com", is_admin=True)
    with pytest.raises(BadRequestError, match="Cannot remove the last active admin"):
        admin_service.update_user(db, acting, last.id, AdminUserUpdate(**payload))
    db.expire_all()
    assert last.is_admin is True and last.is_active is True


def test_admin_can_be_demoted_while_another_active_admin_remains(
    client: Any, factory: Any, admin_headers: dict[str, str]
) -> None:
    other = factory.user("second-admin@example.com", is_admin=True)
    response = client.put(
        f"{API}/users/{other.id}", json={"is_admin": False}, headers=admin_headers
    )
    assert response.status_code == 200
    assert response.json()["is_admin"] is False


def test_inactive_admins_do_not_count_as_remaining(factory: Any, db: Any) -> None:
    from app.exceptions import BadRequestError
    from app.schemas.admin import AdminUserUpdate
    from app.services import admin_service

    acting = factory.user("acting@example.com", is_admin=True, is_active=False)
    last = factory.user("last@example.com", is_admin=True)
    with pytest.raises(BadRequestError, match="Cannot remove the last active admin"):
        admin_service.update_user(db, acting, last.id, AdminUserUpdate(is_active=False))


def test_update_unknown_user_404(client: Any, admin_headers: dict[str, str]) -> None:
    response = client.put(f"{API}/users/999999", json={"is_active": False}, headers=admin_headers)
    assert response.status_code == 404


# ---------------------------------------------------------------------------
# Stats
# ---------------------------------------------------------------------------


def test_stats(
    client: Any, factory: Any, admin: Any, user: Any, admin_headers: dict[str, str]
) -> None:
    factory.user("old@example.com", created_at=datetime.now(UTC) - timedelta(days=45))
    p = factory.project(user)
    factory.feedback_batch(p, [{}, {}, {}])
    response = client.get(f"{API}/stats", headers=admin_headers)
    assert response.status_code == 200
    body = response.json()
    assert_matches_ts(body, "AdminStats")
    assert body["total_users"] == 3
    assert body["total_projects"] == 1
    assert body["total_feedback"] == 3
    signups = body["signups_per_day"]
    assert len(signups) == 30
    for point in signups:
        assert_matches_ts(point, "TrendPoint")
    assert signups[-1]["date"] == datetime.now(UTC).date().isoformat()
    # admin + user were created "now" (inside the test transaction); "old" is out of range.
    assert sum(p["count"] for p in signups) == 2
    assert signups[-1]["count"] == 2
