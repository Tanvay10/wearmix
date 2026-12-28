import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ScanCreditLedger(Base):
    """Append-only scan credit ledger.

    Sources: ``recurring_free`` (the 48-hour allowance, amount -1 on consume),
    ``referral_reward`` (+1 grants, -1 spends; the spendable balance),
    ``purchased`` (future). The recurring allowance derives from the latest
    recurring consume timestamp, so unused allowance never accumulates.
    """

    __tablename__ = "scan_credit_ledger"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    source: Mapped[str] = mapped_column(String(30), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)
    reference_type: Mapped[str | None] = mapped_column(String(30))
    reference_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("ix_scan_credit_user_created", "user_id", "created_at"),
        Index(
            "uq_scan_credit_referral_grant",
            "user_id",
            "reference_id",
            unique=True,
            postgresql_where=text(
                "source = 'referral_reward' AND kind = 'grant' AND reference_id IS NOT NULL"
            ),
        ),
        Index(
            "uq_scan_credit_recurring_consume_ref",
            "user_id",
            "reference_id",
            unique=True,
            postgresql_where=text(
                "source = 'recurring_free' AND kind = 'consume' AND reference_id IS NOT NULL"
            ),
        ),
    )


class FeatureInterest(Base):
    """One user's interest registration for a future feature (e.g. Before You Buy)."""

    __tablename__ = "feature_interests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    feature: Mapped[str] = mapped_column(String(50), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    __table_args__ = (
        Index("uq_feature_interest_user_feature", "user_id", "feature", unique=True),
    )
