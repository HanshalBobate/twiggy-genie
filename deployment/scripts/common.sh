#!/usr/bin/env bash
set -euo pipefail

DEPLOY_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
ENV_FILE="${DEPLOY_DIR}/.env"
COMPOSE_FILE="${DEPLOY_DIR}/docker-compose.yml"
STATE_DIR="${DEPLOY_DIR}/.state"
BUILD_DIR="${DEPLOY_DIR}/.build"
SRC_DIR="${BUILD_DIR}/src"
BACKUP_DIR="${DEPLOY_DIR}/backups"

DEFAULT_GITHUB_REPO="HanshalBobate/twiggy-genie"
DEFAULT_GITHUB_BRANCH="main"
BACKEND_IMAGE="twiggy-genie-backend"
FRONTEND_IMAGE="twiggy-genie-frontend"
BACKEND_CONTAINER="twiggy-genie-backend"
FRONTEND_CONTAINER="twiggy-genie-frontend"

mkdir -p "${STATE_DIR}" "${BUILD_DIR}" "${BACKUP_DIR}"

env_get() {
  local key="$1"
  local fallback="${2:-}"
  if [[ ! -f "${ENV_FILE}" ]]; then
    printf "%s" "${fallback}"
    return 0
  fi
  local line
  line="$(grep -E "^[[:space:]]*${key}=" "${ENV_FILE}" | tail -n 1 || true)"
  if [[ -z "${line}" ]]; then
    printf "%s" "${fallback}"
    return 0
  fi
  local val="${line#*=}"
  val="${val%$'\r'}"
  val="${val#\"}"
  val="${val%\"}"
  val="${val#\'}"
  val="${val%\'}"
  printf "%s" "${val}"
}

require_docker() {
  if ! command -v docker >/dev/null 2>&1; then
    echo "ERROR: Docker Engine is not installed or not on PATH." >&2
    exit 1
  fi
  if ! docker compose version >/dev/null 2>&1; then
    echo "ERROR: Docker Compose v2 plugin ('docker compose') is not available." >&2
    exit 1
  fi
  if ! docker info >/dev/null 2>&1; then
    echo "ERROR: Docker daemon is not running." >&2
    exit 1
  fi
}

require_git() {
  if ! command -v git >/dev/null 2>&1; then
    echo "ERROR: git is required to fetch commits from GitHub." >&2
    exit 1
  fi
}

validate_env_file() {
  if [[ ! -f "${ENV_FILE}" ]]; then
    echo "ERROR: Missing ${ENV_FILE}. Copy .env.example to .env or place the provided .env here." >&2
    exit 1
  fi

  # Restrict permissions on Unix-like systems (safe no-op if unsupported)
  chmod 600 "${ENV_FILE}" 2>/dev/null || true

  local app_env debug_val secret_key groq_key groq_keys db_url
  app_env="$(env_get APP_ENV production)"
  debug_val="$(env_get DEBUG false)"
  secret_key="$(env_get SECRET_KEY "")"
  groq_key="$(env_get GROQ_API_KEY "")"
  groq_keys="$(env_get GROQ_API_KEYS "")"
  db_url="$(env_get DATABASE_URL "sqlite:////app/data/twiggy_genie.db")"

  if [[ "${app_env}" == "production" && "${debug_val,,}" == "true" ]]; then
    echo "ERROR: DEBUG must be false when APP_ENV=production." >&2
    exit 1
  fi
  if [[ -z "${secret_key}" || "${secret_key}" == "dev-insecure-secret-key-change-in-production" || "${secret_key}" == REPLACE_WITH_* ]]; then
    echo "ERROR: SECRET_KEY is missing or still set to a placeholder in .env." >&2
    exit 1
  fi
  if [[ "${#secret_key}" -lt 32 ]]; then
    echo "ERROR: SECRET_KEY must be at least 32 characters long." >&2
    exit 1
  fi
  if [[ ( -z "${groq_key}" || "${groq_key}" == REPLACE_WITH_* ) && -z "${groq_keys}" ]]; then
    echo "ERROR: GROQ_API_KEY (or GROQ_API_KEYS) must be set in .env." >&2
    exit 1
  fi
  if [[ "${db_url}" != *"/app/data/"* ]]; then
    echo "WARNING: DATABASE_URL does not point inside /app/data/ — SQLite may not persist across updates!" >&2
  fi
}

github_repo() {
  env_get GITHUB_REPO "${DEFAULT_GITHUB_REPO}"
}

github_branch() {
  env_get GITHUB_BRANCH "${DEFAULT_GITHUB_BRANCH}"
}

query_github_latest_sha() {
  local repo branch sha=""
  repo="$(github_repo)"
  branch="$(github_branch)"

  # Prefer GitHub REST API (gives commit SHA cleanly without cloning)
  if command -v curl >/dev/null 2>&1; then
    local json=""
    json="$(curl -fsSL --max-time 15 \
      -H "Accept: application/vnd.github+json" \
      -H "User-Agent: twiggy-genie-deployer" \
      "https://api.github.com/repos/${repo}/commits/${branch}" 2>/dev/null || true)"
    if [[ -n "${json}" ]]; then
      if command -v python3 >/dev/null 2>&1; then
        sha="$(printf "%s" "${json}" | python3 -c "import sys,json; print(json.load(sys.stdin).get('sha',''))" 2>/dev/null || true)"
      elif command -v python >/dev/null 2>&1; then
        sha="$(printf "%s" "${json}" | python -c "import sys,json; print(json.load(sys.stdin).get('sha',''))" 2>/dev/null || true)"
      else
        sha="$(printf "%s" "${json}" | grep -oE '"sha"[[:space:]]*:[[:space:]]*"[0-9a-f]{40}"' | head -n 1 | grep -oE '[0-9a-f]{40}' || true)"
      fi
    fi
  fi

  # Fallback to git ls-remote (immune to anonymous GitHub API rate limits)
  if [[ ! "${sha}" =~ ^[0-9a-f]{40}$ ]] && command -v git >/dev/null 2>&1; then
    sha="$(git ls-remote "https://github.com/${repo}.git" "refs/heads/${branch}" 2>/dev/null | awk '{print $1}' | head -n 1 || true)"
  fi

  if [[ ! "${sha}" =~ ^[0-9a-f]{40}$ ]]; then
    echo "ERROR: Could not retrieve latest commit SHA for ${repo}@${branch}." >&2
    return 1
  fi
  printf "%s" "${sha}"
}

get_container_commit() {
  local container="$1"
  if ! docker inspect "${container}" >/dev/null 2>&1; then
    printf "NOT_DEPLOYED"
    return 0
  fi
  local sha=""
  sha="$(docker inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "${container}" 2>/dev/null || true)"
  if [[ -z "${sha}" || "${sha}" == "<no value>" ]]; then
    sha="$(MSYS_NO_PATHCONV=1 docker exec "${container}" cat /app/BUILD_COMMIT 2>/dev/null | tr -d '[:space:]' || true)"
  fi
  printf "%s" "${sha:-UNKNOWN}"
}

get_recorded_commit() {
  if [[ -f "${STATE_DIR}/deployed_commit" ]]; then
    tr -d '[:space:]' < "${STATE_DIR}/deployed_commit"
  else
    printf "NONE"
  fi
}

short_sha() {
  printf "%s" "${1:0:12}"
}

fetch_exact_commit() {
  local target_sha="$1"
  local repo="https://github.com/$(github_repo).git"
  local branch
  branch="$(github_branch)"

  if [[ ! -d "${SRC_DIR}/.git" ]]; then
    echo "[git] Cloning ${repo} into ${SRC_DIR}..."
    rm -rf "${SRC_DIR}"
    git clone --no-tags --branch "${branch}" "${repo}" "${SRC_DIR}"
  else
    echo "[git] Fetching updates from ${repo}..."
    git -C "${SRC_DIR}" fetch origin "${branch}" --no-tags
  fi

  # Ensure exact commit is present locally
  if ! git -C "${SRC_DIR}" cat-file -e "${target_sha}^{commit}" 2>/dev/null; then
    git -C "${SRC_DIR}" fetch origin "${target_sha}" --no-tags || {
      echo "ERROR: Commit ${target_sha} not found in ${repo}." >&2
      return 1
    }
  fi

  local resolved_sha
  resolved_sha="$(git -C "${SRC_DIR}" rev-parse "${target_sha}^{commit}")"
  git -C "${SRC_DIR}" checkout --force --detach "${resolved_sha}"

  local head_sha
  head_sha="$(git -C "${SRC_DIR}" rev-parse HEAD)"
  if [[ "${head_sha}" != "${resolved_sha}" ]]; then
    echo "ERROR: Checked-out HEAD (${head_sha}) does not match expected commit (${resolved_sha})." >&2
    return 1
  fi
  echo "[git] Checked out exact commit: ${head_sha}"
}

build_images_for_commit() {
  local target_sha="$1"
  local tag
  tag="$(short_sha "${target_sha}")"
  local proj_dir="${SRC_DIR}/twiggy-genie"

  if [[ ! -d "${proj_dir}/backend" || ! -d "${proj_dir}/frontend" ]]; then
    echo "ERROR: Expected twiggy-genie/backend and twiggy-genie/frontend in ${SRC_DIR}." >&2
    return 1
  fi

  # Copy deployment-managed Dockerfiles & strict .dockerignore files into build staging dir
  # (keeps deployment/.env completely OUTSIDE both Docker build contexts)
  cp "${DEPLOY_DIR}/docker/Dockerfile.backend" "${proj_dir}/Dockerfile.backend"
  cp "${DEPLOY_DIR}/docker/backend.dockerignore" "${proj_dir}/Dockerfile.backend.dockerignore"
  cp "${DEPLOY_DIR}/docker/Dockerfile.frontend" "${proj_dir}/frontend/Dockerfile.frontend"
  cp "${DEPLOY_DIR}/docker/frontend.dockerignore" "${proj_dir}/frontend/Dockerfile.frontend.dockerignore"

  echo "[build] Building ${BACKEND_IMAGE}:${tag} (BUILD_COMMIT_SHA=${target_sha})..."
  (cd "${proj_dir}" && docker build \
    -f "Dockerfile.backend" \
    --build-arg "BUILD_COMMIT_SHA=${target_sha}" \
    -t "${BACKEND_IMAGE}:${tag}" \
    ".")

  echo "[build] Building ${FRONTEND_IMAGE}:${tag} (BUILD_COMMIT_SHA=${target_sha})..."
  (cd "${proj_dir}/frontend" && docker build \
    -f "Dockerfile.frontend" \
    --build-arg "BUILD_COMMIT_SHA=${target_sha}" \
    -t "${FRONTEND_IMAGE}:${tag}" \
    ".")

  echo "[build] Built immutable images tagged '${tag}'."
}

compose_up_tag() {
  local tag="$1"
  shift || true
  IMAGE_TAG="${tag}" docker compose \
    --env-file "${ENV_FILE}" \
    -f "${COMPOSE_FILE}" \
    "$@" \
    up -d --no-build
}

wait_for_health() {
  local container="$1"
  local max_wait="${2:-120}"
  local elapsed=0

  echo "[health] Waiting for ${container} to become healthy (timeout ${max_wait}s)..."
  while (( elapsed < max_wait )); do
    local state status
    state="$(docker inspect --format '{{.State.Status}}' "${container}" 2>/dev/null || echo "missing")"
    status="$(docker inspect --format '{{if .State.Health}}{{.State.Health.Status}}{{else}}none{{end}}' "${container}" 2>/dev/null || echo "none")"

    if [[ "${state}" == "exited" || "${state}" == "dead" ]]; then
      echo "ERROR: ${container} stopped unexpectedly (state=${state}). Recent logs:" >&2
      docker logs --tail 40 "${container}" >&2 || true
      return 1
    fi
    if [[ "${status}" == "healthy" ]]; then
      echo "[health] ${container} is healthy."
      return 0
    fi
    if [[ "${status}" == "unhealthy" ]]; then
      echo "ERROR: ${container} reported unhealthy. Recent logs:" >&2
      docker logs --tail 40 "${container}" >&2 || true
      return 1
    fi
    sleep 3
    elapsed=$((elapsed + 3))
  done
  echo "ERROR: Timed out waiting for ${container} health check." >&2
  docker logs --tail 40 "${container}" >&2 || true
  return 1
}

verify_running_commit() {
  local expected_sha="$1"
  local be_sha fe_sha
  be_sha="$(get_container_commit "${BACKEND_CONTAINER}")"
  fe_sha="$(get_container_commit "${FRONTEND_CONTAINER}")"

  echo "[verify] Expected SHA : ${expected_sha}"
  echo "[verify] Backend SHA  : ${be_sha}"
  echo "[verify] Frontend SHA : ${fe_sha}"

  if [[ "${be_sha}" != "${expected_sha}" || "${fe_sha}" != "${expected_sha}" ]]; then
    echo "ERROR: Running container commit mismatch!" >&2
    return 1
  fi
  echo "[verify] Both containers verified at exact commit ${expected_sha}."
}

record_deployed_commit() {
  local sha="$1"
  local action="${2:-deploy}"
  printf "%s\n" "${sha}" > "${STATE_DIR}/deployed_commit"
  printf "%s | %s | %s\n" "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "${action}" "${sha}" >> "${STATE_DIR}/deploy_history.log"
}
