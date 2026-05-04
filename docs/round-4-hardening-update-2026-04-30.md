# Round-4 Hardening Update - 2026-04-30

The Round-4 assessment was materially correct. This update applies the code-scoped fixes that can be completed from the local worktree without live Clerk, Hetzner, Cloudflare, or customer credentials.

## Implemented

| Area | Update |
| --- | --- |
| Clerk JWT performance | JWKS clients now enable key caching with a 5-minute lifespan, and `require_user` reuses `request.state.auth` to avoid duplicate JWT work when a router-level dependency and inline dependency both run. |
| Runtime settings | `get_settings()` is memoized with `reset_settings_cache()` for tests and env-mutating scripts. Claude now reads API key/base URL from cached settings. |
| Audit log hardening | Added async-capable audit dispatch through Celery in production-like environments, synchronous fallback for dev/tests, composite indexes, and a 90-day prune task. |
| Tenant groundwork | Added `business_membership` with actor scoping helpers. Routes keep a single-tenant fallback when no memberships exist, but scope businesses, bids, ADK matches, and tender documents once memberships are present. |
| Tender document crawling | TED and bund document fetchers now respect robots.txt when available and rate-limit document requests to at most one request per second. Legacy byte-download methods no longer treat a `tender_id` as a URL. |
| Seed safety | `seed_business` no longer overwrites an existing business on rerun unless `CUSTOMER_SEED_FORCE=true`; optional `CUSTOMER_OWNER_ACTOR_ID` creates an owner membership. |
| CI/release checks | CI now validates production Compose and prod+Traefik Compose. Added `scripts/release-check.ps1` as a Windows mirror of the Bash release gate. |
| Frontend auth recovery | API calls retry once with `getToken({ skipCache: true })` after a 401 when the request did not provide its own Authorization header. |

## Still Open

- Live Clerk JWKS smoke test against a real Clerk dev/staging instance.
- Restore drill against a throwaway database.
- Real Hetzner/Cloudflare onboarding run.
- Full Claude Vision/PDF/BoQ parsing pipeline.
- DB-backed master plane with `Deployment` / `ProvisioningJob` tables.
- Load/smoke tests for 10+ customer deployments.

## Verification

- Backend compile: passed
- Backend tests: 40 passed
- Alembic head: `j20260430`
- Dev Compose config: passed
- Prod Compose config: passed
- Prod + Traefik Compose config: passed
- Frontend lint: passed
- Frontend build: passed
