"""FastAPI application factory and entrypoint (``uvicorn app.main:app``)."""

import logging

from fastapi import APIRouter, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.config import settings
from app.database import SessionLocal
from app.exceptions import register_exception_handlers
from app.rate_limit import register_rate_limiter

API_PREFIX = "/api/v1"
# App-wide request body cap (bytes); the public router sets a much smaller one.
MAX_BODY_SIZE = 1_000_000

logger = logging.getLogger(__name__)


def configure_logging() -> None:
    """Configure root logging once (format + level from settings)."""
    logging.basicConfig(
        level=settings.LOG_LEVEL.upper(),
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


def get_routers() -> list[APIRouter]:
    """Return the API routers to mount under ``/api/v1``.

    ===== ROUTER REGISTRATION (Phase 2) =====
    Phase 2 agents: import each module router here and append it, e.g.::

        from app.routers import auth, projects, feedback, public, tags, analytics, dashboard, admin
        return [
            auth.router, projects.router, feedback.router, public.router,
            tags.router, analytics.router, dashboard.router, admin.router,
        ]

    Each router declares its own ``prefix`` (e.g. ``/auth``) and ``tags``.
    """
    from app.routers import (
        admin,
        analytics,
        auth,
        dashboard,
        feedback,
        projects,
        public,
        tags,
    )

    return [
        auth.router,
        projects.router,
        feedback.router,
        public.router,
        tags.router,
        analytics.router,
        dashboard.router,
        admin.router,
    ]


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    configure_logging()

    # Interactive docs and the raw schema are only served in development/test.
    # (``app.openapi()`` still works everywhere - tests and tooling call it directly.)
    expose_docs = settings.is_development
    app = FastAPI(
        title="FeedbackHub API",
        version="1.0.0",
        docs_url="/docs" if expose_docs else None,
        redoc_url="/redoc" if expose_docs else None,
        openapi_url="/openapi.json" if expose_docs else None,
        max_body_size=MAX_BODY_SIZE,
    )

    # Auth uses bearer tokens in the Authorization header, never cookies, so browsers
    # must not send credentials cross-origin.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    register_rate_limiter(app)

    for router in get_routers():
        app.include_router(router, prefix=API_PREFIX)

    @app.get("/health", tags=["health"])
    def health() -> JSONResponse:
        """Liveness + database connectivity check."""
        database = "ok"
        try:
            with SessionLocal() as db:
                db.execute(text("SELECT 1"))
        except Exception as exc:  # noqa: BLE001 - any DB failure means "error"
            logger.warning("Health check: database unreachable: %s", exc.__class__.__name__)
            database = "error"
        status_code = 200 if database == "ok" else 503
        return JSONResponse(status_code=status_code, content={"status": "ok", "database": database})

    logger.info("FeedbackHub API created (environment=%s)", settings.ENVIRONMENT)
    return app


app = create_app()
