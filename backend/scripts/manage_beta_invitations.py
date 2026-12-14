"""Admin CLI for Wearmix beta invitations. Generated codes are written only to CSV."""

import argparse
import asyncio
import csv
import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import get_settings
from app.models.beta import BetaCapacity, BetaInvitation


def digest(code: str) -> str:
    return hashlib.sha256(code.encode("utf-8")).hexdigest()


async def run(args: argparse.Namespace) -> None:
    settings = get_settings()
    engine = create_async_engine(str(settings.database_url), pool_pre_ping=True)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        async with factory() as db:
            if args.action == "generate":
                if not args.output:
                    raise SystemExit("generate requires --output for the one-time invitation CSV")
                output = Path(args.output).resolve()
                if output.exists():
                    raise SystemExit(f"Refusing to overwrite existing file: {output}")
                capacity = await db.scalar(select(BetaCapacity).where(BetaCapacity.id == 1).with_for_update())
                if capacity is None:
                    raise SystemExit("Missing beta_capacity row; run alembic upgrade head first")
                now = datetime.now(UTC)
                active = await db.scalar(select(func.count(BetaInvitation.id)).where(
                    BetaInvitation.redeemed_at.is_(None), BetaInvitation.revoked_at.is_(None),
                    BetaInvitation.expires_at > now,
                )) or 0
                remaining = capacity.capacity - capacity.registered_count - active
                if args.count > remaining:
                    raise SystemExit(f"Requested {args.count}; only {max(0, remaining)} places remain")
                records: list[tuple[str, UUID, datetime]] = []
                for _ in range(args.count):
                    code = secrets.token_urlsafe(32)
                    invite = BetaInvitation(
                        code_hash=digest(code), expires_at=now + timedelta(days=args.expires_days)
                    )
                    db.add(invite)
                    await db.flush()
                    records.append((code, invite.id, invite.expires_at))
                try:
                    file_descriptor = os.open(output, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
                    with os.fdopen(file_descriptor, "w", newline="", encoding="utf-8") as file:
                        writer = csv.writer(file)
                        writer.writerow(["invitation_link", "invitation_id", "expires_at_utc"])
                        writer.writerows([
                            [f"{settings.beta_frontend_url.rstrip('/')}/beta#{code}", str(invite_id), expires.isoformat()]
                            for code, invite_id, expires in records
                        ])
                        file.flush()
                        os.fsync(file.fileno())
                    await db.commit()
                except Exception:
                    await db.rollback()
                    output.unlink(missing_ok=True)
                    raise
                print(f"Created {len(records)} invitation(s); one-time CSV written to {output}")
            elif args.action == "list":
                invites = (await db.scalars(select(BetaInvitation).order_by(BetaInvitation.created_at))).all()
                for invite in invites:
                    print(f"{invite.id}\t{invite.created_at}\t{invite.expires_at}\t{invite.redeemed_at or ''}\t{invite.revoked_at or ''}")
            else:
                invite = await db.scalar(select(BetaInvitation).where(BetaInvitation.id == UUID(args.invitation_id)).with_for_update())
                if invite is None:
                    raise SystemExit("Invitation not found")
                if invite.redeemed_at is not None:
                    raise SystemExit("A redeemed invitation cannot be revoked")
                invite.revoked_at = datetime.now(UTC)
                invite.reserved_email = None
                invite.reserved_until = None
                await db.commit()
                print(f"Revoked invitation {invite.id}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    generate = subparsers.add_parser("generate")
    generate.add_argument("--count", type=int, default=50)
    generate.add_argument("--expires-days", type=int, default=30)
    generate.add_argument("--output")
    subparsers.add_parser("list")
    revoke = subparsers.add_parser("revoke")
    revoke.add_argument("invitation_id")
    asyncio.run(run(parser.parse_args()))
