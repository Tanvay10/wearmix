import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class AIBudgetMonth(Base):
    __tablename__ = "ai_budget_months"

    month: Mapped[str] = mapped_column(String(7), primary_key=True)
    budget_inr: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False)
    reserved_inr: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False, default=0)
    spent_inr: Mapped[Decimal] = mapped_column(Numeric(12, 4), nullable=False, default=0)
    alerted_thresholds: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AIUsageEvent(Base):
    __tablename__ = "ai_usage_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    provider: Mapped[str] = mapped_column(String(32), nullable=False)
    feature: Mapped[str] = mapped_column(String(64), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    estimated_cost_inr: Mapped[Decimal] = mapped_column(Numeric(12, 6), nullable=False, default=0)
    input_tokens: Mapped[int] = mapped_column(default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(default=0, nullable=False)
    latency_ms: Mapped[int | None] = mapped_column(nullable=True)
    cache_hit: Mapped[bool] = mapped_column(default=False, nullable=False)
    error_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    __table_args__ = (
        Index("ix_ai_usage_created_provider", "created_at", "provider"),
        Index("ix_ai_usage_created_feature", "created_at", "feature"),
        Index("ix_ai_usage_user_created", "user_id", "created_at"),
    )
