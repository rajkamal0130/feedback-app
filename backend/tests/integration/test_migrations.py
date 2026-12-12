"""The hand-written Alembic migration must produce exactly the schema the models declare."""

from typing import Any

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import inspect

from alembic import command
from app.models import Base
from tests.helpers import alembic_config


def _diffs(engine: Any) -> list[Any]:
    with engine.connect() as conn:
        ctx = MigrationContext.configure(conn, opts={"compare_type": True})
        return list(compare_metadata(ctx, Base.metadata))


def test_database_is_at_head(engine: Any) -> None:
    head = ScriptDirectory.from_config(alembic_config()).get_current_head()
    with engine.connect() as conn:
        assert MigrationContext.configure(conn).get_current_revision() == head


def test_migrated_schema_matches_models(engine: Any) -> None:
    assert _diffs(engine) == []


def test_expected_indexes_and_constraints_exist(engine: Any) -> None:
    insp = inspect(engine)
    feedback_indexes = {ix["name"]: ix["column_names"] for ix in insp.get_indexes("feedback")}
    assert feedback_indexes["ix_feedback_project_id_created_at"] == ["project_id", "created_at"]
    assert feedback_indexes["ix_feedback_project_id_status"] == ["project_id", "status"]
    assert feedback_indexes["ix_feedback_project_id_category"] == ["project_id", "category"]
    checks = {c["name"] for c in insp.get_check_constraints("feedback")}
    assert "ck_feedback_rating_range" in checks
    uniques = {c["name"]: c["column_names"] for c in insp.get_unique_constraints("tags")}
    assert uniques["uq_tags_project_id_name"] == ["project_id", "name"]
    tag_link_indexes = {ix["name"]: ix["column_names"] for ix in insp.get_indexes("feedback_tags")}
    assert tag_link_indexes["ix_feedback_tags_tag_id"] == ["tag_id"]
    token_indexes = {ix["name"]: ix for ix in insp.get_indexes("refresh_tokens")}
    assert token_indexes["ix_refresh_tokens_token_hash"]["unique"]
    assert token_indexes["ix_refresh_tokens_token_hash"]["column_names"] == ["token_hash"]
    assert token_indexes["ix_refresh_tokens_family_id"]["column_names"] == ["family_id"]
    assert "ix_refresh_tokens_token" not in token_indexes
    token_columns = {c["name"]: c for c in insp.get_columns("refresh_tokens")}
    assert "token" not in token_columns
    assert not token_columns["token_hash"]["nullable"]
    assert not token_columns["family_id"]["nullable"]
    enum_names = {e["name"] for e in insp.get_enums()}
    assert {"feedback_category", "feedback_status", "feedback_source"} <= enum_names


def test_downgrade_to_base_and_upgrade_again(engine: Any) -> None:
    """Round-trip: the downgrade path must cleanly remove everything (incl. enum types)."""
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    try:
        insp = inspect(engine)
        assert set(insp.get_table_names()) <= {"alembic_version"}
        assert insp.get_enums() == []
    finally:
        command.upgrade(cfg, "head")
    assert _diffs(engine) == []


def test_0002_downgrade_restores_plain_token_column(engine: Any) -> None:
    """0002 -> 0001 -> head round-trip (existing refresh tokens are dropped both ways)."""
    from sqlalchemy import text

    cfg = alembic_config()
    with engine.begin() as conn:
        user_id = conn.execute(
            text(
                "INSERT INTO users (email, hashed_password, full_name) "
                "VALUES ('mig@example.com', 'x', 'Mig') RETURNING id"
            )
        ).scalar_one()
        conn.execute(
            text(
                "INSERT INTO refresh_tokens (user_id, token_hash, family_id, expires_at) "
                "VALUES (:uid, :h, :f, now() + interval '1 day')"
            ),
            {"uid": user_id, "h": "a" * 64, "f": "f" * 36},
        )
    try:
        command.downgrade(cfg, "0001")
        insp = inspect(engine)
        columns = {c["name"] for c in insp.get_columns("refresh_tokens")}
        assert "token" in columns and not {"token_hash", "family_id"} & columns
        indexes = {ix["name"]: ix for ix in insp.get_indexes("refresh_tokens")}
        assert indexes["ix_refresh_tokens_token"]["unique"]
        assert "ix_feedback_tags_tag_id" not in {
            ix["name"] for ix in insp.get_indexes("feedback_tags")
        }
        with engine.connect() as conn:
            assert conn.execute(text("SELECT count(*) FROM refresh_tokens")).scalar_one() == 0
    finally:
        command.upgrade(cfg, "head")
        with engine.begin() as conn:
            conn.execute(text("DELETE FROM users WHERE email = 'mig@example.com'"))
    assert _diffs(engine) == []
