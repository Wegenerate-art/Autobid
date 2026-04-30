# AutoBid Audit Fixes

Date: 2026-04-27
Branch: `codex/audit-fixes`
Repository: `Wegenerate-art/Autobid`

## Purpose

This update documents the fixes made after comparing the current AutoBid codebase with the supplied blueprint, Day 1-8 development logs, and AutoBid documentation. The goal was to stabilize the existing Day 8/9 stack without adding large new features.

The work focused on high-confidence bugs in deployment configuration, backend startup, database migrations, AI endpoint error handling, and the Next.js dashboard build.

## Current Project Status

The repository currently contains the core AutoBid application stack:

- FastAPI backend
- PostgreSQL database
- Redis queue/cache
- TED scraper
- service.bund.de scraper
- Claude AI analysis endpoint
- Claude bid-generation endpoint
- Next.js dashboard
- Clerk authentication wiring
- Celery worker and Celery Beat schedule
- Uptime Kuma service entry in Docker Compose

The project is not yet feature-complete against the full blueprint. The following larger blueprint items are still pending or only scaffolded:

- Master server / multi-customer control plane
- Terraform-based customer onboarding automation
- n8n workflow layer
- Submission bot with Playwright
- Daily digest email
- Customer profile UI
- Bid review and submit workflow
- Production-grade secret management
- Backup and restore scripts
- Full production hardening

## Fixes Made

### Docker Compose

File: `infrastructure/docker-compose.yml`

Changes:

- Fixed invalid YAML indentation around the `uptime-kuma` service.
- Added `restart: unless-stopped` to the main application services.
- Added PostgreSQL and Redis healthchecks.
- Updated backend, Celery worker, and Celery Beat dependencies to wait for healthy PostgreSQL and Redis services.
- Added a frontend startup command:

```sh
npm install && npm run dev -- --hostname 0.0.0.0
```

- Replaced hardcoded secrets with environment-variable based configuration.
- Added frontend environment variables for API URL and Clerk keys.

Why:

The previous Compose file could not be parsed by Docker Compose. The backend also had a known startup race where it could start before PostgreSQL was ready. The hardcoded Anthropic API key was unsafe to keep in source control.

### Environment Example

File: `.env.example`

Changes:

- Added a sample environment file with expected local variables:

```env
DATABASE_URL=postgresql://autobid_user:autobid_pass@postgres:5432/autobid
REDIS_URL=redis://redis:6379
ANTHROPIC_API_KEY=
CORS_ORIGINS=http://localhost:3000
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY=
CLERK_SECRET_KEY=
```

Why:

The application now expects secrets and deployment-specific settings to come from environment variables instead of source code.

### Backend Startup and CORS

File: `backend/app/main.py`

Changes:

- Moved database table initialization into a FastAPI startup handler.
- Added retry logic for database initialization.
- Made CORS origins configurable through `CORS_ORIGINS`.

Why:

This reduces failures when the API starts while PostgreSQL is still initializing and avoids hardcoding a single frontend origin.

### Database Engine

File: `backend/app/database.py`

Changes:

- Switched to the modern SQLAlchemy `declarative_base` import.
- Added `pool_pre_ping=True` to the SQLAlchemy engine.

Why:

This avoids stale database connections and removes deprecated SQLAlchemy usage.

### Database Model Integrity

File: `backend/app/models.py`

Changes:

- Added a real foreign key from `bid.tender_id` to `tender.id`.
- Marked `bid.tender_id` as non-nullable.

Why:

Bid records should always belong to a tender. The schema in the blueprint also defines this relationship.

### Alembic Migrations

Files:

- `backend/alembic.ini`
- `backend/migrations/env.py`
- `backend/migrations/versions/a20260427_create_core_tables.py`

Changes:

- Made Alembic use `DATABASE_URL` from the environment when present.
- Changed the default local Alembic URL to use `localhost`.
- Added a real migration to create the core `customer`, `tender`, and `bid` tables.

Why:

The existing initial migration was empty. This meant Alembic did not actually create the documented database schema.

### Tender API

File: `backend/app/api/tenders.py`

Changes:

- Added `match_score` to tender list responses.
- Added `cpv_code` and `match_score` to tender detail responses.
- Changed tender ID route parameter parsing to use UUID validation.
- Returned ISO-formatted `created_at` values.

Why:

The frontend expected match score data but the API did not return it. UUID validation also makes bad IDs fail cleanly.

### Claude AI Analysis Endpoint

File: `backend/app/api/ai.py`

Changes:

- Added a clear `503` response when `ANTHROPIC_API_KEY` is missing.
- Added error handling for Claude HTTP errors and request failures.
- Added validation around Claude JSON parsing.
- Saved the analysis payload into `tender.parsed_data["analysis"]`.
- Returned `tender_id` as a string.

Why:

Before this change, missing API keys, Claude errors, or invalid JSON could surface as unclear server errors.

### Claude Bid Generation Endpoint

File: `backend/app/api/bid.py`

Changes:

- Added a clear `503` response when `ANTHROPIC_API_KEY` is missing.
- Added error handling for Claude HTTP errors and request failures.
- Added validation around Claude response content.
- Returned `tender_id` as a string.

Why:

Bid generation now fails with clearer API responses instead of raw exceptions.

### Frontend Dashboard

File: `frontend/app/page.tsx`

Changes:

- Added reusable fetch error handling.
- Added a visible error panel for failed API calls.
- Prevented the UI from getting stuck on loading states after failed requests.
- Displayed match score in the tender list and detail view.
- Stopped changing tender `status` to the AI recommendation after analysis.
- Updated the source link text from `View on TED` to `View source`.

Why:

The dashboard could previously remain stuck if the backend or AI endpoint failed. It also mixed AI recommendation with tender workflow status, which would make the pipeline state inaccurate.

### Clerk / Next.js Compatibility

Files:

- `frontend/app/layout.tsx`
- `frontend/app/page.tsx`
- `frontend/proxy.ts`
- `frontend/next.config.ts`

Changes:

- Moved the sign-out redirect from `UserButton` to `ClerkProvider`.
- Replaced deprecated `middleware.ts` convention with `proxy.ts`.
- Added explicit Turbopack root config.

Why:

The installed Clerk version no longer accepts `afterSignOutUrl` on `UserButton`, which caused the production build to fail. Next.js 16 also warns that `middleware.ts` has been renamed to `proxy.ts`.

## Validation Performed

The following checks passed after the updates:

```sh
docker compose -f infrastructure\docker-compose.yml config
python -m compileall backend\app backend\migrations
npm run lint
npm run build
npm audit --audit-level=high
git diff --check
```

Results:

- Docker Compose now parses successfully.
- Backend Python files compile successfully.
- Frontend lint passes.
- Frontend production build passes.
- No high or critical npm audit findings were reported.
- No whitespace errors were reported by Git.

## Known Limitations

- Docker containers were not built or started because Docker Desktop was not running on the local machine.
- `npm audit` still reports moderate PostCSS/Next-related advisories with no available fix from the current dependency tree.
- The Anthropic key that was previously committed should be treated as exposed and rotated before production use.
- The migration added in this update is intended for clean or compatible databases. Existing production databases should be reviewed before applying migrations.
- Authentication is wired through Clerk, but production Clerk environment variables still need to be supplied.

## Recommended Next Steps

1. Rotate the exposed Anthropic API key.
2. Create a real `.env` file from `.env.example`.
3. Start Docker Desktop.
4. Run the full stack locally:

```sh
docker compose -f infrastructure\docker-compose.yml up --build
```

5. Test the API health endpoint:

```sh
curl http://localhost:8000/health
```

6. Test the dashboard at:

```text
http://localhost:3000
```

7. Seed or create a customer profile before testing Claude analysis.
8. Run TED and Bund scraper endpoints against a local database.
9. Commit the branch and push it to GitHub after local stack testing.
