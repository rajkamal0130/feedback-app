"""Shared pytest configuration.

Unit tests (``tests/unit``) need nothing but the Python environment.

Integration tests (``tests/integration``, marker ``integration``) run against a real
PostgreSQL database because the app relies on Postgres-only SQL (``date_trunc``,
``timezone()``, native enums, ``ILIKE``):

* ``TEST_DATABASE_URL`` (default
  ``postgresql://feedbackhub:feedbackhub@localhost:5432/feedbackhub_test``) selects the DB.
* At collection time the server is probed (``connect_timeout=2``). If it is unreachable
  every ``integration`` test is SKIPPED with a clear reason - the unit suite never fails
  because the database is missing.
* Once per session the test database is created if missing, its ``public`` schema is
  reset and the Alembic migrations are applied to ``head`` (so the hand-written migration
  is what the tests run against).
* Each test runs inside an outer connection-level transaction; every Session (the test's
  own and one per HTTP request) joins it with ``join_transaction_mode="create_savepoint"``
  so service-level ``db.commit()`` / ``db.rollback()`` only touch a SAVEPOINT. The outer
  transaction is rolled back after the test, leaving the database empty.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Generator, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.engine import make_url

from tests.helpers import alembic_config, make_auth_headers

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_TEST_DATABASE_URL = "postgresql://feedbackhub:feedbackhub@localhost:5432/feedbackhub_test"
TEST_DATABASE_URL = os.environ.get("TEST_DATABASE_URL", DEFAULT_TEST_DATABASE_URL)

# Point the application at the test database BEFORE any ``app`` module is imported, so the
# module-level engine (used by /health) and alembic/env.py never touch a dev/prod database.
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ.setdefault("ENVIRONMENT", "test")

DEFAULT_PASSWORD = "password123"


# ---------------------------------------------------------------------------
# Database reachability (decides whether integration tests run or skip)
# ---------------------------------------------------------------------------


def _libpq_url(database: str | None = None) -> str:
    """TEST_DATABASE_URL as a plain libpq URI (no SQLAlchemy driver suffix)."""
    url = make_url(TEST_DATABASE_URL).set(drivername="postgresql")
    if database is not None:
        url = url.set(database=database)
    return url.render_as_string(hide_password=False)


def _sqlalchemy_url() -> str:
    """TEST_DATABASE_URL using the psycopg (v3) SQLAlchemy driver."""
    return (
        make_url(TEST_DATABASE_URL)
        .set(drivername="postgresql+psycopg")
        .render_as_string(hide_password=False)
    )


def _display_target() -> str:
    url = make_url(TEST_DATABASE_URL)
    return f"{url.host or 'localhost'}:{url.port or 5432}/{url.database}"


def probe_database() -> str | None:
    """Return ``None`` if the Postgres server answers, else a human-readable skip reason."""
    try:
        import psycopg
    except ImportError:  # pragma: no cover - psycopg is a hard dependency
        return "psycopg is not installed"
    try:
        # Connect to the maintenance DB: the test DB itself may not exist yet.
        with psycopg.connect(_libpq_url("postgres"), connect_timeout=2):
            pass
    except Exception as exc:  # noqa: BLE001 - any failure means "not reachable"
        return (
            f"Postgres not reachable at {_display_target()} ({exc.__class__.__name__}); "
            "start it with `docker compose up -d db` (or set TEST_DATABASE_URL)"
        )
    return None


_PROBE_KEY = pytest.StashKey[str | None]()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers", "integration: needs a running PostgreSQL (TEST_DATABASE_URL); auto-skipped"
    )


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Mark everything under tests/integration as ``integration`` and skip if no DB."""
    integration_dir = BACKEND_DIR / "tests" / "integration"
    integration_items = []
    for item in items:
        if integration_dir in Path(str(item.path)).parents:
            item.add_marker(pytest.mark.integration)
        if item.get_closest_marker("integration") is not None:
            integration_items.append(item)
    if not integration_items:
        return
    reason = probe_database()
    config.stash[_PROBE_KEY] = reason
    if reason is not None:
        skip = pytest.mark.skip(reason=reason)
        for item in integration_items:
            item.add_marker(skip)


# ---------------------------------------------------------------------------
# Session-scoped: create DB, reset schema, migrate to head
# ---------------------------------------------------------------------------


def _ensure_database_exists() -> None:
    import psycopg
    from psycopg import sql

    name = make_url(TEST_DATABASE_URL).database
    assert name, "TEST_DATABASE_URL must include a database name"
    with psycopg.connect(_libpq_url("postgres"), connect_timeout=2, autocommit=True) as conn:
        exists = conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (name,)).fetchone()
        if exists is None:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))


def reset_schema(engine: Any) -> None:
    """Drop and recreate the ``public`` schema (tables, enum types, alembic_version)."""
    from sqlalchemy import text

    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))


@pytest.fixture(scope="session")
def engine() -> Iterator[Any]:
    """Engine bound to a freshly migrated test database (Alembic ``upgrade head``)."""
    from sqlalchemy import create_engine

    from alembic import command
    from app.config import settings

    # Safety net: alembic/env.py migrates settings.DATABASE_URL - make sure it's the test DB.
    if settings.DATABASE_URL != TEST_DATABASE_URL:
        pytest.fail(
            f"app settings point at {settings.DATABASE_URL!r}, not TEST_DATABASE_URL; "
            "refusing to migrate a non-test database"
        )
    _ensure_database_exists()
    eng = create_engine(_sqlalchemy_url(), pool_pre_ping=True)
    reset_schema(eng)
    command.upgrade(alembic_config(), "head")
    yield eng
    eng.dispose()


# ---------------------------------------------------------------------------
# Per-test isolation: outer transaction + SAVEPOINT-joined sessions
# ---------------------------------------------------------------------------


@pytest.fixture
def connection(engine: Any) -> Iterator[Any]:
    conn = engine.connect()
    outer = conn.begin()
    try:
        yield conn
    finally:
        if outer.is_active:
            outer.rollback()
        conn.close()


@pytest.fixture
def session_factory(connection: Any) -> Callable[[], Any]:
    """Session factory whose sessions share the test connection via SAVEPOINTs."""
    from sqlalchemy.orm import sessionmaker

    return sessionmaker(
        bind=connection,
        join_transaction_mode="create_savepoint",
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,  # same as app.database.SessionLocal
    )


@pytest.fixture
def db(session_factory: Callable[[], Any]) -> Iterator[Any]:
    """A Session for arranging data and asserting on DB state inside a test."""
    session = session_factory()
    try:
        yield session
    finally:
        session.close()


# ---------------------------------------------------------------------------
# App / HTTP client
# ---------------------------------------------------------------------------


@pytest.fixture
def app_instance(session_factory: Callable[[], Any]) -> Iterator[Any]:
    """The FastAPI app with ``get_db`` overridden to use a fresh SAVEPOINT session per request."""
    from app.database import get_db
    from app.main import app

    def _override_get_db() -> Generator[Any, None, None]:
        session = session_factory()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    try:
        yield app
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def limiter_disabled() -> Iterator[None]:
    """Turn the slowapi limiter off (most tests call login/register many times)."""
    from app.rate_limit import limiter

    previous = limiter.enabled
    limiter.enabled = False
    limiter.reset()
    try:
        yield
    finally:
        limiter.enabled = previous
        limiter.reset()


@pytest.fixture
def limiter_enabled() -> Iterator[None]:
    """Turn the slowapi limiter ON with empty counters (reset again afterwards)."""
    from app.rate_limit import limiter

    previous = limiter.enabled
    limiter.enabled = True
    limiter.reset()
    try:
        yield
    finally:
        limiter.enabled = previous
        limiter.reset()


@pytest.fixture
def client(app_instance: Any, limiter_disabled: None) -> Iterator[Any]:
    """TestClient with the DB override and rate limiting disabled."""
    from fastapi.testclient import TestClient

    with TestClient(app_instance) as test_client:
        yield test_client


@pytest.fixture
def rate_limited_client(app_instance: Any, limiter_enabled: None) -> Iterator[Any]:
    """TestClient with the DB override and rate limiting ENABLED (fresh counters)."""
    from fastapi.testclient import TestClient

    with TestClient(app_instance) as test_client:
        yield test_client


# ---------------------------------------------------------------------------
# Factories
# ---------------------------------------------------------------------------


_PASSWORD_HASH_CACHE: dict[str, str] = {}


def _hashed(password: str) -> str:
    """bcrypt is slow on purpose; hash each distinct test password only once."""
    from app.auth.security import hash_password

    if password not in _PASSWORD_HASH_CACHE:
        _PASSWORD_HASH_CACHE[password] = hash_password(password)
    return _PASSWORD_HASH_CACHE[password]


class Factory:
    """Creates committed rows (inside the test's SAVEPOINT-isolated transaction)."""

    def __init__(self, db: Any) -> None:
        self.db = db
        self._seq = 0

    def _next(self) -> int:
        self._seq += 1
        return self._seq

    def user(
        self,
        email: str | None = None,
        *,
        password: str = DEFAULT_PASSWORD,
        full_name: str | None = None,
        is_admin: bool = False,
        is_active: bool = True,
        created_at: datetime | None = None,
    ) -> Any:
        from app.models import User

        n = self._next()
        user = User(
            email=(email or f"user{n}@example.com").lower(),
            hashed_password=_hashed(password),
            full_name=full_name or f"User {n}",
            is_admin=is_admin,
            is_active=is_active,
        )
        if created_at is not None:
            user.created_at = created_at
        self.db.add(user)
        self.db.commit()
        return user

    def project(
        self,
        owner: Any,
        name: str | None = None,
        *,
        slug: str | None = None,
        description: str | None = None,
        is_active: bool = True,
    ) -> Any:
        from app.models import Project

        n = self._next()
        project = Project(
            user_id=owner.id,
            name=name or f"Project {n}",
            slug=slug or f"project-{n}",
            description=description,
            is_active=is_active,
        )
        self.db.add(project)
        self.db.commit()
        return project

    def tag(self, project: Any, name: str | None = None, color: str = "#6366f1") -> Any:
        from app.models import Tag

        tag = Tag(project_id=project.id, name=name or f"tag-{self._next()}", color=color)
        self.db.add(tag)
        self.db.commit()
        return tag

    def feedback(
        self,
        project: Any,
        *,
        title: str | None = None,
        message: str = "Some feedback message",
        category: str = "other",
        status: str = "new",
        rating: int | None = None,
        source: str = "form",
        submitter_name: str | None = None,
        submitter_email: str | None = None,
        created_at: datetime | None = None,
        tags: list[Any] | None = None,
    ) -> Any:
        from app.models import Feedback, FeedbackCategory, FeedbackSource, FeedbackStatus

        fb = Feedback(
            project_id=project.id,
            title=title or f"Feedback {self._next()}",
            message=message,
            category=FeedbackCategory(category),
            status=FeedbackStatus(status),
            rating=rating,
            source=FeedbackSource(source),
            submitter_name=submitter_name,
            submitter_email=submitter_email,
        )
        if created_at is not None:
            fb.created_at = created_at
            fb.updated_at = created_at
        if tags:
            fb.tags = list(tags)
        self.db.add(fb)
        self.db.commit()
        return fb

    def feedback_batch(self, project: Any, specs: list[dict[str, Any]]) -> list[Any]:
        """Create one feedback item per spec dict (keys = :meth:`feedback` kwargs)."""
        return [self.feedback(project, **spec) for spec in specs]

    def refresh_token(
        self,
        user: Any,
        *,
        token: str | None = None,
        expires_at: datetime | None = None,
        family_id: str | None = None,
        revoked: bool = False,
    ) -> tuple[Any, str]:
        """Persist a refresh token row; returns ``(row, raw_token)`` (only the hash is stored)."""
        from app.auth.security import (
            create_refresh_token_value,
            hash_refresh_token,
            new_token_family_id,
            refresh_token_expires_at,
        )
        from app.models import RefreshToken

        raw = token or create_refresh_token_value()
        rt = RefreshToken(
            user_id=user.id,
            token_hash=hash_refresh_token(raw),
            family_id=family_id or new_token_family_id(),
            expires_at=expires_at or refresh_token_expires_at(),
            revoked=revoked,
        )
        self.db.add(rt)
        self.db.commit()
        return rt, raw


@pytest.fixture
def factory(db: Any) -> Factory:
    return Factory(db)


@pytest.fixture
def auth_headers() -> Callable[[Any], dict[str, str]]:
    """Callable: ``auth_headers(user)`` -> bearer header dict."""
    return make_auth_headers


@pytest.fixture
def user(factory: Factory) -> Any:
    return factory.user("owner@example.com", full_name="Owner One")


@pytest.fixture
def other_user(factory: Factory) -> Any:
    return factory.user("intruder@example.com", full_name="Other Person")


@pytest.fixture
def admin(factory: Factory) -> Any:
    return factory.user("admin@example.com", full_name="Admin Person", is_admin=True)


@pytest.fixture
def headers(user: Any) -> dict[str, str]:
    return make_auth_headers(user)


@pytest.fixture
def admin_headers(admin: Any) -> dict[str, str]:
    return make_auth_headers(admin)


@pytest.fixture
def project(factory: Factory, user: Any) -> Any:
    return factory.project(user, "Acme App", slug="acme-app", description="Acme's product")


@pytest.fixture
def tags(factory: Factory, project: Any) -> list[Any]:
    return [
        factory.tag(project, "ui", "#ff0000"),
        factory.tag(project, "billing", "#00ff00"),
        factory.tag(project, "mobile", "#0000ff"),
    ]
