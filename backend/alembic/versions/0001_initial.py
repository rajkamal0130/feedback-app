"""initial schema: users, refresh_tokens, projects, feedback, tags, feedback_tags

Revision ID: 0001
Revises:
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Enum types are created explicitly once, then referenced with create_type=False.
feedback_category = postgresql.ENUM(
    "bug", "feature_request", "improvement", "praise", "other",
    name="feedback_category", create_type=False,
)
feedback_status = postgresql.ENUM(
    "new", "under_review", "planned", "in_progress", "done", "closed",
    name="feedback_status", create_type=False,
)
feedback_source = postgresql.ENUM(
    "form", "manual",
    name="feedback_source", create_type=False,
)


def _timestamps() -> list[sa.Column]:
    """id / created_at / updated_at columns shared by every entity table."""
    return [
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    feedback_category.create(bind, checkfirst=True)
    feedback_status.create(bind, checkfirst=True)
    feedback_source.create(bind, checkfirst=True)

    # users
    op.create_table(
        "users",
        *_timestamps(),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("hashed_password", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=100), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("is_verified", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("is_admin", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # refresh_tokens
    op.create_table(
        "refresh_tokens",
        *_timestamps(),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token", sa.String(length=512), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked", sa.Boolean(), server_default=sa.false(), nullable=False),
    )
    op.create_index("ix_refresh_tokens_user_id", "refresh_tokens", ["user_id"])
    op.create_index("ix_refresh_tokens_token", "refresh_tokens", ["token"], unique=True)

    # projects
    op.create_table(
        "projects",
        *_timestamps(),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.true(), nullable=False),
    )
    op.create_index("ix_projects_user_id", "projects", ["user_id"])
    op.create_index("ix_projects_slug", "projects", ["slug"], unique=True)

    # feedback
    op.create_table(
        "feedback",
        *_timestamps(),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("category", feedback_category, server_default="other", nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=True),
        sa.Column("status", feedback_status, server_default="new", nullable=False),
        sa.Column("submitter_name", sa.String(length=100), nullable=True),
        sa.Column("submitter_email", sa.String(length=255), nullable=True),
        sa.Column("source", feedback_source, server_default="form", nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_feedback_rating_range"),
    )
    op.create_index("ix_feedback_project_id_created_at", "feedback", ["project_id", "created_at"])
    op.create_index("ix_feedback_project_id_status", "feedback", ["project_id", "status"])
    op.create_index("ix_feedback_project_id_category", "feedback", ["project_id", "category"])

    # tags
    op.create_table(
        "tags",
        *_timestamps(),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("color", sa.String(length=7), server_default="#6366f1", nullable=False),
        sa.UniqueConstraint("project_id", "name", name="uq_tags_project_id_name"),
    )
    op.create_index("ix_tags_project_id", "tags", ["project_id"])

    # feedback_tags (association)
    op.create_table(
        "feedback_tags",
        sa.Column("feedback_id", sa.Integer(), sa.ForeignKey("feedback.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("tag_id", sa.Integer(), sa.ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("feedback_tags")

    op.drop_index("ix_tags_project_id", table_name="tags")
    op.drop_table("tags")

    op.drop_index("ix_feedback_project_id_category", table_name="feedback")
    op.drop_index("ix_feedback_project_id_status", table_name="feedback")
    op.drop_index("ix_feedback_project_id_created_at", table_name="feedback")
    op.drop_table("feedback")

    op.drop_index("ix_projects_slug", table_name="projects")
    op.drop_index("ix_projects_user_id", table_name="projects")
    op.drop_table("projects")

    op.drop_index("ix_refresh_tokens_token", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_user_id", table_name="refresh_tokens")
    op.drop_table("refresh_tokens")

    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")

    bind = op.get_bind()
    feedback_source.drop(bind, checkfirst=True)
    feedback_status.drop(bind, checkfirst=True)
    feedback_category.drop(bind, checkfirst=True)
