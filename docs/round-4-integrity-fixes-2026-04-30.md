# Round-4 Integrity Fixes - 2026-04-30

The integrity assessment was correct. This update fixes the issues introduced by the Round-4 hardening pass while keeping the deployment model aligned with the PRD: one customer deployment owns a shared tender feed, while business-specific data remains scoped by membership.

## Fixed

| Issue | Resolution |
| --- | --- |
| Fresh tenders hidden after memberships exist | `/tenders` and tender detail are deployment-wide again, so newly scraped tenders remain visible before ADK evaluation creates matches. Tender document access only scopes when a tender has business-specific matches. |
| Any authenticated user could create a business | `POST /businesses` now allows first-user bootstrap, then requires an existing owner/admin membership. |
| Membership roles were unused | Added role helpers. Business updates require `admin`; submission dry-runs require `admin`; submission approvals require `owner`. |
| Robots check blocked async event loop | `can_fetch_url_async()` offloads the cached synchronous robots parser through `asyncio.to_thread`; TED and bund scrapers use the async helper. |
| JWKS connectivity failures looked like invalid tokens | Clerk JWKS connection failures now return `503 Identity provider unreachable` instead of `401 Authentication token is invalid`. |
| ADK match filtering happened after loading all rows | `list_matches()` accepts scoped business ids and filters in the SQL query. |
| Submission list was unscoped | `/submissions` now scopes through the associated bid's business when memberships exist. |
| Force seeding could silently overwrite profile data | `CUSTOMER_SEED_FORCE=true` now emits a warning before overwriting an existing business profile. |

## Operator Note

Membership enforcement intentionally falls open while the deployment has zero `business_membership` rows so the first customer can be bootstrapped. Once `seed_business` runs with `CUSTOMER_OWNER_ACTOR_ID`, the deployment flips to scoped mode: non-owner/non-admin Clerk users will receive 404 or 403 responses for business-scoped and operator actions until they are added as members.

## Verification

- Backend compile: passed
- Backend tests: 51 passed
- Alembic head: `j20260430`
- Dev Compose config: passed
- Prod Compose config: passed
- Prod + Traefik Compose config: passed
- Frontend lint: passed
- Frontend build: passed

## Still Open

- DB-backed master plane remains deferred.
- Live Clerk JWKS smoke test remains a staging task.
- Restore drill and Hetzner/Cloudflare provisioning remain operator tasks.
- Claude Vision/PDF/BoQ parser remains outside this fix pass.
