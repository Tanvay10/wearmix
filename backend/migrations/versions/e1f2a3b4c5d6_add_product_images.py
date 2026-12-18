"""Add AI product image generations and the active display photo pointer."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "e1f2a3b4c5d6"
down_revision = "d2e3f4a5b6c7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "clothing_items",
        sa.Column("product_photo_path", sa.String(500), nullable=True),
    )
    op.create_table(
        "product_image_generations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "item_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("clothing_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("photography_style", sa.String(40), nullable=False, server_default="ghost_mannequin"),
        sa.Column("source_hash", sa.String(64), nullable=False),
        sa.Column("bg_provider", sa.String(40), nullable=True),
        sa.Column("bg_model", sa.String(80), nullable=True),
        sa.Column("generation_provider", sa.String(40), nullable=False, server_default="gemini"),
        sa.Column("generation_model", sa.String(80), nullable=False),
        sa.Column("prompt_version", sa.String(20), nullable=False, server_default="ghost-v1"),
        sa.Column("generated_image_path", sa.String(500), nullable=True),
        sa.Column("input_width", sa.Integer(), nullable=True),
        sa.Column("input_height", sa.Integer(), nullable=True),
        sa.Column("output_width", sa.Integer(), nullable=True),
        sa.Column("output_height", sa.Integer(), nullable=True),
        sa.Column("estimated_cost_inr", sa.Float(), nullable=True),
        sa.Column("error_code", sa.String(60), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_product_image_generations_item_id", "product_image_generations", ["item_id"]
    )
    op.create_index(
        "ix_product_image_generations_user_id", "product_image_generations", ["user_id"]
    )
    op.create_index(
        "ix_product_image_generations_source_hash", "product_image_generations", ["source_hash"]
    )
    op.create_index(
        "ix_product_image_item_hash_style",
        "product_image_generations",
        ["item_id", "source_hash", "photography_style"],
    )
    op.create_index(
        "ix_product_image_user_created", "product_image_generations", ["user_id", "created_at"]
    )
    op.create_index("ix_product_image_created", "product_image_generations", ["created_at"])


def downgrade() -> None:
    op.drop_table("product_image_generations")
    op.drop_column("clothing_items", "product_photo_path")
