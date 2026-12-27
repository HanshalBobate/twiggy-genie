#!/bin/sh
set -eu

export PORT="${PORT:-8080}"
export BACKEND_PORT="${BACKEND_PORT:-8000}"
export FRONTEND_PORT="${FRONTEND_PORT:-3000}"
export APP_ENV="${APP_ENV:-production}"
export DEBUG="${DEBUG:-false}"
export DATABASE_URL="${DATABASE_URL:-sqlite:////app/data/twiggy_genie.db}"
export MCP_SERVER_URL="${MCP_SERVER_URL:-http://127.0.0.1:${BACKEND_PORT}/mcp}"
export BACKEND_URL="${BACKEND_URL:-http://127.0.0.1:${BACKEND_PORT}}"
export ENFORCE_OPEN_HOURS="${ENFORCE_OPEN_HOURS:-true}"

if [ "$APP_ENV" = "production" ] && [ -z "${SECRET_KEY:-}" ]; then
  echo "[selfhost] ERROR: SECRET_KEY is required when APP_ENV=production." >&2
  echo "[selfhost] Generate one with: openssl rand -hex 32" >&2
  exit 1
fi

BACKEND_PID=""
FRONTEND_PID=""
CADDY_PID=""

cleanup() {
  echo "[selfhost] Shutting down services..."
  for pid in "$CADDY_PID" "$FRONTEND_PID" "$BACKEND_PID"; do
    if [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null; then
      kill "$pid" 2>/dev/null || true
    fi
  done
  wait 2>/dev/null || true
}
trap cleanup INT TERM

echo "[selfhost] Running database migrations and idempotent dataset seed..."
cd /app/backend
python entrypoint.py

echo "[selfhost] Starting FastAPI backend on 127.0.0.1:${BACKEND_PORT}..."
uvicorn app.main:app --host 127.0.0.1 --port "${BACKEND_PORT}" --workers 1 &
BACKEND_PID=$!

# Wait for backend health
i=0
until python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:${BACKEND_PORT}/api/health', timeout=2)" >/dev/null 2>&1; do
  i=$((i + 1))
  if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
    echo "[selfhost] ERROR: Backend exited during startup." >&2
    exit 1
  fi
  if [ "$i" -ge 60 ]; then
    echo "[selfhost] ERROR: Backend failed to become healthy within 60s." >&2
    exit 1
  fi
  sleep 1
done
echo "[selfhost] Backend healthy."

echo "[selfhost] Starting Next.js frontend on 127.0.0.1:${FRONTEND_PORT}..."
cd /app/frontend
/usr/local/bin/node /app/frontend/node_modules/next/dist/bin/next start -H 127.0.0.1 -p "${FRONTEND_PORT}" &
FRONTEND_PID=$!

# Wait for frontend readiness
i=0
until /usr/local/bin/node -e "fetch('http://127.0.0.1:${FRONTEND_PORT}/').then(r=>process.exit(r.ok?0:1)).catch(()=>process.exit(1))" >/dev/null 2>&1; do
  i=$((i + 1))
  if ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
    echo "[selfhost] ERROR: Frontend exited during startup." >&2
    exit 1
  fi
  if [ "$i" -ge 60 ]; then
    echo "[selfhost] ERROR: Frontend failed to become ready within 60s." >&2
    exit 1
  fi
  sleep 1
done
echo "[selfhost] Frontend ready."

echo "[selfhost] Starting Caddy reverse proxy on :${PORT}..."
caddy run --config /app/Caddyfile --adapter caddyfile &
CADDY_PID=$!

# Monitor all three child processes; exit container if any dies unexpectedly
while true; do
  for name_pid in "backend:${BACKEND_PID}" "frontend:${FRONTEND_PID}" "caddy:${CADDY_PID}"; do
    name="${name_pid%%:*}"
    pid="${name_pid#*:}"
    if ! kill -0 "$pid" 2>/dev/null; then
      echo "[selfhost] ERROR: ${name} (pid ${pid}) exited unexpectedly; stopping container." >&2
      cleanup
      exit 1
    fi
  done
  sleep 2
done
