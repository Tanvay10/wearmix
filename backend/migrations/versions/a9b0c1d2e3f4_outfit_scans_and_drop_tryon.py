"""Drop obsolete virtual try-on table; add outfit scans and item embeddings."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision = "a9b0c1d2e3f4"
down_revision = "e1f2a3b4c5d6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_table("virtual_tryon_jobs")
    op.add_column(
        "clothing_items",
        sa.Column("embedding", JSONB, nullable=True),
    )
    op.create_table(
        "outfit_scans",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "source_item_id",
            UUID(as_uuid=True),
            sa.ForeignKey("clothing_items.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_image_path", sa.String(500), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("garment_item_ids", JSONB, nullable=False, server_default="[]"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_outfit_scans_user_created", "outfit_scans", ["user_id", "created_at"])
    op.create_index("ix_outfit_scans_user_status", "outfit_scans", ["user_id", "status"])


def downgrade() -> None:
    op.drop_table("outfit_scans")
    op.drop_column("clothing_items", "embedding")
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
        sa.Column("processing_started_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_virtual_tryon_user_created", "virtual_tryon_jobs", ["user_id", "created_at"])
    op.create_index("ix_virtual_tryon_user_status", "virtual_tryon_jobs", ["user_id", "status"])
    op.create_index(
        "ix_virtual_tryon_processing_started", "virtual_tryon_jobs", ["status", "processing_started_at"]
    )
    op.create_index(
        "uq_virtual_tryon_user_request_key",
        "virtual_tryon_jobs",
        ["user_id", "request_key"],
        unique=True,
        postgresql_where=sa.text("request_key IS NOT NULL"),
    )
