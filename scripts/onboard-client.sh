#!/usr/bin/env bash
set -euo pipefail

APP_DOMAIN="${APP_DOMAIN:-autobid.cloud}"
APP_DIR="${APP_DIR:-/opt/autobid}"
REPO_URL="${REPO_URL:-}"
RELEASE_TAG="${RELEASE_TAG:-}"
SERVER_IP="${SERVER_IP:-}"
SERVER_NAME=""
SUBDOMAIN=""
CUSTOMER_NAME=""
CUSTOMER_BRANCHE=""
CUSTOMER_REGION=""
CUSTOMER_CPV_CODES=""
CUSTOMER_STUNDENSATZ_EUR=""
CUSTOMER_MARGE_PROZENT=""
CUSTOMER_MIN_VOLUME_EUR=""
CUSTOMER_MAX_VOLUME_EUR=""
CUSTOMER_OWNER_ACTOR_ID="${CUSTOMER_OWNER_ACTOR_ID:-}"
DRY_RUN="false"
CONFIRM_PROVISION="false"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --name) CUSTOMER_NAME="$2"; SERVER_NAME="$2"; shift 2 ;;
    --subdomain) SUBDOMAIN="$2"; shift 2 ;;
    --branche) CUSTOMER_BRANCHE="$2"; shift 2 ;;
    --region) CUSTOMER_REGION="$2"; shift 2 ;;
    --cpv) CUSTOMER_CPV_CODES="$2"; shift 2 ;;
    --stundensatz) CUSTOMER_STUNDENSATZ_EUR="$2"; shift 2 ;;
    --marge) CUSTOMER_MARGE_PROZENT="$2"; shift 2 ;;
    --min-volume) CUSTOMER_MIN_VOLUME_EUR="$2"; shift 2 ;;
    --max-volume) CUSTOMER_MAX_VOLUME_EUR="$2"; shift 2 ;;
    --owner-actor-id) CUSTOMER_OWNER_ACTOR_ID="$2"; shift 2 ;;
    --repo-url) REPO_URL="$2"; shift 2 ;;
    --release-tag) RELEASE_TAG="$2"; shift 2 ;;
    --server-ip) SERVER_IP="$2"; shift 2 ;;
    --app-domain) APP_DOMAIN="$2"; shift 2 ;;
    --app-dir) APP_DIR="$2"; shift 2 ;;
    --dry-run) DRY_RUN="true"; shift ;;
    --confirm-provision) CONFIRM_PROVISION="true"; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

for required in CUSTOMER_NAME SUBDOMAIN CUSTOMER_BRANCHE CUSTOMER_REGION CUSTOMER_CPV_CODES REPO_URL RELEASE_TAG; do
  if [[ -z "${!required}" ]]; then
    echo "$required is required" >&2
    exit 2
  fi
done

if [[ "$DRY_RUN" == "true" ]]; then
  echo "Dry run: would onboard $CUSTOMER_NAME at https://$SUBDOMAIN.$APP_DOMAIN using $RELEASE_TAG"
  exit 0
fi

if [[ -z "$SERVER_IP" ]]; then
  if [[ "$CONFIRM_PROVISION" != "true" ]]; then
    echo "Refusing to provision a VPS without --confirm-provision. Use --server-ip to target an existing host." >&2
    exit 2
  fi
  command -v hcloud >/dev/null 2>&1 || { echo "hcloud CLI is required for provisioning" >&2; exit 2; }
  : "${HCLOUD_TOKEN:?set HCLOUD_TOKEN}"
  : "${HCLOUD_SSH_KEY_NAME:?set HCLOUD_SSH_KEY_NAME}"
  server_slug="$(echo "$SUBDOMAIN" | tr -cd '[:alnum:]-')"
  hcloud server create \
    --name "autobid-$server_slug" \
    --type "${HCLOUD_SERVER_TYPE:-cx22}" \
    --image "${HCLOUD_IMAGE:-ubuntu-24.04}" \
    --location "${HCLOUD_LOCATION:-fsn1}" \
    --ssh-key "$HCLOUD_SSH_KEY_NAME" \
    --label "app=autobid,client=$server_slug"
  SERVER_IP="$(hcloud server ip "autobid-$server_slug")"
fi

if [[ -n "${CLOUDFLARE_API_TOKEN:-}" && -n "${CLOUDFLARE_ZONE_ID:-}" ]]; then
  curl --fail --silent --show-error \
    -X POST "https://api.cloudflare.com/client/v4/zones/$CLOUDFLARE_ZONE_ID/dns_records" \
    -H "Authorization: Bearer $CLOUDFLARE_API_TOKEN" \
    -H "Content-Type: application/json" \
    --data "{\"type\":\"A\",\"name\":\"$SUBDOMAIN\",\"content\":\"$SERVER_IP\",\"ttl\":120,\"proxied\":false}" >/dev/null
else
  echo "Cloudflare env not set; create A record $SUBDOMAIN.$APP_DOMAIN -> $SERVER_IP manually."
fi

ssh "root@$SERVER_IP" "set -euo pipefail
  apt-get update
  apt-get install -y ca-certificates curl git jq
  install -m 0755 -d /etc/apt/keyrings
  curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  echo \"deb [arch=\$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu \$(. /etc/os-release && echo \$VERSION_CODENAME) stable\" > /etc/apt/sources.list.d/docker.list
  apt-get update
  apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
  mkdir -p '$APP_DIR'
  if [[ ! -d '$APP_DIR/.git' ]]; then git clone '$REPO_URL' '$APP_DIR'; fi
  cd '$APP_DIR'
  git fetch --tags
  git checkout '$RELEASE_TAG'
"

remote_env="$(cat <<EOF
ENVIRONMENT=production
AUTH_REQUIRED=true
AUTO_CREATE_DB_SCHEMA=false
REQUIRE_PRODUCTION_ENV=true
DATABASE_URL=postgresql://autobid_user:${POSTGRES_PASSWORD:?set POSTGRES_PASSWORD}@postgres:5432/autobid
POSTGRES_PASSWORD=${POSTGRES_PASSWORD}
REDIS_URL=redis://redis:6379
ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY:?set ANTHROPIC_API_KEY}
ANTHROPIC_BASE_URL=${ANTHROPIC_BASE_URL:-https://eu.api.anthropic.com}
ANTHROPIC_MODEL=${ANTHROPIC_MODEL:-claude-sonnet-4-6}
ANTHROPIC_PARSE_MODEL=${ANTHROPIC_PARSE_MODEL:-claude-opus-4-6}
ANTHROPIC_MATCH_MODEL=${ANTHROPIC_MATCH_MODEL:-claude-sonnet-4-6}
ANTHROPIC_BID_MODEL=${ANTHROPIC_BID_MODEL:-claude-opus-4-6}
ANTHROPIC_FILTER_MODEL=${ANTHROPIC_FILTER_MODEL:-claude-haiku-4-5}
CLERK_SECRET_KEY=${CLERK_SECRET_KEY:?set CLERK_SECRET_KEY}
CLERK_JWKS_URL=${CLERK_JWKS_URL:?set CLERK_JWKS_URL}
CLERK_AUTHORIZED_PARTIES=https://$SUBDOMAIN.$APP_DOMAIN
VITE_CLERK_PUBLISHABLE_KEY=${VITE_CLERK_PUBLISHABLE_KEY:?set VITE_CLERK_PUBLISHABLE_KEY}
VITE_API_URL=https://api.$SUBDOMAIN.$APP_DOMAIN
CORS_ORIGINS=https://$SUBDOMAIN.$APP_DOMAIN
DASHBOARD_BASE_URL=https://$SUBDOMAIN.$APP_DOMAIN
RESEND_API_KEY=${RESEND_API_KEY:?set RESEND_API_KEY}
DIGEST_FROM_EMAIL=${DIGEST_FROM_EMAIL:?set DIGEST_FROM_EMAIL}
DIGEST_TO_EMAIL=${DIGEST_TO_EMAIL:?set DIGEST_TO_EMAIL}
BID_OUTPUT_DIR=/data/bids
TENDER_DOCUMENT_DIR=/data/tenders
REPAIR_PACKET_DIR=/data/repair-packets
APP_DOMAIN=$SUBDOMAIN.$APP_DOMAIN
ACME_EMAIL=${ACME_EMAIL:?set ACME_EMAIL}
CUSTOMER_NAME=$CUSTOMER_NAME
CUSTOMER_BRANCHE=$CUSTOMER_BRANCHE
CUSTOMER_REGION=$CUSTOMER_REGION
CUSTOMER_CPV_CODES=$CUSTOMER_CPV_CODES
CUSTOMER_STUNDENSATZ_EUR=$CUSTOMER_STUNDENSATZ_EUR
CUSTOMER_MARGE_PROZENT=$CUSTOMER_MARGE_PROZENT
CUSTOMER_MIN_VOLUME_EUR=$CUSTOMER_MIN_VOLUME_EUR
CUSTOMER_MAX_VOLUME_EUR=$CUSTOMER_MAX_VOLUME_EUR
CUSTOMER_OWNER_ACTOR_ID=$CUSTOMER_OWNER_ACTOR_ID
EOF
)"

printf '%s\n' "$remote_env" | ssh "root@$SERVER_IP" "cat > '$APP_DIR/.env'"

ssh "root@$SERVER_IP" "set -euo pipefail
  cd '$APP_DIR'
  docker compose -f infrastructure/docker-compose.prod.yml -f infrastructure/docker-compose.traefik.yml config >/dev/null
  docker compose -f infrastructure/docker-compose.prod.yml -f infrastructure/docker-compose.traefik.yml run --rm backend alembic upgrade head
  docker compose -f infrastructure/docker-compose.prod.yml -f infrastructure/docker-compose.traefik.yml run --rm backend python -m app.scripts.seed_business
  docker compose -f infrastructure/docker-compose.prod.yml -f infrastructure/docker-compose.traefik.yml up -d --build
  curl --fail --silent --show-error 'https://$SUBDOMAIN.$APP_DOMAIN/health'
"

echo "Setup complete: https://$SUBDOMAIN.$APP_DOMAIN"
