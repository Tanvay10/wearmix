# Cloudinary backup and recovery

## Current state

Wearmix does **not** configure Cloudinary backups, cross-region replication, an S3 export, or a tested restore. The script below exports database references only; it is not an image backup. Keep `IMAGE_STORAGE_PROVIDER=local` until an independent Cloudinary backup policy is configured and a restore drill succeeds.

## Backup strategy

Use Cloudinary account-level asset backups/versioning when available for the account, and retain a second encrypted copy in a separately administered object store. Confirm retention, region, access controls, and restore/export capability with the Cloudinary account owner before relying on it. Do not assume the authenticated delivery type itself is a backup.

Coordinate each backup set as one recovery point:

1. Pause image uploads, replacements, deletes, try-on jobs, and the local-to-Cloudinary migration. This avoids a database snapshot referring to an asset created after the snapshot.
2. Create an encrypted PostgreSQL dump and record its checksum and timestamp. Keep it off the EC2 instance.
3. Export the Cloudinary asset reference manifest from the same database state:

   ```bash
   docker compose -f docker-compose.ec2.yml exec -T backend \
     python scripts/export_cloudinary_manifest.py --output /tmp/cloudinary-manifest.json
   docker compose -f docker-compose.ec2.yml cp \
     backend:/tmp/cloudinary-manifest.json ./cloudinary-manifest.json
   ```

4. Export the authenticated Cloudinary originals and variants using the account’s configured backup/export facility into the encrypted off-instance backup location. Include the `public_id`, `asset_folder`, format, delivery type, byte count, and checksum for each object. The manifest maps those objects to Wearmix records and includes wardrobe photos, additional item photos, and try-on inputs/results.
5. Store the manifest, PostgreSQL dump, Cloudinary export, checksums, and provider/account metadata together under one backup-set identifier. Resume normal writes only after all parts report success.

The PostgreSQL `uploads_data` volume is persistent but is not a backup. Keep snapshots of the old local image volume until every migrated reference and restore check has passed.

## Restore procedure

1. Choose a backup set and restore its PostgreSQL dump into an isolated database first. Keep application traffic stopped.
2. Restore the Cloudinary objects from the matching account backup/export. Preserve each authenticated delivery type, owner folder (`wearmix/users/<owner-id>/<asset-type>`), format, and public ID. If restoring to a new Cloudinary account, configure the new credentials on the backend and upload the bytes with the same owner folder and public ID so stored `cloudinary://` references remain valid.
3. Compare the restored object inventory against `cloudinary-manifest.json`: every referenced object must exist, be authenticated, and be in the expected user/asset folder. Do not rewrite database references based only on a successful upload response.
4. With the restored database and Cloudinary credentials, run a verification pass that calls the provider’s authenticated `exists` check and reads a sample from each asset type. Check all references for missing assets before opening traffic.
5. If public IDs or folders cannot be preserved, generate a mapping from each old reference to its new authenticated reference and update all matching `ClothingItem`, `ItemImage`, and `VirtualTryOnJob` path fields transactionally with compare-and-swap conditions. Keep the old object export until the restored application has passed photo display, crop, edit, and try-on input checks.
6. Restore the database and Cloudinary assets as a pair. A PostgreSQL-only restore is incomplete when rows contain Cloudinary references.

## Recovery testing

Before production cutover, perform a staging drill that restores a recent dump and its matching asset export into isolated services. Verify:

- Every manifest reference resolves through Wearmix’s signed image route.
- Cross-user references are rejected by authenticated Cloudinary folder checks.
- Wardrobe thumbnails, medium images, backups, additional photos, and VTON assets resolve.
- Rotation/background removal can write new variants and update database references.
- The database and object checksums match the backup manifest.
- The restored services remain in local mode until the Cloudinary and worker tests pass.

Record the elapsed restore time, missing/corrupt asset count, and operator steps. Do not describe this backup policy as active until the account backup/export is actually configured and the drill has passed.
