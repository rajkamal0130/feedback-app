"""DB-free tests for app wiring: config parsing, exception handlers, rate limiter,
health endpoint, dependencies, OpenAPI completeness and the frontend type contract."""

import json
import logging
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import jwt
import pytest
from fastapi import FastAPI, Request
from fastapi.security import HTTPAuthorizationCredentials
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app import database, main
from app.config import DEFAULT_SECRET_KEY, INSECURE_SECRET_KEYS, Settings, settings
from app.dependencies import Pagination, get_current_admin, get_current_user, get_pagination
from app.exceptions import (
    AppError,
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    register_exception_handlers,
)
from app.models import User
from app.rate_limit import (
    RATE_LIMITED_DETAIL,
    limiter,
    project_slug_key,
    rate_limit_exceeded_handler,
    register_rate_limiter,
)
from app.schemas.admin import AdminStats
from app.schemas.analytics import AnalyticsSummary, DashboardOverview
from app.schemas.auth import TokenResponse
from app.schemas.common import ChartPoint, MessageResponse, Page, TrendPoint
from app.schemas.feedback import FeedbackRead
from app.schemas.project import ProjectRead, PublicProjectRead
from app.schemas.tag import TagRead
from app.schemas.user import UserRead
from tests.helpers import ts_fields

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


def _settings(**env: Any) -> Settings:
    return Settings(_env_file=None, **env)  # type: ignore[call-arg]


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("http://a.com, http://b.com ,", ["http://a.com", "http://b.com"]),
        ('["http://x.com", "http://y.com"]', ["http://x.com", "http://y.com"]),
        ("  ", []),
        (["http://list.com"], ["http://list.com"]),
    ],
)
def test_cors_origins_parsing(raw: Any, expected: list[str]) -> None:
    assert _settings(CORS_ORIGINS=raw).CORS_ORIGINS == expected


def test_cors_origins_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "http://env-a.com,http://env-b.com")
    assert _settings().CORS_ORIGINS == ["http://env-a.com", "http://env-b.com"]
    monkeypatch.setenv("CORS_ORIGINS", json.dumps(["http://json.com"]))
    assert _settings().CORS_ORIGINS == ["http://json.com"]


STRONG_KEY = "0123456789abcdef0123456789abcdef"  # 32 chars


@pytest.mark.parametrize(
    ("env", "expected"),
    [("development", True), ("TEST", True), ("local", True), ("production", False)],
)
def test_is_development(env: str, expected: bool) -> None:
    assert _settings(ENVIRONMENT=env, SECRET_KEY=STRONG_KEY).is_development is expected


@pytest.mark.parametrize("secret", sorted(INSECURE_SECRET_KEYS))
@pytest.mark.parametrize("env", ["production", "staging"])
def test_placeholder_secret_key_is_rejected_outside_development(secret: str, env: str) -> None:
    with pytest.raises(ValidationError, match="known placeholder"):
        _settings(ENVIRONMENT=env, SECRET_KEY=secret)


def test_default_secret_key_is_rejected_in_production() -> None:
    with pytest.raises(ValidationError, match="openssl rand -hex 32"):
        _settings(ENVIRONMENT="production")


def test_short_secret_key_is_rejected_outside_development() -> None:
    with pytest.raises(ValidationError, match="at least 32 characters"):
        _settings(ENVIRONMENT="production", SECRET_KEY=STRONG_KEY[:-1])


@pytest.mark.parametrize("env", ["development", "test", "testing", "dev", "local"])
def test_weak_secret_key_is_allowed_in_development_and_test(env: str) -> None:
    assert _settings(ENVIRONMENT=env).SECRET_KEY == DEFAULT_SECRET_KEY
    assert _settings(ENVIRONMENT=env, SECRET_KEY="short").SECRET_KEY == "short"


def test_strong_secret_key_is_accepted_in_production() -> None:
    assert _settings(ENVIRONMENT="production", SECRET_KEY=STRONG_KEY).SECRET_KEY == STRONG_KEY


@pytest.mark.parametrize("alg", ["HS256", "HS384", "HS512"])
def test_algorithm_accepts_hmac_algorithms(alg: str) -> None:
    assert _settings(ALGORITHM=alg).ALGORITHM == alg


@pytest.mark.parametrize("alg", ["none", "RS256", "hs256", ""])
def test_algorithm_rejects_anything_else(alg: str) -> None:
    with pytest.raises(ValidationError):
        _settings(ALGORITHM=alg)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("postgresql://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgres://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("postgresql+psycopg://u:p@h/db", "postgresql+psycopg://u:p@h/db"),
        ("sqlite:///x.db", "sqlite:///x.db"),
    ],
)
def test_database_url_normalisation(url: str, expected: str) -> None:
    assert _settings(DATABASE_URL=url).sqlalchemy_database_url == expected
    assert database.normalize_database_url(url) == expected


def test_settings_defaults_match_prp() -> None:
    s = _settings()
    assert s.ALGORITHM == "HS256"
    assert s.ACCESS_TOKEN_EXPIRE_MINUTES == 30
    assert s.REFRESH_TOKEN_EXPIRE_DAYS == 7
    assert s.PUBLIC_FEEDBACK_RATE_LIMIT == "10/minute"
    assert s.REFRESH_RATE_LIMIT == "30/minute"
    assert s.RATE_LIMIT_STORAGE_URI == "memory://"


def test_engine_and_alembic_use_normalised_url() -> None:
    assert database.DATABASE_URL == settings.sqlalchemy_database_url
    assert database.DATABASE_URL.startswith("postgresql+psycopg://")
    assert database.engine.url.drivername == "postgresql+psycopg"


def test_get_db_closes_session(monkeypatch: pytest.MonkeyPatch) -> None:
    session = MagicMock()
    monkeypatch.setattr(database, "SessionLocal", lambda: session)
    gen = database.get_db()
    assert next(gen) is session
    with pytest.raises(StopIteration):
        next(gen)
    session.close.assert_called_once()


# ---------------------------------------------------------------------------
# Exception handlers
# ---------------------------------------------------------------------------


@pytest.fixture
def error_client() -> Iterator[TestClient]:
    app = FastAPI()
    register_exception_handlers(app)

    errors: dict[str, Exception] = {
        "bad": BadRequestError("bad thing"),
        "unauth": UnauthorizedError(),
        "forbidden": ForbiddenError(),
        "missing": NotFoundError("Widget not found"),
        "conflict": ConflictError(),
        "app": AppError(),
        "boom": RuntimeError("secret internals"),
    }

    @app.get("/raise/{name}")
    def _raise(name: str) -> None:
        raise errors[name]

    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.mark.parametrize(
    ("name", "status", "detail"),
    [
        ("bad", 400, "bad thing"),
        ("unauth", 401, "Not authenticated"),
        ("forbidden", 403, "Not enough permissions"),
        ("missing", 404, "Widget not found"),
        ("conflict", 409, "Conflict"),
        ("app", 500, "Internal server error"),
    ],
)
def test_app_errors_render_detail_json(
    error_client: TestClient, name: str, status: int, detail: str
) -> None:
    response = error_client.get(f"/raise/{name}")
    assert response.status_code == status
    assert response.json() == {"detail": detail}


def test_unauthorized_sets_www_authenticate(error_client: TestClient) -> None:
    assert error_client.get("/raise/unauth").headers["www-authenticate"] == "Bearer"


def test_unhandled_error_is_generic_500(
    error_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.ERROR, logger="app.exceptions"):
        response = error_client.get("/raise/boom")
    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    assert "secret internals" not in response.text
    assert any("Unhandled error" in r.message for r in caplog.records)


# ---------------------------------------------------------------------------
# Rate limiter registration
# ---------------------------------------------------------------------------


def test_register_rate_limiter_installs_limiter_and_429_handler() -> None:
    app = FastAPI()
    register_rate_limiter(app)
    assert app.state.limiter is limiter
    assert RateLimitExceeded in app.exception_handlers


def test_limit_decorator_returns_429_after_limit() -> None:
    local = Limiter(key_func=get_remote_address)
    app = FastAPI()
    register_rate_limiter(app)
    app.state.limiter = local

    @app.get("/limited")
    @local.limit("2/minute")
    def limited(request: Request) -> dict[str, bool]:
        return {"ok": True}

    with TestClient(app) as client:
        assert [client.get("/limited").status_code for _ in range(2)] == [200, 200]
        blocked = client.get("/limited")
        assert blocked.status_code == 429
        assert blocked.json() == {"detail": RATE_LIMITED_DETAIL}
        assert 1 <= int(blocked.headers["retry-after"]) <= 60
        local.reset()
        assert client.get("/limited").status_code == 200


def test_429_handler_without_limit_state_omits_retry_after() -> None:
    request = MagicMock()
    request.state = SimpleNamespace()
    response = rate_limit_exceeded_handler(request, RuntimeError("x"))
    assert response.status_code == 429
    assert json.loads(bytes(response.body)) == {"detail": RATE_LIMITED_DETAIL}
    assert "retry-after" not in response.headers


def test_429_handler_survives_storage_errors() -> None:
    request = MagicMock()
    request.state = SimpleNamespace(view_rate_limit=("limit", ["key", "scope"]))
    request.app.state.limiter.limiter.get_window_stats.side_effect = ConnectionError("redis")
    response = rate_limit_exceeded_handler(request, RuntimeError("x"))
    assert response.status_code == 429 and "retry-after" not in response.headers


def _route_limits(suffix: str) -> list[Any]:
    matches = [
        limits
        for name, limits in limiter._route_limits.items()  # noqa: SLF001 - slowapi registry
        if name.endswith(suffix)
    ]
    assert len(matches) == 1, suffix
    return matches[0]


@pytest.mark.parametrize(
    ("route", "limit_setting"),
    [
        ("auth.login", "AUTH_RATE_LIMIT"),
        ("auth.register", "AUTH_RATE_LIMIT"),
        ("auth.change_password", "AUTH_RATE_LIMIT"),
        ("auth.refresh", "REFRESH_RATE_LIMIT"),
    ],
)
def test_auth_routes_are_rate_limited(route: str, limit_setting: str) -> None:
    from limits import parse

    limits = _route_limits(route)
    assert [lim.limit for lim in limits] == [parse(getattr(settings, limit_setting))]
    assert all(lim.key_func is get_remote_address for lim in limits)


def test_public_submit_is_limited_per_ip_then_per_project() -> None:
    from limits import parse

    per_ip, per_project = _route_limits("public.submit_public_feedback")
    assert per_ip.limit == parse(settings.PUBLIC_FEEDBACK_RATE_LIMIT)
    assert per_ip.key_func is get_remote_address
    assert per_project.limit == parse(settings.PUBLIC_FEEDBACK_PER_PROJECT_RATE_LIMIT)
    assert per_project.key_func is project_slug_key


def test_project_slug_key() -> None:
    request = MagicMock()
    request.path_params = {"slug": "acme"}
    assert project_slug_key(request) == "slug:acme"
    request.path_params = {}
    assert project_slug_key(request) == "slug:"


def test_stacked_limits_with_slug_key_func() -> None:
    """slowapi honours a second decorator with its own key_func (budget per slug)."""
    local = Limiter(key_func=get_remote_address)
    app = FastAPI()
    register_rate_limiter(app)
    app.state.limiter = local

    @app.post("/p/{slug}")
    @local.limit("1/minute", key_func=project_slug_key)
    @local.limit("5/minute")
    def submit(request: Request, slug: str) -> dict[str, bool]:
        return {"ok": True}

    with TestClient(app) as client:
        assert client.post("/p/a").status_code == 200
        assert client.post("/p/a").status_code == 429  # slug budget used up (IP has 4 left)
        assert client.post("/p/b").status_code == 200  # other project unaffected


def test_limiter_uses_configured_storage() -> None:
    assert type(limiter._storage).__name__ == "MemoryStorage"  # noqa: SLF001


# ---------------------------------------------------------------------------
# Main app: routers, OpenAPI, health
# ---------------------------------------------------------------------------


EXPECTED_OPERATIONS = {
    ("GET", "/health"),
    ("POST", "/api/v1/auth/register"),
    ("POST", "/api/v1/auth/login"),
    ("POST", "/api/v1/auth/refresh"),
    ("POST", "/api/v1/auth/logout"),
    ("GET", "/api/v1/auth/me"),
    ("PUT", "/api/v1/auth/me"),
    ("PUT", "/api/v1/auth/me/password"),
    ("GET", "/api/v1/projects"),
    ("POST", "/api/v1/projects"),
    ("GET", "/api/v1/projects/{project_id}"),
    ("PUT", "/api/v1/projects/{project_id}"),
    ("DELETE", "/api/v1/projects/{project_id}"),
    ("GET", "/api/v1/public/{slug}"),
    ("POST", "/api/v1/public/{slug}/feedback"),
    ("GET", "/api/v1/projects/{project_id}/feedback"),
    ("POST", "/api/v1/projects/{project_id}/feedback"),
    ("GET", "/api/v1/feedback/{feedback_id}"),
    ("PUT", "/api/v1/feedback/{feedback_id}"),
    ("DELETE", "/api/v1/feedback/{feedback_id}"),
    ("GET", "/api/v1/projects/{project_id}/tags"),
    ("POST", "/api/v1/projects/{project_id}/tags"),
    ("DELETE", "/api/v1/tags/{tag_id}"),
    ("GET", "/api/v1/projects/{project_id}/analytics/summary"),
    ("GET", "/api/v1/projects/{project_id}/analytics/trend"),
    ("GET", "/api/v1/projects/{project_id}/analytics/breakdown"),
    ("GET", "/api/v1/projects/{project_id}/analytics/top-tags"),
    ("GET", "/api/v1/projects/{project_id}/feedback/export"),
    ("GET", "/api/v1/dashboard/overview"),
    ("GET", "/api/v1/admin/users"),
    ("PUT", "/api/v1/admin/users/{user_id}"),
    ("GET", "/api/v1/admin/stats"),
}


def test_openapi_documents_all_32_prp_endpoints() -> None:
    spec = main.app.openapi()
    operations = {(method.upper(), path) for path, item in spec["paths"].items() for method in item}
    assert len(EXPECTED_OPERATIONS) == 32
    assert operations == EXPECTED_OPERATIONS
    for path, item in spec["paths"].items():
        for method, op in item.items():
            assert op.get("summary"), f"{method} {path} has no summary"


def test_get_routers_returns_all_modules() -> None:
    prefixes = {r.prefix for r in main.get_routers()}
    assert {"/auth", "/projects", "/public", "/dashboard", "/admin", ""} <= prefixes
    assert len(main.get_routers()) == 8


def test_create_app_configures_cors() -> None:
    app = main.create_app()
    cors = [m for m in app.user_middleware if m.cls.__name__ == "CORSMiddleware"]
    assert cors and cors[0].kwargs["allow_origins"] == settings.CORS_ORIGINS
    # Bearer tokens only - never let browsers attach cookies cross-origin.
    assert cors[0].kwargs["allow_credentials"] is False


def test_docs_are_served_in_development() -> None:
    assert settings.is_development
    with TestClient(main.create_app()) as client:
        assert client.get("/docs").status_code == 200
        assert client.get("/openapi.json").status_code == 200


def test_docs_are_hidden_outside_development(monkeypatch: pytest.MonkeyPatch) -> None:
    prod = _settings(ENVIRONMENT="production", SECRET_KEY=STRONG_KEY)
    monkeypatch.setattr(main, "settings", prod)
    app = main.create_app()
    assert (app.docs_url, app.redoc_url, app.openapi_url) == (None, None, None)
    # The schema can still be generated programmatically (tests, tooling).
    assert "/api/v1/auth/login" in app.openapi()["paths"]
    with TestClient(app) as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404, path


@pytest.fixture
def unlimited_client() -> Iterator[TestClient]:
    previous = limiter.enabled
    limiter.enabled = False
    try:
        with TestClient(main.app) as client:
            yield client
    finally:
        limiter.enabled = previous


def test_public_router_rejects_large_bodies_with_413(unlimited_client: TestClient) -> None:
    from app.routers.public import PUBLIC_MAX_BODY_SIZE

    body = b'{"title": "t", "message": "' + b"x" * PUBLIC_MAX_BODY_SIZE + b'"}'
    response = unlimited_client.post(
        "/api/v1/public/acme/feedback", content=body, headers={"content-type": "application/json"}
    )
    assert response.status_code == 413


def test_app_wide_body_limit(unlimited_client: TestClient) -> None:
    url = "/api/v1/auth/login"
    headers = {"content-type": "application/json"}
    # 100 kB is fine app-wide (rejected by validation, not by size) ...
    medium = b'{"email": "a@example.com", "password": "' + b"x" * 100_000 + b'"}'
    assert unlimited_client.post(url, content=medium, headers=headers).status_code == 422
    # ... but bodies over MAX_BODY_SIZE are refused outright.
    huge = b'{"email": "a@example.com", "password": "' + b"x" * main.MAX_BODY_SIZE + b'"}'
    assert unlimited_client.post(url, content=huge, headers=headers).status_code == 413


class _GoodSession:
    def __enter__(self) -> "_GoodSession":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def execute(self, *_: object) -> None:
        return None


class _BrokenSession(_GoodSession):
    def execute(self, *_: object) -> None:
        raise ConnectionError("db down")


@pytest.mark.parametrize(
    ("session_cls", "status", "db_state"),
    [(_GoodSession, 200, "ok"), (_BrokenSession, 503, "error")],
)
def test_health(
    monkeypatch: pytest.MonkeyPatch, session_cls: type, status: int, db_state: str
) -> None:
    monkeypatch.setattr(main, "SessionLocal", session_cls)
    with TestClient(main.app) as client:
        response = client.get("/health")
    assert response.status_code == status
    assert response.json() == {"status": "ok", "database": db_state}


# ---------------------------------------------------------------------------
# Dependencies
# ---------------------------------------------------------------------------


def _user(**overrides: Any) -> User:
    now = datetime.now(UTC)
    values: dict[str, Any] = {
        "id": 7,
        "email": "u@example.com",
        "hashed_password": "x",
        "full_name": "U",
        "is_active": True,
        "is_verified": False,
        "is_admin": False,
        "created_at": now,
        "updated_at": now,
    }
    values.update(overrides)
    return User(**values)


def _creds(token: str, scheme: str = "Bearer") -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme=scheme, credentials=token)


def test_get_current_user_happy_path() -> None:
    from app.auth.security import create_access_token

    user = _user()
    db = MagicMock()
    db.get.return_value = user
    assert get_current_user(_creds(create_access_token(7)), db) is user
    db.get.assert_called_once_with(User, 7)


def test_get_current_user_rejects_missing_and_non_bearer() -> None:
    with pytest.raises(UnauthorizedError):
        get_current_user(None, MagicMock())
    with pytest.raises(UnauthorizedError):
        get_current_user(_creds("abc", scheme="Basic"), MagicMock())


@pytest.mark.parametrize("found", [None, _user(is_active=False)])
def test_get_current_user_rejects_unknown_or_inactive(found: User | None) -> None:
    from app.auth.security import create_access_token

    db = MagicMock()
    db.get.return_value = found
    with pytest.raises(UnauthorizedError, match="not found or inactive"):
        get_current_user(_creds(create_access_token(7)), db)


def test_get_current_user_rejects_non_numeric_subject() -> None:
    now = datetime.now(UTC)
    token = jwt.encode(
        {"sub": "abc", "type": "access", "iat": now, "exp": now + timedelta(minutes=5)},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    with pytest.raises(UnauthorizedError, match="subject"):
        get_current_user(_creds(token), MagicMock())


def test_expired_token_rejected() -> None:
    from app.auth.security import decode_access_token

    past = datetime.now(UTC) - timedelta(hours=2)
    token = jwt.encode(
        {"sub": "1", "type": "access", "iat": past, "exp": past + timedelta(minutes=1)},
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    with pytest.raises(UnauthorizedError, match="expired"):
        decode_access_token(token)


def test_token_signed_with_other_key_or_alg_none_rejected() -> None:
    from app.auth.security import decode_access_token

    now = datetime.now(UTC)
    claims = {"sub": "1", "type": "access", "iat": now, "exp": now + timedelta(minutes=5)}
    forged = jwt.encode(claims, "another-secret-key-of-sufficient-length!", algorithm="HS256")
    with pytest.raises(UnauthorizedError):
        decode_access_token(forged)
    unsigned = jwt.encode(claims, key=None, algorithm="none")
    with pytest.raises(UnauthorizedError):
        decode_access_token(unsigned)


def test_access_token_extra_claims_cannot_override_reserved() -> None:
    from app.auth.security import create_access_token, decode_access_token

    payload = decode_access_token(create_access_token(5, extra={"sub": "999", "type": "x", "r": 1}))
    assert payload["sub"] == "5" and payload["type"] == "access" and payload["r"] == 1


def test_long_passwords_are_truncated_consistently_to_72_bytes() -> None:
    from app.auth.security import hash_password, verify_password

    base = "é" * 36  # 72 UTF-8 bytes
    hashed = hash_password(base + "tail-ignored")
    assert verify_password(base, hashed)
    assert verify_password(base + "other-tail", hashed)


def test_get_current_admin() -> None:
    admin = _user(is_admin=True)
    assert get_current_admin(admin) is admin
    with pytest.raises(ForbiddenError):
        get_current_admin(_user())


def test_pagination() -> None:
    p = get_pagination(page=3, page_size=25)
    assert p == Pagination(page=3, page_size=25)
    assert (p.offset, p.limit) == (50, 25)


# ---------------------------------------------------------------------------
# Frontend contract: Pydantic response models <-> frontend/src/types/index.ts
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("model", "interface"),
    [
        (UserRead, "User"),
        (TokenResponse, "TokenResponse"),
        (ProjectRead, "Project"),
        (PublicProjectRead, "PublicProject"),
        (TagRead, "Tag"),
        (FeedbackRead, "Feedback"),
        (AnalyticsSummary, "AnalyticsSummary"),
        (DashboardOverview, "DashboardOverview"),
        (AdminStats, "AdminStats"),
        (ChartPoint, "ChartPoint"),
        (TrendPoint, "TrendPoint"),
        (MessageResponse, "MessageResponse"),
        (Page[int], "Page"),
    ],
)
def test_response_models_match_frontend_types(model: type[BaseModel], interface: str) -> None:
    required, optional = ts_fields(interface)
    assert set(model.model_fields) == required | optional


def test_frontend_filter_params_match_backend_query_names() -> None:
    _, optional = ts_fields("FeedbackFilters")
    openapi = main.app.openapi()
    params = {
        p["name"]
        for p in openapi["paths"]["/api/v1/projects/{project_id}/feedback"]["get"]["parameters"]
    } - {"project_id"}
    assert optional == params


def test_simple_namespace_user_read() -> None:
    """UserRead validates from any attribute object (no ORM session needed)."""
    obj = SimpleNamespace(**{k: getattr(_user(), k) for k in UserRead.model_fields})
    assert UserRead.model_validate(obj).id == 7
