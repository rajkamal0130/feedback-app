"""Dashboard endpoints (cross-project overview for the signed-in user, or all for admins)."""

from fastapi import APIRouter

from app.dependencies import CurrentUser, DbSession
from app.schemas.analytics import DashboardOverview
from app.services import analytics_service
from app.services.analytics_service import OverviewScope

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/overview", response_model=DashboardOverview)
def get_overview(
    db: DbSession, current_user: CurrentUser, scope: OverviewScope = "mine"
) -> DashboardOverview:
    """Totals plus the 10 newest feedback items.

    ``scope=mine`` (default) covers the caller's projects; ``scope=all`` covers every
    project and requires admin (403 otherwise).
    """
    return analytics_service.get_overview(db, current_user, scope)
