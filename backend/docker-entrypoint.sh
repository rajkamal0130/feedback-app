#!/bin/sh
# Run DB migrations, then hand off to the main process (uvicorn by default).
set -eu

if [ "${SKIP_MIGRATIONS:-0}" != "1" ]; then
    echo "[entrypoint] Running database migrations (alembic upgrade head)..."
    alembic upgrade head
fi

if [ "$#" -eq 0 ]; then
    # Trust X-Forwarded-For only from the proxies listed in FORWARDED_ALLOW_IPS so that
    # rate limits key on the real client IP behind a reverse proxy / load balancer.
    set -- uvicorn app.main:app --host 0.0.0.0 --port 8000 \
        --proxy-headers --forwarded-allow-ips "${FORWARDED_ALLOW_IPS:-127.0.0.1}"
fi

echo "[entrypoint] Starting: $*"
exec "$@"
