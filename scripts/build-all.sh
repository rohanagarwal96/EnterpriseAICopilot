#!/usr/bin/env bash
set -euo pipefail

GIT_SHA=$(git rev-parse --short HEAD)
echo "Building production images — tag: ${GIT_SHA}"
echo ""

build_image() {
  local name=$1
  local context=$2
  local dockerfile="${context}/Dockerfile.prod"
  echo "==> copilot-${name}:${GIT_SHA}"
  docker build -f "${dockerfile}" \
    -t "copilot-${name}:${GIT_SHA}" \
    -t "copilot-${name}:latest" \
    "${context}"
  SIZE=$(docker image inspect "copilot-${name}:${GIT_SHA}" \
    --format='{{.Size}}' | awk '{printf "%.0f MB", $1/1048576}')
  echo "    size: ${SIZE}"
  echo ""
}

build_image backend        ./backend
build_image frontend       ./frontend
build_image mcp-codebase   ./mcp-servers/codebase
build_image mcp-confluence ./mcp-servers/confluence
build_image mcp-jira       ./mcp-servers/jira

echo "=== Build complete. Image summary ==="
docker images --format "table {{.Repository}}\t{{.Tag}}\t{{.Size}}" \
  | grep -E "^copilot-.*${GIT_SHA}"
echo ""
echo "All images must be < 500MB."
