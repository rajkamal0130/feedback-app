"""Feedback endpoints: inbox listing, manual creation, detail, triage and CSV export."""

from fastapi import APIRouter, Response, status
from fastapi.responses import StreamingResponse

from app.dependencies import CurrentUser, DbSession, PaginationParams
from app.models import Feedback, FeedbackSource
from app.schemas.common import Page
from app.schemas.feedback import FeedbackCreate, FeedbackFilterParams, FeedbackRead, FeedbackUpdate
from app.services import feedback_service
from app.services.ownership import get_owned_feedback, get_owned_project

router = APIRouter(prefix="", tags=["feedback"])


@router.get("/projects/{project_id}/feedback", response_model=Page[FeedbackRead])
def list_feedback(
    project_id: int,
    db: DbSession,
    current_user: CurrentUser,
    pagination: PaginationParams,
    filters: FeedbackFilterParams,
) -> Page[FeedbackRead]:
    """List a project's feedback, newest first, with filters and pagination."""
    project = get_owned_project(db, project_id, current_user, access="read")
    items, total = feedback_service.list_feedback(
        db, project, filters, offset=pagination.offset, limit=pagination.limit
    )
    return Page[FeedbackRead](
        items=[FeedbackRead.model_validate(item) for item in items],
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
    )


# Declared before any /feedback/{id}-style route so it can never be shadowed.
@router.get(
    "/projects/{project_id}/feedback/export",
    response_class=StreamingResponse,
    responses={200: {"content": {"text/csv": {}}, "description": "CSV file"}},
)
def export_feedback(
    project_id: int,
    db: DbSession,
    current_user: CurrentUser,
    filters: FeedbackFilterParams,
) -> StreamingResponse:
    """Download the project's filtered feedback as CSV."""
    project = get_owned_project(db, project_id, current_user, access="read")
    rows = feedback_service.export_feedback_rows(db, project, filters)
    filename = feedback_service.export_filename(project)
    return StreamingResponse(
        feedback_service.iter_csv(rows),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/projects/{project_id}/feedback",
    response_model=FeedbackRead,
    status_code=status.HTTP_201_CREATED,
)
def create_feedback(
    project_id: int, payload: FeedbackCreate, db: DbSession, current_user: CurrentUser
) -> Feedback:
    """Manually add feedback to a project (source = manual)."""
    project = get_owned_project(db, project_id, current_user)
    return feedback_service.create_feedback(db, project, payload, FeedbackSource.manual)


@router.get("/feedback/{feedback_id}", response_model=FeedbackRead)
def get_feedback(feedback_id: int, db: DbSession, current_user: CurrentUser) -> Feedback:
    """Feedback detail including tags."""
    return get_owned_feedback(db, feedback_id, current_user, access="read")


@router.put("/feedback/{feedback_id}", response_model=FeedbackRead)
def update_feedback(
    feedback_id: int, payload: FeedbackUpdate, db: DbSession, current_user: CurrentUser
) -> Feedback:
    """Update status, category and/or the tag set (tags must belong to the same project)."""
    feedback = get_owned_feedback(db, feedback_id, current_user)
    return feedback_service.update_feedback(db, feedback, payload)


@router.delete("/feedback/{feedback_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_feedback(feedback_id: int, db: DbSession, current_user: CurrentUser) -> Response:
    """Delete a feedback item."""
    feedback = get_owned_feedback(db, feedback_id, current_user)
    feedback_service.delete_feedback(db, feedback)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
