import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.beta import BetaCapacity, BetaInvitation
from app.models.user import User
from app.schemas.email import normalise_email
from app.utils.errors import CodedHTTPException


def invitation_hash(code: str) -> str:
    return hashlib.sha256(code.strip().encode("utf-8")).hexdigest()


async def _lock_capacity(db: AsyncSession) -> BetaCapacity:
    capacity = await db.scalar(select(BetaCapacity).where(BetaCapacity.id == 1).with_for_update())
    if capacity is None:
        raise RuntimeError("Beta capacity row is missing; apply database migrations")
    return capacity


async def reserve_invitation(db: AsyncSession, code: str, email: str) -> None:
    email = normalise_email(email)
    now = datetime.now(UTC)
    await _lock_capacity(db)
    invitation = await db.scalar(
        select(BetaInvitation)
        .where(BetaInvitation.code_hash == invitation_hash(code))
        .with_for_update()
    )
    if invitation is None or invitation.revoked_at is not None:
        raise CodedHTTPException(400, "BETA_INVITE_INVALID", "That invitation code is invalid.")
    if invitation.expires_at <= now:
        raise CodedHTTPException(400, "BETA_INVITE_EXPIRED", "That invitation has expired.")
    if invitation.redeemed_at is not None:
        raise CodedHTTPException(409, "BETA_INVITE_USED", "That invitation has already been used.")
    capacity = await db.get(BetaCapacity, 1)
    if capacity.registered_count >= min(capacity.capacity, get_settings().beta_capacity):
        raise CodedHTTPException(409, "BETA_CAPACITY_REACHED", "Beta registration is currently full.")
    if invitation.reserved_until and invitation.reserved_until > now:
        if invitation.reserved_email != email:
            raise CodedHTTPException(409, "BETA_INVITE_RESERVED", "That invitation is being used by another registration.")
    invitation.reserved_email = email
    invitation.reserved_until = now + timedelta(minutes=30)
    await db.flush()


async def create_member_invitation(
    db: AsyncSession, user: User, *, expires_in_days: int = 30
) -> tuple[BetaInvitation, str]:
    """Allocate one shareable invite slot to a beta member, under the global capacity lock."""
    settings = get_settings()
    if not settings.beta_registration_enabled:
        raise CodedHTTPException(404, "BETA_REGISTRATION_CLOSED", "Private beta invitations are closed.")

    capacity = await _lock_capacity(db)
    now = datetime.now(UTC)
    hard_limit = min(capacity.capacity, settings.beta_capacity)
    active = await db.scalar(
        select(func.count(BetaInvitation.id)).where(
            BetaInvitation.redeemed_at.is_(None),
            BetaInvitation.revoked_at.is_(None),
            BetaInvitation.expires_at > now,
        )
    ) or 0
    remaining = max(0, hard_limit - capacity.registered_count - active)
    if remaining < 1:
        raise CodedHTTPException(409, "BETA_INVITE_CAPACITY", "No beta invitations are available right now.")

    code = secrets.token_urlsafe(32)
    invitation = BetaInvitation(
        code_hash=invitation_hash(code),
        created_by=user.id,
        expires_at=now + timedelta(days=expires_in_days),
    )
    db.add(invitation)
    await db.flush()
    return invitation, code


async def consume_invitation_for_new_user(
    db: AsyncSession, user: User, referral_code: str | None = None
) -> None:
    """Redeem an email-bound invitation in the same transaction as account creation.

    A valid friend referral code doubles as an invitation: a new user who
    arrived through a member's referral link needs no separate beta token.
    Either way the signup counts against beta capacity.
    """
    now = datetime.now(UTC)
    capacity = await _lock_capacity(db)
    hard_limit = min(capacity.capacity, get_settings().beta_capacity)
    if capacity.registered_count >= hard_limit:
        raise CodedHTTPException(409, "BETA_CAPACITY_REACHED", "Beta registration is currently full.")

    invitation = await db.scalar(
        select(BetaInvitation)
        .where(
            BetaInvitation.reserved_email == normalise_email(user.email),
            BetaInvitation.reserved_until > now,
            BetaInvitation.expires_at > now,
            BetaInvitation.redeemed_at.is_(None),
            BetaInvitation.revoked_at.is_(None),
        )
        .order_by(BetaInvitation.created_at.desc())
        .with_for_update()
        .limit(1)
    )
    if invitation is None:
        clean_referral = (referral_code or "").strip().upper()
        referrer_id = (
            await db.scalar(select(User.id).where(User.referral_code == clean_referral))
            if clean_referral
            else None
        )
        if referrer_id is not None and referrer_id != user.id:
            capacity.registered_count += 1
            await db.flush()
            return
        expired = await db.scalar(
            select(BetaInvitation.id).where(
                BetaInvitation.reserved_email == normalise_email(user.email),
                BetaInvitation.redeemed_at.is_(None),
                BetaInvitation.revoked_at.is_(None),
            ).limit(1)
        )
        code = "BETA_INVITE_EXPIRED" if expired else "BETA_INVITATION_REQUIRED"
        message = (
            "Your invitation has expired. Enter your code again."
            if expired
            else "A valid invitation or referral code is required to join the app."
        )
        raise CodedHTTPException(403, code, message)

    invitation.redeemed_by = user.id
    invitation.redeemed_at = now
    invitation.reserved_email = None
    invitation.reserved_until = None
    user.beta_invitation_id = invitation.id
    capacity.registered_count += 1
    await db.flush()


def admin_user_ids() -> set[UUID]:
    result: set[UUID] = set()
    for value in get_settings().beta_admin_user_ids.split(","):
        try:
            if value.strip():
                result.add(UUID(value.strip()))
        except ValueError:
            continue
    return result
