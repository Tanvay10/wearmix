"""Allow beta capacity above the original 50 person launch limit."""

from alembic import op
import sqlalchemy as sa

revision = "c3d5e7f901ab"
down_revision = "f9b0c1d2e3f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_beta_capacity_max_50", "beta_capacity", type_="check")
    op.create_check_constraint(
        "ck_beta_capacity_max_10000",
        "beta_capacity",
        "capacity BETWEEN 1 AND 10000",
    )
    # Keep all invitation/account records; only raise the old capacity setting so
    # deployments can accept more than 50 participants after upgrading.
    op.execute("UPDATE beta_capacity SET capacity = 500 WHERE id = 1 AND capacity < 500")


def downgrade() -> None:
    op.execute("UPDATE beta_capacity SET capacity = 50 WHERE id = 1 AND capacity > 50")
    op.drop_constraint("ck_beta_capacity_max_10000", "beta_capacity", type_="check")
    op.create_check_constraint(
        "ck_beta_capacity_max_50",
        "beta_capacity",
        "capacity BETWEEN 1 AND 50",
    )
