"""DB-free unit tests for feedback/tag schemas, CSV export helpers and query building."""

import csv
import io
from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from pydantic import ValidationError
from sqlalchemy.dialects import postgresql

from app.models import FeedbackCategory, FeedbackSource, FeedbackStatus
from app.schemas.feedback import (
    FeedbackCreate,
    FeedbackFilters,
    FeedbackRead,
    FeedbackUpdate,
    PublicFeedbackCreate,
    get_feedback_filters,
)
from app.schemas.tag import TagCreate
from app.services.feedback_service import (
    CSV_COLUMNS,
    build_feedback_query,
    export_filename,
    feedback_to_csv_row,
    iter_csv,
    sanitize_csv_cell,
)
from app.services.query_utils import escape_like


def _compile(filters: FeedbackFilters, project_id: int = 7) -> tuple[str, dict[str, Any]]:
    """Compile build_feedback_query for PostgreSQL, returning SQL text and params."""
    compiled = build_feedback_query(project_id, filters).compile(dialect=postgresql.dialect())
    return str(compiled), dict(compiled.params)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------


class TestFeedbackCreate:
    def test_defaults_and_trimming(self) -> None:
        fb = FeedbackCreate(title="  Hello\x00 ", message="\n body \t")
        assert fb.title == "Hello"
        assert fb.message == "body"
        assert fb.category == FeedbackCategory.other
        assert fb.rating is None
        assert fb.submitter_email is None

    def test_html_is_not_escaped(self) -> None:
        fb = FeedbackCreate(title="<script>x</script>", message="a & b")
        assert fb.title == "<script>x</script>"
        assert fb.message == "a & b"

    @pytest.mark.parametrize("title", ["", "   ", "x" * 201])
    def test_title_length(self, title: str) -> None:
        with pytest.raises(ValidationError):
            FeedbackCreate(title=title, message="m")

    def test_message_max_length(self) -> None:
        FeedbackCreate(title="t", message="m" * 5000)
        with pytest.raises(ValidationError):
            FeedbackCreate(title="t", message="m" * 5001)

    @pytest.mark.parametrize("rating", [0, 6, -1])
    def test_rating_out_of_range(self, rating: int) -> None:
        with pytest.raises(ValidationError):
            FeedbackCreate(title="t", message="m", rating=rating)

    def test_blank_optional_fields_become_none(self) -> None:
        fb = FeedbackCreate(title="t", message="m", submitter_name="  ", submitter_email="")
        assert fb.submitter_name is None
        assert fb.submitter_email is None

    def test_invalid_email_rejected(self) -> None:
        with pytest.raises(ValidationError):
            FeedbackCreate(title="t", message="m", submitter_email="not-an-email")

    def test_name_too_long(self) -> None:
        with pytest.raises(ValidationError):
            FeedbackCreate(title="t", message="m", submitter_name="n" * 101)

    def test_invalid_category(self) -> None:
        with pytest.raises(ValidationError):
            FeedbackCreate(title="t", message="m", category="nope")  # type: ignore[arg-type]

    def test_public_honeypot_field(self) -> None:
        fb = PublicFeedbackCreate(title="t", message="m", website="http://spam")
        assert fb.website == "http://spam"


class TestFeedbackUpdate:
    def test_partial(self) -> None:
        upd = FeedbackUpdate(status=FeedbackStatus.done)
        assert upd.model_fields_set == {"status"}
        assert upd.tag_ids is None

    def test_invalid_status(self) -> None:
        with pytest.raises(ValidationError):
            FeedbackUpdate(status="bogus")  # type: ignore[arg-type]


class TestTagCreate:
    def test_defaults(self) -> None:
        tag = TagCreate(name="  UI  ")
        assert tag.name == "UI"
        assert tag.color == "#6366f1"

    def test_color_normalised(self) -> None:
        assert TagCreate(name="a", color="#ABCDEF").color == "#abcdef"

    @pytest.mark.parametrize("color", ["red", "#fff", "#12345G", "123456"])
    def test_invalid_color(self, color: str) -> None:
        with pytest.raises(ValidationError):
            TagCreate(name="a", color=color)

    @pytest.mark.parametrize("name", ["", "   ", "x" * 51])
    def test_invalid_name(self, name: str) -> None:
        with pytest.raises(ValidationError):
            TagCreate(name=name)


def test_feedback_read_from_attributes() -> None:
    now = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    tag = SimpleNamespace(
        id=1, project_id=2, name="ui", color="#000000", created_at=now, updated_at=now
    )
    obj = SimpleNamespace(
        id=5,
        project_id=2,
        title="t",
        message="m",
        category=FeedbackCategory.bug,
        rating=4,
        status=FeedbackStatus.new,
        submitter_name=None,
        submitter_email=None,
        source=FeedbackSource.form,
        tags=[tag],
        created_at=now,
        updated_at=now,
    )
    data = FeedbackRead.model_validate(obj).model_dump(mode="json")
    assert data["category"] == "bug"
    assert data["source"] == "form"
    assert data["tags"][0]["name"] == "ui"
    assert set(data) == {
        "id",
        "project_id",
        "title",
        "message",
        "category",
        "rating",
        "status",
        "submitter_name",
        "submitter_email",
        "source",
        "tags",
        "created_at",
        "updated_at",
    }


def test_filter_dependency_trims_q() -> None:
    filters = get_feedback_filters(
        status=None,
        category=None,
        rating=None,
        tag_id=None,
        date_from=None,
        date_to=None,
        q="   ",
    )
    assert filters.q is None


# ---------------------------------------------------------------------------
# LIKE escaping and query compilation
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("plain", "plain"),
        ("100%", "100\\%"),
        ("a_b", "a\\_b"),
        ("back\\slash", "back\\\\slash"),
        ("%_\\", "\\%\\_\\\\"),
    ],
)
def test_escape_like(raw: str, expected: str) -> None:
    assert escape_like(raw) == expected


def test_query_no_filters() -> None:
    sql, params = _compile(FeedbackFilters())
    assert "feedback.project_id = %(project_id_1)s" in sql
    assert "ILIKE" not in sql
    assert params == {"project_id_1": 7}


def test_query_all_filters() -> None:
    filters = FeedbackFilters(
        status=FeedbackStatus.planned,
        category=FeedbackCategory.bug,
        rating=3,
        tag_id=11,
        date_from=date(2026, 1, 1),
        date_to=date(2026, 1, 31),
        q="50%_off",
    )
    sql, params = _compile(filters)
    assert "feedback.status =" in sql
    assert "feedback.category =" in sql
    assert "feedback.rating =" in sql
    assert "feedback_tags.tag_id" in sql
    assert "feedback.created_at >=" in sql
    assert "feedback.created_at <" in sql
    assert sql.count("ILIKE") == 2
    assert "ESCAPE" in sql
    values = list(params.values())
    assert "%50\\%\\_off%" in values
    assert 11 in values
    assert 3 in values
    # `to` is inclusive of the whole day: upper bound is the next midnight (exclusive).
    assert datetime(2026, 2, 1, tzinfo=UTC) in values
    assert datetime(2026, 1, 1, tzinfo=UTC) in values


def test_query_is_unordered_and_unpaginated() -> None:
    sql, _ = _compile(FeedbackFilters(status=FeedbackStatus.new))
    assert "ORDER BY" not in sql
    assert "LIMIT" not in sql


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("=SUM(A1)", "'=SUM(A1)"),
        ("+1", "'+1"),
        ("-1", "'-1"),
        ("@cmd", "'@cmd"),
        ("\tx", "'\tx"),
        ("safe", "safe"),
        (None, ""),
        (5, "5"),
        (FeedbackStatus.in_progress, "in_progress"),
    ],
)
def test_sanitize_csv_cell(value: Any, expected: str) -> None:
    assert sanitize_csv_cell(value) == expected


def test_csv_row_and_document() -> None:
    now = datetime(2026, 3, 4, 5, 6, 7, tzinfo=UTC)
    item = SimpleNamespace(
        id=1,
        created_at=now,
        title="=HYPERLINK()",
        message='multi\nline, "quoted"',
        category=FeedbackCategory.praise,
        status=FeedbackStatus.done,
        rating=None,
        submitter_name="Ann",
        submitter_email="ann@example.com",
        source=FeedbackSource.manual,
        tags=[SimpleNamespace(name="zeta"), SimpleNamespace(name="alpha")],
    )
    row = feedback_to_csv_row(item)  # type: ignore[arg-type]
    assert len(row) == len(CSV_COLUMNS)
    assert row[2] == "'=HYPERLINK()"
    assert row[6] == ""
    assert row[10] == "alpha, zeta"

    text = "".join(iter_csv([row]))
    parsed = list(csv.reader(io.StringIO(text)))
    assert parsed[0] == list(CSV_COLUMNS)
    assert parsed[1][3] == 'multi\nline, "quoted"'
    assert parsed[1][1] == now.isoformat()


def test_csv_header_only_when_empty() -> None:
    assert "".join(iter_csv([])).strip() == ",".join(CSV_COLUMNS)


def test_export_filename() -> None:
    project = SimpleNamespace(slug="my-app")
    assert export_filename(project, date(2026, 12, 12)) == "my-app-feedback-2026-12-12.csv"  # type: ignore[arg-type]
