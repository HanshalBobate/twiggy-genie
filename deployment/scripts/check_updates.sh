#!/usr/bin/env bash
set -euo pipefail

# shellcheck source=common.sh
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/common.sh"

FAIL_ON_UPDATE="false"
for arg in "$@"; do
  case "${arg}" in
    --fail-on-update) FAIL_ON_UPDATE="true" ;;
    -h|--help)
      echo "Usage: ./scripts/check_updates.sh [--fail-on-update]"
      exit 0
      ;;
    *)
      echo "Unknown option: ${arg}" >&2
      exit 2
      ;;
  esac
done

check_enabled="$(env_get CHECK_UPDATES true)"
if [[ "${check_enabled,,}" != "true" ]]; then
  echo "[check_updates] CHECK_UPDATES=false in .env; skipping GitHub check."
  exit 0
fi

repo="$(github_repo)"
branch="$(github_branch)"

echo "[check_updates] Querying GitHub: ${repo}@${branch}..."
latest_sha="$(query_github_latest_sha)"

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
  be_sha="$(get_container_commit "${BACKEND_CONTAINER}")"
  fe_sha="$(get_container_commit "${FRONTEND_CONTAINER}")"
else
  be_sha="DOCKER_UNAVAILABLE"
  fe_sha="DOCKER_UNAVAILABLE"
fi
recorded_sha="$(get_recorded_commit)"

echo "------------------------------------------------------------"
echo "Repository       : https://github.com/${repo} (${branch})"
echo "Latest GitHub SHA: ${latest_sha}"
echo "Deployed Backend : ${be_sha}"
echo "Deployed Frontend: ${fe_sha}"
echo "Recorded SHA     : ${recorded_sha}"
echo "AUTO_UPDATE      : $(env_get AUTO_UPDATE false)"
echo "------------------------------------------------------------"

if [[ "${be_sha}" == "${latest_sha}" && "${fe_sha}" == "${latest_sha}" ]]; then
  echo "STATUS: CURRENT — Deployment is running the latest commit."
  exit 0
fi

if [[ "${be_sha}" != "${fe_sha}" && "${be_sha}" != "NOT_DEPLOYED" && "${fe_sha}" != "NOT_DEPLOYED" && "${be_sha}" != "DOCKER_UNAVAILABLE" ]]; then
  echo "STATUS: DRIFT_DETECTED — Backend and frontend are on different commits."
else
  echo "STATUS: UPDATE_AVAILABLE — Newer commit available: ${latest_sha}"
fi

echo "Run './scripts/update.sh' to build and deploy ${latest_sha}."
if [[ "${FAIL_ON_UPDATE}" == "true" ]]; then
  exit 10
fi
exit 0
