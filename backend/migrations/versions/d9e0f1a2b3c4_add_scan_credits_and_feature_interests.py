"""Add scan credit ledger, feature interests, and referral scan-reward fields.

Revision ID: d9e0f1a2b3c4
Revises: b7c8d9e0f1a2
Create Date: 2026-12-26
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "d9e0f1a2b3c4"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scan_credit_ledger",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("source", sa.String(length=30), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("reference_type", sa.String(length=30), nullable=True),
        sa.Column("reference_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_scan_credit_ledger_user_id"), "scan_credit_ledger", ["user_id"]
    )
    op.create_index(
        "ix_scan_credit_user_created", "scan_credit_ledger", ["user_id", "created_at"]
    )
    op.create_index(
        "uq_scan_credit_referral_grant",
        "scan_credit_ledger",
        ["user_id", "reference_id"],
        unique=True,
        postgresql_where=sa.text(
            "source = 'referral_reward' AND kind = 'grant' AND reference_id IS NOT NULL"
        ),
    )
    op.create_index(
        "uq_scan_credit_recurring_consume_ref",
        "scan_credit_ledger",
        ["user_id", "reference_id"],
        unique=True,
        postgresql_where=sa.text(
            "source = 'recurring_free' AND kind = 'consume' AND reference_id IS NOT NULL"
        ),
    )

    op.create_table(
        "feature_interests",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("feature", sa.String(length=50), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_feature_interests_user_id"), "feature_interests", ["user_id"]
    )
    op.create_index(
        "uq_feature_interest_user_feature",
        "feature_interests",
        ["user_id", "feature"],
        unique=True,
    )

    op.add_column(
        "referrals",
        sa.Column("scan_reward_processed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "referrals",
        sa.Column("inviter_reward_granted", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("referrals", "inviter_reward_granted")
    op.drop_column("referrals", "scan_reward_processed_at")
    op.drop_table("feature_interests")
    op.drop_table("scan_credit_ledger")
