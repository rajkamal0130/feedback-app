"""Public form endpoints: no auth, inactive-project 404, honeypot, rate limits, body cap."""

from typing import Any

from sqlalchemy import func, select

from app.config import settings
from app.models import Feedback
from tests.helpers import assert_matches_ts

API = "/api/v1/public"
VALID = {"title": "Great app", "message": "Really like it", "category": "praise", "rating": 5}
THANKS = {"message": "Thanks for your feedback!"}


def _count(db: Any, project: Any) -> int:
    db.expire_all()
    return db.scalar(select(func.count(Feedback.id)).where(Feedback.project_id == project.id))


def test_get_public_project_shape(client: Any, project: Any) -> None:
    response = client.get(f"{API}/{project.slug}")
    assert response.status_code == 200
    assert_matches_ts(response.json(), "PublicProject")
    assert response.json() == {
        "name": "Acme App",
        "slug": "acme-app",
        "description": "Acme's product",
    }


def test_unknown_and_inactive_projects_404(client: Any, factory: Any, user: Any) -> None:
    inactive = factory.project(user, "Paused", slug="paused", is_active=False)
    assert client.get(f"{API}/does-not-exist").status_code == 404
    assert client.get(f"{API}/{inactive.slug}").status_code == 404
    response = client.post(f"{API}/{inactive.slug}/feedback", json=VALID)
    assert response.status_code == 404
    assert response.json() == {"detail": "Project not found"}


def test_submit_without_auth_creates_form_feedback(
    client: Any, project: Any, db: Any, headers: dict[str, str]
) -> None:
    response = client.post(
        f"{API}/{project.slug}/feedback",
        json={**VALID, "submitter_name": "Ann", "submitter_email": "ann@example.com"},
    )
    assert response.status_code == 201
    # Anonymous submitters get no ids, status or timestamps back.
    assert response.json() == THANKS
    assert _count(db, project) == 1
    stored = db.scalar(select(Feedback).where(Feedback.project_id == project.id))
    assert stored.source.value == "form"
    assert stored.status.value == "new"
    assert stored.submitter_email == "ann@example.com"
    inbox = client.get(f"/api/v1/projects/{project.id}/feedback", headers=headers).json()
    assert [i["title"] for i in inbox["items"]] == ["Great app"]


def test_submit_validation_422(client: Any, project: Any) -> None:
    for payload in (
        {"message": "no title"},
        {"title": "t", "message": "m", "rating": 0},
        {"title": "t", "message": "m", "category": "spam"},
        {**VALID, "website": "x" * 501},
    ):
        assert client.post(f"{API}/{project.slug}/feedback", json=payload).status_code == 422


def test_honeypot_returns_201_but_stores_nothing(client: Any, project: Any, db: Any) -> None:
    response = client.post(
        f"{API}/{project.slug}/feedback", json={**VALID, "website": "http://spam.example"}
    )
    # Identical to a real submission so bots get no signal.
    assert response.status_code == 201
    assert response.json() == THANKS
    assert _count(db, project) == 0


def test_blank_honeypot_is_ignored(client: Any, project: Any, db: Any) -> None:
    response = client.post(f"{API}/{project.slug}/feedback", json={**VALID, "website": "   "})
    assert response.status_code == 201
    assert response.json() == THANKS
    assert _count(db, project) == 1


def _limit_count() -> int:
    return int(settings.PUBLIC_FEEDBACK_RATE_LIMIT.split("/")[0].split()[0])


def test_eleventh_submission_in_a_minute_gets_429(
    rate_limited_client: Any, project: Any, db: Any
) -> None:
    allowed = _limit_count()
    assert allowed == 10, "PRP: 10/minute per IP"
    url = f"{API}/{project.slug}/feedback"
    statuses = [rate_limited_client.post(url, json=VALID).status_code for _ in range(allowed)]
    assert statuses == [201] * allowed
    blocked = rate_limited_client.post(url, json=VALID)
    assert blocked.status_code == 429
    assert _count(db, project) == allowed
    # Reading the public project is not limited.
    assert rate_limited_client.get(f"{API}/{project.slug}").status_code == 200


def test_rate_limit_counters_reset_between_tests(rate_limited_client: Any, project: Any) -> None:
    """Runs after the 429 test: would fail if counters leaked across tests."""
    url = f"{API}/{project.slug}/feedback"
    assert rate_limited_client.post(url, json=VALID).status_code == 201


def test_oversized_body_is_rejected_with_413(client: Any, project: Any, db: Any) -> None:
    from app.routers.public import PUBLIC_MAX_BODY_SIZE

    payload = {**VALID, "message": "x" * PUBLIC_MAX_BODY_SIZE}
    response = client.post(f"{API}/{project.slug}/feedback", json=payload)
    assert response.status_code == 413
    assert _count(db, project) == 0


def test_per_project_limit_is_shared_across_ips(
    rate_limited_client: Any, project: Any, factory: Any, user: Any
) -> None:
    """Every client IP draws from one per-project budget (PUBLIC_FEEDBACK_PER_PROJECT_...)."""
    from limits import parse

    from app.rate_limit import limiter, project_slug_key

    per_project = parse(settings.PUBLIC_FEEDBACK_PER_PROJECT_RATE_LIMIT)
    # Pre-fill the project's bucket to one below its limit instead of sending 200 requests.
    key = project_slug_key(type("R", (), {"path_params": {"slug": project.slug}})())
    url = f"{API}/{project.slug}/feedback"
    # slowapi's default key_style="url": the limit scope is the request path.
    for _ in range(per_project.amount - 1):
        limiter.limiter.hit(per_project, key, url)
    assert rate_limited_client.post(url, json=VALID).status_code == 201
    blocked = rate_limited_client.post(url, json=VALID)
    assert blocked.status_code == 429
    assert blocked.json() == {"detail": "Too many requests, please try again later."}
    # Another project's budget is independent.
    other = factory.project(user, "Other", slug="other-project")
    assert rate_limited_client.post(f"{API}/{other.slug}/feedback", json=VALID).status_code == 201
