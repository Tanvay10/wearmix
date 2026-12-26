"""Async garment detection job (tagging queue).

The synchronous detect endpoint waits on a Gemini call that can exceed proxy
timeouts (Vercel/nginx); the split dialog now starts detection here and polls
`GET /items/{id}/detect-garments/result` for the outcome stored in Redis.
"""

import asyncio
import hashlib
import json
import logging
from pathlib import Path
from uuid import UUID

import httpx
from sqlalchemy import select

from app.config import get_settings
from app.models.ai_analysis_cache import AIAnalysisCache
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
                        # Analysis cache: identical image + model + prompt
                        # version must never pay for a second Gemini call.
                        cached_garments: list[dict] | None = None
                        image_sha256: str | None = None
                        cache_model = ""
                        cache_prompt_version = ""
                        if not ai_endpoints:
                            image_sha256 = await asyncio.to_thread(
                                lambda: hashlib.sha256(Path(image_path).read_bytes()).hexdigest()
                            )
                            cache_model = (
                                f"{get_settings().ai_provider}:{get_settings().ai_vision_model}"
                            )
                            prompt_file = (
                                Path(__file__).resolve().parents[1]
                                / "prompts"
                                / "garment_detection.txt"
                            )
                            cache_prompt_version = hashlib.sha256(
                                prompt_file.read_bytes()
                            ).hexdigest()[:16]
                            cached = await db.scalar(
                                select(AIAnalysisCache).where(
                                    AIAnalysisCache.user_id == UUID(user_id),
                                    AIAnalysisCache.image_sha256 == image_sha256,
                                    AIAnalysisCache.model == cache_model,
                                    AIAnalysisCache.locale == "detect",
                                    AIAnalysisCache.prompt_version == cache_prompt_version,
                                )
                            )
                            if cached is not None and isinstance(cached.tags, dict):
                                cached_garments = cached.tags.get("garments")
                        if cached_garments is not None:
                            from app.services.ai_usage import record_ai_cache_hit

                            await record_ai_cache_hit(
                                user_id=UUID(user_id),
                                provider=get_settings().ai_provider,
                                feature="detect",
                                model=cache_model,
                            )
                            payload = {"status": "done", "garments": cached_garments}
                        else:
                            import time as _time

                            ai = AIService(endpoints=ai_endpoints, user_id=UUID(user_id))
                            _started = _time.monotonic()
                            garments = await ai.detect_garments(image_path)
                            _latency_ms = round((_time.monotonic() - _started) * 1000)
                            payload = {
                                "status": "done",
                                "garments": [garment_to_dict(g) for g in garments],
                                "usage": {
                                    **ai.last_usage_snapshot(),
                                    "latency_ms": _latency_ms,
                                    "model": get_settings().ai_vision_model,
                                },
                            }
                            logger.info(
                                "garment detection item_id=%s garments=%d latency_ms=%d "
                                "in_tokens=%s out_tokens=%s est_cost_inr=%s",
                                item_id,
                                len(garments),
                                _latency_ms,
                                payload["usage"]["input_tokens"],
                                payload["usage"]["output_tokens"],
                                payload["usage"]["estimated_cost_inr"],
                            )
                            if image_sha256 is not None and not ai_endpoints:
                                try:
                                    db.add(
                                        AIAnalysisCache(
                                            user_id=UUID(user_id),
                                            image_sha256=image_sha256,
                                            model=cache_model,
                                            locale="detect",
                                            prompt_version=cache_prompt_version,
                                            tags={"garments": payload["garments"]},
                                        )
                                    )
                                    await db.commit()
                                except Exception:  # noqa: BLE001 - cache is best-effort
                                    await db.rollback()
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
                except Exception as e:
                    # NOTE: `Coded` is a plain mixin, not an exception class —
                    # `except Coded` itself raises TypeError and masks the real
                    # error. Extract code/params attribute-wise instead.
                    if isinstance(e, httpx.HTTPError):
                        logger.exception("Garment detection failed for item %s", item_id)
                        payload = {
                            "status": "error",
                            "error_code": "AI_UNREACHABLE",
                            "detail": "The AI service could not be reached",
                        }
                    else:
                        code = getattr(e, "code", None) or "GARMENT_DETECTION_FAILED"
                        logger.error(
                            "Garment detection failed for item %s: %s", item_id, code, exc_info=True
                        )
                        payload = {
                            "status": "error",
                            "error_code": code,
                            "detail": "The AI provider could not complete garment detection",
                            "params": getattr(e, "params", None) or {},
                        }
    finally:
        await db.close()
    await redis.set(key, json.dumps(payload), ex=RESULT_TTL_SECONDS)
    return {"status": payload["status"]}
