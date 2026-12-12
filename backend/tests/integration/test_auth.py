"""Auth module: register, login, refresh rotation, logout, profile, password, rate limits."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select

from app.auth.security import hash_refresh_token
from app.config import settings
from app.models import RefreshToken, User
from tests.helpers import assert_matches_ts

API = "/api/v1/auth"
PASSWORD = "password123"


def _login(client: Any, email: str, password: str = PASSWORD) -> Any:
    return client.post(f"{API}/login", json={"email": email, "password": password})


def _stored(db: Any, raw_token: str) -> RefreshToken | None:
    """The refresh_tokens row for a raw token (rows hold only the SHA-256 digest)."""
    db.expire_all()
    return db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_refresh_token(raw_token))
    )


# ---------------------------------------------------------------------------
# Register
# ---------------------------------------------------------------------------


def test_register_creates_user_with_frontend_shape(client: Any, db: Any) -> None:
    response = client.post(
        f"{API}/register",
        json={"email": "New.Person@Example.COM", "password": PASSWORD, "full_name": "  New P  "},
    )
    assert response.status_code == 201
    body = response.json()
    assert_matches_ts(body, "User")
    assert body["email"] == "new.person@example.com"
    assert body["full_name"] == "New P"
    assert body["is_active"] is True
    assert body["is_admin"] is False
    assert body["is_verified"] is False
    assert "hashed_password" not in body and "password" not in body
    stored = db.scalar(select(User).where(User.email == "new.person@example.com"))
    assert stored is not None
    assert stored.hashed_password != PASSWORD and stored.hashed_password.startswith("$2")


def test_register_duplicate_email_is_case_insensitive_409(client: Any, user: Any) -> None:
    response = client.post(
        f"{API}/register",
        json={"email": user.email.upper(), "password": PASSWORD, "full_name": "Dup"},
    )
    assert response.status_code == 409
    assert response.json() == {"detail": "Email already registered"}


def test_register_validation_errors_422(client: Any) -> None:
    for payload in (
        {"email": "not-an-email", "password": PASSWORD, "full_name": "A"},
        {"email": "a@example.com", "password": "short", "full_name": "A"},
        {"email": "a@example.com", "password": PASSWORD, "full_name": "   "},
        {"email": "a@example.com", "password": PASSWORD},
        # 37 chars but 74 UTF-8 bytes: bcrypt would silently truncate it.
        {"email": "a@example.com", "password": "é" * 37, "full_name": "A"},
    ):
        assert client.post(f"{API}/register", json=payload).status_code == 422, payload


# ---------------------------------------------------------------------------
# Login
# ---------------------------------------------------------------------------


def test_login_returns_token_pair(client: Any, user: Any, db: Any) -> None:
    response = _login(client, "  OWNER@example.com ")
    assert response.status_code == 200
    body = response.json()
    assert_matches_ts(body, "TokenResponse")
    assert body["token_type"] == "bearer"
    stored = _stored(db, body["refresh_token"])
    assert stored is not None and stored.user_id == user.id and stored.revoked is False
    # The raw token is never persisted.
    assert stored.token_hash != body["refresh_token"] and len(stored.token_hash) == 64
    assert len(stored.family_id) == 36
    me = client.get(f"{API}/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.status_code == 200
    assert me.json()["id"] == user.id


def test_login_wrong_password_and_unknown_email_same_401(client: Any, user: Any) -> None:
    wrong = _login(client, user.email, "wrong-password")
    unknown = _login(client, "nobody@example.com")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json() == {"detail": "Invalid email or password"}


def test_deactivated_user_cannot_log_in(client: Any, factory: Any) -> None:
    inactive = factory.user("inactive@example.com", is_active=False)
    response = _login(client, inactive.email)
    assert response.status_code == 401


# ---------------------------------------------------------------------------
# /me
# ---------------------------------------------------------------------------


def test_me_requires_valid_token(client: Any) -> None:
    assert client.get(f"{API}/me").status_code == 401
    bad = client.get(f"{API}/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert bad.status_code == 401
    assert bad.headers.get("www-authenticate") == "Bearer"
    basic = client.get(f"{API}/me", headers={"Authorization": "Basic abc"})
    assert basic.status_code == 401


def test_me_returns_current_user(client: Any, user: Any, headers: dict[str, str]) -> None:
    response = client.get(f"{API}/me", headers=headers)
    assert response.status_code == 200
    assert_matches_ts(response.json(), "User")
    assert response.json()["email"] == user.email


def test_access_token_of_deactivated_user_is_rejected(
    client: Any, user: Any, headers: dict[str, str], db: Any
) -> None:
    user.is_active = False
    db.commit()
    assert client.get(f"{API}/me", headers=headers).status_code == 401


def test_update_profile(client: Any, headers: dict[str, str]) -> None:
    response = client.put(f"{API}/me", json={"full_name": "  Renamed  "}, headers=headers)
    assert response.status_code == 200
    assert response.json()["full_name"] == "Renamed"
    assert client.put(f"{API}/me", json={"full_name": ""}, headers=headers).status_code == 422


# ---------------------------------------------------------------------------
# Refresh / logout
# ---------------------------------------------------------------------------


def _refresh(client: Any, token: str) -> Any:
    return client.post(f"{API}/refresh", json={"refresh_token": token})


def test_refresh_rotates_within_the_same_family(client: Any, user: Any, db: Any) -> None:
    first = _login(client, user.email).json()
    rotated = _refresh(client, first["refresh_token"])
    assert rotated.status_code == 200
    second = rotated.json()
    assert_matches_ts(second, "TokenResponse")
    assert second["refresh_token"] != first["refresh_token"]
    old_row, new_row = _stored(db, first["refresh_token"]), _stored(db, second["refresh_token"])
    assert old_row is not None and new_row is not None
    assert old_row.revoked is True and new_row.revoked is False
    assert old_row.family_id == new_row.family_id
    # The new token keeps rotating normally.
    third = _refresh(client, second["refresh_token"])
    assert third.status_code == 200


def test_refresh_token_reuse_revokes_the_whole_family(client: Any, user: Any, db: Any) -> None:
    first = _login(client, user.email).json()
    second = _refresh(client, first["refresh_token"]).json()
    other_session = _login(client, user.email).json()  # a separate login = separate family

    # Replaying the already-rotated token is treated as theft ...
    reuse = _refresh(client, first["refresh_token"])
    assert reuse.status_code == 401
    assert reuse.json() == {"detail": "Invalid or expired refresh token"}
    # ... so the legitimate successor in that family is revoked too,
    assert _refresh(client, second["refresh_token"]).status_code == 401
    family = _stored(db, first["refresh_token"]).family_id  # type: ignore[union-attr]
    live = db.scalars(
        select(RefreshToken).where(
            RefreshToken.family_id == family, RefreshToken.revoked.is_(False)
        )
    ).all()
    assert live == []
    # ... while other sessions (families) are untouched.
    assert _refresh(client, other_session["refresh_token"]).status_code == 200


def test_refresh_rejects_unknown_and_expired_tokens(client: Any, user: Any, factory: Any) -> None:
    assert _refresh(client, "nope").status_code == 401
    _, expired = factory.refresh_token(user, expires_at=datetime.now(UTC) - timedelta(seconds=1))
    response = _refresh(client, expired)
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or expired refresh token"}


def test_expired_token_does_not_trigger_family_revocation(
    client: Any, user: Any, factory: Any, db: Any
) -> None:
    sibling, sibling_raw = factory.refresh_token(user)
    _, expired = factory.refresh_token(
        user,
        family_id=sibling.family_id,
        expires_at=datetime.now(UTC) - timedelta(seconds=1),
    )
    assert _refresh(client, expired).status_code == 401
    assert _refresh(client, sibling_raw).status_code == 200


def test_issuing_tokens_purges_long_expired_rows(
    client: Any, user: Any, other_user: Any, factory: Any, db: Any
) -> None:
    long_ago = datetime.now(UTC) - timedelta(days=3)
    recently = datetime.now(UTC) - timedelta(hours=1)
    old_row, _ = factory.refresh_token(user, expires_at=long_ago)
    recent_row, _ = factory.refresh_token(user, expires_at=recently)
    others_row, _ = factory.refresh_token(other_user, expires_at=long_ago)
    ids = (old_row.id, recent_row.id, others_row.id)
    assert _login(client, user.email).status_code == 200
    db.expire_all()
    remaining = set(db.scalars(select(RefreshToken.id).where(RefreshToken.id.in_(ids))).all())
    # Only the user's rows expired > 1 day ago are deleted; other users are untouched.
    assert remaining == {recent_row.id, others_row.id}


def test_deactivated_user_cannot_refresh(client: Any, user: Any, db: Any) -> None:
    tokens = _login(client, user.email).json()
    user.is_active = False
    db.commit()
    response = client.post(f"{API}/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 401


def test_logout_revokes_refresh_token_and_is_idempotent(client: Any, user: Any, db: Any) -> None:
    tokens = _login(client, user.email).json()
    response = client.post(f"{API}/logout", json={"refresh_token": tokens["refresh_token"]})
    assert response.status_code == 200
    assert _stored(db, tokens["refresh_token"]).revoked is True  # type: ignore[union-attr]
    assert_matches_ts(response.json(), "MessageResponse")
    assert response.json() == {"message": "Logged out"}
    refresh = client.post(f"{API}/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refresh.status_code == 401
    # Logging out twice / with an unknown token still succeeds.
    again = client.post(f"{API}/logout", json={"refresh_token": tokens["refresh_token"]})
    assert again.status_code == 200
    unknown = client.post(f"{API}/logout", json={"refresh_token": "unknown"})
    assert unknown.status_code == 200


# ---------------------------------------------------------------------------
# Change password
# ---------------------------------------------------------------------------


def test_change_password_wrong_current_400(client: Any, headers: dict[str, str]) -> None:
    response = client.put(
        f"{API}/me/password",
        json={"current_password": "wrong-one", "new_password": "newpassword1"},
        headers=headers,
    )
    assert response.status_code == 400
    assert response.json() == {"detail": "Current password is incorrect"}


def test_change_password_revokes_sessions_and_swaps_credentials(
    client: Any, user: Any, headers: dict[str, str], db: Any
) -> None:
    tokens = _login(client, user.email).json()
    response = client.put(
        f"{API}/me/password",
        json={"current_password": PASSWORD, "new_password": "brand-new-pass"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json() == {"message": "Password updated"}
    db.expire_all()
    active = db.scalars(
        select(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))
    ).all()
    assert active == []
    refresh = client.post(f"{API}/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert refresh.status_code == 401
    assert _login(client, user.email).status_code == 401
    assert _login(client, user.email, "brand-new-pass").status_code == 200


# ---------------------------------------------------------------------------
# Rate limiting (limiter ENABLED with fresh counters)
# ---------------------------------------------------------------------------


def _limit_count(limit: str) -> int:
    return int(limit.split("/")[0].split()[0])


def test_login_is_rate_limited(rate_limited_client: Any, user: Any) -> None:
    allowed = _limit_count(settings.AUTH_RATE_LIMIT)
    for _ in range(allowed):
        assert _login(rate_limited_client, user.email, "wrong-password").status_code == 401
    blocked = _login(rate_limited_client, user.email)
    assert blocked.status_code == 429


def test_register_is_rate_limited(rate_limited_client: Any) -> None:
    allowed = _limit_count(settings.AUTH_RATE_LIMIT)
    for i in range(allowed):
        response = rate_limited_client.post(
            f"{API}/register",
            json={"email": f"rl{i}@example.com", "password": PASSWORD, "full_name": "RL"},
        )
        assert response.status_code == 201
    blocked = rate_limited_client.post(
        f"{API}/register",
        json={"email": "rl-final@example.com", "password": PASSWORD, "full_name": "RL"},
    )
    assert blocked.status_code == 429


def test_rate_limited_response_shape(rate_limited_client: Any, user: Any) -> None:
    for _ in range(_limit_count(settings.AUTH_RATE_LIMIT)):
        _login(rate_limited_client, user.email, "wrong-password")
    blocked = _login(rate_limited_client, user.email)
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "Too many requests, please try again later."}
    assert int(blocked.headers["retry-after"]) >= 1


def test_refresh_is_rate_limited(rate_limited_client: Any) -> None:
    allowed = _limit_count(settings.REFRESH_RATE_LIMIT)
    for _ in range(allowed):
        assert _refresh(rate_limited_client, "unknown-token").status_code == 401
    assert _refresh(rate_limited_client, "unknown-token").status_code == 429


def test_change_password_is_rate_limited(rate_limited_client: Any, headers: dict[str, str]) -> None:
    body = {"current_password": "wrong-one", "new_password": "newpassword1"}
    url = f"{API}/me/password"
    for _ in range(_limit_count(settings.AUTH_RATE_LIMIT)):
        assert rate_limited_client.put(url, json=body, headers=headers).status_code == 400
    assert rate_limited_client.put(url, json=body, headers=headers).status_code == 429
