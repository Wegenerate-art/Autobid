#!/usr/bin/env bash
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-infrastructure/docker-compose.prod.yml}"
BACKUP_DIR="${BACKUP_DIR:-backups}"
DB_SERVICE="${DB_SERVICE:-postgres}"
DB_USER="${POSTGRES_USER:-autobid_user}"
DB_NAME="${POSTGRES_DB:-autobid}"

mkdir -p "$BACKUP_DIR"
timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_file="$BACKUP_DIR/autobid-$timestamp.sql"

docker compose -f "$COMPOSE_FILE" exec -T "$DB_SERVICE" pg_dump -U "$DB_USER" "$DB_NAME" > "$backup_file"
test -s "$backup_file"

echo "Backup written to $backup_file"
