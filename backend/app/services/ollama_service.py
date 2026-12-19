"""Local Ollama inference client (the default AI backend).

One process-wide client per worker: a single HTTP pool, a bounded concurrency
semaphore (OLLAMA_NUM_PARALLEL), and a load lock so only one request triggers
a cold model load. Every reply is validated and failures are typed; callers
receive structured results and never raw HTTP. Model weights live in the
Ollama container's persistent volume; the endpoint is private to the compose
network (never published).

Typed request/response models mirror the subset of the Ollama HTTP API this
application uses (`POST /api/chat`, `GET /api/ps`, `GET /api/tags`).
"""

from __future__ import annotations

import asyncio
import base64
import json
import logging
import time
from dataclasses import dataclass, field
from io import BytesIO
from typing import Any

import httpx
from PIL import Image

from app.config import get_settings

logger = logging.getLogger(__name__)


class OllamaError(RuntimeError):
    """Typed Ollama failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class OllamaMessage:
    role: str  # "system" | "user" | "assistant"
    content: str
    images: tuple[str, ...] = ()  # base64 JPEG/PNG payloads (no data: prefix)


@dataclass(frozen=True)
class OllamaChatResult:
    text: str
    model: str
    latency_ms: int
    prompt_tokens: int = 0
    output_tokens: int = 0
    done_reason: str | None = None

    def as_metadata(self) -> dict:
        return {
            "provider": "ollama",
            "model": self.model,
            "latency_ms": self.latency_ms,
            "input_tokens": self.prompt_tokens,
            "output_tokens": self.output_tokens,
            "estimated_cost_inr": 0.0,  # local inference has no per-request cost
        }


@dataclass
class _State:
    semaphore: asyncio.Semaphore | None = None
    load_lock: asyncio.Lock | None = None
    loaded: bool = False
    warm: bool = False
    transport: httpx.AsyncBaseTransport | None = None
    extra: dict = field(default_factory=dict)


def _encode_image(image: Image.Image) -> str:
    buf = BytesIO()
    image.convert("RGB").save(buf, format="JPEG", quality=80, optimize=True)
    return base64.b64encode(buf.getvalue()).decode("ascii")


class OllamaClient:
    """Validated local inference with bounded concurrency and one model load."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        model: str | None = None,
        timeout: float | None = None,
        max_retries: int | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ):
        settings = get_settings()
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout = timeout if timeout is not None else settings.ollama_timeout
        self.max_retries = (
            max_retries if max_retries is not None else settings.ollama_max_retries
        )
        self.num_parallel = settings.ollama_num_parallel
        self.keep_alive = settings.ollama_keep_alive
        self.context_length = settings.ollama_context_length
        self._state = _State(transport=transport)

    # -- internal plumbing -------------------------------------------------
    def _semaphore(self) -> asyncio.Semaphore:
        if self._state.semaphore is None:
            self._state.semaphore = asyncio.Semaphore(self.num_parallel)
        return self._state.semaphore

    def _load_lock_obj(self) -> asyncio.Lock:
        if self._state.load_lock is None:
            self._state.load_lock = asyncio.Lock()
        return self._state.load_lock

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            timeout=self.timeout,
            transport=self._state.transport,
            base_url=self.base_url,
        )

    async def ensure_loaded(self) -> None:
        """Load the model once: concurrent first requests share one load.

        Uses /api/ps to check whether the model is already resident, and a
        tiny generate call (num_predict=1) to trigger the load otherwise.
        """
        if self._state.loaded:
            return
        async with self._load_lock_obj():
            if self._state.loaded:
                return
            async with self._client() as client:
                try:
                    response = await client.get("/api/ps")
                    response.raise_for_status()
                    running = [
                        entry.get("name") or entry.get("model")
                        for entry in response.json().get("models", [])
                    ]
                    if not any(name and name.split(":")[0] == self.model.split(":")[0] for name in running):
                        warm = await client.post(
                            "/api/generate",
                            json={
                                "model": self.model,
                                "prompt": "",
                                "keep_alive": self.keep_alive,
                                "options": {"num_predict": 1},
                            },
                        )
                        warm.raise_for_status()
                except httpx.HTTPError as exc:
                    raise OllamaError(
                        "ollama_unavailable", "The local AI service could not be reached"
                    ) from exc
            self._state.loaded = True
            logger.info("Ollama model %s loaded", self.model)

    # -- public API ---------------------------------------------------------
    async def chat(
        self,
        messages: list[OllamaMessage],
        *,
        json_mode: bool = False,
        temperature: float = 0.2,
        max_tokens: int | None = None,
    ) -> OllamaChatResult:
        """Run one chat completion and validate the reply.

        Transient failures (network, 429, 5xx) retry up to max_retries;
        everything else (missing model, bad request) fails immediately.
        """
        if not messages:
            raise OllamaError("ollama_invalid_request", "No messages supplied")
        await self.ensure_loaded()
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {
                    **{"role": message.role, "content": message.content},
                    **({"images": list(message.images)} if message.images else {}),
                }
                for message in messages
            ],
            "stream": False,
            "keep_alive": self.keep_alive,
            "options": {
                "temperature": temperature,
                "num_ctx": self.context_length,
                **({"num_predict": max_tokens} if max_tokens else {}),
            },
        }
        if json_mode:
            payload["format"] = "json"

        last_error: OllamaError | None = None
        async with self._semaphore():
            for attempt in range(self.max_retries + 1):
                started = time.monotonic()
                try:
                    async with self._client() as client:
                        response = await client.post("/api/chat", json=payload)
                except httpx.HTTPError as exc:
                    last_error = OllamaError(
                        "ollama_unavailable", "The local AI service could not be reached"
                    )
                    if attempt < self.max_retries:
                        await asyncio.sleep(1.0 * (2**attempt))
                        continue
                    raise last_error from exc

                latency_ms = round((time.monotonic() - started) * 1000)
                if response.status_code == 404:
                    raise OllamaError(
                        "ollama_model_missing",
                        f"Model {self.model!r} is not available in the local AI service",
                    )
                if response.status_code == 429 or response.status_code >= 500:
                    last_error = OllamaError(
                        "ollama_unavailable",
                        f"The local AI service returned HTTP {response.status_code}",
                    )
                    if attempt < self.max_retries:
                        await asyncio.sleep(1.0 * (2**attempt))
                        continue
                    raise last_error
                if response.status_code != 200:
                    raise OllamaError(
                        "ollama_invalid_request",
                        f"The local AI service returned HTTP {response.status_code}",
                    )

                try:
                    data = response.json()
                    text = data["message"]["content"]
                except (KeyError, TypeError, ValueError) as exc:
                    raise OllamaError(
                        "ollama_invalid_response", "The local AI reply could not be read"
                    ) from exc
                if not isinstance(text, str) or not text.strip():
                    raise OllamaError("ollama_empty_response", "The local AI returned an empty reply")
                result = OllamaChatResult(
                    text=text.strip(),
                    model=str(data.get("model") or self.model),
                    latency_ms=latency_ms,
                    prompt_tokens=int(data.get("prompt_eval_count") or 0),
                    output_tokens=int(data.get("eval_count") or 0),
                    done_reason=data.get("done_reason"),
                )
                logger.info(
                    "ollama inference model=%s latency_ms=%d in_tokens=%d out_tokens=%d",
                    result.model,
                    result.latency_ms,
                    result.prompt_tokens,
                    result.output_tokens,
                )
                return result
        raise last_error or OllamaError("ollama_unavailable", "Local AI request failed")  # pragma: no cover

    async def chat_json(
        self, messages: list[OllamaMessage], *, max_tokens: int | None = None
    ) -> tuple[dict, OllamaChatResult]:
        """Chat in JSON mode and parse the reply; raises on invalid JSON."""
        result = await self.chat(messages, json_mode=True, max_tokens=max_tokens)
        try:
            parsed = json.loads(result.text)
        except json.JSONDecodeError as exc:
            raise OllamaError(
                "ollama_invalid_json", "The local AI did not return valid JSON"
            ) from exc
        if not isinstance(parsed, dict):
            raise OllamaError("ollama_invalid_json", "The local AI JSON is not an object")
        return parsed, result

    async def health(self) -> dict:
        """Reachability + configured model presence (never raises)."""
        try:
            async with self._client() as client:
                response = await client.get("/api/tags")
                response.raise_for_status()
                names = [m.get("name", "") for m in response.json().get("models", [])]
                has_model = any(n.split(":")[0] == self.model.split(":")[0] for n in names)
                return {
                    "status": "healthy" if has_model else "degraded",
                    "endpoints": [
                        {
                            "name": "ollama",
                            "status": "healthy" if has_model else "model_missing",
                            "model": self.model,
                        }
                    ],
                }
        except Exception:  # noqa: BLE001 - health probe never raises
            return {
                "status": "unhealthy",
                "endpoints": [{"name": "ollama", "status": "unhealthy", "model": self.model}],
            }


_client: OllamaClient | None = None
_client_lock: asyncio.Lock | None = None


def get_ollama_client() -> OllamaClient:
    """Process-wide Ollama client (one HTTP config, one semaphore, one load)."""
    global _client, _client_lock
    if _client is None:
        if _client_lock is None:
            _client_lock = asyncio.Lock()
        _client = OllamaClient()
    return _client
