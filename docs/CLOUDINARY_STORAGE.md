# Wearmix image storage

Wearmix keeps image processing in `ImageService`. Its storage provider owns persistence and retrieval:

- `LocalStorageProvider` stores relative paths under `STORAGE_PATH` (the default and the development mode).
- `CloudinaryStorageProvider` stores authenticated Cloudinary images and saves references as `cloudinary://<user-id>/<asset-type>/<public-id>` in the existing image path columns.
- `ImageService` resolves each reference by its format, so existing local references still work after Cloudinary is enabled. Cloudinary references are private and served through a short-lived Wearmix HMAC URL; the backend obtains a short-lived authenticated Cloudinary URL only for its own download.
- Image workers use `local_copy`/`local_copy_async` for filesystem-only model libraries. Cloudinary downloads are materialized in a temporary directory and removed when processing completes or raises. Transformed variants are uploaded to the selected provider.

No database migration is needed: existing path fields accept the storage reference string and JSON path arrays remain compatible. Existing rows are not rewritten at startup. Keep `IMAGE_STORAGE_PROVIDER=local` until a migration has been reviewed and run.

## Configuration

Set these on the backend and worker containers (never in frontend environment variables):

```dotenv
IMAGE_STORAGE_PROVIDER=local # local or cloudinary
CLOUDINARY_CLOUD_NAME=
CLOUDINARY_API_KEY=
CLOUDINARY_API_SECRET=
CLOUDINARY_UPLOAD_MAX_BYTES=20971520
```

Cloudinary credentials are required when the provider is `cloudinary` or when reading a `cloudinary://` reference. Keep them in the deployment secret store. Do not configure public delivery for private user photos. The provider uploads as `authenticated`, verifies the owner folder before reads/deletes, and rejects URL/path references from callers that do not match its strict reference format.

## Migrate existing local references

The migration is explicit and resumable. It verifies each Cloudinary upload by downloading it before committing database references and leaves the original local file untouched. Run from the backend container where the database and local image volume are available.

```powershell
# Preview only; no uploads or database changes
docker compose -f docker-compose.ec2.yml run --rm backend python scripts/migrate_images_to_cloudinary.py

# Apply, with local storage and Cloudinary credentials available in the container
docker compose -f docker-compose.ec2.yml run --rm backend python scripts/migrate_images_to_cloudinary.py --apply

# Limit a trial run to the first 10 unique references
docker compose -f docker-compose.ec2.yml run --rm backend python scripts/migrate_images_to_cloudinary.py --apply --limit 10
```

Review the JSON summary and Cloudinary usage before switching the app and workers to `IMAGE_STORAGE_PROVIDER=cloudinary`. Keep the local volume and backups until all references have been audited and a restore has been exercised. Rerunning is safe: already-cloud references are skipped, stable IDs are used for assets, and originals are retained. Avoid concurrent edits/uploads during the reference migration; schedule a maintenance window for a consistent inventory.

## Image processing and AI request flow

1. An authenticated API endpoint validates upload size/type and decodes the image with Pillow (including EXIF orientation and pixel limits). `ImageService` creates the normal, medium, and thumbnail variants and a perceptual hash, then saves the variants through the selected provider.
2. The item row is created in PostgreSQL and its tagging job is enqueued in Redis/ARQ with an item ID. The tagging worker reads the current image reference from PostgreSQL rather than trusting a possibly stale queued path.
3. For Cloudinary, the worker downloads the private image into a temporary local file. The existing AI service resizes/compresses it and sends it to the configured vision endpoint. The returned tags are validated/applied through the existing clothing metadata and user-edited-field rules, then persisted to PostgreSQL. ARQ retry/status behavior remains in place; provider errors do not silently change storage or AI providers.
4. Garment detection is initiated by the split workflow. The detector returns boxes; users can correct/select them. The existing crop and garment processing path creates separate item images and queues normal tagging for those new items.
5. Rotation and background removal run through the existing image worker. Pillow/rembg work locally on a temporary copy when needed; new variants are saved first, database references are updated, then superseded assets are deleted.
6. Virtual try-on remains user-initiated and consent-gated. Its worker materializes the person and selected garment inputs, invokes the currently configured try-on provider, validates/stores the output and updates the existing job status for polling.

The Cloudinary adapter changes storage only; it does not enable an AI provider, alter prompts, or claim that a live AI/try-on integration is healthy. Real Cloudinary and AI calls require production credentials and must be verified in the target deployment.
