"""Postgres-specific SQL checks that don't need a server (compiled with the psycopg dialect)."""

import re
from datetime import date

import pytest
from psycopg._queries import PostgresQuery
from psycopg.adapt import Transformer
from sqlalchemy.dialects.postgresql import psycopg as pg_psycopg

from app.schemas.feedback import FeedbackFilters
from app.services.analytics_service import (
    DateRange,
    build_signups_query,
    build_trend_query,
)
from app.services.feedback_service import build_feedback_query

RNG = DateRange(date(2026, 3, 1), date(2026, 3, 10))


def _server_side_sql(stmt: object) -> str:
    """Render ``stmt`` exactly as psycopg 3 sends it to Postgres ($n placeholders)."""
    compiled = stmt.compile(dialect=pg_psycopg.dialect())  # type: ignore[attr-defined]
    query = PostgresQuery(Transformer())
    query.convert(compiled.string, compiled.params)
    return query.query.decode()


@pytest.mark.parametrize(
    "stmt",
    [
        build_trend_query(1, RNG, "day"),
        build_trend_query(1, RNG, "week"),
        build_trend_query(1, RNG, "month"),
        build_signups_query(RNG),
    ],
)
def test_group_by_expression_is_textually_identical_to_select(stmt: object) -> None:
    """Postgres rejects ``SELECT f($1) ... GROUP BY f($5)``; the bucket must reuse one param."""
    sql = _server_side_sql(stmt)
    select_expr = re.search(r"SELECT (date_trunc\(.*?\)\)) AS bucket", sql)
    group_expr = re.search(r"GROUP BY (date_trunc\(.*?\)\))", sql)
    assert select_expr and group_expr
    assert select_expr.group(1) == group_expr.group(1)


def test_search_uses_single_char_escape_for_postgres() -> None:
    sql = _server_side_sql(build_feedback_query(1, FeedbackFilters(q="50%")))
    assert sql.count("ILIKE") == 2
    # With standard_conforming_strings=on (PG default) '\' is a one-character escape.
    assert sql.count("ESCAPE '\\'") == 2
