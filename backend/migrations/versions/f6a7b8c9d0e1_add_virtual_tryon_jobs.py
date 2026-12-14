"""Add private OpenAI virtual try-on jobs.

Revision ID: f6a7b8c9d0e1
Revises: c8d9e0f1a2b3
Create Date: 2026-12-12
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "f6a7b8c9d0e1"
down_revision: str | None = "c8d9e0f1a2b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "virtual_tryon_jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("person_image_path", sa.String(500), nullable=False),
        sa.Column("garment_image_paths", JSONB, nullable=False, server_default="[]"),
        sa.Column("garment_item_ids", JSONB, nullable=False, server_default="[]"),
        sa.Column("garment_descriptions", JSONB, nullable=False, server_default="[]"),
        sa.Column("request_key", sa.String(64), nullable=True),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("result_image_path", sa.String(500), nullable=True),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.Column("provider_usage", JSONB, nullable=True),
        sa.Column("consented_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index(
        "ix_virtual_tryon_user_created", "virtual_tryon_jobs", ["user_id", "created_at"]
    )
    op.create_index("ix_virtual_tryon_user_status", "virtual_tryon_jobs", ["user_id", "status"])
    op.create_index(
        "uq_virtual_tryon_user_request_key",
        "virtual_tryon_jobs",
        ["user_id", "request_key"],
        unique=True,
        postgresql_where=sa.text("request_key IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("uq_virtual_tryon_user_request_key", table_name="virtual_tryon_jobs")
    op.drop_index("ix_virtual_tryon_user_status", table_name="virtual_tryon_jobs")
    op.drop_index("ix_virtual_tryon_user_created", table_name="virtual_tryon_jobs")
    op.drop_table("virtual_tryon_jobs")
