"""Rate limiting (slowapi) shared limiter and app registration.

Usage in routers::

    from fastapi import Request
    from app.config import settings
    from app.rate_limit import limiter

    @router.post("/login")
    @limiter.limit(settings.AUTH_RATE_LIMIT)
    def login(request: Request, ...): ...

The decorated endpoint MUST accept a ``request: Request`` parameter.

Clients are keyed by ``request.client.host``. Behind a reverse proxy, uvicorn must run with
``--proxy-headers --forwarded-allow-ips <proxy ip>`` so that this is the real client IP
(see ``docker-entrypoint.sh``) rather than the proxy's address.
"""

import logging
import math
import time

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import settings

logger = logging.getLogger(__name__)

RATE_LIMITED_DETAIL = "Too many requests, please try again later."

limiter = Limiter(key_func=get_remote_address, storage_uri=settings.RATE_LIMIT_STORAGE_URI)


def project_slug_key(request: Request) -> str:
    """Rate-limit key shared by every client posting to the same public project slug."""
    return f"slug:{request.path_params.get('slug', '')}"


def _retry_after_seconds(request: Request) -> int | None:
    """Seconds until the exceeded limit's window resets, or None if it can't be determined."""
    current = getattr(request.state, "view_rate_limit", None)
    app_limiter = getattr(request.app.state, "limiter", None)
    if current is None or app_limiter is None:
        return None
    try:
        reset_at, _remaining = app_limiter.limiter.get_window_stats(current[0], *current[1])
    except Exception:  # noqa: BLE001 - headers are best effort; never turn a 429 into a 500
        logger.debug("Could not compute Retry-After", exc_info=True)
        return None
    return max(1, math.ceil(float(reset_at) - time.time()))


def rate_limit_exceeded_handler(request: Request, exc: Exception) -> JSONResponse:
    """Render a 429 as ``{"detail": ...}`` (same shape as every other API error)."""
    retry_after = _retry_after_seconds(request)
    headers = {"Retry-After": str(retry_after)} if retry_after is not None else None
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content={"detail": RATE_LIMITED_DETAIL},
        headers=headers,
    )


def register_rate_limiter(app: FastAPI) -> None:
    """Attach the shared limiter to ``app`` and install the 429 handler."""
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
