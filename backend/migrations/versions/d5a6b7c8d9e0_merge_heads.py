"""merge garment extraction assets head with outfits favorite head

Revision ID: d5a6b7c8d9e0
Revises: c9d0e1f2a3b4, f1a2b3c4d5e6
Create Date: 2026-12-14

"""

from collections.abc import Sequence

revision: str = "d5a6b7c8d9e0"
down_revision: str | Sequence[str] | None = ("c9d0e1f2a3b4", "f1a2b3c4d5e6")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
