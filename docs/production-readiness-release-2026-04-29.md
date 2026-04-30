# AutoBid Production Readiness Release - 2026-04-29

## Status

This release is a production-readiness foundation update. It does not make AutoBid fully production-ready on its own, but it adds the release controls, production configuration guardrails, backend auth enforcement, prompt/model routing, audit logging, tender document storage, onboarding scaffolding, container scaffolding, CI workflow, and backup tooling needed before a real staging VPS rollout.

Recommended release state: staging candidate only.

## What Changed

### Runtime Safety

- Added `backend/app/config.py` with production configuration validation.
- Production-like environments now require explicit runtime values for database, Redis, Claude, Clerk, digest email, dashboard URL, CORS, bid storage, and repair-packet storage.
- Production validation rejects local CORS/dashboard URLs, default local database credentials, non-EU Anthropic base URLs, wildcard CORS, and ORM auto schema creation.
- Backend startup now calls production validation before serving traffic.
- ORM `Base.metadata.create_all()` is skipped when `AUTO_CREATE_DB_SCHEMA=false`; production deployments should rely on Alembic migrations.
- FastAPI application routers now use a Clerk JWT dependency in production. `/` and `/health` remain public.
- The frontend API helper forwards Clerk bearer tokens from `useAuth().getToken()`.
- Production validation now requires backend auth to be enabled and requires either `CLERK_JWT_KEY` or `CLERK_JWKS_URL`.

### Environment Template

- Updated `.env.example` with release-related settings:
  - `ENVIRONMENT`
  - `AUTO_CREATE_DB_SCHEMA`
  - `REQUIRE_PRODUCTION_ENV`
  - `AUTH_REQUIRED`
  - `DB_INIT_RETRIES`
  - `DB_INIT_RETRY_DELAY`
  - EU Anthropic default base URL
  - Clerk JWKS / JWT verification settings
  - Per-task Anthropic model settings

### Containers And Deployment

- Added `infrastructure/docker-compose.prod.yml`.
- Added `frontend/Dockerfile` for static Vite build served by Nginx.
- Added `frontend/nginx.conf` with SPA fallback and `/health`.
- Added backend and frontend `.dockerignore` files.
- Production Compose removes source bind mounts from application containers and uses named volumes for bid documents, repair packets, Postgres, Redis, and Uptime Kuma.

### Release Operations

- Added `scripts/backup.sh` for Postgres backups through Docker Compose.
- Added `scripts/restore.sh` for restoring SQL backups into a running stack.
- Added `scripts/release-check.sh` for local release checks.
- Added `.github/workflows/ci.yml` for backend compile/tests/Alembic/Compose and frontend lint/build.

### Repository Hygiene

- Updated `.gitignore` to ignore local agent/runtime artifacts:
  - `.claude/`
  - `frontend/.clerk/.tmp/`
  - `docs/rendered-*/`
  - `*.tmp`

### Tests

- Added tests for production configuration rejection and acceptance paths.
- Added tests for per-task Claude model selection.
- Added tests for versioned prompt rendering.

### AI Prompting And Model Routing

- Moved analysis and bid-generation prompts into `backend/app/ai/prompts/`.
- Added a prompt loader in `backend/app/services/prompts.py`.
- Added task-specific Claude model resolution for parsing, matching, bid generation, and filtering.

### Audit Trail

- Added `audit_log` model and Alembic migration.
- Added middleware that writes queryable audit rows for mutating requests.
- Audit rows include actor id/session id when a Clerk JWT is present, method, path, status code, and basic request metadata.
- Added explicit domain audit events for bid generation, submission dry-runs, and submission approvals.

### Tender Documents

- Added `tender_document` model and migration.
- Added tender document storage under `TENDER_DOCUMENT_DIR`.
- Added first-pass TED and service.bund.de attachment discovery/downloading.
- Added tender document list and download endpoints.

### Onboarding And Infrastructure

- Added `scripts/onboard-client.sh` with dry-run mode, Hetzner CLI provisioning path, optional Cloudflare DNS creation, remote Docker setup, release checkout, production env generation, migration, business seed, and Compose startup.
- Added `backend/app/scripts/seed_business.py` for initial business profile seeding from environment values.
- Added Traefik Compose overlay and static Traefik config for HTTPS routing.
- Added Hetzner Terraform starter for VPS, SSH key, and firewall provisioning.

## Verification

Completed successfully on 2026-04-29:

| Check | Result |
| --- | --- |
| `python -m compileall backend/app backend/migrations` | Passed |
| `pytest backend/tests` | 37 passed |
| `npm run lint` | Passed |
| `npm run build` | Passed |
| `docker compose -f infrastructure/docker-compose.yml config` | Passed |
| `docker compose -f infrastructure/docker-compose.prod.yml config` with dummy production env | Passed |
| `docker compose -f infrastructure/docker-compose.prod.yml -f infrastructure/docker-compose.traefik.yml config` with dummy production env | Passed |
| `alembic heads` | Single head: `i20260429` |

## Production Deployment Notes

Before using `docker-compose.prod.yml`, create a production `.env` on the VPS. Do not commit it.

Minimum required production values:

- `ENVIRONMENT=production`
- `AUTO_CREATE_DB_SCHEMA=false`
- `REQUIRE_PRODUCTION_ENV=true`
- `AUTH_REQUIRED=true`
- `DATABASE_URL`
- `POSTGRES_PASSWORD`
- `REDIS_URL`
- `ANTHROPIC_API_KEY`
- `ANTHROPIC_BASE_URL=https://eu.api.anthropic.com`
- `CLERK_SECRET_KEY`
- `CLERK_JWKS_URL` or `CLERK_JWT_KEY`
- `CLERK_AUTHORIZED_PARTIES`
- Optional: `CLERK_JWT_ISSUER`, `CLERK_JWT_AUDIENCE`
- `VITE_CLERK_PUBLISHABLE_KEY`
- `VITE_API_URL`
- `CORS_ORIGINS`
- `DASHBOARD_BASE_URL`
- `RESEND_API_KEY`
- `DIGEST_FROM_EMAIL`
- `DIGEST_TO_EMAIL`
- `BID_OUTPUT_DIR=/data/bids`
- `TENDER_DOCUMENT_DIR=/data/tenders`
- `REPAIR_PACKET_DIR=/data/repair-packets`
- `APP_DOMAIN`
- `ACME_EMAIL`

Expected first staging flow:

1. Rotate any keys that were exposed in local `.env` output.
2. Create the VPS `.env` directly on the server.
3. Run `docker compose -f infrastructure/docker-compose.prod.yml config`.
4. Run `docker compose -f infrastructure/docker-compose.prod.yml up -d --build`.
5. Verify backend `/health`, frontend `/health`, Celery worker logs, Celery Beat logs, and Uptime Kuma.
6. Run `scripts/backup.sh` and confirm a non-empty SQL backup file.
7. Perform a restore drill on a fresh throwaway stack before calling backup coverage complete.

## Remaining Production Blockers

This update does not complete these required production items:

- Secrets must be rotated before any staging or production launch.
- Backend auth is implemented, but it still needs a live Clerk JWKS/public key configuration test against the production Clerk instance.
- `scripts/onboard-client.sh` exists, but still needs a real staging VPS exercise.
- Terraform and Traefik scaffolding exist, but still need a real Hetzner/Cloudflare staging exercise.
- TED/service.bund.de document download is implemented as first-pass attachment discovery, but needs live portal validation and parser integration.
- PDF/BoQ parsing is still missing.
- Real portal submission remains intentionally disabled; current submission workflow is dry-run/review only.
- Portal credential storage still needs Vault or encrypted secret handling.
- Monitoring/alerting still needs dashboards and alert routes beyond the Compose-level Uptime Kuma service.
- Backup restore needs a real restore drill.
- Production legal/security review is still required before automated submissions.

## Recommendation

Use this release as the base for a staging VPS deployment dry-run. The next production-readiness sprint should focus on a live Clerk JWT verification test, onboarding automation, Traefik/SSL, Terraform provisioning, real document download/parsing, and a full backup-restore drill.
