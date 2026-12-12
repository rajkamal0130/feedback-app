"""Unit tests for project slug helpers and schemas (no database required)."""

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from app.models import Project, User
from app.schemas.project import ProjectCreate, ProjectUpdate, PublicProjectRead
from app.services.project_service import (
    SLUG_MAX_LENGTH,
    is_valid_slug,
    slug_with_suffix,
    slugify,
    to_read,
)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("My App", "my-app"),
        ("  Hello,   World!!  ", "hello-world"),
        ("Acme -- App", "acme-app"),
        ("Café 2.0", "caf-2-0"),
        ("---", "project"),
        ("", "project"),
    ],
)
def test_slugify(text: str, expected: str) -> None:
    assert slugify(text) == expected


def test_slugify_truncates_without_trailing_dash() -> None:
    slug = slugify("a" * 119 + " b" * 10)
    assert len(slug) <= SLUG_MAX_LENGTH
    assert not slug.endswith("-")
    assert is_valid_slug(slug)


def test_slug_with_suffix_respects_max_length() -> None:
    assert slug_with_suffix("my-app", 2) == "my-app-2"
    long_slug = slug_with_suffix("a" * SLUG_MAX_LENGTH, 13)
    assert len(long_slug) == SLUG_MAX_LENGTH
    assert long_slug.endswith("-13")


@pytest.mark.parametrize("slug", ["my-app", "app1", "a-b-c-1"])
def test_valid_slugs(slug: str) -> None:
    assert is_valid_slug(slug)


@pytest.mark.parametrize("slug", ["My-App", "-app", "app-", "a--b", "a_b", "a b", "", "a" * 121])
def test_invalid_slugs(slug: str) -> None:
    assert not is_valid_slug(slug)


def test_project_create_validation() -> None:
    data = ProjectCreate(name="  Acme  ", slug=" Acme-App ")
    assert data.name == "Acme"
    assert data.slug == "acme-app"
    assert data.description is None
    with pytest.raises(ValidationError):
        ProjectCreate(name="")
    with pytest.raises(ValidationError):
        ProjectCreate(name="x" * 101)
    with pytest.raises(ValidationError):
        ProjectCreate(name="ok", description="d" * 501)


def test_project_update_tracks_only_sent_fields() -> None:
    assert ProjectUpdate(is_active=False).model_dump(exclude_unset=True) == {"is_active": False}
    assert ProjectUpdate().model_dump(exclude_unset=True) == {}


def test_to_read_and_public_read_from_orm() -> None:
    now = datetime.now(UTC)
    project = Project(
        id=5,
        user_id=1,
        name="Acme",
        slug="acme",
        description=None,
        is_active=True,
        created_at=now,
        updated_at=now,
    )
    project.user = User(id=1, email="o@example.com", full_name="Owner")
    read = to_read(project, 7)
    assert read.feedback_count == 7
    assert (read.owner_name, read.owner_email) == ("Owner", "o@example.com")
    assert read.slug == "acme"
    public = PublicProjectRead.model_validate(project).model_dump()
    assert public == {"name": "Acme", "slug": "acme", "description": None}
