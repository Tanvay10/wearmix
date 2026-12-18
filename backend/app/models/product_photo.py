import uuid
from datetime import datetime

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ProductImageGeneration(Base):
    """One user-requested AI product-photography generation for a garment.

    The generated image is a presentation asset only: the transparent cutout
    stays the canonical wardrobe image and is never overwritten by a
    generation. Rows double as the cost/limit ledger (one row per real
    provider call) and as the cache index (source_hash + models).
    """

    __tablename__ = "product_image_generations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("clothing_items.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    photography_style: Mapped[str] = mapped_column(String(40), nullable=False, default="ghost_mannequin")
    source_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    bg_provider: Mapped[str | None] = mapped_column(String(40))
    bg_model: Mapped[str | None] = mapped_column(String(80))
    generation_provider: Mapped[str] = mapped_column(String(40), nullable=False, default="gemini")
    generation_model: Mapped[str] = mapped_column(String(80), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(20), nullable=False, default="ghost-v1")
    generated_image_path: Mapped[str | None] = mapped_column(String(500))
    input_width: Mapped[int | None] = mapped_column(Integer)
    input_height: Mapped[int | None] = mapped_column(Integer)
    output_width: Mapped[int | None] = mapped_column(Integer)
    output_height: Mapped[int | None] = mapped_column(Integer)
    estimated_cost_inr: Mapped[float | None] = mapped_column(Float)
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
        Index("ix_product_image_item_hash_style", "item_id", "source_hash", "photography_style"),
        Index("ix_product_image_user_created", "user_id", "created_at"),
        Index("ix_product_image_created", "created_at"),
    )
