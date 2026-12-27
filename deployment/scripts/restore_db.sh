#!/usr/bin/env bash
set -euo pipefail

# shellcheck source=common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

if [[ $# -ne 1 ]]; then
  echo "Usage: ./scripts/restore_db.sh backups/twiggy_genie_<timestamp>.db" >&2
  exit 2
fi

SRC_BACKUP="$1"
if [[ ! -f "${SRC_BACKUP}" ]]; then
  echo "ERROR: Backup file not found: ${SRC_BACKUP}" >&2
  exit 1
fi

require_docker

if docker inspect "${BACKEND_CONTAINER}" >/dev/null 2>&1; then
  echo "[restore] Saving safety backup of current DB first..."
  "${DEPLOY_DIR}/scripts/backup_db.sh" || true
fi

echo "[restore] Stopping backend briefly for safe restore (frontend stays untouched)..."
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" stop backend

echo "[restore] Copying ${SRC_BACKUP} into persistent volume twiggy_genie_data..."
docker run --rm \
  -v twiggy_genie_data:/app/data \
  -v "$(cd "$(dirname "${SRC_BACKUP}")" && pwd):/restore_src:ro" \
  python:3.13-slim \
  sh -c "cp '/restore_src/$(basename "${SRC_BACKUP}")' /app/data/twiggy_genie.db && rm -f /app/data/twiggy_genie.db-wal /app/data/twiggy_genie.db-shm && chown 10001:10001 /app/data/twiggy_genie.db"

echo "[restore] Restarting backend..."
docker compose --env-file "${ENV_FILE}" -f "${COMPOSE_FILE}" start backend
wait_for_health "${BACKEND_CONTAINER}" 90
echo "[restore] Restore complete."
