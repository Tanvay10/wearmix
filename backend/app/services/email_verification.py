"""Email verification tokens: issue, email, redeem.

Only the token's SHA-256 hash is stored; the plaintext travels exclusively in
the verification email link. Tokens are single-use, expire after 24 hours, and
issuing a new one invalidates earlier unconsumed tokens for the account.
"""

import hashlib
import html
import logging
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.email_verification import EmailVerificationToken
from app.models.user import User
from app.schemas.notification import EmailConfig
from app.services.notification_providers import EmailMessage, EmailProvider
from app.utils.errors import CodedHTTPException

logger = logging.getLogger(__name__)

TOKEN_TTL = timedelta(hours=24)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def issue_verification_token(db: AsyncSession, user: User) -> str:
    """Invalidate outstanding tokens and mint a fresh one. Caller commits."""
    now = datetime.now(UTC)
    await db.execute(
        update(EmailVerificationToken)
        .where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    token = secrets.token_urlsafe(32)
    db.add(
        EmailVerificationToken(
            user_id=user.id,
            token_hash=_hash(token),
            expires_at=now + TOKEN_TTL,
        )
    )
    await db.flush()
    return token


def verification_link(token: str) -> str:
    return get_settings().app_link(f"/verify-email?token={token}")


def build_verification_email(user: User, token: str) -> EmailMessage:
    link = verification_link(token)
    subject = "Verify your Wearmix email address"
    text_body = (
        f"Welcome to Wearmix, {user.display_name}.\n\n"
        "Please verify your email address to finish creating your account:\n"
        f"{link}\n\n"
        "This link expires in 24 hours. If you did not create this account, "
        "you can ignore this email.\n"
    )
    html_body = f"""\
<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
    <h2 style="color: #111827;">Verify your email address</h2>
    <p style="color: #374151; line-height: 1.6;">
        Welcome to Wearmix, {html.escape(user.display_name)}. Please verify your
        email address to finish creating your account.
    </p>
    <div style="text-align: center; margin: 30px 0;">
        <a href="{html.escape(link)}"
           style="background: #111827; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; display: inline-block;">
            Verify email address
        </a>
    </div>
    <p style="color: #9CA3AF; font-size: 13px;">
        This link expires in 24 hours. If you did not create this account, you can ignore this email.
    </p>
</div>"""
    return EmailMessage(to=user.email, subject=subject, html_body=html_body, text_body=text_body)


async def send_verification_email(user: User, token: str) -> bool:
    """Send the verification email; never raises (registration must not fail on SMTP)."""
    provider = EmailProvider(EmailConfig(address=user.email))
    if not provider.is_configured():
        # Local/dev convenience: without SMTP there is no other way to act on the
        # link, and the address only ever reaches the server log.
        logger.warning(
            "SMTP is not configured; verification link for %s: %s", user.email, verification_link(token)
        )
        return False
    try:
        result = await provider.send(build_verification_email(user, token))
    except Exception:
        logger.exception("Failed to send verification email to %s", user.email)
        return False
    if not result.get("success"):
        logger.warning("Verification email to %s failed: %s", user.email, result.get("error"))
        return False
    return True


async def verify_email_token(db: AsyncSession, token: str) -> User:
    """Redeem a token: mark the account verified. Caller commits."""
    now = datetime.now(UTC)
    row = await db.scalar(
        select(EmailVerificationToken).where(EmailVerificationToken.token_hash == _hash(token))
    )
    if row is None or row.consumed_at is not None:
        raise CodedHTTPException(
            400, "INVALID_VERIFICATION_TOKEN", "This verification link is invalid."
        )
    if row.expires_at <= now:
        raise CodedHTTPException(
            400, "VERIFICATION_TOKEN_EXPIRED", "This verification link has expired. Request a new one."
        )
    user = await db.get(User, row.user_id)
    if user is None:
        raise CodedHTTPException(
            400, "INVALID_VERIFICATION_TOKEN", "This verification link is invalid."
        )
    row.consumed_at = now
    user.email_verified = True
    await db.flush()
    return user
