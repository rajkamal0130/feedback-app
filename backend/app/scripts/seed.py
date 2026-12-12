"""
Seed the database with demo data.

Creates a demo user (demo@feedbackhub.dev / demo12345), two projects, a few tags per
project and ~200 feedback items spread over the last 90 days. Idempotent: does nothing
if the demo user already exists.

Only runs when ENVIRONMENT is development/test (the demo password is public).

Usage (from backend/):
    python -m app.scripts.seed
"""

import argparse
import logging
import random
import sys
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.config import settings
from app.database import SessionLocal
from app.models import (
    Feedback,
    FeedbackCategory,
    FeedbackSource,
    FeedbackStatus,
    Project,
    Tag,
    User,
)

logger = logging.getLogger("app.scripts.seed")

DEMO_EMAIL = "demo@feedbackhub.dev"
DEMO_PASSWORD = "demo12345"
DEMO_NAME = "Demo User"
FEEDBACK_COUNT = 200
DAYS_BACK = 90

PROJECTS: list[dict[str, str]] = [
    {
        "name": "Acme App",
        "slug": "acme-app",
        "description": "Acme's flagship mobile and web app.",
    },
    {
        "name": "Shopfront",
        "slug": "shopfront",
        "description": "E-commerce storefront and checkout.",
    },
]

TAGS: list[tuple[str, str]] = [
    ("ui", "#6366f1"),
    ("performance", "#f59e0b"),
    ("mobile", "#10b981"),
    ("billing", "#ef4444"),
    ("onboarding", "#3b82f6"),
]

TITLES: dict[FeedbackCategory, list[str]] = {
    FeedbackCategory.bug: [
        "App crashes on login",
        "Checkout button does nothing",
        "Images fail to load on slow networks",
        "Password reset email never arrives",
        "Search returns duplicate results",
        "Dark mode text is unreadable",
    ],
    FeedbackCategory.feature_request: [
        "Add export to CSV",
        "Support for multiple currencies",
        "Please add a dark mode",
        "Allow saving items to a wishlist",
        "Keyboard shortcuts for power users",
        "Two-factor authentication",
    ],
    FeedbackCategory.improvement: [
        "Make the dashboard load faster",
        "Clearer error messages on forms",
        "Simplify the onboarding steps",
        "Bigger tap targets on mobile",
        "Better filtering on the orders page",
    ],
    FeedbackCategory.praise: [
        "Love the new design!",
        "Support team was super helpful",
        "Checkout is so smooth now",
        "Best app in its category",
        "Great update, thank you",
    ],
    FeedbackCategory.other: [
        "Question about pricing",
        "How do I delete my account?",
        "Partnership inquiry",
        "General comment",
    ],
}

MESSAGES: list[str] = [
    "I noticed this while using the app this week and wanted to let you know.",
    "This has happened several times now, on both my phone and laptop.",
    "It would make my daily workflow a lot easier.",
    "Overall I'm happy, but this one thing keeps bugging me.",
    "My whole team has been talking about this.",
    "Not urgent, but would be really nice to have.",
]

NAMES: list[str] = [
    "Alex Kim",
    "Priya Sharma",
    "Jordan Lee",
    "Maria Garcia",
    "Chen Wei",
    "Sam Taylor",
    "Fatima Khan",
    "Liam O'Brien",
    "Aisha Bello",
    "Noah Smith",
]

CATEGORY_WEIGHTS: dict[FeedbackCategory, int] = {
    FeedbackCategory.bug: 30,
    FeedbackCategory.feature_request: 25,
    FeedbackCategory.improvement: 20,
    FeedbackCategory.praise: 15,
    FeedbackCategory.other: 10,
}

RATING_BY_CATEGORY: dict[FeedbackCategory, list[int]] = {
    FeedbackCategory.bug: [1, 1, 2, 2, 3],
    FeedbackCategory.feature_request: [3, 3, 4, 4, 5],
    FeedbackCategory.improvement: [2, 3, 3, 4, 4],
    FeedbackCategory.praise: [4, 5, 5, 5],
    FeedbackCategory.other: [2, 3, 4, 5],
}


def _status_for_age(rng: random.Random, age_days: int) -> FeedbackStatus:
    """Older feedback is more likely to be resolved; recent feedback is mostly new."""
    if age_days < 7:
        choices = (
            [FeedbackStatus.new] * 6 + [FeedbackStatus.under_review] * 3 + [FeedbackStatus.planned]
        )
    elif age_days < 30:
        choices = (
            [FeedbackStatus.new] * 2
            + [FeedbackStatus.under_review] * 3
            + [FeedbackStatus.planned] * 2
            + [FeedbackStatus.in_progress] * 2
            + [FeedbackStatus.done]
        )
    else:
        choices = (
            [FeedbackStatus.under_review]
            + [FeedbackStatus.planned]
            + [FeedbackStatus.in_progress]
            + [FeedbackStatus.done] * 4
            + [FeedbackStatus.closed] * 3
        )
    return rng.choice(choices)


def _build_feedback(
    rng: random.Random, project: Project, tags: list[Tag], now: datetime
) -> Feedback:
    """Create one random (but plausible) feedback item for a project."""
    category = rng.choices(
        list(CATEGORY_WEIGHTS.keys()), weights=list(CATEGORY_WEIGHTS.values()), k=1
    )[0]
    # Skew toward recent dates so the trend chart rises.
    age_days = int(DAYS_BACK * (rng.random() ** 1.4))
    created_at = now - timedelta(
        days=age_days, hours=rng.randint(0, 23), minutes=rng.randint(0, 59)
    )
    rating = rng.choice(RATING_BY_CATEGORY[category]) if rng.random() < 0.8 else None
    source = FeedbackSource.form if rng.random() < 0.85 else FeedbackSource.manual
    anonymous = rng.random() < 0.3
    name = None if anonymous else rng.choice(NAMES)
    email = None if name is None else f"{name.split()[0].lower()}{rng.randint(1, 99)}@example.com"
    status = _status_for_age(rng, age_days)
    updated_at = (
        created_at
        if status == FeedbackStatus.new
        else min(now, created_at + timedelta(days=rng.randint(0, 10)))
    )

    item = Feedback(
        project_id=project.id,
        title=rng.choice(TITLES[category]),
        message=rng.choice(MESSAGES),
        category=category,
        rating=rating,
        status=status,
        submitter_name=name,
        submitter_email=email,
        source=source,
        created_at=created_at,
        updated_at=updated_at,
    )
    item.tags = rng.sample(tags, k=rng.choice([0, 0, 1, 1, 2]))
    return item


def seed(db: Session) -> bool:
    """
    Insert demo data if it is not already present.

    Args:
        db: Database session

    Returns:
        True if data was created, False if the demo user already existed.
    """
    existing = db.execute(select(User.id).where(User.email == DEMO_EMAIL)).scalar_one_or_none()
    if existing is not None:
        logger.info("Demo user %s already exists (id=%s); skipping seed.", DEMO_EMAIL, existing)
        return False

    rng = random.Random(42)
    now = datetime.now(UTC)

    user = User(
        email=DEMO_EMAIL,
        hashed_password=hash_password(DEMO_PASSWORD),
        full_name=DEMO_NAME,
        is_active=True,
        is_verified=True,
        is_admin=False,
    )
    db.add(user)
    db.flush()

    projects: list[Project] = []
    for spec in PROJECTS:
        project = Project(user_id=user.id, **spec)
        db.add(project)
        projects.append(project)
    db.flush()

    tags_by_project: dict[int, list[Tag]] = {}
    for project in projects:
        project_tags = [Tag(project_id=project.id, name=n, color=c) for n, c in TAGS]
        db.add_all(project_tags)
        tags_by_project[project.id] = project_tags
    db.flush()

    # ~60% of feedback goes to the first project, the rest to the second.
    for i in range(FEEDBACK_COUNT):
        project = projects[0] if rng.random() < 0.6 else projects[1]
        db.add(_build_feedback(rng, project, tags_by_project[project.id], now))
        if i % 50 == 49:
            db.flush()

    db.commit()
    logger.info(
        "Seeded demo user %s with %d projects, %d tags and %d feedback items.",
        DEMO_EMAIL,
        len(projects),
        len(TAGS) * len(projects),
        FEEDBACK_COUNT,
    )
    return True


def _insert_sample_data(db: Session, owner: User, rng: random.Random) -> list[Project]:
    """Create the sample projects, tags and feedback for ``owner`` (no commit)."""
    now = datetime.now(UTC)
    projects: list[Project] = []
    for spec in PROJECTS:
        slug = spec["slug"]
        taken = db.execute(select(Project.id).where(Project.slug == slug)).scalar_one_or_none()
        if taken is not None:
            slug = f"{slug}-{owner.id}"
        project = Project(
            user_id=owner.id, name=spec["name"], slug=slug, description=spec["description"]
        )
        db.add(project)
        projects.append(project)
    db.flush()

    tags_by_project: dict[int, list[Tag]] = {}
    for project in projects:
        project_tags = [Tag(project_id=project.id, name=n, color=c) for n, c in TAGS]
        db.add_all(project_tags)
        tags_by_project[project.id] = project_tags
    db.flush()

    # ~60% of feedback goes to the first project, the rest to the second.
    for i in range(FEEDBACK_COUNT):
        project = projects[0] if rng.random() < 0.6 else projects[1]
        db.add(_build_feedback(rng, project, tags_by_project[project.id], now))
        if i % 50 == 49:
            db.flush()
    return projects


def seed_for_owner(db: Session, owner_email: str) -> bool:
    """
    Load the sample projects and feedback into an EXISTING account.

    Safe outside development: no account with a published password is created.

    Args:
        db: Database session
        owner_email: Email of the existing user who will own the sample projects

    Returns:
        True if data was created, False if the user already owns sample projects.

    Raises:
        ValueError: If no user has that email.
    """
    owner = db.execute(
        select(User).where(User.email == owner_email.strip().lower())
    ).scalar_one_or_none()
    if owner is None:
        raise ValueError(f"No user with email {owner_email!r}")
    names = [spec["name"] for spec in PROJECTS]
    already = db.execute(
        select(Project.id).where(Project.user_id == owner.id, Project.name.in_(names))
    ).first()
    if already is not None:
        logger.info("User %s already has sample projects; skipping.", owner.email)
        return False
    projects = _insert_sample_data(db, owner, random.Random(42))
    db.commit()
    logger.info(
        "Loaded %d sample projects (%s) and %d feedback items for %s.",
        len(projects),
        ", ".join(p.slug for p in projects),
        FEEDBACK_COUNT,
        owner.email,
    )
    return True


def main(argv: list[str] | None = None) -> None:
    """Entry point for `python -m app.scripts.seed [--owner-email EMAIL]`."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    parser = argparse.ArgumentParser(description="Load FeedbackHub sample data.")
    parser.add_argument(
        "--owner-email",
        help="Load sample projects into this existing account (allowed in any environment).",
    )
    args = parser.parse_args(argv)
    if args.owner_email is None and not settings.is_development:
        # The demo account has a published password: never create it outside dev/test.
        logger.error(
            "Refusing to seed demo data in ENVIRONMENT=%r (only development/test). "
            "Use --owner-email to load sample data into an existing account.",
            settings.ENVIRONMENT,
        )
        sys.exit(1)
    db = SessionLocal()
    try:
        if args.owner_email is not None:
            seed_for_owner(db, args.owner_email)
        else:
            seed(db)
    except ValueError as exc:
        db.rollback()
        logger.error("%s", exc)
        sys.exit(1)
    except Exception:
        db.rollback()
        logger.exception("Seeding failed")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    main()
