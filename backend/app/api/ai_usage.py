from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from app.config import get_settings
from app.database import DbSession
from app.models.ai_usage import AIUsageEvent
from app.models.user import User
from app.services.ai_usage import monthly_usage
from app.utils.auth import get_current_user

router = APIRouter(prefix="/internal/ai-usage", tags=["internal-ai-usage"])


def _admins() -> set[UUID]:
    ids: set[UUID] = set()
    for raw in get_settings().ai_usage_admin_user_ids.split(","):
        try:
            if raw.strip():
                ids.add(UUID(raw.strip()))
        except ValueError:
            continue
    return ids


async def _require_admin(user: User) -> None:
    if not _admins() or user.id not in _admins():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not found")


@router.get("")
async def ai_usage_dashboard(
    db: DbSession,
    user: Annotated[User, Depends(get_current_user)],
) -> dict:
    await _require_admin(user)
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    return await monthly_usage(db, start=month_start)


@router.get("/users/{user_id}")
async def ai_user_usage(
    user_id: UUID,
    db: DbSession,
    user: Annotated[User, Depends(get_current_user)],
) -> dict:
    await _require_admin(user)
    month_start = datetime.now(UTC).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    rows = (await db.scalars(
        select(AIUsageEvent).where(
            AIUsageEvent.user_id == user_id, AIUsageEvent.created_at >= month_start
        ).order_by(AIUsageEvent.created_at.desc()).limit(500)
    )).all()
    return {
        "month": month_start.strftime("%Y-%m"),
        "user_id": str(user_id),
        "requests": len(rows),
        "estimated_cost_inr": sum(float(row.estimated_cost_inr) for row in rows),
        "events": [
            {"provider": row.provider, "feature": row.feature, "model": row.model,
             "status": row.status, "estimated_cost_inr": float(row.estimated_cost_inr),
             "latency_ms": row.latency_ms, "cache_hit": row.cache_hit,
             "error_code": row.error_code, "created_at": row.created_at}
            for row in rows
        ],
    }
