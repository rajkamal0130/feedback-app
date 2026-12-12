"""Unit tests for auth schemas and security helpers (no database required)."""

from datetime import UTC, datetime

import jwt
import pytest
from pydantic import ValidationError

from app.auth.security import (
    create_access_token,
    create_refresh_token_value,
    decode_access_token,
    hash_password,
    hash_refresh_token,
    new_token_family_id,
    refresh_token_expires_at,
    verify_password,
)
from app.config import settings
from app.exceptions import UnauthorizedError
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
)
from app.schemas.user import UserRead


def test_register_request_lowercases_email_and_strips_name() -> None:
    req = RegisterRequest(email="Alice@Example.COM", password="password1", full_name="  Alice  ")
    assert req.email == "alice@example.com"
    assert req.full_name == "Alice"


@pytest.mark.parametrize("password", ["short", "x" * 7, "x" * 73])
def test_register_request_rejects_bad_password_length(password: str) -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@example.com", password=password, full_name="A")


@pytest.mark.parametrize("password", ["x" * 8, "x" * 72])
def test_register_request_accepts_password_bounds(password: str) -> None:
    assert RegisterRequest(email="a@example.com", password=password, full_name="A").password


@pytest.mark.parametrize(
    "password",
    ["é" * 37, "😀" * 19, "a" * 70 + "é" * 2],  # <= 72 chars but > 72 UTF-8 bytes
)
def test_password_rejects_more_than_72_utf8_bytes(password: str) -> None:
    assert len(password) <= 72 < len(password.encode("utf-8"))
    with pytest.raises(ValidationError, match="at most 72 bytes"):
        RegisterRequest(email="a@example.com", password=password, full_name="A")
    with pytest.raises(ValidationError, match="at most 72 bytes"):
        ChangePasswordRequest(current_password="old-password", new_password=password)


@pytest.mark.parametrize("password", ["é" * 36, "😀" * 18, "a" * 70 + "é"])
def test_password_accepts_exactly_72_utf8_bytes(password: str) -> None:
    assert len(password.encode("utf-8")) <= 72
    assert RegisterRequest(email="a@example.com", password=password, full_name="A").password


def test_refresh_token_hash_is_sha256_hex_and_deterministic() -> None:
    import hashlib

    token = create_refresh_token_value()
    digest = hash_refresh_token(token)
    assert digest == hashlib.sha256(token.encode()).hexdigest() == hash_refresh_token(token)
    assert len(digest) == 64 and digest != token
    assert hash_refresh_token(token + "x") != digest


def test_token_family_ids_are_unique_uuid4() -> None:
    import uuid

    first, second = new_token_family_id(), new_token_family_id()
    assert first != second
    assert uuid.UUID(first).version == 4 and len(first) == 36


def test_register_request_rejects_invalid_email_and_blank_name() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(email="not-an-email", password="password1", full_name="A")
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@example.com", password="password1", full_name="   ")
    with pytest.raises(ValidationError):
        RegisterRequest(email="a@example.com", password="password1", full_name="x" * 101)


def test_login_request_normalises_email() -> None:
    assert LoginRequest(email=" Bob@Example.com ", password="pw").email == "bob@example.com"


def test_change_password_and_profile_validation() -> None:
    with pytest.raises(ValidationError):
        ChangePasswordRequest(current_password="old", new_password="short")
    assert ChangePasswordRequest(current_password="old", new_password="newpassword").new_password
    with pytest.raises(ValidationError):
        UpdateProfileRequest(full_name="")


def test_token_response_defaults_to_bearer() -> None:
    assert TokenResponse(access_token="a", refresh_token="r").token_type == "bearer"


def test_user_read_never_exposes_password_hash() -> None:
    class FakeUser:
        id = 1
        email = "a@example.com"
        full_name = "A"
        hashed_password = "secret-hash"
        is_active = True
        is_verified = False
        is_admin = False
        created_at = datetime.now(UTC)
        updated_at = datetime.now(UTC)

    data = UserRead.model_validate(FakeUser()).model_dump()
    assert "hashed_password" not in data
    assert data["email"] == "a@example.com"


def test_hash_and_verify_password() -> None:
    hashed = hash_password("correct horse")
    assert hashed != "correct horse"
    assert verify_password("correct horse", hashed)
    assert not verify_password("wrong horse", hashed)
    assert not verify_password("anything", "not-a-bcrypt-hash")


def test_access_token_roundtrip() -> None:
    token = create_access_token(42)
    payload = decode_access_token(token)
    assert payload["sub"] == "42"
    assert payload["type"] == "access"


def test_decode_rejects_tampered_and_wrong_type_tokens() -> None:
    with pytest.raises(UnauthorizedError):
        decode_access_token(create_access_token(1) + "x")
    wrong_type = jwt.encode(
        {
            "sub": "1",
            "type": "refresh",
            "iat": datetime.now(UTC),
            "exp": refresh_token_expires_at(),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    with pytest.raises(UnauthorizedError):
        decode_access_token(wrong_type)


def test_refresh_token_values_are_unique_and_expire_in_future() -> None:
    assert create_refresh_token_value() != create_refresh_token_value()
    assert refresh_token_expires_at() > datetime.now(UTC)
