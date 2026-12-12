"""refresh tokens: store sha256 hash + family id; index feedback_tags.tag_id

Existing refresh tokens are deleted instead of back-filled (simpler and safer: the old
plaintext column is dropped), so every user must log in again after this migration.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-12 00:00:00.000000

"""
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Invalidate all sessions: plaintext tokens are not migrated.
    op.execute("DELETE FROM refresh_tokens")
    op.drop_index("ix_refresh_tokens_token", table_name="refresh_tokens")
    op.drop_column("refresh_tokens", "token")
    op.add_column("refresh_tokens", sa.Column("token_hash", sa.String(length=64), nullable=False))
    op.add_column("refresh_tokens", sa.Column("family_id", sa.String(length=36), nullable=False))
    op.create_index(
        "ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"], unique=True
    )
    op.create_index("ix_refresh_tokens_family_id", "refresh_tokens", ["family_id"])

    op.create_index("ix_feedback_tags_tag_id", "feedback_tags", ["tag_id"])


def downgrade() -> None:
    op.drop_index("ix_feedback_tags_tag_id", table_name="feedback_tags")

    # Hashed tokens cannot be turned back into raw values: invalidate all sessions.
    op.execute("DELETE FROM refresh_tokens")
    op.drop_index("ix_refresh_tokens_family_id", table_name="refresh_tokens")
    op.drop_index("ix_refresh_tokens_token_hash", table_name="refresh_tokens")
    op.drop_column("refresh_tokens", "family_id")
    op.drop_column("refresh_tokens", "token_hash")
    op.add_column("refresh_tokens", sa.Column("token", sa.String(length=512), nullable=False))
    op.create_index("ix_refresh_tokens_token", "refresh_tokens", ["token"], unique=True)
