#!/usr/bin/env bash
set -euo pipefail

# shellcheck source=common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

TARGET_INPUT=""
PROFILE_ARGS=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --profile)
      PROFILE_ARGS+=("--profile" "$2")
      shift 2
      ;;
    -h|--help)
      echo "Usage: ./scripts/deploy.sh [commit-sha] [--profile proxy] [--profile quick-tunnel|--profile named-tunnel]"
      exit 0
      ;;
    *)
      TARGET_INPUT="$1"
      shift
      ;;
  esac
done

require_docker
require_git
validate_env_file

TARGET_SHA="${TARGET_INPUT:-${TARGET_COMMIT_SHA:-}}"
if [[ -z "${TARGET_SHA}" ]]; then
  echo "[deploy] Resolving latest commit on $(github_repo)@$(github_branch)..."
  TARGET_SHA="$(query_github_latest_sha)"
fi

fetch_exact_commit "${TARGET_SHA}"
RESOLVED_SHA="$(git -C "${SRC_DIR}" rev-parse HEAD)"
TAG="$(short_sha "${RESOLVED_SHA}")"

# Build immutable SHA-tagged images BEFORE touching any running containers or volumes
build_images_for_commit "${RESOLVED_SHA}"

echo "[deploy] Starting Twiggy Genie stack with IMAGE_TAG=${TAG}..."
compose_up_tag "${TAG}" "${PROFILE_ARGS[@]}"

wait_for_health "${BACKEND_CONTAINER}" 120
wait_for_health "${FRONTEND_CONTAINER}" 120
verify_running_commit "${RESOLVED_SHA}"
record_deployed_commit "${RESOLVED_SHA}" "deploy"

fe_bind="$(env_get FRONTEND_BIND 127.0.0.1)"
fe_port="$(env_get FRONTEND_PORT 3000)"
be_bind="$(env_get BACKEND_BIND 127.0.0.1)"
be_port="$(env_get BACKEND_PORT 8000)"

echo "============================================================"
echo "DEPLOYMENT SUCCESSFUL"
echo "Commit SHA : ${RESOLVED_SHA}"
echo "Image Tag  : ${TAG}"
echo "Frontend   : http://${fe_bind}:${fe_port}"
echo "Backend    : http://${be_bind}:${be_port}/api/health"
echo "MCP URL    : http://${be_bind}:${be_port}/mcp"
echo "============================================================"
