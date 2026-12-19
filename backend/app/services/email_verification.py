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


def _expiry_label() -> str:
    expires = (datetime.now(UTC) + TOKEN_TTL).strftime("%d %b %Y, %H:%M UTC")
    return expires


def build_verification_email(user: User, token: str) -> EmailMessage:
    link = verification_link(token)
    name = html.escape(user.display_name or "there")
    address = html.escape(user.email)
    safe_link = html.escape(link, quote=True)
    expires = _expiry_label()
    subject = "Verify your email address · Wearmix"

    text_body = (
        f"Hi {user.display_name or 'there'},\n\n"
        f"Welcome to Wearmix. Confirm {user.email} to finish setting up your "
        "digital wardrobe:\n\n"
        f"{link}\n\n"
        f"The link expires on {expires} (24 hours).\n\n"
        "If you didn't create a Wearmix account, you can safely ignore this "
        "email - nothing will happen until the address is confirmed.\n\n"
        "-\n"
        "Wearmix - your digital wardrobe\n"
    )

    html_body = f"""\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Verify your email</title>
</head>
<body style="margin:0; padding:0; background:#f6f4ef;">
<div style="display:none; max-height:0; overflow:hidden; opacity:0;">
    Confirm your email to finish setting up your Wearmix wardrobe.
    &nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;&nbsp;&zwnj;
</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#f6f4ef; padding:32px 12px;">
  <tr>
    <td align="center">
      <table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0"
             style="max-width:560px; background:#ffffff; border-radius:16px; border:1px solid #e7e2d8;">
        <tr>
          <td style="padding:32px 32px 8px 32px; font-family: Georgia, 'Times New Roman', serif;
                     font-size:22px; letter-spacing:0.02em; color:#1c1917;">
            Wearmix
          </td>
        </tr>
        <tr>
          <td style="padding:8px 32px 0 32px; font-family: -apple-system, BlinkMacSystemFont,
                     'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
            <h1 style="margin:16px 0 8px 0; font-size:22px; line-height:1.3; color:#1c1917; font-weight:600;">
              Confirm your email
            </h1>
            <p style="margin:0 0 8px 0; font-size:15px; line-height:1.6; color:#57534e;">
              Hi {name}, welcome to Wearmix. Confirm
              <strong style="color:#1c1917;">{address}</strong> to finish setting
              up your digital wardrobe.
            </p>
          </td>
        </tr>
        <tr>
          <td align="center" style="padding:24px 32px;">
            <table role="presentation" cellpadding="0" cellspacing="0" border="0">
              <tr>
                <td align="center" style="border-radius:10px; background:#1c1917;">
                  <a href="{safe_link}"
                     style="display:inline-block; padding:14px 32px; font-family:-apple-system,
                            BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
                            font-size:15px; font-weight:600; color:#ffffff; text-decoration:none;
                            border-radius:10px;">
                    Verify email address
                  </a>
                </td>
              </tr>
            </table>
          </td>
        </tr>
        <tr>
          <td style="padding:0 32px 8px 32px; font-family:-apple-system, BlinkMacSystemFont,
                     'Segoe UI', Roboto, Helvetica, Arial, sans-serif;">
            <p style="margin:0 0 6px 0; font-size:13px; line-height:1.6; color:#78716c;">
              Button not working? Paste this link into your browser:
            </p>
            <p style="margin:0 0 16px 0; font-size:12px; line-height:1.6; word-break:break-all;">
              <a href="{safe_link}" style="color:#57534e;">{safe_link}</a>
            </p>
            <p style="margin:0 0 4px 0; font-size:13px; line-height:1.6; color:#78716c;">
              This link expires on {expires} (24 hours).
            </p>
            <p style="margin:0 0 16px 0; font-size:13px; line-height:1.6; color:#78716c;">
              If you didn't create a Wearmix account, you can safely ignore this
              email - nothing happens until the address is confirmed.
            </p>
          </td>
        </tr>
        <tr>
          <td style="padding:16px 32px 28px 32px; border-top:1px solid #f0ece3;
                     font-family:-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto,
                     Helvetica, Arial, sans-serif; font-size:12px; color:#a8a29e;">
            Wearmix · your digital wardrobe
          </td>
        </tr>
      </table>
    </td>
  </tr>
</table>
</body>
</html>"""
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
