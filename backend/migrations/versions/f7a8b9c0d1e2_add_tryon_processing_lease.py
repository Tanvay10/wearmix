"""Track virtual try-on processing leases for stale-job recovery."""

from alembic import op
import sqlalchemy as sa

revision = "f7a8b9c0d1e2"
down_revision = "e6f7a8b9c0d1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "virtual_tryon_jobs",
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_virtual_tryon_processing_started",
        "virtual_tryon_jobs",
        ["status", "processing_started_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_virtual_tryon_processing_started", table_name="virtual_tryon_jobs")
    op.drop_column("virtual_tryon_jobs", "processing_started_at")
