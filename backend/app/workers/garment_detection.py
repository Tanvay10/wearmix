"""Async garment detection job (tagging queue).

The synchronous detect endpoint waits on a Gemini call that can exceed proxy
timeouts (Vercel/nginx); the split dialog now starts detection here and polls
`GET /items/{id}/detect-garments/result` for the outcome stored in Redis.
"""

import json
import logging
from uuid import UUID

import httpx
from sqlalchemy import select

from app.models.item import ClothingItem
from app.models.preference import UserPreference
from app.services.ai_service import AIService
from app.services.image_service import ImageService
from app.utils.errors import Coded
from app.workers.db import get_db_session

logger = logging.getLogger(__name__)

RESULT_TTL_SECONDS = 600


def detection_key(item_id: str) -> str:
    return f"detect-garments:{item_id}"


def garment_to_dict(garment) -> dict:
    return {
        "type": garment.type,
        "subtype": garment.subtype,
        "colors": garment.colors,
        "pattern": garment.pattern,
        "material": garment.material,
        "style": list(garment.style),
        "left": garment.left,
        "top": garment.top,
        "width": garment.width,
        "height": garment.height,
        "confidence": garment.confidence,
        "polygon": [[x, y] for x, y in garment.polygon],
    }


async def detect_garments_job(ctx: dict, item_id: str, user_id: str) -> dict:
    redis = ctx["redis"]
    key = detection_key(item_id)
    payload: dict
    db = get_db_session(ctx)
    try:
        item = await db.get(ClothingItem, UUID(item_id))
        if item is None:
            payload = {"status": "error", "error_code": "ITEM_NOT_FOUND", "detail": "Item not found"}
        else:
            ai_endpoints = await db.scalar(
                select(UserPreference.ai_endpoints).where(UserPreference.user_id == item.user_id)
            )
            image_service = ImageService()
            if not image_service.exists(item.image_path):
                payload = {"status": "error", "error_code": "IMAGE_NOT_FOUND", "detail": "Image not found"}
            else:
                try:
                    async with image_service.local_copy_async(item.image_path) as image_path:
                        garments = await AIService(
                            endpoints=ai_endpoints, user_id=UUID(user_id)
                        ).detect_garments(image_path)
                    payload = {
                        "status": "done",
                        "garments": [garment_to_dict(g) for g in garments],
                    }
                except httpx.HTTPStatusError as e:
                    logger.error(
                        "Garment detection provider rejected item %s: HTTP %s",
                        item_id,
                        e.response.status_code,
                    )
                    payload = {
                        "status": "error",
                        "error_code": "AI_HTTP_ERROR",
                        "detail": "The AI provider rejected the garment detection request",
                        "params": {"status": e.response.status_code},
                    }
                except Coded as e:
                    logger.error("Garment detection failed for item %s: %s", item_id, e.code)
                    payload = {
                        "status": "error",
                        "error_code": e.code,
                        "detail": "The AI provider could not complete garment detection",
                        "params": e.params or {},
                    }
                except Exception as e:
                    logger.exception("Garment detection failed for item %s", item_id)
                    payload = {
                        "status": "error",
                        "error_code": "AI_UNREACHABLE",
                        "detail": "The AI service could not be reached",
                    }
    finally:
        await db.close()
    await redis.set(key, json.dumps(payload), ex=RESULT_TTL_SECONDS)
    return {"status": payload["status"]}
