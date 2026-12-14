# Wearmix AI cost and provider controls

## Provider defaults

Wearmix uses AI_PROVIDER=gemini with Gemini 2.5 Flash-Lite for hosted garment metadata and text. Set GEMINI_API_KEY on the backend only. In production, also set GEMINI_PAID_TIER_CONFIRMED=true; the backend refuses Gemini calls without this explicit confirmation. Free-tier calls are possible only with DEBUG=true and GEMINI_ALLOW_FREE_DEV=true. Use only non-sensitive test images after reviewing Google's data-use terms; Google states that free-tier data may be used to improve its products, while paid-tier data is not used for that purpose.

The alternative AI_PROVIDER=openai_compatible supports configured OpenAI-compatible endpoints. Configure AI_OPENAI_COMPATIBLE_ESTIMATE_PER_REQUEST_INR conservatively: the ledger reserves this amount before each request because arbitrary endpoints do not expose comparable invoice prices. Credentials must remain server-side.

AI_MONTHLY_BUDGET_INR=500 is a shared, application-wide ceiling across hosted metadata calls and virtual try-on. PostgreSQL reserves the estimated cost before a hosted request. Requests are blocked when the budget is reached or the ledger is unavailable. Failed provider calls remain charged at their reservation, since upstream providers can bill requests that fail after acceptance. Estimates are not invoice totals.

Configure AI_BUDGET_ALERT_THRESHOLDS=50,80,100. When AI_USAGE_ALERT_WEBHOOK_URL is set, a JSON event is sent once when each threshold is crossed within the month. The webhook receives only the month, threshold, budget, and aggregate estimated spend; no user photos, prompts, or item metadata. Without a webhook, threshold crossings remain visible through the usage dashboard totals.

Set AI_USAGE_ADMIN_USER_IDS to a comma-separated allowlist of internal account UUIDs. The dashboard is available at /dashboard/admin/ai-usage and the underlying API returns 404 to everyone outside this allowlist. Do not add a general user role or ordinary navigation entry.

Apply migrations before turning hosted AI back on:

    cd backend
    alembic upgrade head

## Reducing recurring inference

Image resize/compression, pHash duplicate checks, exact SHA-256 analysis caching, thumbnail processing, and RF-DETR/OpenCLIP inference use local code. Successful clothing analysis is cached by user ID, canonical image SHA-256, model, locale, and prompt version. A user's cache is never shared with another user's account. Re-analysis of a changed file or prompt version performs a new request.

The optional RF-DETR adapter does not fetch weights. Set GARMENT_DETECTOR_PROVIDER=rfdetr, provide RFDETR_CHECKPOINT_PATH and a matching comma-separated RFDETR_CLASS_NAMES list. Use an apparel-trained checkpoint whose exact weights have been reviewed for commercial use. If labels do not map to a Wearmix category, it returns unknown; users can correct boxes manually. The code path is CPU compatible in principle, but performance and detection accuracy have not been benchmarked on this deployment or checkpoint; keep Gemini enabled or the detector disabled until those measurements are made.

OpenCLIP is opt-in (OPENCLIP_ENABLED=true) and requires local checkpoint weights plus OPENCLIP_WEIGHTS_LICENSE_CONFIRMED=true. Model code licensing does not establish the license or data provenance for downloaded weights. No automatic weight download occurs. backend/requirements-ai-local.txt contains optional packages only; install them in the inference worker image after checking the selected release and hardware support.

Pillow image preparation and the existing rembg integration are local. Background removal is optional and CPU/GPU resource use is controlled by the existing image worker concurrency setting. Outfit and pairing scoring can be kept local; only explanations or metadata that need visual understanding should use Gemini. Do not put image bytes, prompts, or raw model output in usage events.

## Virtual try-on

Try-on is disabled unless AI_IMAGE_GENERATION_ENABLED=true, VIRTUAL_TRYON_PROVIDER is explicitly set, the selected provider key is present, and its limit is non-zero. FASHN requires FASHN_API_KEY and FASHN_MONTHLY_CREDIT_LIMIT; OpenAI try-on additionally requires AI_IMAGE_PROVIDER=openai_compatible and an OpenAI endpoint. The current FASHN adapter uses tryon-v1.6, requires explicit user consent, accepts one garment per request, and uses an async Wearmix job with status polling. There is no automatic provider fallback. Set FASHN_MONTHLY_CREDIT_LIMIT=0 to keep it unavailable. Each output uses one FASHN credit; the API adapter records a configured per-credit estimate before starting. Generated images are downloaded into Wearmix storage, not exposed as a permanent provider URL.

FASHN pricing is published in credits and can change; top-up prices, tax, FX, and payment fees may differ. FASHN_CREDIT_COST_USD and AI_USD_TO_INR are configuration estimates, not an invoice quote. Compatibility scoring and outfit previews remain available without virtual try-on.

## Rollout and measurement

1. Configure a paid Gemini key and paid-tier confirmation, apply the migration, and set a monthly budget and alert recipient.
2. Keep FASHN, RF-DETR and OpenCLIP disabled until keys/weights, license terms and usage limits are reviewed.
3. Run representative images through the real deployment and compare the AI usage dashboard with provider invoices. Adjust estimator settings and thresholds from observed data.
4. Exercise budget rejection, provider timeout, cache-hit, retry, and user-scope behavior in a staging database before production rollout.
5. Keep API errors user-readable and preserve manual editing when a provider is unavailable.

## Model and provider facts checked

- Gemini 2.5 Flash-Lite's published paid tier lists image/text input at $0.10 per million tokens and output (including thinking tokens) at $0.40 per million; its free tier is not an appropriate default for private user photos. See [Google Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing).
- RF-DETR Small code/model family is Apache-2.0 according to its [official FAQ](https://rfdetr.roboflow.com/latest/faq/). A custom fine-tuned checkpoint still needs its own license and data review.
- OpenCLIP's implementation is MIT-licensed ([repository license](https://github.com/mlfoundations/open_clip/blob/main/LICENSE)); this does not grant rights to every pretrained checkpoint.
- FASHN documents tryon-v1.6 as a stable legacy endpoint, one credit per output, a /v1/run submission and /v1/status/{id} polling. It recommends the Agent API for new integrations; Wearmix keeps the single-task v1.6 adapter explicit and configurable. See [FASHN v1.6 docs](https://docs.fashn.ai/api-reference/tryon-v1-6).

No live provider credentials or RF-DETR/OpenCLIP checkpoints are included in this repository, so real external inference, checkpoint licensing, detector accuracy, CPU latency, and invoice reconciliation must be verified in the target deployment before claiming production readiness.
