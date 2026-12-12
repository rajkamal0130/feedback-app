"""Authentication endpoints: register, login, token refresh/logout and profile."""

from fastapi import APIRouter, Request, status

from app.config import settings
from app.dependencies import CurrentUser, DbSession
from app.models import User
from app.rate_limit import limiter
from app.schemas.auth import (
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
    UpdateProfileRequest,
)
from app.schemas.common import MessageResponse
from app.schemas.user import UserRead
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
@limiter.limit(settings.AUTH_RATE_LIMIT)
def register(request: Request, data: RegisterRequest, db: DbSession) -> User:
    """Create a new account (409 if the email is already registered)."""
    return auth_service.register_user(db, data)


@router.post("/login", response_model=TokenResponse)
@limiter.limit(settings.AUTH_RATE_LIMIT)
def login(request: Request, data: LoginRequest, db: DbSession) -> TokenResponse:
    """Exchange email/password for an access + refresh token pair."""
    return auth_service.login(db, data.email, data.password)


@router.post("/refresh", response_model=TokenResponse)
@limiter.limit(settings.REFRESH_RATE_LIMIT)
def refresh(request: Request, data: RefreshRequest, db: DbSession) -> TokenResponse:
    """Rotate a refresh token: revoke it and issue a new token pair."""
    return auth_service.rotate_refresh_token(db, data.refresh_token)


@router.post("/logout", response_model=MessageResponse)
def logout(data: LogoutRequest, db: DbSession) -> MessageResponse:
    """Revoke the given refresh token. Always succeeds (idempotent)."""
    auth_service.revoke_refresh_token(db, data.refresh_token)
    return MessageResponse(message="Logged out")


@router.get("/me", response_model=UserRead)
def get_me(current_user: CurrentUser) -> User:
    """Return the authenticated user."""
    return current_user


@router.put("/me", response_model=UserRead)
def update_me(data: UpdateProfileRequest, current_user: CurrentUser, db: DbSession) -> User:
    """Update the authenticated user's profile."""
    return auth_service.update_profile(db, current_user, data.full_name)


@router.put("/me/password", response_model=MessageResponse)
@limiter.limit(settings.AUTH_RATE_LIMIT)
def change_password(
    request: Request, data: ChangePasswordRequest, current_user: CurrentUser, db: DbSession
) -> MessageResponse:
    """Change password (requires the current one) and sign out all sessions."""
    auth_service.change_password(db, current_user, data.current_password, data.new_password)
    return MessageResponse(message="Password updated")
