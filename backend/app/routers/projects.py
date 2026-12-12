"""Project CRUD endpoints (scoped to the authenticated owner)."""

from fastapi import APIRouter, Response, status

from app.dependencies import CurrentUser, DbSession
from app.schemas.project import ProjectCreate, ProjectRead, ProjectUpdate
from app.services import project_service
from app.services.ownership import get_owned_project
from app.services.project_service import ProjectScope

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectRead])
def list_projects(
    current_user: CurrentUser, db: DbSession, scope: ProjectScope = "mine"
) -> list[ProjectRead]:
    """List projects (newest first) with feedback counts and owner info.

    ``scope=mine`` (default) returns the caller's projects; ``scope=all`` returns every
    user's projects and requires admin (403 otherwise).
    """
    return project_service.list_projects(db, current_user, scope)


@router.post("", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(data: ProjectCreate, current_user: CurrentUser, db: DbSession) -> ProjectRead:
    """Create a project; a unique slug is generated from the name if not supplied."""
    project = project_service.create_project(db, current_user, data)
    return project_service.to_read(project, 0)


@router.get("/{project_id}", response_model=ProjectRead)
def get_project(project_id: int, current_user: CurrentUser, db: DbSession) -> ProjectRead:
    """Get a project (owner, or read-only admin; 404 if missing or not accessible)."""
    project = get_owned_project(db, project_id, current_user, access="read")
    return project_service.to_read(project, project_service.count_feedback(db, project.id))


@router.put("/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: int, data: ProjectUpdate, current_user: CurrentUser, db: DbSession
) -> ProjectRead:
    """Update name/description/slug/is_active (400 bad slug, 409 slug taken)."""
    project = get_owned_project(db, project_id, current_user)
    project = project_service.update_project(db, project, data)
    return project_service.to_read(project, project_service.count_feedback(db, project.id))


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: int, current_user: CurrentUser, db: DbSession) -> Response:
    """Delete a project together with its feedback and tags."""
    project = get_owned_project(db, project_id, current_user)
    project_service.delete_project(db, project)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
