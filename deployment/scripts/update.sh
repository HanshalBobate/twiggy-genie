#!/usr/bin/env bash
set -euo pipefail

# shellcheck source=common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

AUTO_MODE="false"
FORCE="false"
TARGET_INPUT=""
PROFILE_ARGS=()

while [[ $# -gt 0 ]]; do
  case "$1" in
    --auto) AUTO_MODE="true"; shift ;;
    --force) FORCE="true"; shift ;;
    --profile)
      PROFILE_ARGS+=("--profile" "$2")
      shift 2
      ;;
    -h|--help)
      echo "Usage: ./scripts/update.sh [commit-sha] [--force] [--auto] [--profile ...]"
      exit 0
      ;;
    *)
      TARGET_INPUT="$1"
      shift
      ;;
  esac
done

if [[ "${AUTO_MODE}" == "true" ]]; then
  auto_enabled="$(env_get AUTO_UPDATE false)"
  if [[ "${auto_enabled,,}" != "true" ]]; then
    echo "[update] AUTO_UPDATE=false; automatic deployment disabled. Exiting safely."
    exit 0
  fi
fi

require_docker
require_git
validate_env_file

PREV_SHA="$(get_container_commit "${BACKEND_CONTAINER}")"
if [[ "${PREV_SHA}" == "NOT_DEPLOYED" || "${PREV_SHA}" == "UNKNOWN" ]]; then
  PREV_SHA="$(get_recorded_commit)"
fi

if [[ -n "${TARGET_INPUT}" ]]; then
  TARGET_SHA="${TARGET_INPUT}"
else
  echo "[update] Checking GitHub for latest $(github_repo)@$(github_branch) commit..."
  TARGET_SHA="$(query_github_latest_sha)"
fi

fetch_exact_commit "${TARGET_SHA}"
RESOLVED_SHA="$(git -C "${SRC_DIR}" rev-parse HEAD)"
NEW_TAG="$(short_sha "${RESOLVED_SHA}")"

BE_CURR="$(get_container_commit "${BACKEND_CONTAINER}")"
FE_CURR="$(get_container_commit "${FRONTEND_CONTAINER}")"

if [[ "${FORCE}" != "true" && "${BE_CURR}" == "${RESOLVED_SHA}" && "${FE_CURR}" == "${RESOLVED_SHA}" ]]; then
  echo "[update] Already running exact commit ${RESOLVED_SHA}. Nothing to update."
  exit 0
fi

# Non-destructive pre-update SQLite backup if backend is currently running
if docker inspect "${BACKEND_CONTAINER}" >/dev/null 2>&1; then
  echo "[update] Creating pre-update SQLite backup before updating..."
  if ! "${DEPLOY_DIR}/scripts/backup_db.sh"; then
    echo "WARNING: Pre-update backup skipped or failed (continuing without deleting existing volume)." >&2
  fi
fi

# Build new images FIRST; if build fails, previous deployment remains untouched!
echo "[update] Building new images for ${RESOLVED_SHA} (previous deployment remains live)..."
if ! build_images_for_commit "${RESOLVED_SHA}"; then
  echo "ERROR: Build failed for ${RESOLVED_SHA}. Previous deployment (${PREV_SHA}) was NOT replaced." >&2
  exit 1
fi

echo "[update] Switching services to IMAGE_TAG=${NEW_TAG} (persistent volume & .env preserved)..."
compose_up_tag "${NEW_TAG}" "${PROFILE_ARGS[@]}"

if ! wait_for_health "${BACKEND_CONTAINER}" 120 || ! wait_for_health "${FRONTEND_CONTAINER}" 120 || ! verify_running_commit "${RESOLVED_SHA}"; then
  echo "ERROR: New deployment (${RESOLVED_SHA}) failed health or commit verification!" >&2
  if [[ "${PREV_SHA}" =~ ^[0-9a-f]{40}$ ]]; then
    PREV_TAG="$(short_sha "${PREV_SHA}")"
    if docker image inspect "${BACKEND_IMAGE}:${PREV_TAG}" >/dev/null 2>&1 && docker image inspect "${FRONTEND_IMAGE}:${PREV_TAG}" >/dev/null 2>&1; then
      echo "[rollback] Restoring previous working deployment ${PREV_SHA} (tag ${PREV_TAG})..." >&2
      compose_up_tag "${PREV_TAG}" "${PROFILE_ARGS[@]}" || true
      wait_for_health "${BACKEND_CONTAINER}" 90 || true
      wait_for_health "${FRONTEND_CONTAINER}" 90 || true
      record_deployed_commit "${PREV_SHA}" "rollback_after_failed_${NEW_TAG}"
    else
      echo "ERROR: Previous images (${PREV_TAG}) not found locally for automatic rollback." >&2
    fi
  fi
  exit 1
fi

record_deployed_commit "${RESOLVED_SHA}" "update"
echo "============================================================"
echo "UPDATE SUCCESSFUL"
echo "Previous SHA : ${PREV_SHA}"
echo "Current SHA  : ${RESOLVED_SHA}"
echo "Image Tag    : ${NEW_TAG}"
echo "Volume       : twiggy_genie_data (preserved)"
echo "============================================================"
