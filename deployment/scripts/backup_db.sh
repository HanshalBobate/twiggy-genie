#!/usr/bin/env bash
set -euo pipefail

# shellcheck source=common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

require_docker

if ! docker inspect "${BACKEND_CONTAINER}" >/dev/null 2>&1; then
  echo "ERROR: Backend container '${BACKEND_CONTAINER}' is not running." >&2
  exit 1
fi

ts="$(date -u +%Y%m%dT%H%M%SZ)"
dest="${BACKUP_DIR}/twiggy_genie_${ts}.db"

echo "[backup] Creating consistent online SQLite backup..."
MSYS_NO_PATHCONV=1 docker exec "${BACKEND_CONTAINER}" python -c "
import os, sqlite3, sys
src_path = '/app/data/twiggy_genie.db'
if not os.path.exists(src_path):
    print('NO_DB', file=sys.stderr)
    sys.exit(2)
src = sqlite3.connect(src_path)
dst = sqlite3.connect('/tmp/tg_backup.db')
src.backup(dst)
dst.close()
src.close()
"
MSYS_NO_PATHCONV=1 docker cp "${BACKEND_CONTAINER}:/tmp/tg_backup.db" "$(cygpath -w "${dest}" 2>/dev/null || printf '%s' "${dest}")"
MSYS_NO_PATHCONV=1 docker exec "${BACKEND_CONTAINER}" rm -f /tmp/tg_backup.db
chmod 600 "${dest}" 2>/dev/null || true

echo "[backup] Saved: ${dest}"
