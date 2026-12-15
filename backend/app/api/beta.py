import csv
import io
import secrets
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func, select

from app.config import get_settings
from app.database import DbSession
from app.models.beta import BetaCapacity, BetaFeedback, BetaInvitation, BetaUsageEvent
from app.models.user import User
from app.services.beta import admin_user_ids, create_member_invitation, invitation_hash, reserve_invitation
from app.utils.auth import get_current_user
from app.utils.errors import CodedHTTPException
from app.utils.rate_limit import rate_limit_by_ip, rate_limit_by_user

public_router = APIRouter(prefix="/beta", tags=["Wearmix beta"])
admin_router = APIRouter(prefix="/admin/beta/invitations", tags=["Beta administration"])


class ClaimRequest(BaseModel):
    code: str = Field(min_length=12, max_length=128)
    email: EmailStr


class FeedbackRequest(BaseModel):
    category: Literal["bug", "idea", "other"]
    message: str = Field(min_length=5, max_length=5000)


class UsageEventRequest(BaseModel):
    event_type: Literal["page_view", "item_added", "outfit_created", "suggestion_created", "try_on_started"]
    page: str | None = Field(default=None, max_length=100, pattern=r"^/[a-zA-Z0-9/_-]*$")


class GenerateRequest(BaseModel):
    count: int = Field(default=50, ge=1, le=500)
    expires_in_days: int = Field(default=30, ge=1, le=365)


async def require_beta_admin(user: Annotated[User, Depends(get_current_user)]) -> User:
    if not user.is_beta_admin and user.id not in admin_user_ids():
        # Avoid disclosing this management surface to regular users.
        raise CodedHTTPException(status.HTTP_404_NOT_FOUND, "NOT_FOUND", "Not found")
    return user


@public_router.post("/claim", status_code=status.HTTP_202_ACCEPTED)
async def claim_invitation(request: Request, payload: ClaimRequest, db: DbSession) -> dict[str, str]:
    if not get_settings().beta_registration_enabled:
        raise CodedHTTPException(404, "BETA_REGISTRATION_CLOSED", "Private beta registration is closed.")
    await rate_limit_by_ip(request, "beta_invitation_claim", 8, 60)
    await reserve_invitation(db, payload.code, str(payload.email))
    return {"status": "registration_ready"}


@public_router.post("/feedback", status_code=status.HTTP_201_CREATED)
async def submit_beta_feedback(
    payload: FeedbackRequest,
    db: DbSession,
    user: Annotated[User, Depends(get_current_user)],
) -> dict[str, str]:
    await rate_limit_by_user(user.id, "beta_feedback", 5, 3600)
    db.add(BetaFeedback(user_id=user.id, category=payload.category, message=payload.message.strip()))
    await db.flush()
    return {"status": "received"}


@public_router.post("/events", status_code=status.HTTP_202_ACCEPTED)
async def track_beta_event(
    payload: UsageEventRequest,
    db: DbSession,
    user: Annotated[User, Depends(get_current_user)],
) -> dict[str, str]:
    await rate_limit_by_user(user.id, "beta_usage_events", 120, 3600)
    db.add(BetaUsageEvent(user_id=user.id, event_type=payload.event_type, page=payload.page))
    await db.flush()
    return {"status": "recorded"}


@public_router.post("/invitations", status_code=status.HTTP_201_CREATED)
async def create_member_invitation_link(
    db: DbSession,
    user: Annotated[User, Depends(get_current_user)],
) -> dict[str, str]:
    # Any signed-in user can refer someone; the single-use code and capacity lock
    # still control who can claim a beta place.
    await rate_limit_by_user(user.id, "beta_invitation_create", 20, 86400)
    invitation, code = await create_member_invitation(db, user)
    invite_link = f"{get_settings().beta_frontend_url.rstrip('/')}/beta?code={code}"
    # The plaintext code is returned only once to its authenticated creator; it is never stored or logged.
    return {"invitation_link": invite_link, "expires_at": invitation.expires_at.isoformat()}


@admin_router.post("")
async def generate_invitations(
    payload: GenerateRequest,
    db: DbSession,
    admin: Annotated[User, Depends(require_beta_admin)],
) -> StreamingResponse:
    now = datetime.now(UTC)
    capacity = await db.scalar(select(BetaCapacity).where(BetaCapacity.id == 1).with_for_update())
    if capacity is None:
        raise RuntimeError("Beta capacity row is missing; apply database migrations")
    active = await db.scalar(
        select(func.count(BetaInvitation.id)).where(
            BetaInvitation.redeemed_at.is_(None),
            BetaInvitation.revoked_at.is_(None),
            BetaInvitation.expires_at > now,
        )
    ) or 0
    remaining = max(0, min(capacity.capacity, get_settings().beta_capacity) - capacity.registered_count - active)
    if payload.count > remaining:
        raise CodedHTTPException(409, "BETA_INVITE_CAPACITY", "Requested invitations exceed the remaining beta places.", {"remaining": remaining})

    rows: list[tuple[str, UUID, datetime]] = []
    for _ in range(payload.count):
        code = secrets.token_urlsafe(32)
        invitation = BetaInvitation(
            code_hash=invitation_hash(code),
            created_by=admin.id,
            expires_at=now + timedelta(days=payload.expires_in_days),
        )
        db.add(invitation)
        await db.flush()
        rows.append((code, invitation.id, invitation.expires_at))

    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(["invitation_link", "invitation_id", "expires_at_utc"])
    for code, invitation_id, expires_at in rows:
        invite_link = f"{get_settings().beta_frontend_url.rstrip('/')}/beta?code={code}"
        writer.writerow([invite_link, invitation_id, expires_at.isoformat()])
    buffer.seek(0)
    return StreamingResponse(
        iter([buffer.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": 'attachment; filename="wearmix-beta-invitations.csv"', "Cache-Control": "no-store"},
    )


@admin_router.get("")
async def list_invitations(
    db: DbSession,
    _admin: Annotated[User, Depends(require_beta_admin)],
    limit: int = Query(default=100, ge=1, le=500),
) -> dict:
    invitations = (await db.scalars(
        select(BetaInvitation).order_by(BetaInvitation.created_at.desc()).limit(limit)
    )).all()
    capacity = await db.get(BetaCapacity, 1)
    # Deliberately exclude code_hash and any plaintext code from this response.
    return {
        "capacity": capacity.capacity if capacity else get_settings().beta_capacity,
        "registered": capacity.registered_count if capacity else 0,
        "invitations": [
            {
                "id": str(item.id),
                "created_at": item.created_at,
                "expires_at": item.expires_at,
                "reserved": bool(item.reserved_until and item.reserved_until > datetime.now(UTC)),
                "redeemed_at": item.redeemed_at,
                "revoked_at": item.revoked_at,
            }
            for item in invitations
        ],
    }


@admin_router.post("/{invitation_id}/revoke")
async def revoke_invitation(
    invitation_id: UUID,
    db: DbSession,
    _admin: Annotated[User, Depends(require_beta_admin)],
) -> dict[str, str]:
    invitation = await db.scalar(
        select(BetaInvitation).where(BetaInvitation.id == invitation_id).with_for_update()
    )
    if invitation is None:
        raise CodedHTTPException(404, "BETA_INVITE_NOT_FOUND", "Invitation not found.")
    if invitation.redeemed_at is not None:
        raise CodedHTTPException(409, "BETA_INVITE_USED", "A redeemed invitation cannot be revoked.")
    invitation.revoked_at = datetime.now(UTC)
    invitation.reserved_email = None
    invitation.reserved_until = None
    await db.flush()
    return {"status": "revoked"}
