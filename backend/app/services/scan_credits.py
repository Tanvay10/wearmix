"""Outfit-scan credits: weekly free allowance + referral-earned scans.

Separate from the per-user AI-use allowance in ``ai_quota`` (which meters
provider calls): a *scan* is one successful outfit scan (split completion).
Rules:
- 4 free scans per 7-day cycle anchored at the user's signup timestamp;
  unused scans expire at cycle end (counted from ledger entries inside the
  current cycle window, so they never accumulate).
- Referral credits (+1 to inviter and +1 to the referred friend, issued only
  after the friend verifies email *and* completes their first successful
  scan) never expire and are spent only when no weekly scan remains.
- Consumption is atomic under a user-row lock inside the split transaction,
  so concurrent scans cannot double-spend; failed scans consume nothing
  because the ledger row only commits with the split itself.
"""

import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.item import ClothingItem, ItemStatus
from app.models.referral import Referral
from app.models.scan_credit import FeatureInterest, ScanCreditLedger
from app.models.user import User
from app.services.ai_quota import get_or_create_referral_code
from app.utils.errors import Coded

logger = logging.getLogger(__name__)

WEEKLY_FREE_SCANS = 4
WEEKLY_CYCLE = timedelta(days=7)
FREE_SCAN_INTERVAL = WEEKLY_CYCLE  # legacy alias
WARDROBE_MIN_ITEMS = 12
REFERRAL_MONTHLY_LIMIT = 7
IST = ZoneInfo("Asia/Kolkata")

SOURCE_RECURRING = "recurring_free"
SOURCE_REFERRAL = "referral_reward"
SOURCE_PURCHASED = "purchased"


class ScanAllowanceExhausted(Coded, RuntimeError):
    code = "SCAN_ALLOWANCE_EXHAUSTED"

    def __init__(self, next_free_at: datetime | None):
        super().__init__(
            "No outfit scans available right now. Your next free scan arrives soon — "
            "invite a friend to earn an extra scan.",
            code="SCAN_ALLOWANCE_EXHAUSTED",
            next_free_at=next_free_at.isoformat() if next_free_at else None,
        )
        self.next_free_at = next_free_at


@dataclass(frozen=True)
class ScanAllowance:
    free_available: bool
    next_free_at: datetime | None
    last_free_scan_at: datetime | None
    referral_balance: int
    total_available: int
    weekly_remaining: int = WEEKLY_FREE_SCANS
    weekly_total: int = WEEKLY_FREE_SCANS
    cycle_start: datetime | None = None
    next_reset_at: datetime | None = None


def ist_month_bounds(now: datetime) -> tuple[datetime, datetime]:
    """[start, end) of now's calendar month in Asia/Kolkata, as aware UTC."""
    local = (now.astimezone(IST) if now.tzinfo else now.replace(tzinfo=UTC).astimezone(IST))
    start_local = local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if start_local.month == 12:
        end_local = start_local.replace(year=start_local.year + 1, month=1)
    else:
        end_local = start_local.replace(month=start_local.month + 1)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)


async def _last_free_scan_at(db: AsyncSession, user_id: UUID) -> datetime | None:
    return await db.scalar(
        select(func.max(ScanCreditLedger.created_at)).where(
            ScanCreditLedger.user_id == user_id,
            ScanCreditLedger.source == SOURCE_RECURRING,
            ScanCreditLedger.kind == "consume",
        )
    )


async def _referral_balance(db: AsyncSession, user_id: UUID) -> int:
    total = await db.scalar(
        select(func.coalesce(func.sum(ScanCreditLedger.amount), 0)).where(
            ScanCreditLedger.user_id == user_id,
            ScanCreditLedger.source == SOURCE_REFERRAL,
        )
    )
    return int(total or 0)


def weekly_cycle_bounds(anchor: datetime, now: datetime) -> tuple[datetime, datetime]:
    """[start, end) of the 7-day cycle containing ``now``, anchored at signup."""
    if now < anchor:
        return anchor, anchor + WEEKLY_CYCLE
    cycles = int((now - anchor).total_seconds() // WEEKLY_CYCLE.total_seconds())
    start = anchor + cycles * WEEKLY_CYCLE
    return start, start + WEEKLY_CYCLE


async def _weekly_consumed_count(
    db: AsyncSession, user_id: UUID, start: datetime, end: datetime
) -> int:
    return int(
        await db.scalar(
            select(func.count(ScanCreditLedger.id)).where(
                ScanCreditLedger.user_id == user_id,
                ScanCreditLedger.source == SOURCE_RECURRING,
                ScanCreditLedger.kind == "consume",
                ScanCreditLedger.created_at >= start,
                ScanCreditLedger.created_at < end,
            )
        )
        or 0
    )


async def get_allowance(
    db: AsyncSession, user_id: UUID, now: datetime | None = None
) -> ScanAllowance:
    now = now or datetime.now(UTC)
    anchor = await db.scalar(select(User.created_at).where(User.id == user_id))
    if anchor is None:
        raise LookupError("User not found")
    if anchor.tzinfo is None:
        anchor = anchor.replace(tzinfo=UTC)
    cycle_start, cycle_end = weekly_cycle_bounds(anchor, now)
    consumed = await _weekly_consumed_count(db, user_id, cycle_start, cycle_end)
    weekly_remaining = max(0, WEEKLY_FREE_SCANS - consumed)
    free_available = weekly_remaining > 0
    balance = await _referral_balance(db, user_id)
    return ScanAllowance(
        free_available=free_available,
        next_free_at=None if free_available else cycle_end,
        last_free_scan_at=await _last_free_scan_at(db, user_id),
        referral_balance=balance,
        total_available=weekly_remaining + balance,
        weekly_remaining=weekly_remaining,
        weekly_total=WEEKLY_FREE_SCANS,
        cycle_start=cycle_start,
        next_reset_at=cycle_end,
    )


async def ensure_scan_available(
    db: AsyncSession, user: User, now: datetime | None = None
) -> ScanAllowance:
    """Read-only gate used before detection work starts."""
    allowance = await get_allowance(db, user.id, now=now)
    if allowance.total_available < 1:
        raise ScanAllowanceExhausted(allowance.next_free_at)
    return allowance


async def consume_scan_credit(
    db: AsyncSession, user_id: UUID, reference_id: UUID, now: datetime | None = None
) -> ScanCreditLedger:
    """Atomically spend one scan credit inside the caller's transaction.

    Locks the user row first so concurrent scans serialize: the second one
    re-reads the allowance after the first commits and cannot double-spend
    the same free slot. Raises ScanAllowanceExhausted when nothing is left.
    """
    locked = await db.execute(
        select(User.id).where(User.id == user_id).with_for_update()
    )
    if locked.first() is None:
        raise LookupError("User not found")

    allowance = await get_allowance(db, user_id, now=now)
    created_at = now or datetime.now(UTC)
    if allowance.free_available:
        entry = ScanCreditLedger(
            user_id=user_id,
            source=SOURCE_RECURRING,
            kind="consume",
            amount=-1,
            reference_type="scan_split",
            reference_id=reference_id,
            description="Outfit scan (free allowance)",
            created_at=created_at,
        )
    elif allowance.referral_balance >= 1:
        entry = ScanCreditLedger(
            user_id=user_id,
            source=SOURCE_REFERRAL,
            kind="consume",
            amount=-1,
            reference_type="scan_split",
            reference_id=reference_id,
            description="Outfit scan (referral credit)",
            created_at=created_at,
        )
    else:
        raise ScanAllowanceExhausted(allowance.next_free_at)

    try:
        async with db.begin_nested():
            db.add(entry)
            await db.flush()
    except IntegrityError:
        # Same scan reference consumed twice (unique index backstop).
        raise ScanAllowanceExhausted(allowance.next_free_at) from None
    return entry


async def _grant_referral_credit(
    db: AsyncSession, user_id: UUID, referral_id: UUID, description: str, now: datetime | None = None
) -> ScanCreditLedger:
    existing = await db.scalar(
        select(ScanCreditLedger).where(
            ScanCreditLedger.user_id == user_id,
            ScanCreditLedger.source == SOURCE_REFERRAL,
            ScanCreditLedger.kind == "grant",
            ScanCreditLedger.reference_id == referral_id,
        )
    )
    if existing is not None:
        return existing
    entry = ScanCreditLedger(
        user_id=user_id,
        source=SOURCE_REFERRAL,
        kind="grant",
        amount=1,
        reference_type="referral",
        reference_id=referral_id,
        description=description,
        created_at=now or datetime.now(UTC),
    )
    try:
        async with db.begin_nested():
            db.add(entry)
            await db.flush()
    except IntegrityError:
        existing = await db.scalar(
            select(ScanCreditLedger).where(
                ScanCreditLedger.user_id == user_id,
                ScanCreditLedger.source == SOURCE_REFERRAL,
                ScanCreditLedger.kind == "grant",
                ScanCreditLedger.reference_id == referral_id,
            )
        )
        if existing is None:
            raise
        return existing
    return entry


async def _referral_grants_in_month(
    db: AsyncSession, user_id: UUID, now: datetime
) -> int:
    start, end = ist_month_bounds(now)
    return int(
        await db.scalar(
            select(func.count(ScanCreditLedger.id)).where(
                ScanCreditLedger.user_id == user_id,
                ScanCreditLedger.source == SOURCE_REFERRAL,
                ScanCreditLedger.kind == "grant",
                ScanCreditLedger.created_at >= start,
                ScanCreditLedger.created_at < end,
            )
        )
        or 0
    )


async def process_referral_scan_reward(
    db: AsyncSession, referred_user: User, now: datetime | None = None
) -> Referral | None:
    """Issue scan referral rewards after the referred user's first successful scan.

    Idempotent: the referral row is locked and stamped, and grants are
    unique per (user, referral). The inviter is capped at
    REFERRAL_MONTHLY_LIMIT granted rewards per IST calendar month; the
    referred friend always receives their joining credit.
    """
    now = now or datetime.now(UTC)
    referrer_id = referred_user.referred_by_id
    if not referrer_id or referrer_id == referred_user.id or not referred_user.email_verified:
        return None
    referral = await db.scalar(
        select(Referral)
        .where(Referral.referred_user_id == referred_user.id)
        .with_for_update()
    )
    if referral is None or referral.scan_reward_processed_at is not None:
        return referral

    await _grant_referral_credit(
        db, referred_user.id, referral.id, "Referral joining reward: first outfit scan", now=now
    )
    granted = False
    if await _referral_grants_in_month(db, referral.referrer_id, now) < REFERRAL_MONTHLY_LIMIT:
        await _grant_referral_credit(
            db,
            referral.referrer_id,
            referral.id,
            "Referral reward: friend completed first scan",
            now=now,
        )
        granted = True
    referral.scan_reward_processed_at = now
    referral.inviter_reward_granted = granted
    await db.flush()
    logger.info(
        "Scan referral reward processed referral_id=%s inviter_granted=%s",
        referral.id,
        granted,
    )
    return referral


async def referral_stats(db: AsyncSession, user: User, now: datetime | None = None) -> dict:
    now = now or datetime.now(UTC)
    code = await get_or_create_referral_code(db, user)
    monthly = await _referral_grants_in_month(db, user.id, now)
    total_earned = int(
        await db.scalar(
            select(func.count(ScanCreditLedger.id)).where(
                ScanCreditLedger.user_id == user.id,
                ScanCreditLedger.source == SOURCE_REFERRAL,
                ScanCreditLedger.kind == "grant",
            )
        )
        or 0
    )
    allowance = await get_allowance(db, user.id, now=now)
    attributed = (
        await db.execute(
            select(User)
            .where(User.referred_by_id == user.id)
            .order_by(User.created_at.desc())
        )
    ).scalars().all()
    referral_rows = (
        await db.execute(select(Referral).where(Referral.referrer_id == user.id))
    ).scalars().all()
    by_referred = {row.referred_user_id: row for row in referral_rows}

    history = []
    for referred in attributed:
        row = by_referred.get(referred.id)
        if row is not None and row.scan_reward_processed_at is not None:
            status = "rewarded"
        elif referred.email_verified:
            status = "joined"
        else:
            status = "invited"
        history.append(
            {
                "id": str(referred.id),
                "name": referred.display_name,
                "status": status,
                "created_at": referred.created_at.isoformat() if referred.created_at else None,
                "reward_at": row.scan_reward_processed_at.isoformat()
                if row is not None and row.scan_reward_processed_at
                else None,
            }
        )
    return {
        "code": code,
        "link": get_settings().app_link(f"/signup?ref={code}"),
        "successful_this_month": monthly,
        "monthly_limit": REFERRAL_MONTHLY_LIMIT,
        "total_scans_earned": total_earned,
        "referral_balance": allowance.referral_balance,
        "history": history,
    }


async def count_valid_wardrobe_items(db: AsyncSession, user_id: UUID) -> int:
    """Saved, ready items only: no archived/deleted, no pending extraction
    or review-flagged items, and no duplicates (same image hash counts once).
    Items without a hash each count individually."""
    rows = (
        await db.execute(
            select(ClothingItem.image_hash).where(
                ClothingItem.user_id == user_id,
                ClothingItem.status == ItemStatus.ready,
                ClothingItem.is_archived.is_(False),
                ClothingItem.processing_kind.is_(None),
                ClothingItem.image_review_required.is_(False),
            )
        )
    ).all()
    seen: set[str] = set()
    count = 0
    for (image_hash,) in rows:
        if image_hash:
            if image_hash in seen:
                continue
            seen.add(image_hash)
        count += 1
    return count


async def get_wardrobe_progress(db: AsyncSession, user: User) -> dict:
    count = await count_valid_wardrobe_items(db, user.id)
    return {
        "valid_count": count,
        "required": WARDROBE_MIN_ITEMS,
        "unlocked": count >= WARDROBE_MIN_ITEMS,
        "remaining": max(0, WARDROBE_MIN_ITEMS - count),
    }


async def register_feature_interest(
    db: AsyncSession, user_id: UUID, feature: str
) -> tuple[FeatureInterest, bool]:
    """Returns (row, already_registered). Duplicate protection via unique index."""
    existing = await db.scalar(
        select(FeatureInterest).where(
            FeatureInterest.user_id == user_id, FeatureInterest.feature == feature
        )
    )
    if existing is not None:
        return existing, True
    row = FeatureInterest(user_id=user_id, feature=feature)
    try:
        async with db.begin_nested():
            db.add(row)
            await db.flush()
    except IntegrityError:
        existing = await db.scalar(
            select(FeatureInterest).where(
                FeatureInterest.user_id == user_id, FeatureInterest.feature == feature
            )
        )
        if existing is None:
            raise
        return existing, True
    return row, False


async def feature_interest_registered(
    db: AsyncSession, user_id: UUID, feature: str
) -> bool:
    found = await db.scalar(
        select(FeatureInterest.id).where(
            FeatureInterest.user_id == user_id, FeatureInterest.feature == feature
        )
    )
    return found is not None
