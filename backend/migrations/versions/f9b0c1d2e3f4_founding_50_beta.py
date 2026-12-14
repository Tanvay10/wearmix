"""Add invitation-only Founding 50 beta records."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "f9b0c1d2e3f4"
down_revision = "f8a9b0c1d2e3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "beta_capacity",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default="50"),
        sa.Column("registered_count", sa.Integer(), nullable=False, server_default="0"),
        sa.CheckConstraint("id = 1", name="ck_beta_capacity_singleton"),
        sa.CheckConstraint("capacity BETWEEN 1 AND 50", name="ck_beta_capacity_max_50"),
        sa.CheckConstraint("registered_count >= 0", name="ck_beta_registered_nonnegative"),
    )
    op.execute("INSERT INTO beta_capacity (id, capacity, registered_count) VALUES (1, 50, 0)")
    op.create_table(
        "beta_invitations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_by", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reserved_email", sa.String(255)),
        sa.Column("reserved_until", sa.DateTime(timezone=True)),
        sa.Column("redeemed_by", postgresql.UUID(as_uuid=True)),
        sa.Column("redeemed_at", sa.DateTime(timezone=True)),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_beta_invitations_code_hash", "beta_invitations", ["code_hash"], unique=True)
    op.create_table(
        "beta_feedback",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(20), nullable=False),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_beta_feedback_user_id", "beta_feedback", ["user_id"])
    op.create_table(
        "beta_usage_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("event_type", sa.String(32), nullable=False),
        sa.Column("page", sa.String(100)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_beta_usage_events_user_id", "beta_usage_events", ["user_id"])
    op.add_column("users", sa.Column("beta_invitation_id", postgresql.UUID(as_uuid=True), nullable=True))
    op.create_foreign_key(
        "fk_users_beta_invitation_id_beta_invitations", "users", "beta_invitations",
        ["beta_invitation_id"], ["id"], ondelete="SET NULL",
    )
    op.create_index("uq_users_beta_invitation_id", "users", ["beta_invitation_id"], unique=True)


def downgrade() -> None:
    op.drop_index("uq_users_beta_invitation_id", table_name="users")
    op.drop_constraint("fk_users_beta_invitation_id_beta_invitations", "users", type_="foreignkey")
    op.drop_column("users", "beta_invitation_id")
    op.drop_index("ix_beta_usage_events_user_id", table_name="beta_usage_events")
    op.drop_table("beta_usage_events")
    op.drop_index("ix_beta_feedback_user_id", table_name="beta_feedback")
    op.drop_table("beta_feedback")
    op.drop_index("ix_beta_invitations_code_hash", table_name="beta_invitations")
    op.drop_table("beta_invitations")
    op.drop_table("beta_capacity")
