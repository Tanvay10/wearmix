"""Add outfit preview generations (AI outfit-on-avatar previews).

Revision ID: b7c8d9e0f1a2
Revises: a9b0c1d2e3f4
Create Date: 2026-12-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "b7c8d9e0f1a2"
down_revision = "a9b0c1d2e3f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "outfit_preview_generations",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("outfit_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("avatar_gender", sa.String(length=10), nullable=False, server_default="male"),
        sa.Column("item_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("source_hash", sa.String(length=64), nullable=False),
        sa.Column("generation_provider", sa.String(length=40), nullable=False, server_default="meta_image"),
        sa.Column("generation_model", sa.String(length=80), nullable=False),
        sa.Column("prompt_version", sa.String(length=20), nullable=False, server_default="outfit-v1"),
        sa.Column("generated_image_path", sa.String(length=500), nullable=True),
        sa.Column("estimated_cost_inr", sa.Float(), nullable=True),
        sa.Column("actual_cost_inr", sa.Float(), nullable=True),
        sa.Column("error_code", sa.String(length=60), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["outfit_id"], ["outfits.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_outfit_preview_generations_source_hash"),
        "outfit_preview_generations",
        ["source_hash"],
    )
    op.create_index(
        op.f("ix_outfit_preview_generations_user_id"),
        "outfit_preview_generations",
        ["user_id"],
    )
    op.create_index(
        op.f("ix_outfit_preview_generations_outfit_id"),
        "outfit_preview_generations",
        ["outfit_id"],
    )
    op.create_index(
        "ix_outfit_preview_user_created",
        "outfit_preview_generations",
        ["user_id", "created_at"],
    )
    op.create_index(
        "ix_outfit_preview_created",
        "outfit_preview_generations",
        ["created_at"],
    )


def downgrade() -> None:
    op.drop_table("outfit_preview_generations")
