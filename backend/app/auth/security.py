"""Password hashing (bcrypt) and JWT access-token helpers (PyJWT)."""

import hashlib
import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.config import settings
from app.exceptions import UnauthorizedError

ACCESS_TOKEN_TYPE = "access"
# bcrypt only uses the first 72 bytes; bcrypt>=5 raises instead of truncating.
_BCRYPT_MAX_BYTES = 72


def _password_bytes(password: str) -> bytes:
    return password.encode("utf-8")[:_BCRYPT_MAX_BYTES]


def hash_password(password: str) -> str:
    """Return a bcrypt hash of ``password`` (as a UTF-8 string)."""
    return bcrypt.hashpw(_password_bytes(password), bcrypt.gensalt()).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check ``plain_password`` against a bcrypt hash; False on mismatch or bad hash."""
    try:
        return bcrypt.checkpw(_password_bytes(plain_password), hashed_password.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def create_access_token(subject: str | int, extra: dict[str, Any] | None = None) -> str:
    """Create a signed access JWT with claims ``sub``, ``type``, ``iat``, ``exp``.

    ``extra`` claims are merged in but cannot override the reserved ones.
    """
    now = datetime.now(UTC)
    payload: dict[str, Any] = dict(extra or {})
    payload.update(
        {
            "sub": str(subject),
            "type": ACCESS_TOKEN_TYPE,
            "iat": now,
            "exp": now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        }
    )
    return jwt.encode(payload, settings.SECRET_KEY, algorithm=settings.ALGORITHM)


def create_refresh_token_value() -> str:
    """Return a new opaque, URL-safe refresh token (stored server-side)."""
    return secrets.token_urlsafe(48)


def hash_refresh_token(token: str) -> str:
    """SHA-256 hex digest of a raw refresh token (only the digest is stored server-side).

    The raw value is 48 random bytes, so a fast unsalted hash is sufficient: it cannot be
    brute-forced, and a leaked database row cannot be replayed as a token.
    """
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def new_token_family_id() -> str:
    """Identifier shared by every refresh token rotated from one login (UUID4 string)."""
    return str(uuid.uuid4())


def refresh_token_expires_at() -> datetime:
    """Return the UTC expiry timestamp for a refresh token issued now."""
    return datetime.now(UTC) + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate an access JWT.

    Raises:
        UnauthorizedError: if the token is invalid, expired, or not an access token.
    """
    try:
        payload: dict[str, Any] = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM],
            options={"require": ["sub", "exp", "iat"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise UnauthorizedError("Token has expired") from exc
    except jwt.PyJWTError as exc:
        raise UnauthorizedError("Invalid token") from exc
    if payload.get("type") != ACCESS_TOKEN_TYPE:
        raise UnauthorizedError("Invalid token type")
    return payload
