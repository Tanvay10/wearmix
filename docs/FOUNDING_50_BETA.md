# Wearmix private beta

The original 50-person limit has been raised. The default capacity is now 500 accounts and can be configured from 1 to 10,000 with `BETA_CAPACITY`.

## Architecture

The application currently authenticates through OIDC and/or forward-auth via NextAuth. There is no local password registration or password-reset endpoint in this repository; existing sign-in behavior is preserved. A user can enter an invitation code and the email they will use with the identity provider on `/beta`. The backend reserves that invitation to the normalized email for 30 minutes. During `/auth/sync`, existing accounts sign in normally; a newly created account must atomically redeem an unexpired reservation. The account insert, invitation redemption, and capacity counter update share the same PostgreSQL transaction.

Invitation codes are generated with a cryptographic random source. PostgreSQL stores only SHA-256 hashes. Any signed-in user can create a single-use invite link from the dashboard; each link reserves one of the remaining 50 beta places and expires after 30 days. The one-time admin CSV also contains invitation links, not separate code columns. Each link puts the code in the URL fragment (`https://wearmix.vercel.app/beta#...`): the browser can prefill the form, while fragments are not sent to Vercel, FastAPI, access logs, or referrer headers. The normal invitation listing API never returns codes or hashes. Admin management endpoints still require a signed-in user whose ID is in `BETA_ADMIN_USER_IDS`.

## Configuration

For the EC2 FastAPI deployment, set:

```dotenv
IMAGE_STORAGE_PROVIDER=local
BETA_REGISTRATION_ENABLED=true
BETA_CAPACITY=500
BETA_ADMIN_USER_IDS=<admin-user-uuid>[,<second-admin-user-uuid>]
BETA_FRONTEND_URL=https://wearmix.vercel.app
CORS_ORIGINS=["https://wearmix.vercel.app"]
```

The Next.js API proxy uses `BACKEND_URL` at request time. In Vercel Production environment variables set `BACKEND_URL` to the existing EC2 API base URL (for example `https://api.your-domain.example`, without `/api/v1`), `NEXTAUTH_URL=https://wearmix.vercel.app`, and the existing server-only OIDC/NextAuth secrets. Do not expose `BACKEND_URL`, `OIDC_CLIENT_SECRET`, `NEXTAUTH_SECRET`, or API credentials with a `NEXT_PUBLIC_` prefix. Configure the identity provider’s callback URL as `https://wearmix.vercel.app/api/auth/callback/oidc`.

Browser API requests use same-origin `/api/v1/*` and do not require CORS. If another client calls FastAPI directly from a browser, use the exact allowed origin above; do not use `*` with credentials. The EC2 Compose file defaults CORS to only `https://wearmix.vercel.app`.

## Vercel image upload limit

The catch-all Next.js route handler streams multipart request bodies and sets `duplex: 'half'`; it does not parse images into memory. A local 8 MiB streaming regression test verifies the proxy forwards the body. This does not validate Vercel’s platform limit. Vercel documents a 4.5 MiB default function request/response limit and an opt-in public beta for up to 20 MiB; enable `VERCEL_SUPPORT_LARGE_REQUEST_BODY=1` for Production and set the API proxy function memory to 4 GB in Project Settings. The EC2 Compose default upload cap is 18 MiB, leaving room for multipart framing below that platform limit; the browser batches bulk uploads at 15 MiB, while permitting a single file up to the backend cap. If the Vercel feature is unavailable, this flow cannot safely support those sizes through the proxy; do not launch photo uploads until staging confirms 413-free uploads or a direct-to-storage upload path is implemented.

## Admin invitation operations

Apply the database migration first. Ensure `API_DOMAIN` is set in the EC2 `.env` file (Compose requires it even when a command targets only the backend). Beta administrators may be enabled through `BETA_ADMIN_USER_IDS` or created with the database-backed flag below. Optionally create a small seed batch as a private one-time CSV. Leave remaining beta places unallocated so users can invite friends from the dashboard:

To create the first beta administrator directly on the backend, deploy the updated backend, apply the migration, and run the interactive command below. It prompts for the new account details, stores a hashed password, grants beta-invitation administration, and sends an email-verification link. SMTP must be configured; the account cannot sign in until its email is verified. This is beta administration only, not a global app-admin role.

```bash
docker compose -f docker-compose.ec2.yml build backend
docker compose -f docker-compose.ec2.yml run --rm backend alembic upgrade head
docker compose -f docker-compose.ec2.yml up -d --force-recreate backend
docker compose -f docker-compose.ec2.yml run --rm -it backend python scripts/create_beta_admin.py
```

The command reports the new user's UUID. Keep it private; the permission is stored on the user record and does not require adding that UUID to `BETA_ADMIN_USER_IDS`.

```powershell
docker compose -f docker-compose.ec2.yml exec -T backend `
  python scripts/manage_beta_invitations.py generate --count 5 --expires-days 30 --output /tmp/wearmix-beta.csv
docker compose -f docker-compose.ec2.yml cp backend:/tmp/wearmix-beta.csv .\wearmix-beta.csv
```

Store the CSV in an approved secrets vault and distribute its links individually. The CLI refuses to overwrite a file and sets restrictive file permissions where supported. Listing and revocation commands do not reveal codes:

```powershell
docker compose -f docker-compose.ec2.yml exec -T backend python scripts/manage_beta_invitations.py list
docker compose -f docker-compose.ec2.yml exec -T backend python scripts/manage_beta_invitations.py revoke <invitation-uuid>
```

Admin API equivalents:

- `POST /api/v1/admin/beta/invitations` with `{"count":50,"expires_in_days":30` returns a one-time CSV.
- `POST /api/v1/beta/invitations` creates one invitation for any signed-in user and returns the link once. Creation is rate-limited per user; registration remains single-use and capacity-limited.
- `GET /api/v1/admin/beta/invitations` lists status, never codes.
- `POST /api/v1/admin/beta/invitations/{id}/revoke` revokes an unused code.

Feedback is stored in `beta_feedback`; authenticated page-view events for allowlisted product pages are stored in `beta_usage_events`. Do not send emails, image names, invitation codes, or query strings as event metadata.

## Deployment order and checklist

1. Back up PostgreSQL and verify a restore. Set the Vercel `BACKEND_URL` to the existing EC2 API URL and verify EC2 firewall/TLS reachability from Vercel.
2. Deploy the backend code with `IMAGE_STORAGE_PROVIDER=local`, `BETA_REGISTRATION_ENABLED=true`, capacity 500 (or another value up to 10,000), exact CORS origin, and configured admin UUIDs.
3. Set `API_DOMAIN` in `.env`, then run `docker compose -f docker-compose.ec2.yml exec backend alembic upgrade head` and verify `/api/v1/health/ready` plus schema head.
4. Optionally create and securely distribute a small seed batch of invitation links. Signed-in users can generate additional links from the dashboard until the configured capacity is allocated. Do not put the CSV in the repository or public storage.
5. Deploy the frontend to Vercel with server-only `BACKEND_URL`, `NEXTAUTH_URL`, the OIDC/NextAuth secrets, 20 MiB request-body opt-in, and 4 GB function memory.
6. In staging, test invalid, expired, reserved, used, revoked and valid codes; two simultaneous registrations; registrations beyond 50; and the configured capacity boundary. Confirm one code cannot produce two accounts and existing users can sign in without a code.
7. From the deployed Vercel preview, upload representative images below and near the configured limit, then verify API response, database item, signed image access, tagging queue completion, and worker logs. Validate the existing AWS worker remains reachable and can read/write persistent image storage.
8. Verify feedback/event writes, admin-only route authorization, CSV download, revocation, CORS, callback URL, password recovery expectations (there is no local password-reset flow in the current app), and rollback plan.
9. Promote to Production only after all checks above pass. Do not claim launch is live until the Vercel deployment and AWS integration are verified.

## Current verification limits

Compose configuration and local frontend proxy tests can be run from the repository. They do not prove Vercel’s request-body beta is enabled, the configured EC2 domain is correct, AWS workers are reachable, or that OIDC callbacks and production database migrations work. Keep the recommendation **NO-GO** until the staging checklist passes.
