"""Tag endpoints (project-scoped labels for feedback)."""

from fastapi import APIRouter, Response, status

from app.dependencies import CurrentUser, DbSession
from app.models import Tag
from app.schemas.tag import TagCreate, TagRead
from app.services import tag_service
from app.services.ownership import get_owned_project, get_owned_tag

router = APIRouter(prefix="", tags=["tags"])


@router.get("/projects/{project_id}/tags", response_model=list[TagRead])
def list_tags(project_id: int, db: DbSession, current_user: CurrentUser) -> list[Tag]:
    """List all tags of a project owned by the current user."""
    project = get_owned_project(db, project_id, current_user, access="read")
    return tag_service.list_tags(db, project)


@router.post(
    "/projects/{project_id}/tags", response_model=TagRead, status_code=status.HTTP_201_CREATED
)
def create_tag(
    project_id: int, payload: TagCreate, db: DbSession, current_user: CurrentUser
) -> Tag:
    """Create a tag (409 if the name already exists in the project)."""
    project = get_owned_project(db, project_id, current_user)
    return tag_service.create_tag(db, project, payload)


@router.delete("/tags/{tag_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(tag_id: int, db: DbSession, current_user: CurrentUser) -> Response:
    """Delete a tag owned (via its project) by the current user."""
    tag = get_owned_tag(db, tag_id, current_user)
    tag_service.delete_tag(db, tag)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
