#!/usr/bin/env bash
set -euo pipefail

COMPOSE_FILE="${COMPOSE_FILE:-infrastructure/docker-compose.prod.yml}"
DB_SERVICE="${DB_SERVICE:-postgres}"
DB_USER="${POSTGRES_USER:-autobid_user}"
DB_NAME="${POSTGRES_DB:-autobid}"

if [[ $# -ne 1 ]]; then
  echo "Usage: scripts/restore.sh backups/autobid-YYYYMMDDTHHMMSSZ.sql" >&2
  exit 2
fi

backup_file="$1"
if [[ ! -s "$backup_file" ]]; then
  echo "Backup file is missing or empty: $backup_file" >&2
  exit 2
fi

echo "Restoring $backup_file into $DB_NAME on $DB_SERVICE"
docker compose -f "$COMPOSE_FILE" exec -T "$DB_SERVICE" psql -U "$DB_USER" "$DB_NAME" < "$backup_file"
echo "Restore completed"
