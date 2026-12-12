"""Integration tests for loading sample data into an existing account."""

from typing import Any

import pytest
from sqlalchemy import func, select

from app.models import Feedback, Project
from app.scripts.seed import FEEDBACK_COUNT, PROJECTS, seed_for_owner

pytestmark = pytest.mark.integration


def test_seed_for_owner_creates_projects_and_feedback(db: Any, user: Any) -> None:
    assert seed_for_owner(db, user.email.upper()) is True

    projects = db.scalars(select(Project).where(Project.user_id == user.id)).all()
    assert sorted(p.name for p in projects) == sorted(spec["name"] for spec in PROJECTS)
    total = db.scalar(
        select(func.count(Feedback.id)).where(Feedback.project_id.in_([p.id for p in projects]))
    )
    assert total == FEEDBACK_COUNT


def test_seed_for_owner_is_idempotent(db: Any, user: Any) -> None:
    assert seed_for_owner(db, user.email) is True
    assert seed_for_owner(db, user.email) is False
    count = db.scalar(select(func.count(Project.id)).where(Project.user_id == user.id))
    assert count == len(PROJECTS)


def test_seed_for_owner_avoids_taken_slugs(db: Any, factory: Any, user: Any) -> None:
    other = factory.user("other@example.com")
    factory.project(other, slug=PROJECTS[0]["slug"])
    assert seed_for_owner(db, user.email) is True
    slugs = set(db.scalars(select(Project.slug).where(Project.user_id == user.id)))
    assert f"{PROJECTS[0]['slug']}-{user.id}" in slugs


def test_seed_for_owner_unknown_email_raises(db: Any) -> None:
    with pytest.raises(ValueError, match="No user"):
        seed_for_owner(db, "ghost@example.com")
