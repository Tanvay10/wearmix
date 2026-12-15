"""Create a password account with beta invitation administration access."""

import argparse
import asyncio
import sys
from getpass import getpass

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import get_settings
from app.models.user import User
from app.schemas.notification import EmailConfig
from app.schemas.user import RegisterRequest
from app.services.email_verification import issue_verification_token, send_verification_email
from app.services.notification_providers import EmailProvider
from app.services.user_service import UserEmailConflictError, UserService


async def create_beta_admin(
    db: AsyncSession, email: str, password: str, display_name: str
) -> tuple[User, str]:
    """Create an unverified password account and mark it as a beta admin."""
    payload = RegisterRequest(email=email, password=password, display_name=display_name)
    user, _identity_id = await UserService(db).register_with_password(
        payload.email, payload.password, payload.display_name
    )
    user.is_beta_admin = True
    token = await issue_verification_token(db, user)
    await db.flush()
    return user, token


async def run() -> int:
    settings = get_settings()
    email = input("Admin email: ").strip()
    display_name = input("Display name: ").strip()
    password = getpass("Password (8-128 characters): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        raise SystemExit("Passwords do not match.")
    if not 8 <= len(password) <= 128:
        raise SystemExit("Password must be between 8 and 128 characters.")

    payload = RegisterRequest(email=email, password=password, display_name=display_name)
    if input(f"Create beta-admin account for {payload.email}? [y/N]: ").strip().lower() != "y":
        raise SystemExit("Cancelled.")
    email_provider = EmailProvider(EmailConfig(address=payload.email))
    if not email_provider.is_configured():
        raise SystemExit("Configure SMTP_HOST and SMTP_FROM_EMAIL or SMTP_USER before creating an admin.")

    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as db:
            try:
                user, token = await create_beta_admin(
                    db, payload.email, payload.password, payload.display_name
                )
            except UserEmailConflictError as error:
                await db.rollback()
                raise SystemExit("An account with that email already exists.") from error
            await db.commit()

        email_sent = await send_verification_email(user, token)
        if not email_sent:
            print(
                f"Created unverified beta-admin user {user.id}, but the verification email failed. "
                "Check SMTP configuration and use the resend-verification flow.",
                file=sys.stderr,
            )
            return 1
        print(f"Created beta-admin user {user.id}. A verification email was sent.")
        return 0
    finally:
        await engine.dispose()


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    raise SystemExit(asyncio.run(run()))
