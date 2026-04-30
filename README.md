# AutoBid

Autonomous AI system for finding, generating, and submitting public tenders.

## Current Stack

- FastAPI backend with PostgreSQL, Redis, Celery worker, and Celery Beat.
- Vite + React customer dashboard protected by Clerk.
- Claude analysis and bid generation.
- DOCX and PDF bid output stored under `/data/bids`.
- Resend daily digest task at 07:00 Europe/Berlin.
- Playwright submission dry-run endpoint.

## Update Notes

- `docs/bids-tenders-update-and-troubleshooting-2026-04-27.md` documents the latest `/bids` layout update, PDF download wiring, tender percentage score display, validation checks, and troubleshooting steps.
- `docs/codex-audit-fixes-2026-04-27.md` documents earlier audit and stabilization work.

## Local Checks

```sh
docker compose -f infrastructure/docker-compose.yml config
python -m compileall backend/app backend/migrations
pytest backend/tests
cd frontend
npm run lint
npm run build
```

## VPS Release Outline

1. Rotate exposed local keys and create the production `.env` directly on the VPS.
2. Back up Postgres before each update.
3. Fetch a release tag, run Alembic migrations, rebuild the Docker stack, and verify `/health`.
4. Use `scripts/update-all-clients.sh --release-tag vX.Y.Z` only after the single-VPS path is proven.
