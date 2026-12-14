"""add garment extraction asset paths and quality metadata to clothing items

Revision ID: c9d0e1f2a3b4
Revises: c3d5e7f901ab
Create Date: 2026-12-14

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "c9d0e1f2a3b4"
down_revision: str | None = "c3d5e7f901ab"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("clothing_items", sa.Column("source_image_path", sa.String(500), nullable=True))
    op.add_column("clothing_items", sa.Column("crop_image_path", sa.String(500), nullable=True))
    op.add_column("clothing_items", sa.Column("cutout_image_path", sa.String(500), nullable=True))
    op.add_column(
        "clothing_items", sa.Column("extraction", postgresql.JSONB(astext_type=sa.Text()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("clothing_items", "extraction")
    op.drop_column("clothing_items", "cutout_image_path")
    op.drop_column("clothing_items", "crop_image_path")
    op.drop_column("clothing_items", "source_image_path")
