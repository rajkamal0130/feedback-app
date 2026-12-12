"""Public (unauthenticated) endpoints backing the embeddable feedback form."""

import logging

from fastapi import APIRouter, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import DbSession
from app.exceptions import NotFoundError
from app.models import FeedbackSource, Project
from app.rate_limit import limiter, project_slug_key
from app.schemas.feedback import PublicFeedbackCreate, PublicFeedbackResponse
from app.schemas.project import PublicProjectRead
from app.services import feedback_service

logger = logging.getLogger(__name__)

# Public form bodies are tiny (title <= 200 chars, message <= 5000 chars, a few short
# fields); anything much larger is abuse and is rejected with 413 before parsing.
PUBLIC_MAX_BODY_SIZE = 64_000

router = APIRouter(prefix="/public", tags=["public"], max_body_size=PUBLIC_MAX_BODY_SIZE)


def _get_active_project(db: Session, slug: str) -> Project:
    """Return the active project with ``slug`` or raise 404."""
    project = db.scalar(select(Project).where(Project.slug == slug, Project.is_active.is_(True)))
    if project is None:
        raise NotFoundError("Project not found")
    return project


@router.get("/{slug}", response_model=PublicProjectRead)
def get_public_project(slug: str, db: DbSession) -> Project:
    """Public project info for the feedback form (404 if missing or inactive)."""
    return _get_active_project(db, slug)


@router.post(
    "/{slug}/feedback",
    response_model=PublicFeedbackResponse,
    status_code=status.HTTP_201_CREATED,
)
# slowapi evaluates a route's limits in registration order (bottom decorator first) and
# stops at the first one exceeded, so the per-IP limit runs first: requests it blocks do
# not eat into the project's shared budget.
@limiter.limit(settings.PUBLIC_FEEDBACK_PER_PROJECT_RATE_LIMIT, key_func=project_slug_key)
@limiter.limit(settings.PUBLIC_FEEDBACK_RATE_LIMIT)
def submit_public_feedback(
    request: Request,
    response: Response,
    slug: str,
    payload: PublicFeedbackCreate,
    db: DbSession,
) -> PublicFeedbackResponse:
    """Submit feedback through the public form (no auth, rate-limited per IP and per project).

    If the ``website`` honeypot is filled in, the submission is silently dropped but the
    same 201 response is returned so bots get no signal.
    """
    project = _get_active_project(db, slug)
    if payload.website and payload.website.strip():
        logger.warning("Honeypot triggered for project id=%s; submission dropped", project.id)
        return PublicFeedbackResponse()
    feedback_service.create_feedback(db, project, payload, FeedbackSource.form)
    return PublicFeedbackResponse()
