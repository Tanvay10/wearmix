"""AI usage and monthly budget ledger."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "d98ef3a7c456"
down_revision = "f6a7b8c9d0e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "ai_analysis_cache",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("image_sha256", sa.String(64), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("locale", sa.String(10), nullable=False),
        sa.Column("prompt_version", sa.String(20), nullable=False, server_default="v1"),
        sa.Column("tags", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "image_sha256", "model", "locale", "prompt_version", name="uq_ai_analysis_cache_scope"),
    )
    op.create_index("ix_ai_analysis_cache_user_created", "ai_analysis_cache", ["user_id", "created_at"])
    op.create_table(
        "item_embeddings",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("clothing_items.id", ondelete="CASCADE"), nullable=False),
        sa.Column("image_sha256", sa.String(64), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("vector", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.UniqueConstraint("user_id", "item_id", "model", name="uq_item_embedding_scope"),
    )
    op.create_index("ix_item_embedding_user_model", "item_embeddings", ["user_id", "model"])
    op.create_table(
        "ai_budget_months",
        sa.Column("month", sa.String(length=7), primary_key=True),
        sa.Column("budget_inr", sa.Numeric(12, 4), nullable=False),
        sa.Column("reserved_inr", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("spent_inr", sa.Numeric(12, 4), nullable=False, server_default="0"),
        sa.Column("alerted_thresholds", postgresql.JSONB(), nullable=False, server_default="[]"),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "ai_usage_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("feature", sa.String(64), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("estimated_cost_inr", sa.Numeric(12, 6), nullable=False, server_default="0"),
        sa.Column("input_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("output_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Integer()),
        sa.Column("cache_hit", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("error_code", sa.String(80)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_ai_usage_created_provider", "ai_usage_events", ["created_at", "provider"])
    op.create_index("ix_ai_usage_created_feature", "ai_usage_events", ["created_at", "feature"])
    op.create_index("ix_ai_usage_user_created", "ai_usage_events", ["user_id", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_item_embedding_user_model", table_name="item_embeddings")
    op.drop_table("item_embeddings")
    op.drop_index("ix_ai_analysis_cache_user_created", table_name="ai_analysis_cache")
    op.drop_table("ai_analysis_cache")
    op.drop_index("ix_ai_usage_user_created", table_name="ai_usage_events")
    op.drop_index("ix_ai_usage_created_feature", table_name="ai_usage_events")
    op.drop_index("ix_ai_usage_created_provider", table_name="ai_usage_events")
    op.drop_table("ai_usage_events")
    op.drop_table("ai_budget_months")
