import asyncio
import base64
import binascii
import hashlib
import io
import json
import logging
import math
import re
from pathlib import Path
from typing import Literal
from uuid import UUID

import httpx
from PIL import Image, ImageOps
from pydantic import BaseModel

from app.config import get_settings
from app.services.garment_detector import DETECTION_EXAMPLE, DetectedGarment, parse_detection
from app.utils.errors import Coded
from app.utils.garment_vocabulary import (
    COLORS,
    FITS,
    FORMALITY,
    MATERIALS,
    PATTERNS,
    SEASONS,
    STYLES,
    TYPES,
    normalize_color,
    render_tagging_prompt,
)
from app.utils.locale import language_name
from app.utils.prompts import load_prompt
from app.utils.rate_limit import rate_limit_ai_request

logger = logging.getLogger(__name__)

AI_RETRY_MAX_BACKOFF_S = 30


class _AIProviderResponseError(Coded, RuntimeError):
    code = "AI_PROVIDER_ERROR"


class AIUnusableResponseError(Coded, RuntimeError):
    code = "AI_RESPONSE_UNUSABLE"


class TextGenerationResult(BaseModel):
    content: str
    model: str
    endpoint: str


class ClothingTags(BaseModel):
    type: str = "unknown"
    subtype: str | None = None
    primary_color: str | None = None
    colors: list[str] = []
    pattern: str | None = None
    material: str | None = None
    style: list[str] = []
    formality: str | None = None
    season: list[str] = []
    fit: str | None = None
    confidence: float = 0.0
    logprobs_confidence: float | None = None
    description: str | None = None
    raw_response: str | None = None
    # The model's type answer when it fell outside VALID_TYPES. Kept so "the model
    # didn't know" (type missing) stays distinguishable from "the model answered
    # something we don't support" (e.g. "culottes"), which otherwise both read "unknown".
    unrecognized_type: str | None = None

    def has_content(self) -> bool:
        return bool(
            self.type != "unknown"
            or self.unrecognized_type
            or self.subtype
            or self.primary_color
            or self.colors
            or self.pattern
            or self.material
            or self.formality
            or self.style
            or self.season
            or self.fit
        )


TAGGING_PROMPT = render_tagging_prompt(load_prompt("clothing_analysis"))
DESCRIPTION_PROMPT = load_prompt("clothing_description")
DETECTION_PROMPT = render_tagging_prompt(load_prompt("garment_detection")).replace(
    "<<EXAMPLE>>", json.dumps(DETECTION_EXAMPLE)
)
# Localized replies wrap the sentence in their own script's quotes, which would otherwise
# show inside the quotes the item dialog already draws around the description.
DESCRIPTION_QUOTES = (('"', '"'), ("“", "”"), ("「", "」"), ("『", "』"), ("«", "»"))


def clean_description(text: str) -> str:
    description = text.strip()
    for opening, closing in DESCRIPTION_QUOTES:
        if description.startswith(opening) and description.endswith(closing):
            inner = description[len(opening) : -len(closing)]
            # A mark inside means the outer two belong to separate quoted spans
            if opening not in inner and closing not in inner:
                description = inner.strip()
            break
    return description


def local_description(tags: "ClothingTags") -> str | None:
    """Zero-cost description from the garment's colour and type.

    Built purely from the structured tags already paid for — e.g. "Blue shirt",
    "Light blue cotton button-down shirt" — so describing an item never needs
    its own AI call.
    """
    color = tags.primary_color or (tags.colors[0] if tags.colors else None)
    noun = tags.subtype or (None if tags.type == "unknown" else tags.type)
    parts: list[str] = []
    if color:
        parts.append(color.replace("-", " "))
    if tags.material:
        parts.append(tags.material)
    if noun:
        parts.append(noun.replace("-", " "))
    if not parts:
        return None
    sentence = " ".join(parts)
    return sentence[0].upper() + sentence[1:]

# Valid values for validation
VALID_TYPES = set(TYPES)
VALID_COLORS = set(COLORS)
VALID_PATTERNS = set(PATTERNS)
VALID_MATERIALS = set(MATERIALS)
VALID_FORMALITY = set(FORMALITY)
VALID_FIT = set(FITS)
VALID_STYLES = set(STYLES)
VALID_SEASONS = set(SEASONS)


def compute_tag_completeness(tags: "ClothingTags") -> float:
    score = 0.0
    if tags.type and tags.type != "unknown":
        score += 0.25
    if tags.primary_color:
        score += 0.20
    if tags.pattern:
        score += 0.15
    if tags.formality:
        score += 0.15
    if tags.material:
        score += 0.10
    if tags.season:
        score += 0.05
    if tags.style:
        score += 0.05
    if tags.colors:
        score += 0.05
    return round(score, 2)


def _message_rejects_logprobs(message: str) -> bool:
    return "logprobs" in message.lower()


def _response_rejects_logprobs(response: httpx.Response) -> bool:
    return response.status_code == 400 and _message_rejects_logprobs(response.text)


def _response_body(response: httpx.Response) -> object:
    try:
        return response.json()
    except ValueError as e:
        raise AIUnusableResponseError("AI endpoint answered with a body that is not JSON") from e


def _first_choice(data: object) -> dict:
    try:
        choice = data["choices"][0]
    except (KeyError, IndexError, TypeError) as e:
        raise AIUnusableResponseError("AI endpoint answered without a completion") from e
    if not isinstance(choice, dict) or not isinstance(choice.get("message"), dict):
        raise AIUnusableResponseError("AI endpoint answered with a completion that has no message")
    return choice


def _provider_error_message(data: object) -> str | None:
    if not isinstance(data, dict) or "error" not in data or "choices" in data:
        return None

    error = data.get("error")
    if isinstance(error, dict):
        message = error.get("message")
        if isinstance(message, str) and message.strip():
            return message
    elif isinstance(error, str) and error.strip():
        return error

    return "provider returned an error response"


def _response_error_detail(response: httpx.Response) -> str | None:
    """Extract a short diagnostic from an upstream error response, if available."""
    try:
        data = response.json()
    except ValueError:
        return None
    if not isinstance(data, dict):
        return None
    error = data.get("error")
    if isinstance(error, dict):
        detail = error.get("message") or error.get("type") or error.get("code")
    elif isinstance(error, str):
        detail = error
    else:
        detail = data.get("message")
    return detail.strip()[:300] if isinstance(detail, str) and detail.strip() else None


_REASONING_EFFORT_REJECTION_MARKERS = (
    "reasoning_effort",
    "reasoning",
    "think value",
    "unsupported parameter",
)

# A provider rejection of the request will not become valid after resending an
# identical body. Reserve retries for transient failures and capability fallbacks.
_NON_RETRYABLE_HTTP_4XX = frozenset({400, 401, 403, 404, 405, 413, 415, 422})


def _message_rejects_reasoning_effort(message: str) -> bool:
    # Providers disagree on unsupported reasoning parameter names.
    text = message.lower()
    return any(marker in text for marker in _REASONING_EFFORT_REJECTION_MARKERS)


def _response_rejects_reasoning_effort(response: httpx.Response) -> bool:
    return response.status_code == 400 and _message_rejects_reasoning_effort(response.text)


def _replacement_token_parameter(response: httpx.Response) -> str | None:
    """Return the provider's suggested alternative completion token parameter."""
    if response.status_code != 400:
        return None
    try:
        error = response.json().get("error", {})
    except (ValueError, AttributeError):
        return None
    if not isinstance(error, dict):
        return None

    message = str(error.get("message") or "").lower()
    rejected = error.get("param")
    if rejected == "max_tokens" and "max_completion_tokens" in message:
        return "max_completion_tokens"
    if rejected == "max_completion_tokens" and "max_tokens" in message:
        return "max_tokens"
    return None


_CONFIDENCE_FIELDS = {"type", "primary_color", "pattern", "material", "formality"}


def compute_confidence_from_logprobs(logprobs_content: list[dict] | None) -> float | None:
    if not logprobs_content:
        return None

    field_probs: dict[str, list[float]] = {}
    current_key = None
    expect_value = False

    for entry in logprobs_content:
        token = entry.get("token", "")
        logprob = entry.get("logprob", 0)
        prob = math.exp(logprob)
        stripped = token.strip().strip('"').strip("'")

        if stripped in _CONFIDENCE_FIELDS:
            current_key = stripped
            expect_value = False
            continue

        if current_key and ":" in token:
            expect_value = True
            continue

        if expect_value and current_key and stripped and stripped not in ("{", "[", ",", "}", "]"):
            if stripped == "null":
                current_key = None
                expect_value = False
                continue
            if current_key not in field_probs:
                field_probs[current_key] = []
            field_probs[current_key].append(prob)
            current_key = None
            expect_value = False

    if not field_probs:
        return None

    weights = {
        "type": 0.30,
        "primary_color": 0.25,
        "pattern": 0.15,
        "material": 0.15,
        "formality": 0.15,
    }
    total_weight = 0.0
    weighted_sum = 0.0

    for field, probs in field_probs.items():
        w = weights.get(field, 0.1)
        weighted_sum += w * min(probs)
        total_weight += w

    if total_weight == 0:
        return None

    return round(weighted_sum / total_weight, 2)


class AIEndpointConfig:
    """Configuration for an AI endpoint."""

    def __init__(
        self,
        url: str,
        vision_model: str = "moondream",
        text_model: str = "phi3:mini",
        name: str = "default",
        enabled: bool = True,
    ):
        self.url = url
        self.vision_model = vision_model
        self.text_model = text_model
        self.name = name
        self.enabled = enabled


class AIService:
    """Service for AI-powered image analysis and text generation."""

    def __init__(self, endpoints: list[dict] | None = None, *, user_id: UUID | None = None):
        """
        Initialize AI service with optional custom endpoints.

        Args:
            endpoints: List of endpoint configs from user preferences.
                      If None or empty, uses default from settings.

        Raises:
            AIDisabledError: backstop when internal AI is disabled; call sites
                should guard with require_internal_ai() first.
        """
        self.settings = get_settings()
        self.user_id = user_id
        if not self.settings.ai_enabled and self.settings.garment_detector_provider != "rfdetr":
            raise AIDisabledError("Internal AI is disabled; defer to an external agent.")
        self.timeout = self.settings.ai_timeout
        self.api_key = self.settings.ai_api_key

        # Build endpoint list
        self._endpoints: list[AIEndpointConfig] = []

        if endpoints:
            for ep in endpoints:
                if ep.get("enabled", True):
                    self._endpoints.append(
                        AIEndpointConfig(
                            url=ep["url"],
                            vision_model=ep.get("vision_model", "moondream"),
                            text_model=ep.get("text_model", "phi3:mini"),
                            name=ep.get("name", "custom"),
                            enabled=True,
                        )
                    )

        # Always add default endpoint as fallback (even if user has custom endpoints)
        # Keep the configured provider as the final fallback.
        default_endpoint = AIEndpointConfig(
            url=self.settings.ai_base_url,
            vision_model=self.settings.ai_vision_model,
            text_model=self.settings.ai_text_model,
            name="default",
        )
        # Keep the default configured provider as the final fallback while limiting
        # how many paid endpoints a single request can fan out to.
        custom_endpoint_slots = max(0, self.settings.ai_max_endpoints_per_request - 1)
        self._endpoints = self._endpoints[:custom_endpoint_slots] + [default_endpoint]

        # Legacy properties for backwards compatibility
        self.base_url = self._endpoints[0].url
        self.vision_model = self._endpoints[0].vision_model
        self.text_model = self._endpoints[0].text_model

    def _get_headers(self) -> dict:
        """Get headers for AI API requests, including auth if configured."""
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _preprocess_image(self, image_path: str | Path, max_side: int | None = None) -> str:
        """
        Preprocess image for AI analysis.
        Returns base64-encoded JPEG string.
        """
        with Image.open(image_path) as img:
            # Convert to RGB if necessary
            if img.mode != "RGB":
                img = img.convert("RGB")

            # Auto-orient based on EXIF
            img = ImageOps.exif_transpose(img)

            # Smaller images cost fewer image tokens; callers pass a task size.
            max_size = max_side if max_side is not None else self.settings.ai_vision_max_side
            img.thumbnail((max_size, max_size), Image.Resampling.LANCZOS)

            # Convert to JPEG bytes
            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=self.settings.ai_vision_jpeg_quality)
            buffer.seek(0)

            return base64.b64encode(buffer.read()).decode("utf-8")

    async def _call_gemini(
        self, messages: list, model: str, task_name: str, token_budget: int
    ) -> tuple[str | None, Exception | None, list | None]:
        """Gemini Developer API adapter. User images are only allowed with paid terms."""
        if not self.settings.effective_gemini_enabled:
            return None, AIUnusableResponseError(
                "Gemini is disabled until a key and paid-tier privacy confirmation are configured"
            ), None
        system_parts: list[str] = []
        user_parts: list[dict] = []
        for message in messages:
            content = message.get("content")
            if message.get("role") == "system":
                if isinstance(content, str):
                    system_parts.append(content)
                continue
            if isinstance(content, str):
                user_parts.append({"text": content})
            elif isinstance(content, list):
                for part in content:
                    image_url = (part.get("image_url") or {}).get("url", "")
                    if image_url.startswith("data:image/") and "," in image_url:
                        header, encoded = image_url.split(",", 1)
                        mime = header.removeprefix("data:").split(";", 1)[0]
                        try:
                            raw = base64.b64decode(encoded, validate=True)
                        except (ValueError, binascii.Error) as exc:
                            return None, AIUnusableResponseError("Invalid encoded image"), None
                        if len(raw) > 1_500_000:
                            return None, AIUnusableResponseError("Prepared image exceeds request limit"), None
                        user_parts.append({"inlineData": {"mimeType": mime, "data": base64.b64encode(raw).decode("ascii")}})
                    elif part.get("type") == "text":
                        user_parts.append({"text": part.get("text", "")})
        if system_parts:
            user_parts.insert(0, {"text": "\n\n".join(system_parts)})
        body = {
            "contents": [{"role": "user", "parts": user_parts}],
            "generationConfig": {
                "maxOutputTokens": token_budget,
                "temperature": 0.2,
            },
        }
        if task_name in {"tags", "garment detection", "garment verification"}:
            body["generationConfig"]["responseMimeType"] = "application/json"
        if self.settings.gemini_thinking_level:
            body["generationConfig"]["thinkingConfig"] = {
                "thinkingLevel": self.settings.gemini_thinking_level
            }
        last_error = None
        for attempt in range(self.settings.ai_max_retries + 1):
            try:
                await rate_limit_ai_request(self.user_id, "vision" if any(
                    "inlineData" in part for part in user_parts
                ) else "text")
                url = (
                    f"{self.settings.gemini_api_base_url.rstrip('/')}/models/"
                    f"{model}:generateContent"
                )
                async with httpx.AsyncClient(timeout=self.timeout) as client:
                    response = await client.post(
                        url,
                        headers={"x-goog-api-key": self.settings.gemini_api_key or ""},
                        json=body,
                    )
                if (
                    response.status_code == 400
                    and "thinkingConfig" in body["generationConfig"]
                    and "thinking" in response.text.lower()
                ):
                    # Model/API version rejects the thinking parameter: drop it
                    # once and retry rather than failing detection outright.
                    logger.warning("Gemini rejected thinkingConfig; retrying without it")
                    body["generationConfig"].pop("thinkingConfig", None)
                    response = await client.post(
                        url,
                        headers={"x-goog-api-key": self.settings.gemini_api_key or ""},
                        json=body,
                    )
                response.raise_for_status()
                data = response.json()
                usage = data.get("usageMetadata") or {}
                self._last_usage_tokens = (
                    int(usage.get("promptTokenCount") or 0),
                    int(usage.get("candidatesTokenCount") or 0),
                )
                content = "".join(
                    part.get("text", "")
                    for part in data["candidates"][0]["content"]["parts"]
                    if isinstance(part, dict)
                ).strip()
                if content:
                    return content, None, None
                last_error = AIUnusableResponseError("Gemini returned an empty response")
            except httpx.HTTPStatusError as exc:
                last_error = _AIProviderResponseError(
                    f"Gemini HTTP {exc.response.status_code}: "
                    f"{_response_error_detail(exc.response) or 'provider error'}"
                )
                if exc.response.status_code in _NON_RETRYABLE_HTTP_4XX:
                    break
            except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
                last_error = AIUnusableResponseError("Gemini response could not be read")
            if attempt < self.settings.ai_max_retries:
                await asyncio.sleep(min(2 ** (attempt + 1), AI_RETRY_MAX_BACKOFF_S))
        return None, last_error, None

    def _parse_tags_from_response(self, response_text: str) -> ClothingTags:
        def extract_json(text: str) -> dict | None:
            try:
                return json.loads(text.strip())
            except json.JSONDecodeError:
                pass

            json_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", text)
            if json_match:
                try:
                    return json.loads(json_match.group(1))
                except json.JSONDecodeError:
                    pass

            start_idx = text.find("{")
            if start_idx != -1:
                brace_count = 0
                for i, char in enumerate(text[start_idx:], start_idx):
                    if char == "{":
                        brace_count += 1
                    elif char == "}":
                        brace_count -= 1
                        if brace_count == 0:
                            json_str = text[start_idx : i + 1]
                            try:
                                return json.loads(json_str)
                            except json.JSONDecodeError:
                                break
            return None

        def validate_value(value: str | None, valid_set: set) -> str | None:
            if value is None:
                return None
            value_lower = value.lower().strip()
            if value_lower in valid_set:
                return value_lower
            return None

        def validate_colors(values: object) -> list[str]:
            if not isinstance(values, list):
                return []
            normalized = (normalize_color(v) for v in values if isinstance(v, str))
            return list(dict.fromkeys(c for c in normalized if c))

        def validate_list(values: list, valid_set: set) -> list:
            if not values:
                return []
            return [v.lower().strip() for v in values if v and v.lower().strip() in valid_set]

        data = extract_json(response_text)
        if not data:
            logger.warning(f"Could not parse JSON from AI response: {response_text[:200]}")
            return ClothingTags(raw_response=response_text)

        if isinstance(data, list):
            data = data[0] if data and isinstance(data[0], dict) else {}

        tags = ClothingTags()
        tags.raw_response = response_text

        raw_type = data.get("type")
        item_type = validate_value(raw_type, VALID_TYPES)
        if item_type:
            tags.type = item_type
        else:
            tags.type = "unknown"
            if isinstance(raw_type, str) and raw_type.strip():
                tags.unrecognized_type = raw_type.strip().lower()[:50]
                logger.warning(f"AI returned unsupported item type: {tags.unrecognized_type!r}")

        tags.subtype = data.get("subtype") if data.get("subtype") else None
        raw_description = data.get("description")
        if isinstance(raw_description, str):
            cleaned_description = raw_description.strip()
            tags.description = cleaned_description[:240] if cleaned_description else None
        raw_primary_color = data.get("primary_color")
        if isinstance(raw_primary_color, str):
            tags.primary_color = normalize_color(raw_primary_color)
        tags.colors = validate_colors(data.get("colors"))
        tags.pattern = validate_value(data.get("pattern"), VALID_PATTERNS)
        tags.material = validate_value(data.get("material"), VALID_MATERIALS)
        tags.formality = validate_value(data.get("formality"), VALID_FORMALITY)
        tags.style = validate_list(data.get("style", []), VALID_STYLES)
        tags.season = validate_list(data.get("season", []), VALID_SEASONS)
        tags.fit = validate_value(data.get("fit"), VALID_FIT)
        tags.confidence = compute_tag_completeness(tags)

        logger.info(
            f"Parsed tags: type={tags.type}, color={tags.primary_color}, pattern={tags.pattern}"
        )
        return tags

    async def _call_with_fallback(
        self,
        messages: list,
        task_name: str,
        use_vision_model: bool = True,
        request_logprobs: bool = False,
        max_tokens: int | None = None,
    ) -> tuple[str | None, Exception | None, list | None]:
        from app.services.ai_usage import (
            AIBudgetExceeded, ai_circuit_is_open, record_ai_cache_hit,
            reserve_ai_budget, settle_ai_budget, update_ai_circuit,
        )

        token_budget = min(self.settings.ai_max_tokens, max_tokens or self.settings.ai_max_tokens)
        model = self.settings.ai_vision_model if use_vision_model else self.settings.ai_text_model
        provider = self.settings.ai_provider
        if await ai_circuit_is_open(provider):
            return None, AIUnusableResponseError("AI provider circuit breaker is open; retry later"), None
        cache_key = None
        cache_redis = None
        if self.user_id is not None:
            try:
                from app.utils.redis_lock import get_redis
                cache_redis = await get_redis()
                cache_material = json.dumps(
                    [str(self.user_id), provider, model, task_name, messages],
                    sort_keys=True, separators=(",", ":"), default=str,
                )
                cache_key = "ai:response:" + hashlib.sha256(cache_material.encode()).hexdigest()
                cached_content = await cache_redis.get(cache_key)
                if cached_content:
                    try:
                        await record_ai_cache_hit(
                            user_id=self.user_id, provider=provider,
                            feature=task_name, model=model,
                        )
                    except Exception:
                        logger.warning("Could not record an AI cache hit")
                    return cached_content, None, None
            except Exception:
                # Cache availability never blocks a request; the budget ledger still does.
                cache_redis = None
                cache_key = None
        # Per-user allowance: one free logical AI use, more granted by verified
        # friend signups. Cached replies above are free and never reach here.
        if self.user_id is not None:
            from app.database import async_session_maker
            from app.services.ai_quota import AIUsageLimitReached, try_consume_ai_use

            try:
                async with async_session_maker() as quota_db:
                    await try_consume_ai_use(quota_db, self.user_id)
                    await quota_db.commit()
            except AIUsageLimitReached as exc:
                return None, exc, None
            except Exception:
                logger.exception("Unable to check AI allowance; blocking provider request")
                return None, AIUnusableResponseError("AI allowance service is unavailable"), None
        if provider == "ollama":
            # Local inference: no API key gating, no per-request provider cost.
            amount = 0.0
        elif provider == "gemini":
            if not self.settings.effective_gemini_enabled:
                return None, AIUnusableResponseError(
                    "Gemini requires an API key and paid-tier confirmation, or explicit debug-only free-tier opt-in"
                ), None
            text_chars = sum(
                len(part if isinstance(part, str) else part.get("text", ""))
                for message in messages
                for part in ([message.get("content")] if isinstance(message.get("content"), str) else (message.get("content") or []))
                if isinstance(part, str) or isinstance(part, dict)
            )
            image_count = sum(
                1 for message in messages if isinstance(message.get("content"), list)
                for part in message["content"] if isinstance(part, dict) and part.get("type") == "image_url"
            )
            in_tokens = text_chars // 4 + image_count * 300
            amount = 0.0 if self.settings.gemini_free_dev_enabled else (
                (in_tokens * self.settings.gemini_input_usd_per_million + token_budget * self.settings.gemini_output_usd_per_million)
                / 1_000_000 * self.settings.ai_usd_to_inr
            )
            if not self.settings.gemini_free_dev_enabled:
                amount = max(amount, 0.005)
        else:
            amount = self.settings.ai_openai_compatible_estimate_per_request_inr
        try:
            usage_id = await reserve_ai_budget(
                user_id=self.user_id, provider=provider, feature=task_name,
                model=model, amount_inr=amount,
            )
        except AIBudgetExceeded as exc:
            return None, AIUnusableResponseError(str(exc)), None
        except Exception as exc:
            logger.exception("Unable to reserve AI budget; blocking provider request")
            return None, AIUnusableResponseError("AI budget service is unavailable"), None
        started = asyncio.get_running_loop().time()
        self._last_usage_tokens = None
        try:
            if provider == "ollama":
                result = await self._call_ollama(messages, task_name, token_budget)
            elif provider == "gemini":
                result = await self._call_gemini(messages, model, task_name, token_budget)
            else:
                result = await self._call_compatible_fallback(
                    messages, task_name, use_vision_model, request_logprobs, max_tokens
                )
            content, error, _ = result
            try:
                await update_ai_circuit(provider, succeeded=content is not None)
            except Exception:
                logger.warning("AI provider circuit state could not be updated")
            token_usage = self._last_usage_tokens
            actual_cost = 0.0 if isinstance(error, httpx.ConnectError) else None
            input_tokens = output_tokens = 0
            if provider == "gemini" and token_usage:
                input_tokens, output_tokens = token_usage
                actual_cost = 0.0 if self.settings.gemini_free_dev_enabled else (
                    input_tokens * self.settings.gemini_input_usd_per_million
                    + output_tokens * self.settings.gemini_output_usd_per_million
                ) / 1_000_000 * self.settings.ai_usd_to_inr
            await settle_ai_budget(
                usage_id, succeeded=content is not None,
                error_code=getattr(error, "code", type(error).__name__) if error else None,
                latency_ms=round((asyncio.get_running_loop().time() - started) * 1000),
                actual_cost_inr=actual_cost,
                input_tokens=input_tokens, output_tokens=output_tokens,
            )
            if content and cache_redis is not None and cache_key:
                try:
                    await cache_redis.set(cache_key, content, ex=7 * 24 * 60 * 60)
                except Exception:
                    logger.debug("AI response cache write failed")
            return result
        except Exception as exc:
            try:
                await update_ai_circuit(provider, succeeded=False)
            except Exception:
                logger.warning("AI provider circuit state could not be updated")
            # A connection that never reached the provider cannot have been
            # billed; don't burn the monthly budget on its full reservation.
            never_billed = 0.0 if isinstance(exc, httpx.ConnectError) else None
            await settle_ai_budget(
                usage_id, succeeded=False, error_code=type(exc).__name__,
                latency_ms=round((asyncio.get_running_loop().time() - started) * 1000),
                actual_cost_inr=never_billed,
            )
            raise

    async def _call_ollama(
        self, messages: list, task_name: str, token_budget: int
    ) -> tuple[str | None, Exception | None, list | None]:
        """Route one request to the local Ollama service.

        Same message shape as the other providers (system text, user text and
        data-URL images); JSON mode for structured tasks. Typed failures are
        converted to the existing error type so callers are unchanged.
        """
        from app.services.ollama_service import (
            OllamaError,
            OllamaMessage,
            get_ollama_client,
        )

        converted: list[OllamaMessage] = []
        system_texts: list[str] = []
        for message in messages:
            role = message.get("role", "user")
            content = message.get("content")
            if role == "system" and isinstance(content, str):
                system_texts.append(content)
                continue
            if isinstance(content, str):
                converted.append(OllamaMessage(role=role, content=content))
            elif isinstance(content, list):
                texts: list[str] = []
                images: list[str] = []
                for part in content:
                    if not isinstance(part, dict):
                        continue
                    if part.get("type") == "image_url":
                        url = (part.get("image_url") or {}).get("url", "")
                        if url.startswith("data:image/") and "," in url:
                            images.append(url.split(",", 1)[1])
                    elif part.get("type") == "text":
                        texts.append(part.get("text", ""))
                converted.append(
                    OllamaMessage(role=role, content="\n".join(texts), images=tuple(images))
                )
        if system_texts:
            converted.insert(0, OllamaMessage(role="system", content="\n\n".join(system_texts)))

        json_mode = task_name in {"tags", "garment detection", "garment verification"}
        try:
            result = await get_ollama_client().chat(
                converted, json_mode=json_mode, max_tokens=token_budget
            )
        except OllamaError as exc:
            return None, AIUnusableResponseError(f"{exc.code}: {exc}"), None
        self._last_usage_tokens = (result.prompt_tokens, result.output_tokens)
        return result.text, None, None

    async def _call_compatible_fallback(
        self,
        messages: list,
        task_name: str,
        use_vision_model: bool = True,
        request_logprobs: bool = False,
        max_tokens: int | None = None,
    ) -> tuple[str | None, Exception | None, list | None]:
        last_error = None
        every_endpoint_repeats = True
        token_budget = min(self.settings.ai_max_tokens, max_tokens or self.settings.ai_max_tokens)


        for endpoint in self._endpoints:
            logger.info(f"Trying AI endpoint for {task_name}: {endpoint.name}")
            model = endpoint.vision_model if use_vision_model else endpoint.text_model
            use_logprobs = request_logprobs
            use_reasoning_effort = bool(self.settings.ai_reasoning_effort)
            current_reasoning_effort = self.settings.ai_reasoning_effort
            token_parameter = "max_tokens"
            token_fallback_attempted = False

            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                attempt = 0
                while attempt < self.settings.ai_max_retries:
                    try:
                        request_body = {
                            "model": model,
                            "messages": messages,
                            "stream": False,
                            token_parameter: token_budget,
                        }
                        if use_logprobs:
                            request_body["logprobs"] = True
                            request_body["top_logprobs"] = 3
                        if use_reasoning_effort and current_reasoning_effort:
                            request_body["reasoning_effort"] = current_reasoning_effort

                        await rate_limit_ai_request(
                            self.user_id, "vision" if use_vision_model else "text"
                        )
                        response = await client.post(
                            f"{endpoint.url}/chat/completions",
                            headers=self._get_headers(),
                            json=request_body,
                        )
                        response.raise_for_status()

                        data = _response_body(response)
                        usage = data.get("usage") if isinstance(data, dict) else None
                        if isinstance(usage, dict):
                            self._last_usage_tokens = (
                                int(usage.get("prompt_tokens") or usage.get("input_tokens") or 0),
                                int(usage.get("completion_tokens") or usage.get("output_tokens") or 0),
                            )
                        provider_error = _provider_error_message(data)
                        if provider_error is not None:
                            if use_logprobs and _message_rejects_logprobs(provider_error):
                                logger.warning(
                                    f"{endpoint.name} rejected logprobs for {task_name}, "
                                    f"retrying without it: {provider_error}"
                                )
                                use_logprobs = False
                                continue
                            if use_reasoning_effort and _message_rejects_reasoning_effort(
                                provider_error
                            ):
                                logger.warning(
                                    f"{endpoint.name} rejected reasoning_effort for {task_name}, "
                                    f"retrying without it: {provider_error}"
                                )
                                use_reasoning_effort = False
                                continue
                            raise _AIProviderResponseError(provider_error)
                        choice = _first_choice(data)
                        content = choice["message"].get("content")
                        logprobs_content = None
                        if use_logprobs:
                            lp = choice.get("logprobs")
                            if lp:
                                logprobs_content = lp.get("content")

                        used_model = data.get("model", model)
                        empty_error = _empty_response_error(choice, endpoint.name, used_model, token_budget)
                        if empty_error is None:
                            logger.info(
                                f"AI {task_name} successful via {endpoint.name} "
                                f"(model: {used_model})"
                            )
                            return content, None, logprobs_content

                        last_error = empty_error
                        logger.warning(str(empty_error))
                        action = _empty_response_action(
                            choice, use_reasoning_effort and current_reasoning_effort != "none"
                        )
                        if action == "lower_reasoning":
                            logger.info(
                                f"Retrying {task_name} via {endpoint.name} with "
                                "reasoning_effort='none' to prevent truncation"
                            )
                            current_reasoning_effort = "none"
                            continue
                        if action == "next_endpoint":
                            break

                    except _AIProviderResponseError as e:
                        last_error = e
                        logger.warning(f"Provider error from {endpoint.name}: {e}")
                    except httpx.HTTPStatusError as e:
                        # Some providers (e.g. Gemini's OpenAI-compat endpoint, or Gemini
                        # native without the paid tier) reject the logprobs param outright.
                        # Retry the same attempt without it instead of burning the retry
                        # budget or losing the tags entirely - this doesn't count against
                        # ai_max_retries since it's a capability mismatch, not a transient
                        # failure.
                        if use_logprobs and _response_rejects_logprobs(e.response):
                            logger.warning(
                                f"{endpoint.name} rejected logprobs for {task_name}, "
                                f"retrying without it: {e}"
                            )
                            use_logprobs = False
                            continue
                        replacement = _replacement_token_parameter(e.response)
                        if replacement and not token_fallback_attempted:
                            logger.warning(
                                f"{endpoint.name} rejected {token_parameter} for {task_name}, "
                                f"retrying with {replacement}"
                            )
                            token_parameter = replacement
                            token_fallback_attempted = True
                            continue
                        if use_reasoning_effort and _response_rejects_reasoning_effort(e.response):
                            logger.warning(
                                f"{endpoint.name} rejected reasoning_effort for {task_name}, "
                                f"retrying without it: {e}"
                            )
                            use_reasoning_effort = False
                            continue
                        last_error = e
                        provider_detail = _response_error_detail(e.response)
                        logger.warning(
                            "HTTP error from %s for %s: status=%s detail=%s",
                            endpoint.name,
                            task_name,
                            e.response.status_code,
                            provider_detail or "(no provider detail)",
                        )
                        if e.response.status_code in _NON_RETRYABLE_HTTP_4XX:
                            break
                    except httpx.RequestError as e:
                        last_error = e
                        logger.warning(f"Request error from {endpoint.name}: {e}")

                    attempt += 1
                    if attempt < self.settings.ai_max_retries:
                        # Without this the retries fire back to back in milliseconds,
                        # so a rate-limited or restarting endpoint is hit three times
                        # in the same instant and the user's manual retry reproduces
                        # the identical failure.
                        await asyncio.sleep(min(2**attempt, AI_RETRY_MAX_BACKOFF_S))

            every_endpoint_repeats = every_endpoint_repeats and repeats_identically(last_error)

        # An endpoint that failed transiently can answer on a later run, even when the endpoint
        # tried last returned a cutoff that repeats identically.
        if not every_endpoint_repeats and repeats_identically(last_error):
            last_error.retryable = True
        return None, last_error, None

    async def analyze_image(self, image_path: str | Path, *, locale: str) -> ClothingTags:
        # PIL preprocessing is CPU-bound and synchronous; run off the event loop so
        # concurrent tagging jobs don't stall each other's in-flight HTTP reads.
        # Tagging one main garment needs less resolution than detection, and
        # smaller images bill fewer image tokens.
        image_base64 = await asyncio.to_thread(
            self._preprocess_image, image_path, self.settings.ai_tagging_max_side
        )

        # System/user separation for injection protection
        messages_tags = [
            {"role": "system", "content": TAGGING_PROMPT},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"},
                    },
                ],
            },
        ]

        tags = ClothingTags()
        description = None

        # First pass: structured tags with logprobs for real confidence
        messages_tags[0]["content"] = TAGGING_PROMPT.replace(
            "<<LANGUAGE>>", language_name(locale)
        )
        tags_content, tags_error, logprobs_content = await self._call_with_fallback(
            messages_tags, "tags", request_logprobs=True, max_tokens=448
        )
        if tags_content:
            tags = self._parse_tags_from_response(tags_content)
            description = tags.description
            logprobs_confidence = compute_confidence_from_logprobs(logprobs_content)
            if logprobs_confidence is not None:
                tags.logprobs_confidence = logprobs_confidence

        # Description comes from colour + type, never a second AI call: use the
        # one in the tags reply when present, otherwise build it locally from
        # the structured tags (e.g. "Blue shirt").
        if description:
            description = clean_description(description)
            tags.description = description
        elif tags.has_content():
            description = local_description(tags)
            tags.description = description

        # A partial answer (an unsupported type with its colours) is still worth
        # saving, so this fails only when the tags pass produced nothing usable.
        # Unparseable tag text counts as nothing, because saving it would store a blank item.
        if not tags.has_content() and not description:
            if tags_error is not None:
                raise tags_error
            raise AIUnusableResponseError("AI returned nothing usable")

        return tags

    def last_usage_cost_inr(self) -> float:
        """Estimated INR cost of the most recent Gemini call (not billed exact)."""
        if not self._last_usage_tokens:
            return 0.0
        input_tokens, output_tokens = self._last_usage_tokens
        usd = (
            input_tokens * self.settings.gemini_input_usd_per_million
            + output_tokens * self.settings.gemini_output_usd_per_million
        ) / 1_000_000
        return round(usd * self.settings.ai_usd_to_inr, 4)

    def last_usage_snapshot(self) -> dict:
        input_tokens, output_tokens = self._last_usage_tokens or (0, 0)
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "estimated_cost_inr": self.last_usage_cost_inr(),
        }

    async def detect_garments(self, image_path: str | Path) -> list[DetectedGarment]:
        """Ask the vision model where each garment in the photo is. Writes nothing.

        Returns no garments when the model finds none or answers with something unreadable;
        raises when no endpoint could be reached at all, so a caller can tell the two apart.
        """
        detector = self.settings.garment_detector_provider
        if detector == "disabled":
            return []
        if detector == "rfdetr":
            from app.services.local_garment_detector import detect_garments as local_detect

            return await asyncio.to_thread(local_detect, image_path)
        image_base64 = await asyncio.to_thread(self._preprocess_image, image_path)
        messages = [
            {"role": "system", "content": DETECTION_PROMPT},
            {
                "role": "user",
                "content": [
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{image_base64}"},
                    },
                ],
            },
        ]
        content, error, _ = await self._call_with_fallback(
            messages, "garment detection", max_tokens=2048
        )
        if content is None:
            raise error or AIUnusableResponseError("AI returned nothing usable")
        return parse_detection(content)

    async def verify_garment_extraction(
        self,
        garment_image: Image.Image,
        garment_type: str | None,
        warnings: list[str] | tuple[str, ...] = (),
    ) -> dict:
        """One bounded Gemini check of a review-flagged garment extraction.

        Called only when local segmentation checks already failed. Returns a
        structured verdict with the call's token usage, latency and estimated
        cost; the client's own single retry (ai_max_retries=1) is the only
        retry. Never raises: an unreadable reply yields verdict "unverified".
        """
        import time as _time

        buf = io.BytesIO()
        image = garment_image.convert("RGB")
        image.thumbnail((512, 512), Image.Resampling.LANCZOS)
        image.save(buf, format="JPEG", quality=80, optimize=True)
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        prompt = (
            "These are the flags the local pipeline raised: "
            + (", ".join(warnings) if warnings else "quality checks failed")
            + "\n"
            f"Expected garment type: {garment_type or 'unknown'}.\n"
            "Decide whether this extracted image is a usable standalone e-commerce "
            "product photo of that garment. Judge: (a) is it a single complete garment, "
            "(b) does it contain any face, skin, hands, phone, other clothing item or "
            "background object, (c) is the silhouette plausibly complete (not a "
            "fragment). Be strict; when unsure say incomplete.\n"
            'Return JSON only: {"verdict": "ok" | "incomplete" | "contaminated", '
            '"issues": ["..."], "confidence": 0.0-1.0}'
        )
        messages = [
            {"role": "system", "content": "You are a strict fashion product QA reviewer."},
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{encoded}"}},
                    {"type": "text", "text": prompt},
                ],
            },
        ]
        started = _time.monotonic()
        content, error, _ = await self._call_with_fallback(
            messages, "garment verification", max_tokens=256
        )
        latency_ms = round((_time.monotonic() - started) * 1000)
        usage = self.last_usage_snapshot()
        payload: dict = {
            "verdict": "unverified",
            "issues": [],
            "confidence": None,
            **usage,
            "latency_ms": latency_ms,
            "model": self.settings.ai_vision_model,
        }
        if content is None:
            payload["error"] = getattr(error, "code", None) or type(error).__name__
            return payload
        try:
            match = re.search(r"\{.*\}", content, re.DOTALL)
            data = json.loads(match.group(0) if match else content)
            verdict = str(data.get("verdict", "")).lower()
            payload["verdict"] = verdict if verdict in {"ok", "incomplete", "contaminated"} else "unverified"
            issues = data.get("issues")
            payload["issues"] = [str(i)[:120] for i in issues[:6]] if isinstance(issues, list) else []
            conf = data.get("confidence")
            payload["confidence"] = (
                round(max(0.0, min(1.0, float(conf))), 3) if isinstance(conf, (int, float)) else None
            )
        except (ValueError, TypeError):
            payload["error"] = "UNPARSEABLE_VERDICT"
        return payload

    async def check_health(self) -> dict:
        """Check health of all configured AI endpoints."""
        if self.settings.ai_provider == "ollama":
            from app.services.ollama_service import get_ollama_client

            return await get_ollama_client().health()
        if self.settings.ai_provider == "gemini":
            if not self.settings.effective_gemini_enabled:
                return {"status": "disabled", "endpoints": [{"name": "gemini", "status": "disabled"}]}
            try:
                async with httpx.AsyncClient(timeout=5) as client:
                    response = await client.get(
                        f"{self.settings.gemini_api_base_url.rstrip('/')}/models/{self.settings.ai_vision_model}",
                        headers={"x-goog-api-key": self.settings.gemini_api_key or ""},
                    )
                    response.raise_for_status()
                return {"status": "healthy", "endpoints": [{"name": "gemini", "status": "healthy"}]}
            except Exception:
                return {"status": "unhealthy", "endpoints": [{"name": "gemini", "status": "unhealthy"}]}
        endpoints_health = []

        for endpoint in self._endpoints:
            try:
                async with httpx.AsyncClient(timeout=5, follow_redirects=True) as client:
                    # Try OpenAI-compatible /v1/models endpoint first
                    response = await client.get(
                        f"{endpoint.url}/models", headers=self._get_headers()
                    )
                    if response.status_code == 200:
                        data = response.json()
                        # OpenAI format: {"data": [{"id": "model-name", ...}]}
                        models = data.get("data", [])
                        model_names = [m.get("id", "") for m in models]
                        endpoints_health.append(
                            {
                                "name": endpoint.name,
                                "url": endpoint.url,
                                "status": "healthy",
                                "vision_model": endpoint.vision_model,
                                "text_model": endpoint.text_model,
                                "available_models": model_names,
                            }
                        )
                        continue

                    endpoints_health.append({"name": endpoint.name, "status": "unhealthy", "error": f"HTTP {response.status_code}"})
            except Exception as e:
                endpoints_health.append(
                    {
                        "name": endpoint.name,
                        "url": endpoint.url,
                        "status": "unhealthy",
                        "error": str(e),
                    }
                )

        # Overall status is healthy if at least one endpoint is healthy
        any_healthy = any(ep["status"] == "healthy" for ep in endpoints_health)
        return {
            "status": "healthy" if any_healthy else "unhealthy",
            "endpoints": endpoints_health,
        }

    async def generate_text(
        self,
        prompt: str,
        system_prompt: str | None = None,
        return_metadata: bool = False,
        max_tokens: int | None = None,
    ) -> str | TextGenerationResult:
        token_budget = min(self.settings.ai_max_tokens, max_tokens) if max_tokens else self.settings.ai_max_tokens
        if self.settings.ai_provider == "ollama":
            from app.services.ollama_service import (
                OllamaError,
                OllamaMessage,
                get_ollama_client,
            )

            chat: list[OllamaMessage] = []
            if system_prompt:
                chat.append(OllamaMessage(role="system", content=system_prompt))
            chat.append(OllamaMessage(role="user", content=prompt))
            try:
                result = await get_ollama_client().chat(
                    chat, temperature=0.4, max_tokens=token_budget
                )
            except OllamaError as exc:
                raise AIUnusableResponseError(f"{exc.code}: {exc}") from exc
            self._last_usage_tokens = (result.prompt_tokens, result.output_tokens)
            if return_metadata:
                return TextGenerationResult(
                    content=result.text, model=result.model, endpoint="ollama"
                )
            return result.text
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        last_error = None

        for endpoint in self._endpoints:
            logger.info(f"Trying text generation via {endpoint.name}")

            use_reasoning_effort = bool(self.settings.ai_reasoning_effort)
            current_reasoning_effort = self.settings.ai_reasoning_effort
            token_parameter = "max_tokens"
            token_fallback_attempted = False

            async with httpx.AsyncClient(timeout=self.timeout, follow_redirects=True) as client:
                # Reserve at most one extra slot for a provider capability fallback; it
                # should not consume one of the configured transient retry attempts.
                for attempt in range(self.settings.ai_max_retries + 1):
                    if attempt >= self.settings.ai_max_retries and not token_fallback_attempted:
                        break
                    try:
                        request_body = {
                            "model": endpoint.text_model,
                            "messages": messages,
                            "stream": False,
                            "temperature": 0.4,
                            token_parameter: token_budget,
                        }
                        if use_reasoning_effort and current_reasoning_effort:
                            request_body["reasoning_effort"] = current_reasoning_effort

                        await rate_limit_ai_request(self.user_id, "text")
                        response = await client.post(
                            f"{endpoint.url}/chat/completions",
                            headers=self._get_headers(),
                            json=request_body,
                        )
                        response.raise_for_status()

                        data = _response_body(response)
                        provider_error = _provider_error_message(data)
                        if provider_error is not None:
                            if use_reasoning_effort and _message_rejects_reasoning_effort(
                                provider_error
                            ):
                                logger.warning(
                                    f"{endpoint.name} rejected reasoning_effort, "
                                    f"retrying without it: {provider_error}"
                                )
                                use_reasoning_effort = False
                                continue
                            raise _AIProviderResponseError(provider_error)
                        choice = _first_choice(data)
                        used_model = data.get("model", endpoint.text_model)
                        message = choice["message"]
                        content = message.get("content")

                        empty_error = _empty_response_error(
                            choice, endpoint.name, used_model, token_budget
                        )
                        if empty_error is not None:
                            last_error = empty_error
                            logger.warning(str(last_error))
                            action = _empty_response_action(
                                choice, use_reasoning_effort and current_reasoning_effort != "none"
                            )
                            if action == "lower_reasoning":
                                logger.info(
                                    f"Retrying text generation via {endpoint.name} with "
                                    "reasoning_effort='none' to prevent truncation"
                                )
                                current_reasoning_effort = "none"
                                continue
                            if action == "next_endpoint":
                                break
                            if attempt < self.settings.ai_max_retries - 1:
                                continue
                            break

                        logger.info(
                            f"Text generation successful via {endpoint.name} (model: {used_model})"
                        )

                        if return_metadata:
                            return TextGenerationResult(
                                content=content,
                                model=used_model,
                                endpoint=endpoint.name,
                            )
                        return content

                    except _AIProviderResponseError as e:
                        last_error = e
                        logger.warning(f"Provider error from {endpoint.name}: {e}")
                        if attempt < self.settings.ai_max_retries - 1:
                            continue
                    except httpx.HTTPStatusError as e:
                        replacement = _replacement_token_parameter(e.response)
                        if replacement and not token_fallback_attempted:
                            logger.warning(
                                f"{endpoint.name} rejected {token_parameter} for text generation, "
                                f"retrying with {replacement}"
                            )
                            token_parameter = replacement
                            token_fallback_attempted = True
                            continue
                        if use_reasoning_effort and _response_rejects_reasoning_effort(e.response):
                            logger.warning(
                                f"{endpoint.name} rejected reasoning_effort, retrying without it: {e}"
                            )
                            use_reasoning_effort = False
                            continue
                        last_error = e
                        logger.warning(f"HTTP error from {endpoint.name}: {e}")
                        if attempt < self.settings.ai_max_retries - 1:
                            continue
                    except httpx.RequestError as e:
                        last_error = e
                        logger.warning(f"Request error from {endpoint.name}: {e}")
                        if attempt < self.settings.ai_max_retries - 1:
                            continue

        if last_error:
            raise last_error
        raise RuntimeError("Failed to generate text - no endpoints available")


class AIResponseTruncatedError(Coded, RuntimeError):
    """Raised when a model's response was cut off before it produced any output content.

    Reasoning-capable models (e.g. Qwen3, DeepSeek-R1) return their chain-of-thought in a
    separate ``reasoning_content`` field, distinct from ``content``. If that reasoning
    consumes the entire completion token budget, the API reports ``finish_reason ==
    "length"`` with an empty ``content`` string. Downstream JSON parsing of an empty
    string then fails with an unhelpful message, which used to get swallowed into a
    generic "AI service is not available" error even though the endpoint responded
    successfully. This error preserves the real cause so callers can surface it.

    ``retryable`` is False for a length cutoff, because the same request under the same token
    budget is cut off again, so the tagging worker fails the job instead of rerunning it.
    """

    code = "AI_RESPONSE_EMPTY"

    def __init__(self, message: str, *, retryable: bool = True, max_tokens: int = 0):
        super().__init__(message, max_tokens=max_tokens)
        self.retryable = retryable
        self.max_tokens = max_tokens


def repeats_identically(error: BaseException | None) -> bool:
    return isinstance(error, AIResponseTruncatedError) and not error.retryable


def _reasoning_text(message: dict) -> str | None:
    return message.get("reasoning_content") or message.get("reasoning")


def _empty_response_action(
    choice: dict, can_lower_reasoning: bool
) -> Literal["lower_reasoning", "next_endpoint", "retry"]:
    # Dropping straight to no reasoning avoids replaying the same truncated request, which
    # is what turned a single slow call into a multi-minute hang. A length cutoff with
    # reasoning already at its floor is deterministic, so retrying only multiplies the wait;
    # any other empty response can be transient and keeps the normal retry budget.
    if can_lower_reasoning and _reasoning_text(choice["message"]):
        return "lower_reasoning"
    if choice.get("finish_reason") == "length":
        return "next_endpoint"
    return "retry"


def _empty_response_error(
    choice: dict, endpoint_name: str, used_model: str, max_tokens: int
) -> AIResponseTruncatedError | None:
    message = choice["message"]
    content = message.get("content")
    if content and content.strip():
        return None

    finish_reason = choice.get("finish_reason")
    reasoning = _reasoning_text(message)
    if finish_reason == "length" and reasoning:
        detail = (
            "its reasoning/thinking output consumed the entire "
            "completion token budget before it produced a response"
        )
    elif finish_reason == "length":
        detail = "the response was cut off before any content was generated"
    else:
        detail = f"finish_reason={finish_reason!r}"

    return AIResponseTruncatedError(
        f"{endpoint_name} (model: {used_model}) returned an empty response: {detail}. "
        f"Try raising AI_MAX_TOKENS (currently {max_tokens}) or disabling extended "
        "thinking/reasoning mode for this model.",
        retryable=finish_reason != "length",
        max_tokens=max_tokens,
    )


class AIDisabledError(RuntimeError):
    """Raised when an internal AI client is requested while that capability is off."""


def require_internal_ai(capability: Literal["vision", "text"]) -> None:
    """Raise AIDisabledError if the given internal-AI capability is disabled.

    Call before constructing AIService directly so deferred work never builds a
    client or reaches a provider.
    """
    settings = get_settings()
    enabled = (
        settings.effective_ai_vision_enabled
        if capability == "vision"
        else settings.effective_ai_text_enabled
    )
    if not enabled:
        raise AIDisabledError(
            f"Internal AI {capability} is disabled "
            f"(AI_INTERNAL_ENABLED / AI_{capability.upper()}_ENABLED=false). "
            "Defer this work to an external agent."
        )


# Singleton instance
_ai_service: AIService | None = None


def get_ai_service() -> AIService:
    """Return the shared AIService, or raise AIDisabledError if internal AI is off."""
    if not get_settings().ai_enabled:
        raise AIDisabledError("Internal AI is disabled; defer to an external agent.")
    global _ai_service
    if _ai_service is None:
        _ai_service = AIService()
    return _ai_service
