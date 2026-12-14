"""Explicitly enabled FASHN Virtual Try-On adapter (one garment per run)."""

import asyncio
import base64
from io import BytesIO

import httpx
from PIL import Image, ImageOps, UnidentifiedImageError

from app.config import get_settings
from app.utils.errors import Coded


class FashnTryOnError(Coded, RuntimeError):
    code = "VIRTUAL_TRYON_FAILED"


def _prepare(data: bytes) -> bytes:
    try:
        with Image.open(BytesIO(data)) as source:
            image = ImageOps.exif_transpose(source).convert("RGB")
            image.thumbnail((768, 1024), Image.Resampling.LANCZOS)
            output = BytesIO()
            image.save(output, format="JPEG", quality=72, optimize=True)
            return output.getvalue()
    except (OSError, ValueError, UnidentifiedImageError) as exc:
        raise FashnTryOnError("Try-on image could not be prepared") from exc


class FashnVirtualTryOnService:
    def __init__(self, *, transport: httpx.AsyncBaseTransport | None = None):
        settings = get_settings()
        if not settings.effective_virtual_tryon_enabled or settings.virtual_tryon_provider != "fashn":
            raise FashnTryOnError("FASHN try-on is not enabled or has no credits configured")
        self.api_key = settings.fashn_api_key
        self.model = settings.fashn_model
        self.transport = transport
        self.timeout = httpx.Timeout(settings.ai_timeout, connect=15)

    async def generate(self, person_image: bytes, garment_image: bytes, *, user_id=None) -> tuple[bytes, dict]:
        from app.services.ai_usage import reserve_ai_budget, settle_ai_budget
        from app.services.ai_usage import ai_circuit_is_open, update_ai_circuit
        from app.utils.rate_limit import rate_limit_ai_request

        person, garment = await asyncio.gather(
            asyncio.to_thread(_prepare, person_image), asyncio.to_thread(_prepare, garment_image)
        )
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        settings = get_settings()
        if await ai_circuit_is_open("fashn"):
            raise FashnTryOnError("FASHN is temporarily unavailable; retry later")
        estimate = settings.fashn_credit_cost_usd * settings.ai_usd_to_inr
        try:
            event_id = await reserve_ai_budget(
                user_id=user_id, provider="fashn", feature="virtual_tryon",
                model=self.model, amount_inr=estimate,
            )
        except Exception as exc:
            raise FashnTryOnError("Monthly AI budget reached or unavailable") from exc
        payload = {
            "model_name": self.model,
            "inputs": {
                "model_image": "data:image/jpeg;base64," + base64.b64encode(person).decode("ascii"),
                "garment_image": "data:image/jpeg;base64," + base64.b64encode(garment).decode("ascii"),
                "category": "auto",
                "mode": "balanced",
                "output_format": "jpeg",
            },
        }
        started = asyncio.get_running_loop().time()
        try:
            await rate_limit_ai_request(user_id, "image")
            async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
                response = await client.post("https://api.fashn.ai/v1/run", headers=headers, json=payload)
                response.raise_for_status()
                run = response.json()
                prediction_id = run["id"]
                for _ in range(60):
                    await asyncio.sleep(2)
                    result_response = await client.get(
                        f"https://api.fashn.ai/v1/status/{prediction_id}", headers=headers
                    )
                    result_response.raise_for_status()
                    result = result_response.json()
                    if result.get("status") == "completed":
                        output = result.get("output")
                        image_url = output[0] if isinstance(output, list) and output else output
                        if not isinstance(image_url, str):
                            raise FashnTryOnError("FASHN returned no result image")
                        image_response = await client.get(image_url)
                        image_response.raise_for_status()
                        with Image.open(BytesIO(image_response.content)) as check:
                            check.verify()
                        await settle_ai_budget(
                            event_id, succeeded=True,
                            latency_ms=round((asyncio.get_running_loop().time() - started) * 1000),
                        )
                        await update_ai_circuit("fashn", succeeded=True)
                        return image_response.content, {"prediction_id": prediction_id, "provider": "fashn"}
                    if result.get("status") in {"failed", "canceled", "cancelled"}:
                        raise FashnTryOnError("FASHN could not complete this try-on")
                raise FashnTryOnError("FASHN try-on timed out")
        except httpx.HTTPStatusError as exc:
            await update_ai_circuit("fashn", succeeded=False)
            await settle_ai_budget(event_id, succeeded=False, error_code=f"HTTP_{exc.response.status_code}", latency_ms=round((asyncio.get_running_loop().time() - started) * 1000))
            raise FashnTryOnError(f"FASHN request failed (HTTP {exc.response.status_code})") from exc
        except httpx.HTTPError as exc:
            await update_ai_circuit("fashn", succeeded=False)
            await settle_ai_budget(event_id, succeeded=False, error_code="NETWORK", latency_ms=round((asyncio.get_running_loop().time() - started) * 1000))
            raise FashnTryOnError("FASHN service could not be reached") from exc
        except Exception:
            await update_ai_circuit("fashn", succeeded=False)
            await settle_ai_budget(event_id, succeeded=False, error_code="VIRTUAL_TRYON_FAILED", latency_ms=round((asyncio.get_running_loop().time() - started) * 1000))
            raise
