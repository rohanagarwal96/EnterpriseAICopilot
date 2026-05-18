# Deployment Runbook — Enterprise AI Copilot

## Architecture Overview

```
Azure VNet (10.0.0.0/16)
├── app-subnet (10.0.1.0/24)  ← Container Apps Environment + NAT Gateway egress
│   ├── frontend              (external HTTPS, port 80)
│   ├── backend               (internal, port 8000)
│   ├── mcp-codebase          (internal, port 8001)
│   ├── mcp-confluence        (internal, port 8002)
│   └── mcp-jira              (internal, port 8003)
├── data-subnet (10.0.2.0/24) ← Qdrant, Redis, Postgres private endpoints
└── pe-subnet (10.0.3.0/24)   ← Azure OpenAI private endpoint
```

All outbound traffic from app-subnet routes through a NAT Gateway with a fixed
static public IP. Add this IP to the Atlassian API allowlist for additional security.
Azure OpenAI traffic never leaves Microsoft's network.

## Prerequisites

| Tool | Minimum Version | Install |
|------|----------------|---------|
| Azure CLI | 2.50 | `winget install Microsoft.AzureCLI` |
| Bicep | 0.24 | `az bicep install` |
| Docker | 24 | Docker Desktop |
| Git Bash / bash | any | Git for Windows |

Log in and set your subscription:

```bash
az login
az account set --subscription "$AZURE_SUBSCRIPTION_ID"
```

Push images to ACR before deploying (requires `scripts/build-all.sh` from SPEC-27):

```bash
az acr login --name "${ACR_NAME%%.*}"   # strip .azurecr.io suffix
ACR_NAME=myregistry.azurecr.io bash scripts/push-all.sh
```

## Step-by-Step Deployment

### 1. Create the Azure OpenAI resource (one-time, manual)

The Bicep template assumes an Azure OpenAI Cognitive Services account named
`${PREFIX}-openai` already exists in the target resource group. Create it via
the Azure portal (Cognitive Services → Azure OpenAI) or CLI:

```bash
az cognitiveservices account create \
  --name "copilot-openai" \
  --resource-group "$RESOURCE_GROUP" \
  --location "$LOCATION" \
  --kind OpenAI \
  --sku S0 \
  --custom-domain "copilot-openai"
```

Deploy the GPT-4o and text-embedding-3-small models in Azure OpenAI Studio.

### 2. Set required environment variables

```bash
export AZURE_OPENAI_ENDPOINT="https://copilot-openai.openai.azure.com/"
export AZURE_OPENAI_API_KEY="<from Azure portal → Keys and Endpoint>"
export ACR_NAME="myregistry.azurecr.io"
```

### 3. Run the deploy script

```bash
bash infra/deploy.sh \
  --resource-group copilot-prod \
  --location eastus \
  --prefix copilot \
  --image-tag $(git rev-parse --short HEAD)
```

The script will:
1. Create the resource group if it doesn't exist
2. Deploy the Bicep template (VNet → private endpoint → Container Apps)
3. Print the frontend URL and NAT Gateway public IP on success

Typical deployment time: 8–12 minutes.

### 4. Note the outputs

```
frontendUrl   → https://<prefix>-frontend.<env-id>.eastus.azurecontainerapps.io
natGatewayIp  → <static-public-ip>   ← add to Atlassian IP allowlist
```

## Post-Deployment Verification

Run these checks after every deployment.

### AC-1: Health endpoint returns 200

```bash
curl -sf "https://$(az deployment group show \
  --resource-group copilot-prod --name main \
  --query 'properties.outputs.frontendUrl.value' -o tsv)/health" \
  && echo "PASS"
```

### AC-2: Azure OpenAI traffic stays private

Enable NSG flow logs on `pe-subnet` in the Azure portal
(Network Security Group → Diagnostic settings → Flow logs).
Send a test chat request and confirm NO flows appear from a public IP to
`privatelink.openai.azure.com`. All flows should originate from `10.0.1.0/24`.

### AC-3: MCP servers have no public endpoint

```bash
# Confirm mcp-codebase has no external ingress (should return nothing)
az containerapp show \
  --name copilot-mcp-codebase \
  --resource-group copilot-prod \
  --query "properties.configuration.ingress.external"
```

Expected output: `false`

### AC-4: Atlassian egress uses fixed IP

```bash
# Get NAT Gateway IP
az deployment group show \
  --resource-group copilot-prod --name main \
  --query 'properties.outputs.natGatewayIp.value' -o tsv
```

Add that IP to your Atlassian organization's IP allowlist:
Atlassian Admin → Security → IP allowlists.

### AC-5: Bicep template is valid

```bash
az bicep build --file infra/main.bicep
echo "Exit code: $?"
```

Expected: `Exit code: 0`

## Updating a Single Service

To redeploy only the backend with a new image (no infra changes):

```bash
az containerapp update \
  --name copilot-backend \
  --resource-group copilot-prod \
  --image "${ACR_NAME}/copilot-backend:$(git rev-parse --short HEAD)"
```

To redeploy all services (re-runs the full Bicep deployment):

```bash
bash infra/deploy.sh --resource-group copilot-prod --location eastus
```

Azure Bicep deployments are idempotent — re-running only updates changed resources.

## Rollback Procedure

To roll back to a previous image tag:

```bash
PREVIOUS_TAG=$(git log --oneline -2 | tail -1 | awk '{print substr($1,1,7)}')

for svc in backend frontend mcp-codebase mcp-confluence mcp-jira; do
  az containerapp update \
    --name "copilot-${svc}" \
    --resource-group copilot-prod \
    --image "${ACR_NAME}/copilot-${svc}:${PREVIOUS_TAG}"
done
```

To roll back the entire infrastructure (rare — VNet/NSG changes only):

```bash
bash infra/deploy.sh \
  --resource-group copilot-prod \
  --location eastus \
  --image-tag "$PREVIOUS_TAG"
```

## Destroying the Environment

```bash
az group delete --name copilot-prod --yes --no-wait
```

This deletes all resources in the resource group. The Azure OpenAI resource
will also be deleted; purge it from the portal if you need to reuse the name:
Cognitive Services → Manage deleted resources → Purge.
