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

- No live Clerk JWKS test was run.
- No restore drill was run.
- No real Hetzner/Cloudflare provisioning was run.
- No Claude Vision/PDF/BoQ parsing pipeline was added.
- No load/smoke tests were added.

## Local Release Split

The dirty tree was committed locally on branch `release/2026-04-29` in coarse, non-overlapping groups to avoid risky hunk-splitting across files with intertwined changes:

| Commit | Scope |
| --- | --- |
| `058c720` | `chore: release baseline config` |
| `0b47d75` | `feat: harden backend production workflows` |
| `74f95fa` | `feat: add production deployment scaffolding` |
| `dce204a` | `docs: record production readiness follow-ups` |

After this note commit passes the final release gate, tag `v0.1.0-staging` should point at the committed tip.

## Verification

- Backend compile: passed
- Backend tests: 37 passed
- Frontend lint: passed
- Frontend build: passed
- Dev Compose config: passed
- Prod Compose config: passed
- Prod + Traefik Compose config: passed
- Alembic head: `i20260429`
- `bash scripts/release-check.sh`: not runnable in this Windows session because `bash` resolves to WSL and no `/bin/bash` is installed. The equivalent release-check commands above were run directly in PowerShell.
