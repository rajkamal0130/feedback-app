"""
Create an admin user, or promote an existing user to admin.

Usage (from backend/):
    python -m app.scripts.create_admin --email admin@example.com --password secret123 \
        [--name "Admin User"]
"""

import argparse
import logging
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import hash_password
from app.database import SessionLocal
from app.models import User

logger = logging.getLogger("app.scripts.create_admin")

MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 72


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(description="Create or promote a FeedbackHub admin user.")
    parser.add_argument("--email", required=True, help="Admin email address")
    parser.add_argument("--password", required=True, help="Password (8-72 characters)")
    parser.add_argument("--name", default="Admin", help="Full name (default: Admin)")
    return parser.parse_args(argv)


def create_or_promote_admin(db: Session, email: str, password: str, full_name: str) -> User:
    """
    Create a new admin, or set ``is_admin=True`` on an existing user with this email.

    The password is only set for newly created users; existing users keep theirs.
    """
    email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is not None:
        user.is_admin = True
        user.is_active = True
        db.commit()
        logger.info("Promoted existing user %s (id=%s) to admin", email, user.id)
        return user
    user = User(
        email=email,
        hashed_password=hash_password(password),
        full_name=full_name.strip() or "Admin",
        is_admin=True,
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    logger.info("Created admin user %s (id=%s)", email, user.id)
    return user


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint. Returns a process exit code."""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = parse_args(argv)
    if not MIN_PASSWORD_LENGTH <= len(args.password) <= MAX_PASSWORD_LENGTH:
        logger.error("Password must be %d-%d characters", MIN_PASSWORD_LENGTH, MAX_PASSWORD_LENGTH)
        return 1
    with SessionLocal() as db:
        create_or_promote_admin(db, args.email, args.password, args.name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
