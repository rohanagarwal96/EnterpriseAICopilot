#!/usr/bin/env bash
# Usage: bash infra/deploy.sh --resource-group <rg> [--location <loc>] [--prefix <pfx>] [--image-tag <tag>]
# Required env vars: AZURE_OPENAI_ENDPOINT, AZURE_OPENAI_API_KEY, ACR_NAME
set -euo pipefail

RESOURCE_GROUP=""
LOCATION="eastus"
PREFIX="copilot"
IMAGE_TAG=$(git rev-parse --short HEAD 2>/dev/null || echo "latest")

usage() {
  echo "Usage: $0 --resource-group <rg> [--location <loc>] [--prefix <pfx>] [--image-tag <tag>]" >&2
  exit 1
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --resource-group) RESOURCE_GROUP="$2"; shift 2 ;;
    --location)       LOCATION="$2";       shift 2 ;;
    --prefix)         PREFIX="$2";         shift 2 ;;
    --image-tag)      IMAGE_TAG="$2";      shift 2 ;;
    *) usage ;;
  esac
done

[[ -n "$RESOURCE_GROUP" ]] || usage

# Validate required env vars before touching Azure
: "${AZURE_OPENAI_ENDPOINT:?'Set AZURE_OPENAI_ENDPOINT before running deploy.sh'}"
: "${AZURE_OPENAI_API_KEY:?'Set AZURE_OPENAI_API_KEY before running deploy.sh'}"
: "${ACR_NAME:?'Set ACR_NAME (e.g. myregistry.azurecr.io) before running deploy.sh'}"

echo "=== Creating resource group: ${RESOURCE_GROUP} (${LOCATION}) ==="
az group create \
  --name "$RESOURCE_GROUP" \
  --location "$LOCATION" \
  --output none

echo "=== Deploying infra/main.bicep ==="
az deployment group create \
  --resource-group "$RESOURCE_GROUP" \
  --name main \
  --template-file infra/main.bicep \
  --parameters \
      prefix="$PREFIX" \
      location="$LOCATION" \
      openAiEndpoint="$AZURE_OPENAI_ENDPOINT" \
      openAiKey="$AZURE_OPENAI_API_KEY" \
      acrRegistry="$ACR_NAME" \
      imageTag="$IMAGE_TAG" \
  --output table

echo ""
echo "=== Deployment outputs ==="
az deployment group show \
  --resource-group "$RESOURCE_GROUP" \
  --name main \
  --query properties.outputs \
  --output json
