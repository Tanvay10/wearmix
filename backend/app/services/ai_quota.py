"""Per-user AI allowance: 1 free use, more granted by verified friend signups.

A "use" is one logical AI operation (one provider call via
``AIService._call_with_fallback``, or one virtual try-on job). Consumption is
an atomic conditional increment so concurrent jobs cannot overspend the
allowance. Cached AI responses are free and never consume a use.
"""

import secrets
import string
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.referral import Referral
from app.models.user import User
from app.utils.errors import Coded

_CODE_ALPHABET = "".join(c for c in string.ascii_uppercase + string.digits if c not in "01IO")


class AIUsageLimitReached(Coded, RuntimeError):
    code = "AI_USAGE_LIMIT_REACHED"

    def __init__(self, used: int, allowance: int):
        super().__init__(
            "You have used your free AI analyses. Invite a friend to Wearmix to get more.",
            code="AI_USAGE_LIMIT_REACHED",
            used=used,
            allowance=allowance,
        )
        self.used = used
        self.allowance = allowance


@dataclass(frozen=True)
class AIQuotaStatus:
    used: int
    allowance: int | None  # None means unlimited (unlocked by a verified referral)
    friends_invited: int
    referral_code: str | None

    @property
    def unlimited(self) -> bool:
        return self.allowance is None

    @property
    def remaining(self) -> int | None:
        if self.allowance is None:
            return None
        return max(0, self.allowance - self.used)


def _allowance_expr():
    settings = get_settings()
    referrals = (
        select(func.count(Referral.id))
        .where(Referral.referrer_id == User.id)
        .correlate(User)
        .scalar_subquery()
    )
    return settings.ai_free_uses + referrals * settings.ai_uses_per_referral


async def quota_status(db: AsyncSession, user: User) -> AIQuotaStatus:
    settings = get_settings()
    friends = await db.scalar(
        select(func.count(Referral.id)).where(Referral.referrer_id == user.id)
    )
    friends = int(friends or 0)
    # AI_USES_PER_REFERRAL=0 means one verified friend unlocks unlimited use;
    # beta admins also bypass the per-user allowance. The shared monthly budget
    # is enforced separately by the AI usage ledger.
    if user.is_beta_admin or (settings.ai_uses_per_referral == 0 and friends >= 1):
        allowance = None
    else:
        allowance = settings.ai_free_uses + friends * settings.ai_uses_per_referral
    return AIQuotaStatus(
        used=user.ai_uses_used,
        allowance=allowance,
        friends_invited=friends,
        referral_code=user.referral_code,
    )


async def try_consume_ai_use(db: AsyncSession, user_id: UUID) -> None:
    """Atomically consume one use; raises AIUsageLimitReached when exhausted.

    Beta admins and users with an unlimited referral allowance are still counted
    for stats but are never refused by the per-user limit.
    """
    settings = get_settings()
    if settings.ai_uses_per_referral == 0:
        friends = await db.scalar(
            select(func.count(Referral.id)).where(Referral.referrer_id == user_id)
        )
        if int(friends or 0) >= 1:
            await db.execute(
                update(User)
                .where(User.id == user_id)
                .values(ai_uses_used=User.ai_uses_used + 1)
                .execution_options(synchronize_session=False)
            )
            return
    result = await db.execute(
        update(User)
        .where(
            User.id == user_id,
            (User.is_beta_admin.is_(True)) | (User.ai_uses_used < _allowance_expr()),
        )
        .values(ai_uses_used=User.ai_uses_used + 1)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        user = await db.get(User, user_id)
        status = await quota_status(db, user) if user else AIQuotaStatus(0, 0, 0, None)
        raise AIUsageLimitReached(status.used, status.allowance or 0)


async def get_or_create_referral_code(db: AsyncSession, user: User) -> str:
    if user.referral_code:
        return user.referral_code
    for _ in range(5):
        code = "".join(secrets.choice(_CODE_ALPHABET) for _ in range(8))
        clash = await db.scalar(select(User.id).where(User.referral_code == code))
        if clash is None:
            user.referral_code = code
            await db.flush()
            return code
    raise RuntimeError("Could not allocate a referral code")


async def attribute_referral(
    db: AsyncSession, new_user: User, referral_code: str | None
) -> None:
    """Link a fresh signup to its referrer (no credit until email-verified)."""
    code = (referral_code or "").strip().upper()
    if not code:
        return
    referrer = await db.scalar(select(User).where(User.referral_code == code))
    if referrer is None or referrer.id == new_user.id:
        return
    new_user.referred_by_id = referrer.id
    await db.flush()


async def credit_referral_on_verification(db: AsyncSession, user: User) -> None:
    """Credit the referrer exactly once, when the referred signup verifies."""
    if not user.referred_by_id or user.referred_by_id == user.id:
        return
    existing = await db.scalar(
        select(Referral.id).where(Referral.referred_user_id == user.id)
    )
    if existing is not None:
        return
    db.add(Referral(referrer_id=user.referred_by_id, referred_user_id=user.id))
    await db.flush()
