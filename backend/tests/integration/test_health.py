"""/health against the real test database."""

from typing import Any


def test_health_reports_database_ok(client: Any) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_docs_and_openapi_are_served(client: Any) -> None:
    assert client.get("/docs").status_code == 200
    spec = client.get("/openapi.json").json()
    assert "/api/v1/projects/{project_id}/analytics/trend" in spec["paths"]
