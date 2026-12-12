"""CSV export: headers, content, filters and spreadsheet formula-injection escaping."""

import csv
import io
from datetime import UTC, datetime
from typing import Any

from app.services.feedback_service import CSV_COLUMNS
from tests.helpers import utc

API = "/api/v1"


def _export(client: Any, project: Any, headers: dict[str, str], **params: Any) -> Any:
    return client.get(
        f"{API}/projects/{project.id}/feedback/export", params=params, headers=headers
    )


def _rows(response: Any) -> list[dict[str, str]]:
    assert response.status_code == 200, response.text
    return list(csv.DictReader(io.StringIO(response.text)))


def test_export_headers_and_columns(client: Any, project: Any, headers: dict[str, str]) -> None:
    response = _export(client, project, headers)
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    today = datetime.now(UTC).date().isoformat()
    assert response.headers["content-disposition"] == (
        f'attachment; filename="acme-app-feedback-{today}.csv"'
    )
    lines = response.text.splitlines()
    assert lines == [",".join(CSV_COLUMNS)]  # header only when there is no feedback
    assert list(CSV_COLUMNS) == [
        "id",
        "created_at",
        "title",
        "message",
        "category",
        "status",
        "rating",
        "submitter_name",
        "submitter_email",
        "source",
        "tags",
    ]


def test_export_row_content(
    client: Any, factory: Any, project: Any, tags: list[Any], headers: dict[str, str]
) -> None:
    ui, billing, _ = tags
    fb = factory.feedback(
        project,
        title="Multi\nline, with comma",
        message='Quote "this"',
        category="bug",
        status="planned",
        rating=4,
        submitter_name="Ann",
        submitter_email="ann@example.com",
        created_at=utc(2026, 3, 1, 9),
        tags=[ui, billing],
    )
    rows = _rows(_export(client, project, headers))
    # ISO-8601 with offset; compare the instant (the offset depends on the DB session TZ).
    assert datetime.fromisoformat(rows[0].pop("created_at")) == utc(2026, 3, 1, 9)
    assert rows == [
        {
            "id": str(fb.id),
            "title": "Multi\nline, with comma",
            "message": 'Quote "this"',
            "category": "bug",
            "status": "planned",
            "rating": "4",
            "submitter_name": "Ann",
            "submitter_email": "ann@example.com",
            "source": "form",
            "tags": "billing, ui",
        }
    ]


def test_export_neutralises_formula_injection(
    client: Any, factory: Any, project: Any, headers: dict[str, str]
) -> None:
    payloads = ['=HYPERLINK("http://evil")', "+1+1", "-2+3", "@SUM(A1)", "\tTab"]
    for i, payload in enumerate(payloads):
        factory.feedback(
            project,
            title=payload,
            message=payload,
            submitter_name=payload,
            created_at=utc(2026, 3, 1 + i),
        )
    rows = _rows(_export(client, project, headers))
    by_title = {row["title"]: row for row in rows}
    for payload in payloads:
        escaped = "'" + payload
        assert escaped in by_title, f"{payload!r} was not neutralised"
        assert by_title[escaped]["message"] == escaped
        assert by_title[escaped]["submitter_name"] == escaped


def test_export_applies_filters(
    client: Any, factory: Any, project: Any, tags: list[Any], headers: dict[str, str]
) -> None:
    ui = tags[0]
    factory.feedback(project, title="Old bug", category="bug", created_at=utc(2026, 1, 5))
    factory.feedback(
        project, title="New bug", category="bug", created_at=utc(2026, 3, 5), tags=[ui]
    )
    factory.feedback(project, title="New praise", category="praise", created_at=utc(2026, 3, 6))
    factory.feedback(project, title="Done thing", status="done", created_at=utc(2026, 3, 7))

    def titles(**params: Any) -> list[str]:
        return [row["title"] for row in _rows(_export(client, project, headers, **params))]

    assert titles() == ["Done thing", "New praise", "New bug", "Old bug"]
    assert titles(category="bug") == ["New bug", "Old bug"]
    assert titles(**{"from": "2026-03-01"}) == ["Done thing", "New praise", "New bug"]
    assert titles(**{"from": "2026-03-01", "to": "2026-03-05"}) == ["New bug"]
    assert titles(status="done") == ["Done thing"]
    assert titles(q="praise") == ["New praise"]
    assert titles(tag_id=ui.id) == ["New bug"]


def test_export_is_not_paginated(
    client: Any, factory: Any, project: Any, headers: dict[str, str]
) -> None:
    factory.feedback_batch(project, [{} for _ in range(105)])
    assert len(_rows(_export(client, project, headers))) == 105


def test_export_requires_auth(client: Any, project: Any) -> None:
    assert client.get(f"{API}/projects/{project.id}/feedback/export").status_code == 401
