"""add password sign-in: users.password_hash and the password identity provider

Revision ID: e7f8a9b0c1d2
Revises: d5a6b7c8d9e0
Create Date: 2026-12-14

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e7f8a9b0c1d2"
down_revision: str | None = "d5a6b7c8d9e0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))
    op.drop_constraint("ck_user_identities_provider", "user_identities", type_="check")
    op.create_check_constraint(
        "ck_user_identities_provider",
        "user_identities",
        "provider IN ('legacy', 'dev', 'oidc', 'forward_auth', 'password')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_user_identities_provider", "user_identities", type_="check")
    op.create_check_constraint(
        "ck_user_identities_provider",
        "user_identities",
        "provider IN ('legacy', 'dev', 'oidc', 'forward_auth')",
    )
    op.drop_column("users", "password_hash")
