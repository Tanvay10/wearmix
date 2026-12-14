import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.user import User


class VirtualTryOnJob(Base):
    """Private, user-owned OpenAI image-edit job and its retained result."""

    __tablename__ = "virtual_tryon_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    person_image_path: Mapped[str] = mapped_column(String(500), nullable=False)
    garment_image_paths: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    garment_item_ids: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    garment_descriptions: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    request_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending")
    processing_started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    result_image_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    provider_usage: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    consented_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )

    user: Mapped["User"] = relationship("User")

    __table_args__ = (
        Index("ix_virtual_tryon_user_created", "user_id", "created_at"),
        Index("ix_virtual_tryon_user_status", "user_id", "status"),
        Index("ix_virtual_tryon_processing_started", "status", "processing_started_at"),
        Index(
            "uq_virtual_tryon_user_request_key",
            "user_id",
            "request_key",
            unique=True,
            postgresql_where=text("request_key IS NOT NULL"),
        ),
    )
