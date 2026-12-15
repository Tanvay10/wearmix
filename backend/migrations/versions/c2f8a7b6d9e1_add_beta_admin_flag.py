"""Add a database-backed beta administrator flag."""

import sqlalchemy as sa
from alembic import op

revision: str = "c2f8a7b6d9e1"
down_revision: str | None = "c1d2e3f4a5b6"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("is_beta_admin", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("users", "is_beta_admin")
