import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, String, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class OutfitPreviewGeneration(Base):
    """One user-requested AI outfit-on-avatar preview generation.

    Generated previews are presentation assets only: wardrobe garment images
    are never overwritten. Rows double as the cost/limit ledger (one row per
    real provider call, including failures) and as the cache index
    (source_hash over avatar + garment references).
    """

    __tablename__ = "outfit_preview_generations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    outfit_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("outfits.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    avatar_gender: Mapped[str] = mapped_column(String(10), nullable=False, default="male")
    item_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    generation_provider: Mapped[str] = mapped_column(String(40), nullable=False, default="meta_image")
    generation_model: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(20), nullable=False, default="outfit-v1")
    generated_image_path: Mapped[str | None] = mapped_column(String(500))
    estimated_cost_inr: Mapped[float | None] = mapped_column(Float)
    actual_cost_inr: Mapped[float | None] = mapped_column(Float)
    error_code: Mapped[str | None] = mapped_column(String(60))
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        Index("ix_outfit_preview_user_created", "user_id", "created_at"),
        Index("ix_outfit_preview_created", "created_at"),
    )
