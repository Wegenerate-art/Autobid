#!/usr/bin/env bash
set -euo pipefail

INVENTORY="${INVENTORY:-scripts/clients.example.json}"
RELEASE_TAG="${RELEASE_TAG:-}"
CONTINUE_ON_ERROR="false"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --inventory) INVENTORY="$2"; shift 2 ;;
    --release-tag) RELEASE_TAG="$2"; shift 2 ;;
    --continue-on-error) CONTINUE_ON_ERROR="true"; shift ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$RELEASE_TAG" ]]; then
  echo "Set --release-tag vX.Y.Z before running updates." >&2
  exit 2
fi

if ! command -v jq >/dev/null 2>&1; then
  echo "jq is required to read $INVENTORY." >&2
  exit 2
fi

count="$(jq length "$INVENTORY")"
for index in $(seq 0 $((count - 1))); do
  name="$(jq -r ".[$index].name" "$INVENTORY")"
  host="$(jq -r ".[$index].host" "$INVENTORY")"
  app_dir="$(jq -r ".[$index].app_dir" "$INVENTORY")"
  health_url="$(jq -r ".[$index].health_url" "$INVENTORY")"

  echo "==> Updating $name on $host"
  if ssh "$host" "set -euo pipefail
    cd '$app_dir'
    mkdir -p backups
    docker compose -f infrastructure/docker-compose.yml exec -T postgres pg_dump -U autobid_user autobid > backups/autobid-\$(date +%Y%m%d%H%M%S).sql
    git fetch --tags
    git checkout '$RELEASE_TAG'
    docker compose -f infrastructure/docker-compose.yml run --rm backend alembic upgrade head
    docker compose -f infrastructure/docker-compose.yml up -d --build
    curl --fail --silent --show-error '$health_url'
  "; then
    echo "==> $name updated"
  elif [[ "$CONTINUE_ON_ERROR" == "true" ]]; then
    echo "==> $name failed; continuing" >&2
  else
    echo "==> $name failed; stopping" >&2
    exit 1
  fi
done
