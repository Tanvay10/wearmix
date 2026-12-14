"""Track authenticated Cloudinary assets per user."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "e6f7a8b9c0d1"
down_revision = "d98ef3a7c456"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "cloudinary_assets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("public_id", sa.String(500), nullable=False, unique=True),
        sa.Column("secure_url", sa.String(2048), nullable=False),
        sa.Column("format", sa.String(16), nullable=False),
        sa.Column("resource_type", sa.String(32), nullable=False, server_default="image"),
        sa.Column("asset_type", sa.String(32), nullable=False),
        sa.Column("delivery_type", sa.String(32), nullable=False, server_default="authenticated"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("ix_cloudinary_assets_user_id", "cloudinary_assets", ["user_id"])


def downgrade() -> None:
    op.drop_index("ix_cloudinary_assets_user_id", table_name="cloudinary_assets")
    op.drop_table("cloudinary_assets")
