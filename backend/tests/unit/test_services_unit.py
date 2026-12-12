"""Service-layer business rules with a mocked SQLAlchemy Session.

These cover branching logic (conflicts, revocation, ownership 404s, tag validation,
self-demotion guard, result shaping). The SQL itself is exercised for real by the Postgres
integration suite in ``tests/integration``.
"""

import logging
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any
from unittest.mock import MagicMock

import pytest
from sqlalchemy.exc import IntegrityError

from app.auth.security import hash_password, hash_refresh_token
from app.exceptions import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)
from app.models import (
    Feedback,
    FeedbackCategory,
    FeedbackSource,
    FeedbackStatus,
    Project,
    RefreshToken,
    Tag,
    User,
)
from app.schemas.admin import AdminUserUpdate
from app.schemas.auth import RegisterRequest
from app.schemas.feedback import FeedbackCreate, FeedbackFilters, FeedbackUpdate
from app.schemas.project import ProjectCreate, ProjectUpdate
from app.schemas.tag import TagCreate
from app.services import (
    admin_service,
    analytics_service,
    auth_service,
    feedback_service,
    ownership,
    project_service,
    tag_service,
)
from app.services.analytics_service import DateRange

NOW = datetime(2026, 3, 10, 12, tzinfo=UTC)
PASSWORD = "password123"
PASSWORD_HASH = hash_password(PASSWORD)


def _integrity_error() -> IntegrityError:
    return IntegrityError("INSERT ...", {}, Exception("duplicate key"))


def make_user(**kw: Any) -> User:
    values: dict[str, Any] = {
        "id": 1,
        "email": "a@example.com",
        "hashed_password": PASSWORD_HASH,
        "full_name": "A",
        "is_active": True,
        "is_verified": False,
        "is_admin": False,
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(kw)
    return User(**values)


def make_project(**kw: Any) -> Project:
    values: dict[str, Any] = {
        "id": 10,
        "user_id": 1,
        "name": "P",
        "slug": "p",
        "description": None,
        "is_active": True,
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(kw)
    project = Project(**values)
    # Owner relationship (used by project_service.to_read); keeps user_id as given.
    project.user = make_user(id=project.user_id)
    return project


def make_tag(tag_id: int, name: str, project_id: int = 10) -> Tag:
    return Tag(
        id=tag_id, project_id=project_id, name=name, color="#123456", created_at=NOW, updated_at=NOW
    )


def make_feedback(**kw: Any) -> Feedback:
    values: dict[str, Any] = {
        "id": 100,
        "project_id": 10,
        "title": "T",
        "message": "M",
        "category": FeedbackCategory.bug,
        "rating": 4,
        "status": FeedbackStatus.new,
        "submitter_name": None,
        "submitter_email": None,
        "source": FeedbackSource.form,
        "created_at": NOW,
        "updated_at": NOW,
    }
    values.update(kw)
    return Feedback(**values)


@pytest.fixture
def db() -> MagicMock:
    return MagicMock()


# ---------------------------------------------------------------------------
# auth_service
# ---------------------------------------------------------------------------


def test_register_user_success(db: MagicMock) -> None:
    db.scalar.return_value = None
    user = auth_service.register_user(
        db, RegisterRequest(email="New@Example.com", password=PASSWORD, full_name="N")
    )
    assert user.email == "new@example.com"
    assert user.hashed_password != PASSWORD
    db.add.assert_called_once_with(user)
    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(user)


def test_register_user_existing_email_409(db: MagicMock) -> None:
    db.scalar.return_value = make_user()
    with pytest.raises(ConflictError):
        auth_service.register_user(
            db, RegisterRequest(email="a@example.com", password=PASSWORD, full_name="A")
        )
    db.add.assert_not_called()


def test_register_user_race_integrity_error_409(db: MagicMock) -> None:
    db.scalar.return_value = None
    db.commit.side_effect = _integrity_error()
    with pytest.raises(ConflictError):
        auth_service.register_user(
            db, RegisterRequest(email="a@example.com", password=PASSWORD, full_name="A")
        )
    db.rollback.assert_called_once()


@pytest.mark.parametrize(
    ("found", "password"),
    [(None, PASSWORD), ("user", "wrong-pass"), ("inactive", PASSWORD)],
)
def test_authenticate_failures_are_generic(db: MagicMock, found: Any, password: str) -> None:
    db.scalar.return_value = {
        None: None,
        "user": make_user(),
        "inactive": make_user(is_active=False),
    }[found]
    with pytest.raises(UnauthorizedError, match="Invalid email or password"):
        auth_service.authenticate(db, "a@example.com", password)


def test_authenticate_unknown_email_still_runs_bcrypt(
    db: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Unknown emails verify against a dummy hash so timing doesn't reveal accounts."""
    verify = MagicMock(return_value=False)
    monkeypatch.setattr(auth_service, "verify_password", verify)
    db.scalar.return_value = None
    with pytest.raises(UnauthorizedError, match="Invalid email or password"):
        auth_service.authenticate(db, "nobody@example.com", "whatever-pass")
    verify.assert_called_once_with("whatever-pass", auth_service._dummy_password_hash())


def test_dummy_password_hash_is_computed_once_and_is_bcrypt() -> None:
    first = auth_service._dummy_password_hash()
    assert first is auth_service._dummy_password_hash()
    assert first.startswith("$2")


def _added_token(db: MagicMock) -> RefreshToken:
    stored = db.add.call_args.args[0]
    assert isinstance(stored, RefreshToken)
    return stored


def test_login_issues_and_persists_hashed_refresh_token(db: MagicMock) -> None:
    db.scalar.return_value = make_user()
    tokens = auth_service.login(db, "a@example.com", PASSWORD)
    stored = _added_token(db)
    assert stored.token_hash == hash_refresh_token(tokens.refresh_token)
    assert stored.token_hash != tokens.refresh_token and len(stored.token_hash) == 64
    assert len(stored.family_id) == 36  # a fresh uuid4 family per login
    assert stored.user_id == 1
    assert stored.expires_at > datetime.now(UTC)
    db.commit.assert_called_once()


def test_each_login_starts_a_new_family(db: MagicMock) -> None:
    db.scalar.return_value = make_user()
    auth_service.login(db, "a@example.com", PASSWORD)
    first = _added_token(db).family_id
    auth_service.login(db, "a@example.com", PASSWORD)
    assert _added_token(db).family_id != first


def test_issue_tokens_purges_long_expired_rows(db: MagicMock) -> None:
    auth_service.issue_tokens(db, make_user())
    purge = db.execute.call_args_list[0].args[0]
    sql = str(purge)
    assert sql.startswith("DELETE FROM refresh_tokens")
    assert "refresh_tokens.user_id" in sql and "refresh_tokens.expires_at <" in sql
    cutoff = next(v for v in purge.compile().params.values() if isinstance(v, datetime))
    expected = datetime.now(UTC) - auth_service.EXPIRED_TOKEN_RETENTION
    assert abs((cutoff - expected).total_seconds()) < 5


def test_rotate_refresh_token_revokes_atomically_and_keeps_family(db: MagicMock) -> None:
    db.execute.return_value.first.return_value = (1, "family-1")
    db.get.return_value = make_user()
    tokens = auth_service.rotate_refresh_token(db, "old")
    claim = db.execute.call_args_list[0].args[0]
    sql = str(claim)
    assert sql.startswith("UPDATE refresh_tokens SET revoked")
    assert "refresh_tokens.token_hash =" in sql
    assert "refresh_tokens.revoked IS false" in sql
    assert "refresh_tokens.expires_at >" in sql
    assert "RETURNING refresh_tokens.user_id, refresh_tokens.family_id" in sql
    assert hash_refresh_token("old") in claim.compile().params.values()
    assert tokens.refresh_token != "old"
    stored = _added_token(db)
    assert stored.family_id == "family-1"
    assert stored.token_hash == hash_refresh_token(tokens.refresh_token)
    db.commit.assert_called_once()


def test_rotate_unknown_or_expired_token_401(db: MagicMock) -> None:
    db.execute.return_value.first.return_value = None
    db.scalar.return_value = None  # no revoked row with this hash either
    with pytest.raises(UnauthorizedError, match="Invalid or expired refresh token"):
        auth_service.rotate_refresh_token(db, "old")
    db.execute.assert_called_once()  # only the claim attempt
    db.commit.assert_not_called()
    db.rollback.assert_called_once()


def test_rotate_reused_token_revokes_whole_family(
    db: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    db.execute.return_value.first.return_value = None
    db.scalar.return_value = "family-1"  # the hash exists but was already revoked
    with (
        caplog.at_level(logging.WARNING, logger="app.services.auth_service"),
        pytest.raises(UnauthorizedError, match="Invalid or expired refresh token"),
    ):
        auth_service.rotate_refresh_token(db, "stolen")
    lookup = str(db.scalar.call_args.args[0])
    assert "refresh_tokens.token_hash =" in lookup and "refresh_tokens.revoked IS true" in lookup
    revoke_family = db.execute.call_args_list[1].args[0]
    sql = str(revoke_family)
    assert sql.startswith("UPDATE refresh_tokens SET revoked")
    assert "refresh_tokens.family_id =" in sql
    assert "family-1" in revoke_family.compile().params.values()
    db.commit.assert_called_once()
    db.add.assert_not_called()
    assert any("reuse detected" in r.getMessage() for r in caplog.records)
    assert "stolen" not in caplog.text  # never log raw tokens


@pytest.mark.parametrize("user", [None, make_user(is_active=False)])
def test_rotate_refresh_token_missing_or_inactive_user(db: MagicMock, user: Any) -> None:
    db.execute.return_value.first.return_value = (1, "family-1")
    db.get.return_value = user
    with pytest.raises(UnauthorizedError, match="Invalid or expired refresh token"):
        auth_service.rotate_refresh_token(db, "old")
    db.commit.assert_not_called()
    db.rollback.assert_called_once()
    db.add.assert_not_called()


def test_revoke_refresh_token_by_hash(db: MagicMock) -> None:
    auth_service.revoke_refresh_token(db, "old")
    stmt = db.execute.call_args.args[0]
    sql = str(stmt)
    assert sql.startswith("UPDATE refresh_tokens SET revoked")
    assert "refresh_tokens.token_hash =" in sql and "refresh_tokens.revoked IS false" in sql
    assert hash_refresh_token("old") in stmt.compile().params.values()
    assert "old" not in stmt.compile().params.values()
    db.commit.assert_called_once()


def test_update_profile(db: MagicMock) -> None:
    user = make_user()
    assert auth_service.update_profile(db, user, "New Name").full_name == "New Name"
    db.commit.assert_called_once()


def test_change_password_success_revokes_tokens(db: MagicMock) -> None:
    user = make_user()
    auth_service.change_password(db, user, PASSWORD, "another-pass")
    assert auth_service.verify_password("another-pass", user.hashed_password)
    db.execute.assert_called_once()  # UPDATE refresh_tokens SET revoked = true
    sql = str(db.execute.call_args.args[0])
    assert "UPDATE refresh_tokens" in sql and "revoked" in sql
    db.commit.assert_called_once()


def test_change_password_wrong_current(db: MagicMock) -> None:
    with pytest.raises(BadRequestError):
        auth_service.change_password(db, make_user(), "nope", "another-pass")
    db.commit.assert_not_called()


# ---------------------------------------------------------------------------
# ownership
# ---------------------------------------------------------------------------


OWNERSHIP_HELPERS = [
    (ownership.get_owned_project, "Project not found"),
    (ownership.get_owned_feedback, "Feedback not found"),
    (ownership.get_owned_tag, "Tag not found"),
]


def _stub_lookup(db: MagicMock, func: Any, owner_id: int | None) -> object:
    """Make the helper's single SELECT return a resource owned by ``owner_id`` (None = missing)."""
    sentinel = SimpleNamespace(user_id=owner_id)
    if func is ownership.get_owned_project:
        db.scalar.return_value = None if owner_id is None else sentinel
    else:
        db.execute.return_value.first.return_value = (
            None if owner_id is None else (sentinel, owner_id)
        )
    return sentinel


def _lookup_sql(db: MagicMock, func: Any) -> str:
    call = db.scalar if func is ownership.get_owned_project else db.execute
    assert call.call_count == 1  # one SELECT per check
    return str(call.call_args.args[0])


@pytest.mark.parametrize(("func", "message"), OWNERSHIP_HELPERS)
@pytest.mark.parametrize("access", ["read", "write"])
def test_ownership_owner_allowed(db: MagicMock, func: Any, message: str, access: str) -> None:
    sentinel = _stub_lookup(db, func, owner_id=1)
    assert func(db, 1, make_user(id=1), access=access) is sentinel
    assert "projects" in _lookup_sql(db, func)


@pytest.mark.parametrize(("func", "message"), OWNERSHIP_HELPERS)
def test_ownership_default_access_is_write(db: MagicMock, func: Any, message: str) -> None:
    sentinel = _stub_lookup(db, func, owner_id=1)
    assert func(db, 1, make_user(id=1)) is sentinel


@pytest.mark.parametrize(("func", "message"), OWNERSHIP_HELPERS)
@pytest.mark.parametrize("access", ["read", "write"])
def test_ownership_missing_is_404(db: MagicMock, func: Any, message: str, access: str) -> None:
    _stub_lookup(db, func, owner_id=None)
    for user in (make_user(id=1), make_user(id=9, is_admin=True)):
        with pytest.raises(NotFoundError, match=message):
            func(db, 1, user, access=access)


@pytest.mark.parametrize(("func", "message"), OWNERSHIP_HELPERS)
@pytest.mark.parametrize("access", ["read", "write"])
def test_ownership_non_owner_non_admin_is_404(
    db: MagicMock, func: Any, message: str, access: str
) -> None:
    _stub_lookup(db, func, owner_id=2)
    with pytest.raises(NotFoundError, match=message):
        func(db, 1, make_user(id=1), access=access)


@pytest.mark.parametrize(("func", "message"), OWNERSHIP_HELPERS)
def test_ownership_admin_can_read(db: MagicMock, func: Any, message: str) -> None:
    sentinel = _stub_lookup(db, func, owner_id=2)
    assert func(db, 1, make_user(id=1, is_admin=True), access="read") is sentinel
    _lookup_sql(db, func)


@pytest.mark.parametrize(("func", "message"), OWNERSHIP_HELPERS)
def test_ownership_admin_cannot_write(db: MagicMock, func: Any, message: str) -> None:
    _stub_lookup(db, func, owner_id=2)
    admin = make_user(id=1, is_admin=True)
    with pytest.raises(ForbiddenError, match="read-only") as exc:
        func(db, 1, admin, access="write")
    assert exc.value.detail == ownership.ADMIN_READ_ONLY_DETAIL
    assert exc.value.detail == "Admins have read-only access to other users' projects"
    with pytest.raises(ForbiddenError):
        func(db, 1, admin)  # default access is write


@pytest.mark.parametrize(
    ("owner_id", "is_admin", "access", "outcome"),
    [
        (1, False, "read", None),
        (1, False, "write", None),
        (1, True, "write", None),
        (2, True, "read", None),
        (2, True, "write", ForbiddenError),
        (2, False, "read", NotFoundError),
        (2, False, "write", NotFoundError),
    ],
)
def test_check_access_matrix(owner_id: int, is_admin: bool, access: Any, outcome: Any) -> None:
    user = make_user(id=1, is_admin=is_admin)
    if outcome is None:
        ownership.check_access(owner_id, user, access, "X not found")
    else:
        with pytest.raises(outcome):
            ownership.check_access(owner_id, user, access, "X not found")


# ---------------------------------------------------------------------------
# project_service
# ---------------------------------------------------------------------------


def test_generate_unique_slug_free(db: MagicMock) -> None:
    db.scalars.return_value = []
    assert project_service.generate_unique_slug(db, "My App") == "my-app"


def test_generate_unique_slug_skips_taken(db: MagicMock) -> None:
    db.scalars.return_value = ["my-app", "my-app-2", "my-app-4"]
    assert project_service.generate_unique_slug(db, "My App") == "my-app-3"


def test_generate_unique_slug_truncated_base_checks_db(db: MagicMock) -> None:
    long_name = "a" * 200
    base = "a" * 120
    db.scalars.return_value = [base]
    # candidate "aaa...a-2" (118 a's) is not covered by the LIKE query -> explicit lookups.
    db.scalar.side_effect = [1, None]  # "-2" exists, "-3" is free
    slug = project_service.generate_unique_slug(db, long_name)
    assert slug == "a" * 118 + "-3"
    assert len(slug) <= project_service.SLUG_MAX_LENGTH


def test_create_project_custom_slug_validation(db: MagicMock) -> None:
    user = make_user()
    with pytest.raises(BadRequestError):
        project_service.create_project(db, user, ProjectCreate(name="X", slug="Not Valid"))
    db.scalar.return_value = 5  # slug exists
    with pytest.raises(ConflictError):
        project_service.create_project(db, user, ProjectCreate(name="X", slug="taken"))
    db.scalar.return_value = None
    project = project_service.create_project(
        db, user, ProjectCreate(name="X", slug="free", description="")
    )
    assert project.slug == "free"
    assert project.description is None
    assert project.user_id == user.id


def test_create_project_auto_slug_and_race(db: MagicMock) -> None:
    db.scalars.return_value = []
    db.commit.side_effect = _integrity_error()
    with pytest.raises(ConflictError):
        project_service.create_project(db, make_user(), ProjectCreate(name="Race"))
    db.rollback.assert_called_once()


def test_update_project_applies_only_sent_fields(db: MagicMock) -> None:
    project = make_project(name="Old", description="keep", slug="old")
    db.scalar.return_value = None
    project_service.update_project(db, project, ProjectUpdate(slug="new-slug", is_active=False))
    assert (project.name, project.description, project.slug, project.is_active) == (
        "Old",
        "keep",
        "new-slug",
        False,
    )
    project_service.update_project(db, project, ProjectUpdate(name="New", description=""))
    assert project.name == "New" and project.description is None


def test_update_project_same_slug_skips_validation(db: MagicMock) -> None:
    project = make_project(slug="same")
    project_service.update_project(db, project, ProjectUpdate(slug="same"))
    db.scalar.assert_not_called()


def test_list_projects_shapes_rows(db: MagicMock) -> None:
    db.execute.return_value.all.return_value = [
        (make_project(id=2), 5, "Ann", "ann@example.com"),
        (make_project(id=1), 0, "Bob", "bob@example.com"),
    ]
    result = project_service.list_projects(db, make_user())
    assert [(p.id, p.feedback_count, p.owner_name, p.owner_email) for p in result] == [
        (2, 5, "Ann", "ann@example.com"),
        (1, 0, "Bob", "bob@example.com"),
    ]
    sql = str(db.execute.call_args.args[0])
    assert "JOIN users" in sql and "projects.user_id = :user_id_1" in sql
    assert db.execute.call_count == 1  # one query, no N+1


def test_list_projects_scope_all_for_admin(db: MagicMock) -> None:
    db.execute.return_value.all.return_value = []
    assert project_service.list_projects(db, make_user(is_admin=True), "all") == []
    sql = str(db.execute.call_args.args[0])
    assert "JOIN users" in sql and "WHERE" not in sql


def test_list_projects_scope_all_requires_admin(db: MagicMock) -> None:
    with pytest.raises(ForbiddenError, match="Only admins can view all projects"):
        project_service.list_projects(db, make_user(), "all")
    db.execute.assert_not_called()


def test_count_and_delete_project(db: MagicMock) -> None:
    db.scalar.return_value = None
    assert project_service.count_feedback(db, 1) == 0
    project = make_project()
    project_service.delete_project(db, project)
    db.delete.assert_called_once_with(project)
    db.commit.assert_called_once()


# ---------------------------------------------------------------------------
# tag_service
# ---------------------------------------------------------------------------


def test_tag_service(db: MagicMock) -> None:
    project = make_project()
    db.scalars.return_value = [make_tag(1, "a")]
    assert [t.name for t in tag_service.list_tags(db, project)] == ["a"]

    db.scalar.return_value = 1
    with pytest.raises(ConflictError):
        tag_service.create_tag(db, project, TagCreate(name="a"))

    db.scalar.return_value = None
    tag = tag_service.create_tag(db, project, TagCreate(name="b", color="#ABCDEF"))
    assert (tag.name, tag.color, tag.project_id) == ("b", "#abcdef", project.id)

    db.commit.side_effect = _integrity_error()
    with pytest.raises(ConflictError):
        tag_service.create_tag(db, project, TagCreate(name="c"))
    db.rollback.assert_called_once()

    db.commit.side_effect = None
    tag_service.delete_tag(db, tag)
    db.delete.assert_called_with(tag)


# ---------------------------------------------------------------------------
# feedback_service
# ---------------------------------------------------------------------------


def test_list_feedback_returns_items_and_total(db: MagicMock) -> None:
    items = [make_feedback(id=1), make_feedback(id=2)]
    db.scalar.return_value = 7
    db.scalars.return_value = iter(items)
    result, total = feedback_service.list_feedback(
        db, make_project(), FeedbackFilters(), offset=0, limit=2
    )
    assert result == items and total == 7
    sql = str(db.scalars.call_args.args[0])
    assert "ORDER BY feedback.created_at DESC, feedback.id DESC" in sql
    assert "LIMIT" in sql and "OFFSET" in sql


def test_create_feedback_sets_source(db: MagicMock) -> None:
    fb = feedback_service.create_feedback(
        db,
        make_project(),
        FeedbackCreate(title="t", message="m", submitter_email="x@example.com"),
        FeedbackSource.manual,
    )
    assert fb.source == FeedbackSource.manual
    assert fb.project_id == 10
    assert fb.submitter_email == "x@example.com"
    db.commit.assert_called_once()


def test_resolve_tags(db: MagicMock) -> None:
    assert feedback_service._resolve_tags(db, 10, []) == []  # noqa: SLF001
    db.scalars.return_value = [make_tag(1, "a")]
    assert len(feedback_service._resolve_tags(db, 10, [1, 1])) == 1  # noqa: SLF001
    db.scalars.return_value = [make_tag(1, "a")]
    with pytest.raises(BadRequestError):
        feedback_service._resolve_tags(db, 10, [1, 2])  # noqa: SLF001


def test_update_feedback_partial(db: MagicMock) -> None:
    fb = make_feedback()
    fb.tags = [make_tag(1, "old")]
    feedback_service.update_feedback(db, fb, FeedbackUpdate(status=FeedbackStatus.done))
    assert fb.status == FeedbackStatus.done and fb.category == FeedbackCategory.bug
    assert [t.name for t in fb.tags] == ["old"]
    db.scalars.return_value = [make_tag(2, "new")]
    feedback_service.update_feedback(
        db, fb, FeedbackUpdate(category=FeedbackCategory.praise, tag_ids=[2])
    )
    assert fb.category == FeedbackCategory.praise
    assert [t.name for t in fb.tags] == ["new"]
    feedback_service.update_feedback(db, fb, FeedbackUpdate(tag_ids=[]))
    assert fb.tags == []


def test_delete_feedback_and_export_rows(db: MagicMock) -> None:
    fb = make_feedback(title="=cmd")
    fb.tags = [make_tag(2, "z"), make_tag(1, "a")]
    feedback_service.delete_feedback(db, fb)
    db.delete.assert_called_once_with(fb)
    db.scalars.return_value = iter([fb])
    rows = feedback_service.export_feedback_rows(db, make_project(), FeedbackFilters())
    assert rows[0][2] == "'=cmd"
    assert rows[0][-1] == "a, z"


# ---------------------------------------------------------------------------
# analytics_service (result shaping; SQL runs in the integration suite)
# ---------------------------------------------------------------------------

RNG = DateRange(date(2026, 3, 1), date(2026, 3, 10))


def test_get_summary_shapes_numbers(db: MagicMock) -> None:
    db.scalar.return_value = 8
    db.execute.return_value.one.side_effect = [(4, 4.0, 2), (2, 3.0, 1)]
    summary = analytics_service.get_summary(db, 10, RNG)
    assert summary.model_dump() == {
        "total": 8,
        "new_in_period": 4,
        "avg_rating": 4.0,
        "resolved_pct": 50.0,
        "new_in_period_change": 100.0,
        "avg_rating_change": 33.3,
        "resolved_pct_change": 0.0,
    }


def test_get_summary_empty(db: MagicMock) -> None:
    db.scalar.return_value = None
    db.execute.return_value.one.side_effect = [(0, None, 0), (0, None, 0)]
    summary = analytics_service.get_summary(db, 10, RNG)
    assert summary.total == 0 and summary.avg_rating is None and summary.resolved_pct == 0.0
    assert summary.new_in_period_change is None


def test_get_trend_zero_fills_from_db_rows(db: MagicMock) -> None:
    db.execute.return_value.all.return_value = [
        (datetime(2026, 3, 2), 3),  # date_trunc returns timestamps
        (date(2026, 3, 5), 1),
    ]
    points = analytics_service.get_trend(db, 10, RNG, "day")
    assert len(points) == 10
    assert {p.date.day: p.count for p in points if p.count} == {2: 3, 5: 1}


def test_to_date_rejects_unexpected_values() -> None:
    with pytest.raises(TypeError):
        analytics_service._to_date("2026-03-01")  # noqa: SLF001


@pytest.mark.parametrize(
    ("by", "rows", "expected"),
    [
        (
            "category",
            [(FeedbackCategory.bug, 2), (FeedbackCategory.praise, 1)],
            [("bug", 2), ("feature_request", 0), ("improvement", 0), ("praise", 1), ("other", 0)],
        ),
        (
            "status",
            [(FeedbackStatus.done, 1)],
            [
                ("new", 0),
                ("under_review", 0),
                ("planned", 0),
                ("in_progress", 0),
                ("done", 1),
                ("closed", 0),
            ],
        ),
        ("rating", [(5, 3), (1, 1)], [("1", 1), ("2", 0), ("3", 0), ("4", 0), ("5", 3)]),
    ],
)
def test_get_breakdown_includes_zero_buckets(
    db: MagicMock, by: Any, rows: list[Any], expected: list[tuple[str, int]]
) -> None:
    db.execute.return_value.all.return_value = rows
    points = analytics_service.get_breakdown(db, 10, RNG, by)
    assert [(p.label, p.value) for p in points] == expected


def test_get_top_tags(db: MagicMock) -> None:
    db.execute.return_value.all.return_value = [("ui", 3), ("billing", 1)]
    points = analytics_service.get_top_tags(db, 10, RNG)
    assert [(p.label, p.value) for p in points] == [("ui", 3), ("billing", 1)]


def test_get_overview(db: MagicMock) -> None:
    fb = make_feedback()
    fb.tags = []
    db.scalar.return_value = 2
    db.execute.return_value.one.return_value = (5, 3, 3.456)
    db.scalars.return_value.all.return_value = [fb]
    overview = analytics_service.get_overview(db, make_user())
    assert overview.total_projects == 2
    assert overview.total_feedback == 5
    assert overview.new_feedback == 3
    assert overview.avg_rating == 3.46
    assert [f.id for f in overview.recent_feedback] == [100]
    assert "user_id" in str(db.scalar.call_args.args[0])


def test_get_overview_scope_all_for_admin(db: MagicMock) -> None:
    db.scalar.return_value = 7
    db.execute.return_value.one.return_value = (0, 0, None)
    db.scalars.return_value.all.return_value = []
    overview = analytics_service.get_overview(db, make_user(is_admin=True), "all")
    assert overview.total_projects == 7 and overview.avg_rating is None
    assert "WHERE" not in str(db.scalar.call_args.args[0])
    assert "user_id" not in str(db.execute.call_args.args[0])  # no ownership filter


def test_get_overview_scope_all_requires_admin(db: MagicMock) -> None:
    with pytest.raises(ForbiddenError, match="Only admins can view all projects"):
        analytics_service.get_overview(db, make_user(), "all")
    db.scalar.assert_not_called()


def test_get_admin_stats(db: MagicMock) -> None:
    db.execute.return_value.all.return_value = [(datetime(2026, 3, 31), 2)]
    db.scalar.side_effect = [5, 3, 40]
    stats = analytics_service.get_admin_stats(db, today=date(2026, 3, 31))
    assert (stats.total_users, stats.total_projects, stats.total_feedback) == (5, 3, 40)
    assert len(stats.signups_per_day) == 30
    assert stats.signups_per_day[-1].count == 2
    assert sum(p.count for p in stats.signups_per_day) == 2


def test_list_users_search_is_escaped(db: MagicMock) -> None:
    users = [make_user()]
    db.scalar.return_value = 1
    db.scalars.return_value.all.return_value = users
    result, total = admin_service.list_users(db, " 50%_off ", 0, 20)
    assert result == users and total == 1
    count_stmt = db.scalar.call_args.args[0]
    params = count_stmt.compile().params
    assert "%50\\%\\_off%" in params.values()


def test_list_users_blank_query_has_no_filter(db: MagicMock) -> None:
    db.scalar.return_value = 0
    db.scalars.return_value.all.return_value = []
    admin_service.list_users(db, "   ", 0, 20)
    assert "WHERE" not in str(db.scalar.call_args.args[0])


def test_update_user_not_found(db: MagicMock) -> None:
    db.get.return_value = None
    with pytest.raises(NotFoundError):
        admin_service.update_user(db, make_user(is_admin=True), 99, AdminUserUpdate())


@pytest.mark.parametrize("data", [{"is_active": False}, {"is_admin": False}])
def test_update_user_self_guard(db: MagicMock, data: dict[str, bool]) -> None:
    admin = make_user(is_admin=True)
    db.get.return_value = admin
    with pytest.raises(BadRequestError):
        admin_service.update_user(db, admin, admin.id, AdminUserUpdate(**data))
    db.commit.assert_not_called()


def test_update_user_deactivate_revokes_tokens(db: MagicMock) -> None:
    admin = make_user(id=1, is_admin=True)
    target = make_user(id=2, email="t@example.com")
    db.get.return_value = target
    admin_service.update_user(db, admin, 2, AdminUserUpdate(is_active=False, is_admin=True))
    assert target.is_active is False and target.is_admin is True
    sql = str(db.execute.call_args.args[0])
    assert "UPDATE refresh_tokens" in sql
    db.commit.assert_called_once()


def test_update_user_activate_does_not_touch_tokens(db: MagicMock) -> None:
    target = make_user(id=2, is_active=False)
    db.get.return_value = target
    admin_service.update_user(db, make_user(is_admin=True), 2, AdminUserUpdate(is_active=True))
    assert target.is_active is True
    db.execute.assert_not_called()


@pytest.mark.parametrize(
    "data", [{"is_admin": False}, {"is_active": False}, {"is_active": False, "is_admin": False}]
)
def test_update_user_refuses_to_remove_last_active_admin(
    db: MagicMock, data: dict[str, bool]
) -> None:
    acting = make_user(id=1, is_admin=True)
    target = make_user(id=2, email="t@example.com", is_admin=True)
    db.get.return_value = target
    db.scalars.return_value.all.return_value = [2]  # only the target is an active admin
    with pytest.raises(BadRequestError, match="Cannot remove the last active admin"):
        admin_service.update_user(db, acting, 2, AdminUserUpdate(**data))
    assert target.is_admin is True and target.is_active is True
    lock = str(db.scalars.call_args.args[0])
    assert "users.is_admin IS true" in lock and "users.is_active IS true" in lock
    assert lock.rstrip().endswith("FOR UPDATE")
    db.commit.assert_not_called()
    db.rollback.assert_called_once()


def test_update_user_demotes_admin_when_another_remains(db: MagicMock) -> None:
    acting = make_user(id=1, is_admin=True)
    target = make_user(id=2, email="t@example.com", is_admin=True)
    db.get.return_value = target
    db.scalars.return_value.all.return_value = [1, 2]
    admin_service.update_user(db, acting, 2, AdminUserUpdate(is_admin=False))
    assert target.is_admin is False
    db.scalars.assert_called_once()
    db.commit.assert_called_once()


@pytest.mark.parametrize(
    ("target_kw", "data"),
    [
        ({"is_admin": False}, {"is_active": False}),  # not an admin
        ({"is_admin": True, "is_active": False}, {"is_admin": False}),  # inactive admin
        ({"is_admin": True}, {"is_admin": True, "is_active": True}),  # no removal
    ],
)
def test_update_user_skips_admin_lock_when_not_removing_an_active_admin(
    db: MagicMock, target_kw: dict[str, bool], data: dict[str, bool]
) -> None:
    db.get.return_value = make_user(id=2, email="t@example.com", **target_kw)
    admin_service.update_user(db, make_user(id=1, is_admin=True), 2, AdminUserUpdate(**data))
    db.scalars.assert_not_called()
    db.commit.assert_called_once()


def test_simple_namespace_project_read() -> None:
    proj = SimpleNamespace(
        id=1,
        user_id=1,
        name="n",
        slug="s",
        description=None,
        is_active=True,
        created_at=NOW,
        updated_at=NOW,
        user=SimpleNamespace(full_name="Owner", email="o@example.com"),
    )
    read = project_service.to_read(proj, 3)  # type: ignore[arg-type]
    assert (read.feedback_count, read.owner_name, read.owner_email) == (3, "Owner", "o@example.com")
    explicit = project_service.to_read(proj, 0, "X", "x@example.com")  # type: ignore[arg-type]
    assert (explicit.owner_name, explicit.owner_email) == ("X", "x@example.com")
