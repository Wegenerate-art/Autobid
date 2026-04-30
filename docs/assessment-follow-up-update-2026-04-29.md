# Assessment Follow-Up Update - 2026-04-29

The assessment was correct. This update addresses the code-scoped parts that could be safely implemented without live cloud credentials or committing the dirty tree.

## Implemented Now

| Assessment Item | New Status | Notes |
| --- | --- | --- |
| Domain-event audit fields | Partial to stronger Partial | `audit_log.metadata_json` now records explicit `bid_generated`, `submission_dry_run`, and `submission_approved` events with ids instead of relying on path parsing. |
| Real document download | Missing to Partial | Added `tender_document` table, local document storage, TED/bund attachment discovery, scraper integration, and list/download endpoints. Live portal validation and parser integration remain. |
| `scripts/onboard-client.sh` | Missing to Partial | Added onboarding script with dry-run, Hetzner CLI provisioning path, optional Cloudflare DNS, remote Docker setup, release checkout, migration, seed, and startup. Needs real staging exercise. |
| Terraform / Traefik | Missing to Partial | Added Hetzner Terraform starter and Traefik Compose overlay/config. Needs live credential exercise and hardening. |
| Seed business on new VPS | Missing to Partial | Added `python -m app.scripts.seed_business` for env-driven initial business profile seeding. |

## Still Not Done

- No commit or tag was created because the working tree already contains broad pre-existing changes. Commit scope should be confirmed before staging.
- No live Clerk JWKS test was run.
- No restore drill was run.
- No real Hetzner/Cloudflare provisioning was run.
- No Claude Vision/PDF/BoQ parsing pipeline was added.
- No load/smoke tests were added.

## Verification

- Backend compile: passed
- Backend tests: 37 passed
- Frontend lint: passed
- Frontend build: passed
- Dev Compose config: passed
- Prod Compose config: passed
- Prod + Traefik Compose config: passed
- Alembic head: `i20260429`
