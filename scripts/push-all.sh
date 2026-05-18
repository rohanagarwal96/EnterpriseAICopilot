#!/usr/bin/env bash
set -euo pipefail

if [[ -z "${ACR_NAME:-}" ]]; then
  echo "ERROR: ACR_NAME environment variable is not set."
  echo "Usage: ACR_NAME=myregistry.azurecr.io bash scripts/push-all.sh"
  exit 1
fi

GIT_SHA=$(git rev-parse --short HEAD)
SERVICES=(backend frontend mcp-codebase mcp-confluence mcp-jira)

echo "Pushing to ${ACR_NAME} — tag: ${GIT_SHA}"
echo ""

for service in "${SERVICES[@]}"; do
  local_sha="copilot-${service}:${GIT_SHA}"
  local_latest="copilot-${service}:latest"
  remote_sha="${ACR_NAME}/copilot-${service}:${GIT_SHA}"
  remote_latest="${ACR_NAME}/copilot-${service}:latest"

  echo "==> ${service}"
  docker tag "${local_sha}"    "${remote_sha}"
  docker tag "${local_latest}" "${remote_latest}"
  docker push "${remote_sha}"
  docker push "${remote_latest}"
  echo ""
done

echo "=== All images pushed to ${ACR_NAME} ==="
