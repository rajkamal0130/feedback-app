"""Authentication request/response schemas."""

from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
)

# bcrypt only considers the first 72 *bytes* of a password.
PASSWORD_MAX_BYTES = 72


def _check_password_bytes(value: str) -> str:
    """Reject passwords bcrypt would silently truncate (multi-byte chars count extra)."""
    if len(value.encode("utf-8")) > PASSWORD_MAX_BYTES:
        raise ValueError(
            f"Password is too long: at most {PASSWORD_MAX_BYTES} bytes when UTF-8 encoded "
            "(non-ASCII characters count as 2-4 bytes)"
        )
    return value


Password = Annotated[str, Field(min_length=8, max_length=72), AfterValidator(_check_password_bytes)]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class RegisterRequest(BaseModel):
    """Payload for ``POST /auth/register``."""

    email: EmailStr
    password: Password
    full_name: FullName

    @field_validator("email")
    @classmethod
    def _lower_email(cls, value: str) -> str:
        """Store emails lowercased so lookups are case-insensitive."""
        return value.strip().lower()


class LoginRequest(BaseModel):
    """Payload for ``POST /auth/login``."""

    email: Annotated[str, StringConstraints(strip_whitespace=True, to_lower=True, max_length=255)]
    password: Annotated[str, Field(max_length=128)]


class TokenResponse(BaseModel):
    """Access + refresh token pair."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(BaseModel):
    """Payload for ``POST /auth/refresh``."""

    refresh_token: str


class LogoutRequest(BaseModel):
    """Payload for ``POST /auth/logout``."""

    refresh_token: str


class UpdateProfileRequest(BaseModel):
    """Payload for ``PUT /auth/me``."""

    full_name: FullName


class ChangePasswordRequest(BaseModel):
    """Payload for ``PUT /auth/me/password``."""

    current_password: Annotated[str, Field(max_length=128)]
    new_password: Password
