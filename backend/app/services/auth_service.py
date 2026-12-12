"""Authentication business logic: registration, login, token rotation, profile.

Refresh tokens are opaque random strings; only their SHA-256 digest is persisted. Every
login starts a new token *family*; each rotation revokes the presented token and issues
its successor in the same family. Presenting an already-revoked token again means it was
copied (reuse), so the whole family is revoked and the legitimate holder must log in again.
"""

import logging
import secrets
from datetime import UTC, datetime, timedelta
from functools import cache

from sqlalchemy import delete, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.auth.security import (
    create_access_token,
    create_refresh_token_value,
    hash_password,
    hash_refresh_token,
    new_token_family_id,
    refresh_token_expires_at,
    verify_password,
)
from app.exceptions import BadRequestError, ConflictError, UnauthorizedError
from app.models import RefreshToken, User
from app.schemas.auth import RegisterRequest, TokenResponse

logger = logging.getLogger(__name__)

INVALID_CREDENTIALS = "Invalid email or password"
INVALID_REFRESH_TOKEN = "Invalid or expired refresh token"
# Expired refresh-token rows are kept this long (for reuse detection), then purged.
EXPIRED_TOKEN_RETENTION = timedelta(days=1)


@cache
def _dummy_password_hash() -> str:
    """A bcrypt hash of a random password, computed once on first use.

    Verifying against it when the email is unknown makes failed logins take the same time
    whether or not the account exists (no user enumeration via response timing).
    """
    return hash_password(secrets.token_urlsafe(32))


def get_user_by_email(db: Session, email: str) -> User | None:
    """Return the user with this (case-insensitive) email, or None."""
    return db.scalar(select(User).where(User.email == email.strip().lower()))


def register_user(db: Session, data: RegisterRequest) -> User:
    """
    Create a new (non-admin) user account.

    Raises:
        ConflictError: if the email is already registered.
    """
    email = data.email.strip().lower()
    if get_user_by_email(db, email) is not None:
        raise ConflictError("Email already registered")
    user = User(email=email, hashed_password=hash_password(data.password), full_name=data.full_name)
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("Email already registered") from exc
    db.refresh(user)
    logger.info("Registered user id=%s", user.id)
    return user


def authenticate(db: Session, email: str, password: str) -> User:
    """
    Verify credentials and return the active user.

    Raises:
        UnauthorizedError: generic message for unknown email, wrong password or inactive user.
    """
    user = get_user_by_email(db, email)
    if user is None:
        verify_password(password, _dummy_password_hash())  # equalise timing
        raise UnauthorizedError(INVALID_CREDENTIALS)
    if not verify_password(password, user.hashed_password) or not user.is_active:
        raise UnauthorizedError(INVALID_CREDENTIALS)
    return user


def _purge_expired_tokens(db: Session, user_id: int, now: datetime) -> None:
    """Delete the user's refresh tokens that expired more than a day ago (no commit)."""
    db.execute(
        delete(RefreshToken)
        .where(
            RefreshToken.user_id == user_id,
            RefreshToken.expires_at < now - EXPIRED_TOKEN_RETENTION,
        )
        .execution_options(synchronize_session=False)
    )


def issue_tokens(db: Session, user: User, family_id: str | None = None) -> TokenResponse:
    """
    Create an access token plus a persisted refresh token for ``user`` and commit.

    Args:
        db: Database session
        user: The authenticated user
        family_id: Token family to continue (rotation); ``None`` starts a new family (login)

    Returns:
        The token pair; only the refresh token's SHA-256 digest is stored.
    """
    _purge_expired_tokens(db, user.id, datetime.now(UTC))
    refresh_value = create_refresh_token_value()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(refresh_value),
            family_id=family_id or new_token_family_id(),
            expires_at=refresh_token_expires_at(),
        )
    )
    db.commit()
    return TokenResponse(access_token=create_access_token(user.id), refresh_token=refresh_value)


def login(db: Session, email: str, password: str) -> TokenResponse:
    """Authenticate and issue a new token pair (in a new token family)."""
    user = authenticate(db, email, password)
    logger.info("User id=%s logged in", user.id)
    return issue_tokens(db, user)


def _revoke_family(db: Session, family_id: str) -> None:
    """Revoke every still-active token of a family (no commit)."""
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked.is_(False))
        .values(revoked=True)
        .execution_options(synchronize_session=False)
    )


def rotate_refresh_token(db: Session, token: str) -> TokenResponse:
    """
    Revoke the given refresh token and issue a fresh token pair in the same family.

    The revocation is a single conditional ``UPDATE ... RETURNING``, so two concurrent
    requests with the same token cannot both succeed.

    Raises:
        UnauthorizedError: unknown, revoked (reuse - the family is revoked) or expired
            token, or inactive/missing user.
    """
    token_hash = hash_refresh_token(token)
    now = datetime.now(UTC)
    claimed = db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked.is_(False),
            RefreshToken.expires_at > now,
        )
        .values(revoked=True)
        .returning(RefreshToken.user_id, RefreshToken.family_id)
        .execution_options(synchronize_session=False)
    ).first()
    if claimed is None:
        reused_family = db.scalar(
            select(RefreshToken.family_id).where(
                RefreshToken.token_hash == token_hash, RefreshToken.revoked.is_(True)
            )
        )
        if reused_family is not None:
            logger.warning(
                "Refresh token reuse detected (family %s); revoking the whole family",
                reused_family,
            )
            _revoke_family(db, reused_family)
            db.commit()
        else:
            db.rollback()
        raise UnauthorizedError(INVALID_REFRESH_TOKEN)
    user_id, family_id = claimed
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        db.rollback()
        raise UnauthorizedError(INVALID_REFRESH_TOKEN)
    return issue_tokens(db, user, family_id=family_id)  # commits revocation + new token


def revoke_refresh_token(db: Session, token: str) -> None:
    """Revoke a refresh token if it exists. Silently ignores unknown or revoked tokens."""
    db.execute(
        update(RefreshToken)
        .where(
            RefreshToken.token_hash == hash_refresh_token(token),
            RefreshToken.revoked.is_(False),
        )
        .values(revoked=True)
        .execution_options(synchronize_session=False)
    )
    db.commit()


def revoke_all_user_tokens(db: Session, user: User) -> None:
    """Revoke every active refresh token of ``user`` (does not commit)."""
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user.id, RefreshToken.revoked.is_(False))
        .values(revoked=True)
    )


def update_profile(db: Session, user: User, full_name: str) -> User:
    """Update the user's display name and commit."""
    user.full_name = full_name
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, current_password: str, new_password: str) -> None:
    """
    Change the user's password and revoke all their refresh tokens.

    Raises:
        BadRequestError: if ``current_password`` is wrong.
    """
    if not verify_password(current_password, user.hashed_password):
        raise BadRequestError("Current password is incorrect")
    user.hashed_password = hash_password(new_password)
    revoke_all_user_tokens(db, user)
    db.commit()
    logger.info("User id=%s changed password; refresh tokens revoked", user.id)
