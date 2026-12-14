# Wearmix infrastructure audit

Audit performed 13 December 2026 before the EC2/Vercel deployment changes.

## Existing architecture

- **Frontend:** Next.js 14 App Router. The browser calls the same-origin `/api/v1` proxy; `frontend/app/api/v1/[...path]/route.ts` forwards requests to the runtime `BACKEND_URL`, with `NEXT_PUBLIC_API_URL` retained as a fallback. The Docker deployment builds a frontend container, but it can be omitted when Vercel hosts the frontend.
- **Backend:** FastAPI, Pydantic settings, SQLAlchemy async sessions and Alembic migrations under `backend/`. Authentication supports OIDC, trusted forward-auth, and a development login. API endpoints are grouped under `backend/app/api/`.
- **Database:** PostgreSQL. Wardrobe, outfits, users, image metadata, AI jobs and virtual try-on jobs are represented by SQLAlchemy models and migrations.
- **Queue:** Redis plus `arq`. `worker` handles garment tagging, virtual try-on, scheduled jobs and stale-job recovery. `image-worker` handles rotation and background removal on a separate queue. Jobs already have persisted status, retry handling and frontend polling.
- **Image storage:** `ImageService` writes full, medium and thumbnail variants to `STORAGE_PATH`; rows store relative path strings. API image responses use signed Wearmix image URLs. Workers share a persistent filesystem volume. This is the main migration constraint: image processing and many API handlers currently expect local paths.
- **AI / image pipeline:** uploads are validated and normalized by Pillow, queued for tagging, and can be split into garment crops. Try-on is an asynchronous worker job. Existing API contracts and the local processing pipeline should remain intact during a staged storage migration.
- **Reverse proxy / health:** Nginx configuration exists in `nginx/`; API health and readiness endpoints exist. Compose has PostgreSQL, Redis, backend, frontend, worker, and image-worker services, persistent volumes, dependency health checks, and restart policies.
- **Configuration:** backend settings use environment variables and `.env`; `BACKEND_URL` is the production frontend proxy target. Compose development defaults expose database/Redis ports, so those defaults are unsuitable for public EC2.

## Changes needed for the target deployment

1. Add an EC2 Compose profile with only API, PostgreSQL, Redis, both existing workers, and Nginx. Keep database and Redis on the private Compose network. Use the existing arq queues rather than introducing a second job framework.
2. Add Cloudinary-signed upload APIs and user-scoped asset metadata. The signing secret remains backend-only; assets use authenticated delivery and per-user folders.
3. Keep local storage as the default until existing local assets have been migrated. The current item path fields and image processing contracts are filesystem-based; making Cloudinary the permanent store for every existing workflow needs a separate adapter rollout and a verified data migration. This deployment change does not delete or silently strand existing local photos.
4. Set Vercel's `BACKEND_URL` to the HTTPS API domain and configure FastAPI CORS for the deployed frontend origin.
5. Provision TLS on the EC2 domain and mount Let's Encrypt certificates into Nginx.

## Files changed for this deployment increment

- `backend/app/config.py`, `backend/app/database.py`: Cloudinary settings and configurable small-instance DB pool.
- `backend/app/models/cloudinary_asset.py`, `backend/app/models/__init__.py`, `backend/migrations/versions/e5f6a7b8c9d0_cloudinary_assets.py`: user-owned asset metadata.
- `backend/app/api/cloudinary_assets.py`, `backend/app/api/router.py`, `backend/requirements.txt`: secure upload signatures, verified asset registration, time-limited delivery URLs and ownership-scoped deletion.
- `frontend/lib/cloudinary-upload.ts`: direct browser-to-Cloudinary upload helper with byte progress.
- `docker-compose.yml`, `docker-compose.prod.yml`, `docker-compose.ec2.yml`, `nginx/templates/ec2-api.conf.template`, `.dockerignore`, `.env.example`: EC2 services, proxy and deployment configuration.
- `DEPLOYMENT.md`: operator runbook.

## Risks and compatibility notes

- Cloudinary remains opt-in and local storage stays the default. Existing local images are not migrated or deleted.
- The signed upload/register/delete API is implemented as an asset foundation. The current wardrobe multipart upload still uses `ImageService`; switching that UI and its crop/rotation/background-removal workers to Cloudinary needs a storage adapter and a staged asset migration.
- Authenticated Cloudinary delivery requires delivery authorization appropriate to the selected Cloudinary plan. Do not switch user photos to public delivery to make browser rendering easier.
- EC2, DNS, Vercel, Cloudinary account settings and Let's Encrypt issuance are external manual steps; no live deployment was performed from this workspace.
