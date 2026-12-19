# Wearmix production deployment (Vercel + EC2)

This deploys the Next.js frontend on Vercel and FastAPI, PostgreSQL, Redis, workers and Nginx on Ubuntu 24.04 EC2. The API domain is assumed to be `api.example.com`; replace it with your domain. The initial EC2 setup uses one API process and one process per existing worker queue, all with conservative concurrency. No GPU is required.

## 1. Provision EC2 and DNS

Create an Ubuntu 24.04 LTS EC2 instance with 4 vCPU, 16 GiB RAM and at least 50 GiB gp3 storage. Allocate an Elastic IP and point an `A` record such as `api.example.com` to it.

Security group inbound rules:

- TCP 22 from your fixed administrator IP only.
- TCP 80 from `0.0.0.0/0` and `::/0` for HTTP and ACME validation.
- TCP 443 from `0.0.0.0/0` and `::/0` for HTTPS.

Do not open 5432, 6379, or 8000 to the internet. Restrict outbound access only if the instance can still reach package registries, Cloudinary, configured AI providers and email/SMTP services.

## 2. Install Docker on Ubuntu 24.04

SSH to the instance, then run:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo \"$VERSION_CODENAME\") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"
newgrp docker
docker version
docker compose version
```

## 3. Get the project and create production configuration

Use your private Git URL; do not put credentials in the URL or commit `.env`:

```bash
sudo mkdir -p /opt/wearmix
sudo chown "$USER":"$USER" /opt/wearmix
git clone <YOUR_PRIVATE_GIT_URL> /opt/wearmix
cd /opt/wearmix
cp .env.example .env
chmod 600 .env
```

Generate strong independent secrets and edit `.env`:

```bash
openssl rand -hex 32
openssl rand -hex 32
nano .env
```

Set at minimum:

```dotenv
APP_ENV=production
DEBUG=false
POSTGRES_USER=wearmix
POSTGRES_PASSWORD=<unique-long-random-password>
POSTGRES_DB=wearmix
SECRET_KEY=<first-random-value>
NEXTAUTH_SECRET=<second-random-value>
APP_URL=https://your-vercel-domain.example
FRONTEND_URL=https://your-vercel-domain.example
CORS_ORIGINS=["https://your-vercel-domain.example"]
API_DOMAIN=api.example.com
STORAGE_PATH=/data/uploads
DATABASE_POOL_SIZE=3
DATABASE_MAX_OVERFLOW=2
IMAGE_WORKER_CONCURRENCY=1
AI_TAGGING_CONCURRENCY=1
```

`API_DOMAIN` must be an uncommented entry in `/opt/wearmix/.env` and must contain
only the API hostname (for example `api.example.com`, not `https://api.example.com`).
Before running Compose, verify it is present:

```bash
grep '^API_DOMAIN=' .env
```

If this prints nothing, edit `.env` and add or uncomment `API_DOMAIN=api.example.com`
using the DNS name pointed at this EC2 instance. Compose intentionally stops if it is missing.

Authentication is email/password only (login + signup pages, email
verification via SMTP). Before production set `GEMINI_API_KEY` and
`GEMINI_PAID_TIER_CONFIRMED=true` for AI features, plus `SMTP_HOST`, `SMTP_PORT`,
`SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM_EMAIL` so verification emails can be
sent. Keep all secrets out of Vercel's `NEXT_PUBLIC_*` variables.

Cloudinary is optional until configured. To enable signed uploads, set `IMAGE_STORAGE_PROVIDER=cloudinary`, `CLOUDINARY_CLOUD_NAME`, `CLOUDINARY_API_KEY`, and `CLOUDINARY_API_SECRET`. The API secret stays in EC2 `.env`. Cloudinary signed uploads use user-scoped authenticated assets. Existing local wardrobe uploads continue working until the frontend and processing pipeline are migrated.

## 4. Issue the initial TLS certificate

Install Certbot and issue the first certificate before starting the TLS-enabled Nginx container:

```bash
sudo apt-get install -y certbot
sudo certbot certonly --standalone --agree-tos --no-eff-email --email you@example.com -d api.example.com
```

Confirm `/etc/letsencrypt/live/api.example.com/fullchain.pem` and `privkey.pem` exist. TCP port 80 must reach this EC2 instance and be free during issuance.

## 5. Build and start EC2 services

```bash
cd /opt/wearmix
docker compose -f docker-compose.ec2.yml config --quiet
docker compose -f docker-compose.ec2.yml build
docker compose -f docker-compose.ec2.yml up -d postgres redis
docker compose -f docker-compose.ec2.yml run --rm backend alembic upgrade head
docker compose -f docker-compose.ec2.yml up -d
docker compose -f docker-compose.ec2.yml ps
```

Nginx terminates TLS and proxies `/api/` to FastAPI. PostgreSQL and Redis are only reachable on the private Compose network. The Next.js frontend is intentionally not run on EC2. The background `worker` (tagging/detection + recovery-sweep cron) and `image-worker` (extraction/background jobs) services start with the default `up -d`. They must never be profile-gated or stopped: without them, uploads stay `processing` forever (the backend still accepts work). To verify, `docker compose -f docker-compose.ec2.yml ps` must show both `worker` and `image-worker` as Up, and `logs image-worker` should show `Starting worker for 3 functions: rotate_item_image_job, remove_item_background_job, extract_garment_cutout_job`.

EC2 enables the tagging worker's recurring cron jobs by default (`WORKER_CRON_JOBS_ENABLED=true`), including stale-item recovery and deferred-storage cleanup. Keep it enabled in production.

Background removal runs through one configured provider — never both, and never silently switched on failure. The preferred local option is rembg (`BACKGROUND_REMOVAL_PROVIDER=rembg`, `BG_REMOVAL_MODEL=u2netp`): the image worker builds one ONNX session at startup and downloads the model into the persistent `rembg_models` volume (`/opt/rembg/models`) only when missing, so restarts reuse it. The hosted ClearBackdrop API remains available with `BACKGROUND_REMOVAL_PROVIDER=clearbackdrop` plus `CLEARBACKDROP_API_KEY` / `CLEARBACKDROP_MODEL=fast` / `CLEARBACKDROP_TIMEOUT=60`. Garment separation comes from clothing-specific human parsing (SegFormer, `HUMAN_PARSING_ENABLED=true`, image-worker only) fenced by the Gemini polygon/box; the background provider only cleans residual background inside that region and is skipped entirely when parsing succeeds. Parsing needs INSTALL_HUMAN_PARSING=true at image-worker build time and roughly 1.1GB of worker RAM — EC2/prod composes default it on with the FASHN parser (finer garment classes, ~1.4GB peak RSS — benchmarked against SegFormer B2 which remains the base-compose default); set HUMAN_PARSING_ENABLED=false (and BACKGROUND_REMOVAL_PROVIDER=clearbackdrop) on a true 1GB host. AI product photography (`PRODUCT_IMAGE_PROVIDER=gemini`) is a separate, explicit user action on the garment detail screen — never automatic — bounded by `MAX_PRODUCT_IMAGES_PER_USER_PER_MONTH` / `MAX_PRODUCT_IMAGES_GLOBAL_PER_DAY` and the shared monthly AI budget; the generated photo only becomes the wardrobe display image when the user activates it.


Garment parsing on EC2 runs the SCHP ATR-18 ONNX model (HUMAN_PARSING_STACK=onnx, HUMAN_PARSING_PROVIDER=schp) on onnxruntime only — no PyTorch in the production image. Download the INT8 weights once into the persistent volume:

    docker compose -f docker-compose.ec2.yml run --rm --entrypoint sh image-worker -c \
      "huggingface-cli download pirocheto/schp-atr-18 onnx/schp-atr-18-int8-static.onnx --local-dir /opt/rembg/models/schp"

Set HUMAN_PARSER_MODEL_PATH=/opt/rembg/models/schp/schp-atr-18-int8-static.onnx (default points at the flat file name). EMBEDDING_PROVIDER=disabled on EC2: Discover shows its empty state.

Optional manual disk cleanup before a rebuild (never run automatically; never touches volumes or user data):

    docker builder prune -f      # build cache only
    docker image prune -f        # dangling images only

Then build one image at a time: docker compose -f docker-compose.ec2.yml build image-worker.

Licence caution: SCHP source code is MIT (Peike Li, 2020), but the ATR training dataset is academic and the pirocheto checkpoint packaging does not itself grant commercial rights. Verify the checkpoint and dataset terms before commercial deployment.


## Local AI (Ollama)

AI inference runs in the `ollama` service (private compose network, no published ports; weights persist in the `ollama_data` volume). Pull the model once after the first start:

    docker compose -f docker-compose.ec2.yml up -d ollama
    docker compose -f docker-compose.ec2.yml exec ollama ollama pull qwen3-vl:2b

Configuration: AI_PROVIDER=ollama, OLLAMA_BASE_URL=http://ollama:11434, OLLAMA_MODEL=qwen3-vl:2b, OLLAMA_TIMEOUT=180, OLLAMA_NUM_PARALLEL=1, OLLAMA_KEEP_ALIVE=5m, OLLAMA_CONTEXT_LENGTH=4096, OLLAMA_MAX_RETRIES=1. qwen3-vl:2b on 2 vCPUs is slow (tens of seconds per photo) and its structured output must be validated; it is CPU-only by design. The legacy Gemini/OpenAI-compatible provider code remains for openai_compatible endpoints but is no longer the default.

## 6. Configure Vercel

Import the `frontend/` directory as the Vercel project root. Set:

- `BACKEND_URL=https://api.example.com` (server-side Next.js proxy target).
- `NEXTAUTH_URL=https://your-vercel-domain.example`.
- `NEXTAUTH_SECRET` to the same value configured on EC2 where the application requires matching session signing.

Do not set a browser-visible API secret. Deploy, then add the final Vercel production domain to EC2 `CORS_ORIGINS` and restart the backend. The app's same-origin `/api/v1` route forwards to `BACKEND_URL`, so browser calls do not need a hardcoded EC2 IP.

## 7. Verify service health and logs

```bash
curl --fail https://api.example.com/api/v1/health
curl --fail https://api.example.com/api/v1/health/ready
docker compose -f docker-compose.ec2.yml logs --tail=150 backend worker image-worker nginx
```

Run migrations before serving a new release. Check worker logs for Redis connection and job startup messages. Use the readiness endpoint for dependency health; `/api/v1/health` is the liveness endpoint.

## 8. Backups and recovery

Take encrypted, off-instance PostgreSQL backups and test restores. A simple manual dump is:

```bash
docker compose -f docker-compose.ec2.yml exec -T postgres sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > "backup-$(date -u +%Y%m%dT%H%M%SZ).sql"
```

Copy backups to a private S3 bucket with encryption and lifecycle retention; do not keep the only backup on the same EC2 disk. The Compose PostgreSQL volume is persistent but is not itself a backup. Keep local image volume snapshots until all assets have been migrated and validated. Cloudinary deletion is irreversible from this app; retain independent backups for important originals.

## 9. Update and restart

```bash
cd /opt/wearmix
git pull --ff-only
docker compose -f docker-compose.ec2.yml build
docker compose -f docker-compose.ec2.yml run --rm backend alembic upgrade head
docker compose -f docker-compose.ec2.yml up -d
docker compose -f docker-compose.ec2.yml ps
```

Certbot renewal can be scheduled on the host. After a successful renewal, reload Nginx:

```bash
sudo certbot renew --quiet && docker compose -f /opt/wearmix/docker-compose.ec2.yml exec nginx nginx -s reload
```

## Resource profile

On a 4 vCPU / 16 GiB EC2 instance, start with one API container, one tagging worker, one image worker, PostgreSQL and Redis. Worker concurrency is set to one for CPU-heavy image work. The database pool defaults to 3 connections plus 2 overflow per Python process; monitor PostgreSQL connections and memory before increasing. Background removal runs on the hosted ClearBackdrop API, so no local inference model is part of the default deployment. Cloudinary removes permanent image storage growth only after the storage adapter rollout is complete.

## Manual setup and implementation boundary

AWS instance/security group, Elastic IP/DNS, Vercel project/domain, SMTP credentials and Cloudinary account/API keys must be configured by an operator. This workspace cannot validate credentials or deploy to those services. The current wardrobe pipeline still accepts multipart uploads and stores processed variants locally. The new signed Cloudinary API tracks user-owned authenticated assets, but converting existing wardrobe CRUD, crop, rotate, background-removal and try-on flows to Cloudinary requires a separate adapter/migration pass; no existing photos are moved or deleted by this deployment increment.
