import logging
import asyncio
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Response
import httpx
from redis.asyncio import Redis
from sqlalchemy import text

from app.config import get_settings
from app.database import DbSession
from app.services.ai_service import get_ai_service
from app.services.background_removal import get_provider
from app.services.storage.cloudinary_provider import CloudinaryStorageProvider

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/health")
async def health_check() -> dict[str, str]:
    return {"status": "healthy"}


@router.get("/capabilities")
async def capabilities() -> dict[str, Any]:
    """Report effective AI capabilities for external agents.

    `ai.*` — whether the internal AI capability is active. `false` means the backend
    is deferring that work to an external agent.
    `features.*` — whether the write-back endpoint for that capability exists and
    accepts agent-authored results. `false` until the endpoint lands.
    Public / no-auth: leaks no user data.
    """
    settings = get_settings()
    return {
        "ai": {
            "vision": settings.effective_ai_vision_enabled,
            "text": settings.effective_ai_text_enabled,
        },
        "features": {
            "external_tagging": True,
            "external_suggestions": True,
            "external_pairings": True,
        },
        "version": "1.0.0",
    }


@router.get("/health/ready")
async def readiness_check(db: DbSession, response: Response) -> dict[str, Any]:
    checks = {
        "database": "unhealthy",
        "redis": "unhealthy",
        "storage": "unhealthy",
    }

    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "healthy"
    except Exception as exc:
        # Readiness is public in container orchestrators. Database exceptions can
        # include hostnames, usernames, or connection details, so keep those in logs.
        # A warning (not a traceback): failing readiness during startup, while
        # dependencies are still coming up, is the expected probe outcome.
        logger.warning("Database readiness check failed: %s", type(exc).__name__)
        checks["database"] = "unhealthy"

    redis = Redis.from_url(get_settings().redis_url, socket_connect_timeout=2, socket_timeout=2)
    try:
        await redis.ping()
        checks["redis"] = "healthy"
    except Exception as exc:
        logger.warning("Redis readiness check failed: %s", type(exc).__name__)
        checks["redis"] = "unhealthy"
    finally:
        await redis.aclose()

    settings = get_settings()
    if settings.image_storage_provider == "local":
        storage_path = Path(settings.storage_path)
        checks["storage"] = (
            "healthy"
            if storage_path.is_dir() and os.access(storage_path, os.W_OK)
            else "unhealthy"
        )
    else:
        try:
            storage = CloudinaryStorageProvider()
        except RuntimeError:
            checks["storage"] = "configuration_error"
        else:
            try:
                await asyncio.to_thread(storage.healthcheck)
                checks["storage"] = "healthy"
            except httpx.HTTPStatusError as exc:
                checks["storage"] = (
                    "configuration_error"
                    if exc.response.status_code in {401, 403}
                    else "connectivity_error"
                )
            except httpx.HTTPError:
                checks["storage"] = "connectivity_error"
            except Exception:
                logger.exception("Cloudinary readiness check failed")
                checks["storage"] = "connectivity_error"

    overall = "healthy" if all(v == "healthy" for v in checks.values()) else "unhealthy"

    result = {
        "status": overall,
        "checks": checks,
    }
    if overall != "healthy":
        response.status_code = 503
    return result


@router.get("/health/features")
async def feature_check() -> dict[str, Any]:
    features: dict[str, Any] = {
        "max_upload_size_mb": get_settings().max_upload_size_mb,
        "max_bulk_upload_count": get_settings().max_bulk_upload_count,
        "ai_ui_enabled": get_settings().effective_ai_ui_enabled,
        "scheduled_outfits": get_settings().effective_ai_text_enabled,
    }
    try:
        get_provider()
        features["background_removal"] = True
    except Exception:
        features["background_removal"] = False
    return features


@router.get("/health/ai")
async def ai_health_check() -> dict[str, Any]:
    if not get_settings().ai_enabled:
        return {"status": "disabled", "endpoints": []}

    ai_service = get_ai_service()
    raw = await ai_service.check_health()

    sanitized_endpoints = []
    for ep in raw.get("endpoints", []):
        sanitized_endpoints.append(
            {
                "name": ep.get("name"),
                "status": ep.get("status"),
            }
        )

    return {
        "status": raw.get("status", "unknown"),
        "endpoints": sanitized_endpoints,
    }
