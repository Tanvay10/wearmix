import logging
from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from app.utils.redis_url import parse_redis_url

logger = logging.getLogger(__name__)

DEFAULT_SECRET_KEY = "change-me-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        env_ignore_empty=True,
        hide_input_in_errors=True,
    )

    # Application
    app_name: str = "Wearmix"
    debug: bool = False
    secret_key: str = Field(default=DEFAULT_SECRET_KEY)
    studio_disabled: bool = False
    app_url: str = Field(default="http://localhost:3000")
    beta_registration_enabled: bool = False
    beta_capacity: int = Field(default=500, ge=1, le=10000)
    beta_admin_user_ids: str = ""
    beta_frontend_url: str = "https://wearmix.vercel.app"

    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    @field_validator("log_level", mode="before")
    @classmethod
    def uppercase_log_level(cls, v: object) -> object:
        return v.upper() if isinstance(v, str) else v

    @field_validator("app_url")
    @classmethod
    def strip_app_url_trailing_slash(cls, v: str) -> str:
        return v.rstrip("/")

    # How many reverse proxies in front of the API append to X-Forwarded-For. The client IP that
    # rate limits key on is that many entries from the right, because everything further left is
    # whatever the client sent. 0 ignores the header and uses the socket peer. Counting too few
    # only merges clients into one bucket; counting too many lets a client pick its own key.
    trusted_proxy_count: int = Field(default=0, ge=0)

    # CORS
    cors_origins: list[str] = Field(default=["http://localhost:3000", "http://localhost:8081"])

    # Database
    database_url: PostgresDsn = Field(
        default="postgresql+asyncpg://wardrobe:wardrobe@localhost:5432/wardrobe"
    )
    database_echo: bool = False
    database_pool_size: int = Field(default=5, ge=1)
    database_max_overflow: int = Field(default=5, ge=0)

    # Redis
    redis_url: str = Field(default="redis://localhost:6379/0")

    # Cloudinary is opt-in so existing local image stores continue working until
    # assets have been migrated and the frontend upload flow is switched over.
    image_storage_provider: Literal["local", "cloudinary"] = "local"
    cloudinary_cloud_name: str | None = None
    cloudinary_api_key: str | None = None
    cloudinary_api_secret: str | None = None
    cloudinary_upload_max_bytes: int = Field(default=20 * 1024 * 1024, ge=1)
    storage_cleanup_grace_hours: int = Field(default=24, ge=1)

    @field_validator("redis_url")
    @classmethod
    def validate_redis_url(cls, value: str) -> str:
        value = value.strip()
        parse_redis_url(value)
        return value

    # Authentication is email/password only (see app/api/auth.py).

    # AI capability switches.
    # ai_internal_enabled is the master switch; ai_vision_enabled / ai_text_enabled
    # inherit it when left unset (None). Defaults preserve current behavior
    # (internal AI on). When a capability is disabled, no AI client is constructed
    # for it and the corresponding work is deferred to an external agent.
    ai_internal_enabled: bool = Field(default=True)
    ai_vision_enabled: bool | None = Field(default=None)
    ai_text_enabled: bool | None = Field(default=None)
    # Unset follows internal AI; true keeps the AI UI for an external agent that
    # authors suggestions and pairings while internal AI is off.
    ai_ui_enabled: bool | None = Field(default=None)

    # AI Service. Hosted providers are explicit; local endpoints remain available
    # through the OpenAI-compatible adapter; hosted providers use their native API.
    ai_provider: Literal["openai_compatible", "gemini"] = "gemini"
    ai_base_url: str = Field(default="")
    ai_api_key: str | None = Field(default=None)
    gemini_api_key: str | None = Field(default=None)
    gemini_api_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_paid_tier_confirmed: bool = False
    gemini_allow_free_dev: bool = False
    ai_monthly_budget_inr: float = Field(default=500, ge=0)
    # Per-user AI allowance: one free use, then each verified friend signup
    # (via the user's referral code) grants more uses. See services/ai_quota.py.
    ai_free_uses: int = Field(default=1, ge=0)
    ai_uses_per_referral: int = Field(default=5, ge=0)
    ai_openai_compatible_estimate_per_request_inr: float = Field(default=1.0, ge=0)
    ai_usd_to_inr: float = Field(default=92.5, gt=0)
    gemini_input_usd_per_million: float = Field(default=0.10, ge=0)
    gemini_output_usd_per_million: float = Field(default=0.40, ge=0)
    ai_usage_admin_user_ids: str = ""
    ai_budget_alert_thresholds: str = "50,80,100"
    ai_usage_alert_webhook_url: str | None = None
    ai_circuit_breaker_failures: int = Field(default=5, ge=1)
    ai_circuit_breaker_seconds: int = Field(default=300, ge=1)
    garment_detector_provider: Literal["gemini", "local", "rfdetr", "disabled"] = "gemini"

    @field_validator("garment_detector_provider", mode="before")
    @classmethod
    def normalize_garment_detector(cls, v: object) -> object:
        # Deployments can briefly set an env value the running image does not
        # know yet (that crashed every worker at import once). Unknown values
        # degrade to the Gemini default with a loud warning instead.
        if v is None:
            return v
        value = str(v).strip().lower()
        if value in ("gemini", "local", "rfdetr", "disabled"):
            return value
        logger.warning("Unknown GARMENT_DETECTOR_PROVIDER=%r; falling back to gemini", v)
        return "gemini"
    rfdetr_checkpoint_path: str | None = None
    rfdetr_class_names: str = ""
    openclip_enabled: bool = False
    openclip_model: str = "ViT-B-32"
    openclip_checkpoint_path: str | None = None
    openclip_weights_license_confirmed: bool = False
    # Local pose model for composite try-on placement (empty = bundled default).
    outfit_recommendation_mode: Literal["local", "gemini"] = "gemini"
    pairing_recommendation_mode: Literal["local", "gemini"] = "gemini"
    ai_vision_model: str = Field(default="gemini-3.5-flash-lite")
    ai_text_model: str = Field(default="gemini-3.5-flash-lite")
    ai_vision_max_side: int = Field(default=448, ge=256, le=1024)
    # Tagging identifies one main garment, so a smaller image is enough there;
    # detection (finding every garment) keeps the larger vision size.
    ai_tagging_max_side: int = Field(default=384, ge=224, le=1024)
    ai_vision_jpeg_quality: int = Field(default=76, ge=40, le=90)
    ai_daily_text_request_limit: int = Field(default=20, ge=0)
    ai_daily_vision_request_limit: int = Field(default=80, ge=0)
    ai_daily_image_request_limit: int = Field(default=5, ge=0)
    ai_global_daily_text_request_limit: int = Field(default=200, ge=0)
    ai_global_daily_vision_request_limit: int = Field(default=500, ge=0)
    ai_global_daily_image_request_limit: int = Field(default=15, ge=0)
    ai_max_endpoints_per_request: int = Field(default=2, ge=1, le=5)
    ai_max_items_in_prompt: int = Field(default=60, ge=10, le=200)
    ai_timeout: int = Field(default=120)
    ai_max_retries: int = Field(default=1, ge=0, le=5)
    ai_max_tokens: int = Field(default=1600, ge=128, le=8192)
    ai_reasoning_effort: str | None = Field(default="none")
    # Gemini thinking level for classification/JSON extraction ("minimal"
    # keeps cost and latency down; None omits the parameter entirely).
    gemini_thinking_level: str | None = Field(default="minimal")
    # One bounded Gemini verification call (plus the client's single retry)
    # is allowed ONLY when local segmentation checks already failed.
    garment_verification_enabled: bool = Field(default=True)

    @field_validator("ai_reasoning_effort", mode="before")
    @classmethod
    def normalize_reasoning_effort(cls, v: str | None) -> str | None:
        if v is None:
            return None
        if isinstance(v, str):
            v_clean = v.strip().lower()
            if not v_clean:
                return None
            if v_clean in ("false", "off", "disabled", "0"):
                return "none"
            return v_clean
        return v

    # arq max_jobs for the tagging worker, and deliberately the only AI
    # concurrency bound: excess jobs wait in Redis, where no clock runs. An
    # in-process gate (a semaphore in ai_service.py) must not be reintroduced,
    # because a job parked on it keeps burning _tagging_call_budget and arq's
    # job_timeout, so a slow local model still cascades into timeouts. Default 1
    # because a local or hosted service may process requests serially and N in flight
    # multiplies each request's observed latency by N against AI_TIMEOUT.
    ai_tagging_concurrency: int = Field(default=1, ge=1)
    # Floor matches arq's own max retry_delay_seconds (tagging.py), so a manual
    # retry is never permitted inside a spacing window arq already exhausted.
    ai_retry_cooldown_seconds: int = Field(default=120, ge=0)
    worker_cron_jobs_enabled: bool = True

    # Weather
    openmeteo_url: str = Field(default="https://api.open-meteo.com/v1")
    geocoding_user_agent: str | None = Field(default=None)

    # Notifications - default ntfy channel (used when user has none configured)
    ntfy_server: str | None = None
    ntfy_token: str | None = None
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_use_tls: bool = True
    smtp_from_name: str = "Wearmix"
    smtp_from_email: str | None = None
    # When set, email is sent via the Mailtrap HTTP API (send.api.mailtrap.io)
    # instead of SMTP — the same service/payload as the JS `mailtrap` client.
    mailtrap_api_key: str | None = None
    # Storage
    storage_path: str = Field(default="/data/wardrobe")
    max_upload_size_mb: int = Field(default=50, ge=1)
    max_bulk_upload_count: int = Field(default=20)
    # Byte size is a poor proxy for decode cost: a 3.8MB JPEG can be 108MP,
    # which needs ~324MB per full-resolution RGB buffer and several exist at
    # once while variants are generated. JPEGs are drafted down before this
    # ceiling is applied, so in practice it only rejects formats Pillow cannot
    # scale during decode (PNG, WebP) and JPEGs still absurd after an 8x draft.
    max_image_megapixels: float = Field(default=50.0, gt=0)

    # Concurrency for the arq:images worker (rotation, background removal).
    # Kept at 1 by default for the same reason as ai_tagging_concurrency: the
    # smallest supported deployment is a Pi, and image jobs hold full-resolution
    # buffers per concurrent job.
    image_worker_concurrency: int = Field(default=1, ge=1)
    image_job_timeout: int = Field(default=300, ge=1)

    # How many items one bulk action touches per request. Uploads have always
    # been capped; select_all was not, so a bulk action over a whole wardrobe
    # ran unbounded work in a single request. A select_all larger than this is
    # walked in batches via the response cursor rather than rejected.
    max_bulk_action_count: int = Field(default=200, ge=1)

    # Background removal: local rembg only (no hosted/paid provider).
    bg_removal_model: str = Field(default="u2netp")  # rembg model name

    # Clothing-specific human parsing (SCHP ONNX). Disabled by default: it
    # loads the ONNX model into the image worker only, and must be a
    # deliberate deployment choice on small instances. When enabled, garment
    # masks come from parsing classes (dress, upper-clothes, pants, shoes…)
    # fenced by the Gemini polygon/box; the background provider is then only
    # a fallback, never the garment separator.
    human_parsing_enabled: bool = Field(default=False)
    # SCHP ONNX ATR-18 is the only parsing provider (operator-supplied
    # weights — see services/human_parsing.py for licence notes). "local"
    # is accepted as an alias; unknown legacy values fall back to SCHP.
    human_parsing_provider: str = Field(default="schp")
    human_parsing_max_side: int = Field(default=512, ge=128, le=1024)
    # SCHP is a full-person parser. On a tight garment crop it mislabels hands
    # holding a phone as the garment, or finds nothing for a worn hat. Parsing
    # a window this many times larger than the detection box keeps the body
    # context; labels are mapped back to the garment crop afterwards. 1.0 keeps
    # the tight-crop behaviour.
    human_parsing_context_scale: float = Field(default=1.0, ge=1.0, le=6.0)
    human_parser_model_path: str = Field(default="")  # LOCAL SCHP ONNX weights (operator-supplied)

    # Product images: "local" registers the existing normalized preview
    # instantly (free); "meta_image" re-renders the cutout as a studio product
    # photo with Meta's Muse Image model on explicit user request (paid, per
    # image); anything else is disabled. Caps of 0 mean unlimited local
    # processing; a paid provider also reserves against the AI budget.
    product_image_provider: str = Field(default="local")  # "local" | "meta_image" | "disabled"
    gemini_image_model: str = Field(default="disabled")  # legacy name; unused
    product_image_estimate_inr: float = Field(default=0.0, ge=0)
    max_product_images_per_user_per_month: int = Field(default=0, ge=0)
    max_product_images_global_per_day: int = Field(default=0, ge=0)
    # Run the hosted product-photo provider right after a split extraction so
    # the split cards come back as e-commerce images. Each garment is one paid
    # image; the shared AI budget and the caps above still apply.
    product_image_autogenerate_on_split: bool = False

    # Meta Model API (OpenAI-compatible Images API at /v1). Muse Image bills
    # per generated image; the INR estimate converts at ai_usd_to_inr.
    meta_api_key: str | None = None
    meta_api_base_url: str = "https://api.meta.ai/v1"
    meta_image_model: str = "muse-image-2.0"
    meta_image_usd_per_image: float = Field(default=0.01, ge=0)
    meta_image_timeout: int = Field(default=120, ge=1)

    # Catalogue enhancement runs locally on CPU. "classical" applies
    # edge-aware alpha matting, white-fringe decontamination and masked
    # sharpening; "onnx" additionally runs an optional ESRGAN-class
    # super-resolution model from CATALOGUE_SR_MODEL_PATH when present;
    # "off" disables the stage. Unknown values degrade to "classical".
    catalogue_enhance_provider: str = Field(default="classical")
    catalogue_sr_model_path: str = Field(default="")
    catalogue_sr_max_input: int = Field(default=512, ge=128, le=1024)
    catalogue_sharpen: float = Field(default=0.35, ge=0, le=2)

    # Operator-supplied authorized product catalogue (JSON list). Empty = shopping disabled.
    shopping_catalogue_path: str = Field(default="")

    # Local-first processing flags (informational; product images are
    # produced locally by segmentation+normalization, never by generation).
    image_processing_mode: str = Field(default="local")
    image_generation_enabled: bool = Field(default=False)



    @property
    def effective_ai_vision_enabled(self) -> bool:
        """Whether internal vision (auto-tagging) is active.

        vision = ai_internal_enabled AND ai_vision_enabled, where ai_vision_enabled
        inherits the master switch when unset (None).
        """
        if not self.ai_internal_enabled:
            return False
        return True if self.ai_vision_enabled is None else self.ai_vision_enabled

    @property
    def effective_ai_text_enabled(self) -> bool:
        """Whether internal text (suggestions/pairings) is active.

        text = ai_internal_enabled AND ai_text_enabled, where ai_text_enabled
        inherits the master switch when unset (None).
        """
        if not self.ai_internal_enabled:
            return False
        return True if self.ai_text_enabled is None else self.ai_text_enabled

    @property
    def effective_gemini_api_key(self) -> str | None:
        return self.gemini_api_key

    @property
    def effective_gemini_enabled(self) -> bool:
        # Free-tier user photos may be used to improve Google's products. Require
        # explicit paid/privacy confirmation before production images are sent.
        return bool(
            self.effective_gemini_api_key
            and (self.gemini_paid_tier_confirmed or (self.debug and self.gemini_allow_free_dev))
        )

    @property
    def gemini_free_dev_enabled(self) -> bool:
        return bool(self.debug and self.gemini_allow_free_dev and not self.gemini_paid_tier_confirmed)

    @property
    def ai_enabled(self) -> bool:
        """True if any internal AI capability is active."""
        return self.effective_ai_vision_enabled or self.effective_ai_text_enabled

    @property
    def effective_ai_ui_enabled(self) -> bool:
        return self.ai_enabled if self.ai_ui_enabled is None else self.ai_ui_enabled

    @property
    def dev_mode(self) -> bool:
        # Debug conveniences only (docs endpoints, default-secret tolerance);
        # sign-in always requires a real email/password account.
        return self.debug

    def validate_security(self) -> str | None:
        if self.secret_key == DEFAULT_SECRET_KEY and not self.debug:
            raise RuntimeError(
                "SECRET_KEY is still the default value. Set a secure SECRET_KEY; the default "
                "is accepted only in DEBUG mode."
            )
        return None

    def app_link(self, path: str = "") -> str:
        return f"{self.app_url}/{path.lstrip('/')}"

    def get_geocoding_user_agent(self) -> str:
        return self.geocoding_user_agent or "Wearmix/1.0"


@lru_cache
def get_settings() -> Settings:
    return Settings()
