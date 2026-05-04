AutoBid

AI system for finding and drafting bids on public tenders. Currently production-grade through the dry-run submission step. Real automated submission is intentionally not enabled and depends on Vault-backed portal credentials and a legal review still in progress.


WHAT IT DOES TODAY

- Scrapes tenders nightly from TED (EU) and on demand from service.bund.de.
- Downloads tender attachments to local storage with sha256 dedup, robots.txt awareness, and 1 request per second rate-limit per portal.
- Runs a deterministic qualification gate per business (CPV, region, contract value, certificates, language, deadline, no-bid rules) before any AI call.
- Calls Claude on the EU endpoint for tender match scoring and bid generation, with per-task model selection: parse and bid use claude-opus-4-6, matching uses claude-sonnet-4-6, filter uses claude-haiku-4-5.
- Generates bid drafts as DOCX and PDF, gated by qualification recommendation with an explicit override-with-reason path.
- Sends a daily digest email at 07:00 Europe/Berlin via Resend.
- Runs Playwright submission dry-runs that open the portal, detect file and password inputs, and never click submit.
- Records every mutating request to an audit_log table with 90-day retention.


WHAT IT DOES NOT DO YET

- Does not submit bids automatically. Submission is dry-run only.
- Does not parse PDF or bill-of-quantities documents with Claude Vision. Documents are downloaded but not yet read by the AI.
- Does not run end-to-end onboarding without operator supervision. The onboard-client.sh script is implemented but untested on a real VPS.
- Does not encrypt portal credentials. Vault integration is on the roadmap and live submission is blocked until it lands.


STACK

- Backend: FastAPI, Postgres 16, Redis 7, Celery worker plus Celery Beat.
- Frontend: Vite, React 19, Tailwind 4, Clerk auth.
- AI: Anthropic Claude with the EU endpoint enforced in production.
- Storage: DOCX and PDF bids in BID_OUTPUT_DIR (default /data/bids), tender attachments in TENDER_DOCUMENT_DIR (default /data/tenders), self-healing repair packets in REPAIR_PACKET_DIR (default /data/repair-packets).
- TLS: Traefik plus Let's Encrypt via the optional Compose overlay.
- Auth: Clerk RS256 JWT verified server-side via JWKS with a 5-minute cache, with azp authorized-parties check and audience and issuer validation.


TENANCY AND ROLES

A single VPS hosts one customer deployment by design. Multiple business profiles are supported via the business table. Access is scoped by business_membership rows that map a Clerk user_id to a business with one of three roles: owner, admin, or member.

The deployment runs in bootstrap mode while business_membership is empty. Any authenticated user can call POST /businesses and becomes the new business's owner. After the first owner is seeded the deployment flips to scoped mode:

- Non-members get 404 on business-scoped resources (bids, matches, submissions, business profile).
- Non-admins get 403 on operator endpoints (/scraper/run/*, /master/clients).
- Submission dry-run requires admin on the bid's business.
- Submission approval requires owner on the bid's business.
- The deployment-wide tender feed remains visible to every authenticated user. Only business-specific data is scoped.

Seed the first owner with:

    docker compose -f infrastructure/docker-compose.prod.yml exec backend \
      CUSTOMER_NAME="Customer GmbH" \
      CUSTOMER_BRANCHE="elektroinstallation" \
      CUSTOMER_REGION="niedersachsen" \
      CUSTOMER_CPV_CODES="45311000,45315000" \
      CUSTOMER_OWNER_ACTOR_ID="user_2abc...someClerkUserId..." \
      python -m app.scripts.seed_business


REQUIRED ENVIRONMENT VARIABLES (PRODUCTION)

Backend startup runs validate_runtime_configuration which refuses to start unless every value below is present and policy-compliant. See backend/app/config.py for the rules.

- ENVIRONMENT: production or staging
- AUTH_REQUIRED: must be true
- AUTO_CREATE_DB_SCHEMA: must be false; use Alembic
- REQUIRE_PRODUCTION_ENV: true
- DATABASE_URL: not the local default credentials
- POSTGRES_PASSWORD
- REDIS_URL
- ANTHROPIC_API_KEY
- ANTHROPIC_BASE_URL: must start with https://eu.api.anthropic.com
- ANTHROPIC_PARSE_MODEL, ANTHROPIC_MATCH_MODEL, ANTHROPIC_BID_MODEL, ANTHROPIC_FILTER_MODEL: per-task overrides; defaults are PRD-aligned
- CLERK_SECRET_KEY
- CLERK_JWKS_URL or CLERK_JWT_KEY: at least one is required
- CLERK_AUTHORIZED_PARTIES: CSV of allowed dashboard origins
- VITE_CLERK_PUBLISHABLE_KEY
- VITE_API_URL: backend URL the frontend should call
- CORS_ORIGINS: no wildcards, no localhost in production
- DASHBOARD_BASE_URL: HTTPS customer URL
- RESEND_API_KEY, DIGEST_FROM_EMAIL, DIGEST_TO_EMAIL
- BID_OUTPUT_DIR, TENDER_DOCUMENT_DIR, REPAIR_PACKET_DIR
- ACME_EMAIL: Let's Encrypt contact when using the Traefik overlay
- APP_DOMAIN: apex used by Traefik labels
- AUDIT_RETENTION_DAYS: default 90
- AUDIT_ASYNC_ENABLED: default true in production

See .env.example for the full template.


LOCAL DEVELOPMENT

    cp .env.example .env
    docker compose -f infrastructure/docker-compose.yml up --build

API: http://localhost:8000 with /health for liveness.
Dashboard: http://localhost:3000.
Uptime Kuma: http://localhost:3001.

In dev AUTH_REQUIRED defaults to false, so requests without a token resolve to a dev-anonymous actor and bypass scoping.


RELEASE GATE

Run before every push:

    bash scripts/release-check.sh         # Linux, macOS, WSL
    pwsh scripts/release-check.ps1        # Windows PowerShell

The gate covers backend compileall, pytest backend/tests, alembic heads single-head check, dev Compose validation, prod Compose validation, prod plus Traefik Compose validation, frontend lint, and frontend build. CI in .github/workflows/ci.yml runs the same gate on every pull request.

Current verified state (commit 6a4cf74): 51 backend tests passing, Alembic head j20260430, all three Compose validations green.


ONBOARDING A NEW CUSTOMER (UNTESTED IN PRODUCTION)

    bash scripts/onboard-client.sh \
      --name "Customer GmbH" \
      --subdomain customer \
      --branche elektroinstallation \
      --region niedersachsen \
      --cpv "45311000,45315000" \
      --stundensatz 68 --marge 22 \
      --min-volume 15000 --max-volume 250000 \
      --repo-url https://github.com/<org>/autobid.git \
      --release-tag v0.1.0-staging \
      --confirm-provision

Required environment for the script:

    HCLOUD_TOKEN, HCLOUD_SSH_KEY_NAME
    CLOUDFLARE_API_TOKEN, CLOUDFLARE_ZONE_ID    # optional; if absent, A record is created manually
    POSTGRES_PASSWORD, ANTHROPIC_API_KEY
    CLERK_SECRET_KEY, CLERK_JWKS_URL
    VITE_CLERK_PUBLISHABLE_KEY
    RESEND_API_KEY, DIGEST_FROM_EMAIL, DIGEST_TO_EMAIL
    ACME_EMAIL

The script provisions a Hetzner CX22 in fsn1 (or uses an existing host via --server-ip), optionally creates the Cloudflare A record, installs Docker, clones the repo at the release tag, writes .env, runs alembic upgrade head, seeds the first business, starts the prod plus Traefik Compose, and curls /health.

Pass --dry-run to validate arguments without touching any cloud.

For Terraform-driven provisioning instead of the bash script, see infrastructure/terraform/README.md.


UPDATING EXISTING CUSTOMERS

Inventory file: scripts/clients.json (template at scripts/clients.example.json).

    bash scripts/update-all-clients.sh --release-tag vX.Y.Z

Per host the script runs pg_dump backup, git fetch --tags then checkout vX.Y.Z, alembic upgrade head, docker compose up -d --build, and a /health curl. Rolling, stops on first failure unless --continue-on-error is passed.


BACKUP AND RESTORE

    bash scripts/backup.sh                          # writes ./backups/autobid-<ts>.sql
    bash scripts/restore.sh backups/autobid-<ts>.sql

Run a restore drill against a throwaway database before relying on backups in production. The current scripts use pg_dump to local disk; off-host backup to Hetzner Storage Box is on the roadmap.


WHAT RUNS AUTOMATICALLY

Three Celery Beat jobs run on schedule, timezone Europe/Berlin:

- 06:00 TED scrape plus document download (app.tasks.tasks.run_ted_scraper)
- 07:00 Daily digest email (app.tasks.tasks.send_daily_digest_task)
- 03:15 audit_log retention prune (app.tasks.tasks.prune_audit_log)

Bund scrape, ADK match evaluation, bid drafting, and submission dry-run are currently manual API actions:

- POST /scraper/run/bund: run bund scrape (admin)
- POST /adk/workflows/evaluate-tenders: evaluate tenders against businesses (authenticated)
- POST /adk/workflows/draft-bids: auto-draft bids for PURSUE matches (authenticated)
- POST /adk/workflows/submission-dry-run/{bid_id}: submission dry-run for one bid (admin on the bid's business)
- POST /adk/approvals/{bid_id}/approve-submission: approve a bid for submission (owner on the bid's business)


REPOSITORY LAYOUT

    backend/
      app/
        api/            FastAPI routers (tenders, bids, businesses, adk, ...)
        adk/            ADK agent specs and workflow orchestration
        ai/prompts/     Versioned prompt templates
        scrapers/       TED, bund, base interface
        services/       claude, qualification, tenancy, audit, scraper_policy, ...
        scripts/        seed_business
        tasks/          Celery app, beat schedule, workers
        config.py       RuntimeSettings and production validation
        security.py     Clerk JWT verification
        models.py       SQLAlchemy schema
        main.py         App wiring, middleware, audit middleware
      migrations/       Alembic
      tests/            Pytest suite (51 tests at this commit)
      Dockerfile
    frontend/
      src/              Vite, React 19, Tailwind app
      Dockerfile
      nginx.conf        Static SPA plus /health
    infrastructure/
      docker-compose.yml          Dev (bind mounts, hot reload)
      docker-compose.prod.yml     Prod (named volumes, healthchecks)
      docker-compose.traefik.yml  Traefik plus Let's Encrypt overlay
      traefik/traefik.yml         Traefik static config
      terraform/                  Hetzner CX22 module (stub)
    scripts/
      onboard-client.sh           New customer provisioning
      update-all-clients.sh       Rolling update
      backup.sh, restore.sh       Postgres
      release-check.sh, .ps1      Release gate
    .github/workflows/ci.yml      Backend plus frontend CI
    docs/                         Sprint notes; see DOCUMENTATION below


DOCUMENTATION

Most recent first.

- docs/round-4-integrity-fixes-2026-04-30.md: current state, operator note on bootstrap to scoped tenancy flip.
- docs/round-4-hardening-update-2026-04-30.md: round-4 hardening details (auth dedup, JWKS caching, async audit, robots.txt rate-limit, memberships).
- docs/assessment-follow-up-update-2026-04-29.md: code-scoped follow-ups to the production-readiness assessment.
- docs/p0-p1-p2-follow-up-2026-04-29.md: production readiness checklist.
- docs/production-readiness-release-2026-04-29.md: release foundation (config validation, prod compose, CI, backup tooling).
- docs/codex-audit-fixes-2026-04-27.md: earlier audit and stabilization.
- docs/bids-tenders-update-and-troubleshooting-2026-04-27.md: bids and tenders UI redesign and troubleshooting.


KNOWN LIMITATIONS BEFORE PRODUCTION

1. Anthropic key in history. An older sk-ant-api03 key sits in the git log of pre-cleanup commits. Rotate at Anthropic before any external sharing of the repo.
2. Real submission is not implemented. Dry-run is the only path.
3. Portal credentials must move to Vault or Fernet-encrypted storage before submissions go live.
4. Operator drills outstanding. Clerk JWKS smoke against a real instance, restore drill against a throwaway database, and one Hetzner plus Cloudflare provision against a sacrificial subdomain. Tag v0.1.0-staging after these pass, not before.
5. Master plane is read-only and reads MASTER_CLIENTS_JSON. The DB-backed master plane (Deployment and ProvisioningJob tables, CRUD UI) is deferred.
6. No PDF or BoQ Vision parsing yet. Tender data quality is limited to what TED API and bund.de RSS expose.
7. Off-host backups to Hetzner Storage Box and LUKS or Postgres encryption-at-rest are not yet in place. Both are required for the GDPR DPA chain per PRD section 7.


STATUS SNAPSHOT

- Auth (Clerk JWT, JWKS cache, RBAC): production-grade
- Tenancy (memberships, scoping, roles): production-grade with operator note
- Audit (async, indexes, retention): production-grade
- Scraping (TED, bund, document download, robots.txt, rate-limit): production-grade
- Bid generation (qualification, override, audit): production-grade
- Daily digest: production-grade
- Submission dry-run: production-grade
- Real submission: not implemented
- Vision and PDF parser: not implemented
- Master plane: read-only stub
- Onboarding script: implemented, untested live
- Restore drill: not exercised
- Hetzner provision drill: not exercised
- CI plus release gate: green
