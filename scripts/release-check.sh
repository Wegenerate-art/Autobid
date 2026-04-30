#!/usr/bin/env bash
set -euo pipefail

created_env_file=0
if [ ! -f .env ]; then
  : > .env
  created_env_file=1
fi
cleanup_env_file() {
  if [ "$created_env_file" = "1" ]; then
    rm -f .env
  fi
}
trap cleanup_env_file EXIT

python -m compileall backend/app backend/migrations
python -m pytest backend/tests
docker compose -f infrastructure/docker-compose.yml config >/dev/null
export POSTGRES_PASSWORD="${POSTGRES_PASSWORD:-release-check-pass}"
export DATABASE_URL="${DATABASE_URL:-postgresql://prod_user:prod_pass@postgres:5432/autobid}"
export REDIS_URL="${REDIS_URL:-redis://redis:6379}"
export VITE_API_URL="${VITE_API_URL:-https://api.customer.autobid.example}"
export VITE_CLERK_PUBLISHABLE_KEY="${VITE_CLERK_PUBLISHABLE_KEY:-pk_test_release}"
export ANTHROPIC_API_KEY="${ANTHROPIC_API_KEY:-test-key}"
export ANTHROPIC_BASE_URL="${ANTHROPIC_BASE_URL:-https://eu.api.anthropic.com}"
export CLERK_SECRET_KEY="${CLERK_SECRET_KEY:-test-clerk}"
export CLERK_JWKS_URL="${CLERK_JWKS_URL:-https://clerk.example/.well-known/jwks.json}"
export CLERK_AUTHORIZED_PARTIES="${CLERK_AUTHORIZED_PARTIES:-https://customer.autobid.example}"
export CORS_ORIGINS="${CORS_ORIGINS:-https://customer.autobid.example}"
export DASHBOARD_BASE_URL="${DASHBOARD_BASE_URL:-https://customer.autobid.example}"
export RESEND_API_KEY="${RESEND_API_KEY:-test-resend}"
export DIGEST_FROM_EMAIL="${DIGEST_FROM_EMAIL:-AutoBid <digest@example.com>}"
export DIGEST_TO_EMAIL="${DIGEST_TO_EMAIL:-ops@example.com}"
export APP_DOMAIN="${APP_DOMAIN:-customer.autobid.example}"
export ACME_EMAIL="${ACME_EMAIL:-ops@example.com}"
docker compose -f infrastructure/docker-compose.prod.yml config >/dev/null
docker compose -f infrastructure/docker-compose.prod.yml -f infrastructure/docker-compose.traefik.yml config >/dev/null

(
  cd backend
  python -m alembic heads
)

(
  cd frontend
  npm run lint
  npm run build
)

echo "Release checks passed"
