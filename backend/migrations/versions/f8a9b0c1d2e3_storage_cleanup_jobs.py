"""Add deferred storage cleanup queue."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "f8a9b0c1d2e3"
down_revision = "f7a8b9c0d1e2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "storage_cleanup_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("storage_reference", sa.String(500), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("last_error", sa.String(80), nullable=True),
    )
    op.create_index("ix_storage_cleanup_created_at", "storage_cleanup_jobs", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_storage_cleanup_created_at", table_name="storage_cleanup_jobs")
    op.drop_table("storage_cleanup_jobs")
