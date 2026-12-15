"""Password-reset tokens: issue, email, redeem (mirrors email verification)."""

import hashlib
import html
import logging
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.password_reset import PasswordResetToken
from app.models.user import User
from app.schemas.notification import EmailConfig
from app.services.notification_providers import EmailMessage, EmailProvider
from app.services.password_auth import hash_password
from app.utils.errors import CodedHTTPException

logger = logging.getLogger(__name__)

TOKEN_TTL = timedelta(hours=1)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


async def issue_reset_token(db: AsyncSession, user: User) -> str:
    """Invalidate outstanding reset tokens and mint a fresh one. Caller commits."""
    now = datetime.now(UTC)
    await db.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.user_id == user.id,
            PasswordResetToken.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    token = secrets.token_urlsafe(32)
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=_hash(token),
            expires_at=now + TOKEN_TTL,
        )
    )
    await db.flush()
    return token


def reset_link(token: str) -> str:
    return get_settings().app_link(f"/reset-password?token={token}")


def build_reset_email(user: User, token: str) -> EmailMessage:
    link = reset_link(token)
    subject = "Reset your Wearmix password"
    text_body = (
        f"Hi {user.display_name},\n\n"
        "We received a request to reset your Wearmix password:\n"
        f"{link}\n\n"
        "This link expires in 1 hour. If you did not request this, you can ignore this email — your password will not change.\n"
    )
    html_body = f"""\
<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px;">
    <h2 style="color: #111827;">Reset your password</h2>
    <p style="color: #374151; line-height: 1.6;">
        Hi {html.escape(user.display_name)}, we received a request to reset your Wearmix password.
    </p>
    <div style="text-align: center; margin: 30px 0;">
        <a href="{html.escape(link)}"
           style="background: #111827; color: white; padding: 12px 24px; border-radius: 8px; text-decoration: none; display: inline-block;">
            Reset password
        </a>
    </div>
    <p style="color: #9CA3AF; font-size: 13px;">
        This link expires in 1 hour. If you did not request this, you can ignore this email — your password will not change.
    </p>
</div>"""
    return EmailMessage(to=user.email, subject=subject, html_body=html_body, text_body=text_body)


async def send_reset_email(user: User, token: str) -> bool:
    """Send the reset email; never raises (the request endpoint stays generic)."""
    provider = EmailProvider(EmailConfig(address=user.email))
    if not provider.is_configured():
        logger.warning(
            "SMTP is not configured; password reset link for %s: %s", user.email, reset_link(token)
        )
        return False
    try:
        result = await provider.send(build_reset_email(user, token))
    except Exception:
        logger.exception("Failed to send password reset email to %s", user.email)
        return False
    if not result.get("success"):
        logger.warning("Password reset email to %s failed: %s", user.email, result.get("error"))
        return False
    return True


async def reset_password_with_token(db: AsyncSession, token: str, new_password: str) -> User:
    """Redeem a reset token: set the new password and mark the email verified
    (proving inbox control). Caller commits."""
    now = datetime.now(UTC)
    row = await db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == _hash(token))
    )
    if row is None or row.consumed_at is not None:
        raise CodedHTTPException(
            400, "INVALID_RESET_TOKEN", "This password reset link is invalid."
        )
    if row.expires_at <= now:
        raise CodedHTTPException(
            400, "RESET_TOKEN_EXPIRED", "This password reset link has expired. Request a new one."
        )
    user = await db.get(User, row.user_id)
    if user is None:
        raise CodedHTTPException(
            400, "INVALID_RESET_TOKEN", "This password reset link is invalid."
        )
    row.consumed_at = now
    user.password_hash = hash_password(new_password)
    user.email_verified = True
    await db.flush()
    return user
