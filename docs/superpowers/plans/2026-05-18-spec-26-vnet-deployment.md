# SPEC-26: Private VNet Deployment Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Define the Azure infrastructure as code (Bicep) to run the Enterprise AI Copilot in a private, tenant-isolated Azure environment — Azure OpenAI behind a private endpoint, MCP servers internal-only, all egress through a NAT Gateway with a static IP.

**Architecture:** Six Bicep files — `main.bicep` orchestrates three modules (`vnet.bicep`, `openai.bicep`, `container-apps.bicep`). The VNet has three subnets: `app-subnet` (Container Apps + NAT Gateway), `data-subnet` (Qdrant/Redis/Postgres private), `pe-subnet` (Azure OpenAI private endpoint). Frontend is publicly reachable; MCP servers are internal-only with no public ingress. A bash wrapper `deploy.sh` handles `az deployment group create`.

**Tech Stack:** Azure Bicep 0.24+, Azure CLI 2.50+, Azure Container Apps, Azure Virtual Network, Azure Private Endpoints, Azure NAT Gateway, Azure Private DNS Zones.

---

## File Map

| File | Action | Responsibility |
|------|--------|----------------|
| `infra/vnet.bicep` | Create | VNet (10.0.0.0/16), 3 subnets, 3 NSGs, NAT Gateway, public IP |
| `infra/openai.bicep` | Create | Private endpoint for Azure OpenAI, private DNS zone, DNS zone link, DNS zone group |
| `infra/container-apps.bicep` | Create | Log Analytics, Container Apps Environment, 5 container app definitions |
| `infra/main.bicep` | Create | Orchestrator — declares params, calls all 3 modules, surfaces outputs |
| `infra/deploy.sh` | Create | CLI wrapper around `az deployment group create` with flag-based arg parsing |
| `docs/deployment.md` | Create | Architecture overview, deployment runbook, post-deployment checklist, rollback |
| `.env.example` | Modify | Add `ACR_NAME` and `AZURE_SUBSCRIPTION_ID` variables with descriptions |
| `README.md` | Modify | Mark SPEC-26 ✅ Complete, append changelog entry |

---

## Task 1: Branch scaffold and .env.example update

**Files:**
- Delete: `infra/.gitkeep`
- Modify: `.env.example`

- [ ] **Step 1: Verify you are on the spec branch**

```bash
git branch --show-current
```

Expected output: `spec/26-vnet-deployment`

- [ ] **Step 2: Remove the placeholder gitkeep**

```bash
rm infra/.gitkeep
```

- [ ] **Step 3: Add deployment env vars to .env.example**

Open `.env.example` and append after the `# --- Feature Flags ---` section:

```bash
# --- Azure Deployment (SPEC-26) ---
# Azure subscription ID — find it in the Azure portal or via: az account show --query id -o tsv
AZURE_SUBSCRIPTION_ID=<your-subscription-id>
# Azure Container Registry hostname (e.g. myregistry.azurecr.io)
# Create one with: az acr create --name <name> --resource-group <rg> --sku Basic
ACR_NAME=<your-registry>.azurecr.io
```

- [ ] **Step 4: Commit**

```bash
git add infra/.gitkeep .env.example
git commit -m "[SPEC-26] scaffold: remove gitkeep, add deployment env vars to .env.example"
```

---

## Task 2: Write infra/vnet.bicep

**Files:**
- Create: `infra/vnet.bicep`

This file declares the VNet with three subnets, three NSGs (one per subnet), a static public IP, and a NAT Gateway attached to app-subnet.

- [ ] **Step 1: Create infra/vnet.bicep**

```bicep
@description('Resource prefix for all resources')
param prefix string

@description('Azure region for deployment')
param location string

// ── Static public IP for NAT Gateway ────────────────────────────────────────

resource natPublicIp 'Microsoft.Network/publicIPAddresses@2023-04-01' = {
  name: '${prefix}-nat-pip'
  location: location
  sku: { name: 'Standard' }
  properties: { publicIPAllocationMethod: 'Static' }
}

// ── NAT Gateway ──────────────────────────────────────────────────────────────

resource natGateway 'Microsoft.Network/natGateways@2023-04-01' = {
  name: '${prefix}-nat-gw'
  location: location
  sku: { name: 'Standard' }
  properties: {
    publicIpAddresses: [{ id: natPublicIp.id }]
    idleTimeoutInMinutes: 4
  }
}

// ── NSG: app-subnet — allow HTTPS inbound from internet, deny everything else ─

resource appNsg 'Microsoft.Network/networkSecurityGroups@2023-04-01' = {
  name: '${prefix}-app-nsg'
  location: location
  properties: {
    securityRules: [
      {
        name: 'Allow-HTTPS-Inbound'
        properties: {
          priority: 100
          protocol: 'Tcp'
          access: 'Allow'
          direction: 'Inbound'
          sourceAddressPrefix: 'Internet'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '443'
        }
      }
      {
        name: 'Deny-All-Inbound'
        properties: {
          priority: 4096
          protocol: '*'
          access: 'Deny'
          direction: 'Inbound'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
        }
      }
    ]
  }
}

// ── NSG: data-subnet — allow inbound from app-subnet only ────────────────────

resource dataNsg 'Microsoft.Network/networkSecurityGroups@2023-04-01' = {
  name: '${prefix}-data-nsg'
  location: location
  properties: {
    securityRules: [
      {
        name: 'Allow-From-AppSubnet'
        properties: {
          priority: 100
          protocol: '*'
          access: 'Allow'
          direction: 'Inbound'
          sourceAddressPrefix: '10.0.1.0/24'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
        }
      }
      {
        name: 'Deny-All-Inbound'
        properties: {
          priority: 4096
          protocol: '*'
          access: 'Deny'
          direction: 'Inbound'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
        }
      }
    ]
  }
}

// ── NSG: pe-subnet — allow inbound from app-subnet only ─────────────────────

resource peNsg 'Microsoft.Network/networkSecurityGroups@2023-04-01' = {
  name: '${prefix}-pe-nsg'
  location: location
  properties: {
    securityRules: [
      {
        name: 'Allow-From-AppSubnet'
        properties: {
          priority: 100
          protocol: '*'
          access: 'Allow'
          direction: 'Inbound'
          sourceAddressPrefix: '10.0.1.0/24'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
        }
      }
      {
        name: 'Deny-All-Inbound'
        properties: {
          priority: 4096
          protocol: '*'
          access: 'Deny'
          direction: 'Inbound'
          sourceAddressPrefix: '*'
          sourcePortRange: '*'
          destinationAddressPrefix: '*'
          destinationPortRange: '*'
        }
      }
    ]
  }
}

// ── VNet with three subnets ──────────────────────────────────────────────────

resource vnet 'Microsoft.Network/virtualNetworks@2023-04-01' = {
  name: '${prefix}-vnet'
  location: location
  properties: {
    addressSpace: { addressPrefixes: ['10.0.0.0/16'] }
    subnets: [
      {
        // app-subnet: Container Apps + outbound via NAT Gateway
        name: 'app-subnet'
        properties: {
          addressPrefix: '10.0.1.0/24'
          networkSecurityGroup: { id: appNsg.id }
          natGateway: { id: natGateway.id }
          delegations: [
            {
              name: 'container-apps-delegation'
              properties: { serviceName: 'Microsoft.App/environments' }
            }
          ]
        }
      }
      {
        // data-subnet: Qdrant, Redis, Postgres private endpoints
        name: 'data-subnet'
        properties: {
          addressPrefix: '10.0.2.0/24'
          networkSecurityGroup: { id: dataNsg.id }
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
      {
        // pe-subnet: Azure OpenAI private endpoint
        name: 'pe-subnet'
        properties: {
          addressPrefix: '10.0.3.0/24'
          networkSecurityGroup: { id: peNsg.id }
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
    ]
  }
}

// ── Outputs consumed by other modules ────────────────────────────────────────

output vnetId string = vnet.id
output appSubnetId string = vnet.properties.subnets[0].id
output dataSubnetId string = vnet.properties.subnets[1].id
output peSubnetId string = vnet.properties.subnets[2].id
output natGatewayIp string = natPublicIp.properties.ipAddress
```

- [ ] **Step 2: Validate the Bicep syntax (install Bicep first if needed)**

```bash
# Install/upgrade Bicep via Azure CLI (one-time)
az bicep install --version latest 2>/dev/null || az bicep upgrade

# Build (compiles to ARM — exit 0 means valid Bicep)
az bicep build --file infra/vnet.bicep
```

Expected: exits 0, produces `infra/vnet.json` (delete it — it's build artefact, not checked in)

```bash
rm -f infra/vnet.json
```

- [ ] **Step 3: Commit**

```bash
git add infra/vnet.bicep
git commit -m "[SPEC-26] add infra/vnet.bicep: VNet, subnets, NSGs, NAT Gateway"
```

---

## Task 3: Write infra/openai.bicep

**Files:**
- Create: `infra/openai.bicep`

This file wires the private endpoint for the Azure OpenAI Cognitive Services account into `pe-subnet`, creates a private DNS zone for `privatelink.openai.azure.com`, links it to the VNet, and binds the DNS zone to the endpoint so DNS queries resolve to the private IP instead of the public endpoint.

- [ ] **Step 1: Create infra/openai.bicep**

```bicep
@description('Resource prefix for all resources')
param prefix string

@description('Azure region (private endpoints must be in the same region as their target resource)')
param location string

@description('Resource ID of pe-subnet (from vnet.bicep output)')
param peSubnetId string

@description('Resource ID of the VNet (from vnet.bicep output)')
param vnetId string

// ── Private Endpoint ─────────────────────────────────────────────────────────
// Points at the Azure OpenAI Cognitive Services account named ${prefix}-openai.
// That account must already exist in the same resource group before deployment.

resource privateEndpoint 'Microsoft.Network/privateEndpoints@2023-04-01' = {
  name: '${prefix}-openai-pe'
  location: location
  properties: {
    subnet: { id: peSubnetId }
    privateLinkServiceConnections: [
      {
        name: 'openai-connection'
        properties: {
          privateLinkServiceId: resourceId(
            'Microsoft.CognitiveServices/accounts',
            '${prefix}-openai'
          )
          groupIds: ['account']
        }
      }
    ]
  }
}

// ── Private DNS Zone ─────────────────────────────────────────────────────────
// Resolves *.openai.azure.com to private IPs within the VNet.

resource privateDnsZone 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.openai.azure.com'
  location: 'global'
}

resource privateDnsZoneLink 'Microsoft.Network/privateDnsZones/virtualNetworkLinks@2020-06-01' = {
  parent: privateDnsZone
  name: '${prefix}-openai-dns-link'
  location: 'global'
  properties: {
    registrationEnabled: false
    virtualNetwork: { id: vnetId }
  }
}

// ── DNS Zone Group ────────────────────────────────────────────────────────────
// Auto-registers the private endpoint IP in the DNS zone.

resource privateDnsZoneGroup 'Microsoft.Network/privateEndpoints/privateDnsZoneGroups@2023-04-01' = {
  parent: privateEndpoint
  name: 'openai-dns-zone-group'
  properties: {
    privateDnsZoneConfigs: [
      {
        name: 'openai-dns-config'
        properties: { privateDnsZoneId: privateDnsZone.id }
      }
    ]
  }
}
```

- [ ] **Step 2: Validate syntax**

```bash
az bicep build --file infra/openai.bicep
rm -f infra/openai.json
```

Expected: exits 0.

- [ ] **Step 3: Commit**

```bash
git add infra/openai.bicep
git commit -m "[SPEC-26] add infra/openai.bicep: private endpoint + DNS zone for Azure OpenAI"
```

---

## Task 4: Write infra/container-apps.bicep

**Files:**
- Create: `infra/container-apps.bicep`

This file provisions a Log Analytics workspace (required by Container Apps), the Container Apps Environment in `app-subnet`, and five container app definitions: `frontend` (external ingress on port 80), `backend` (internal, port 8000), and three MCP servers (all internal).

- [ ] **Step 1: Create infra/container-apps.bicep**

```bicep
@description('Resource prefix')
param prefix string

@description('Azure region')
param location string

@description('Resource ID of app-subnet (from vnet.bicep)')
param appSubnetId string

@description('Azure OpenAI endpoint URL — passed to backend as env var')
param openAiEndpoint string

@description('Azure OpenAI API key — stored as a Container Apps secret')
@secure()
param openAiKey string

@description('Azure Container Registry hostname (e.g. myregistry.azurecr.io)')
param acrRegistry string

@description('Image tag to deploy')
param imageTag string = 'latest'

// ── Log Analytics workspace (required by Container Apps) ─────────────────────

resource logAnalytics 'Microsoft.OperationalInsights/workspaces@2022-10-01' = {
  name: '${prefix}-logs'
  location: location
  properties: {
    sku: { name: 'PerGB2018' }
    retentionInDays: 30
  }
}

// ── Container Apps Environment ────────────────────────────────────────────────

resource caEnv 'Microsoft.App/managedEnvironments@2023-05-01' = {
  name: '${prefix}-ca-env'
  location: location
  properties: {
    vnetConfiguration: {
      infrastructureSubnetId: appSubnetId
      internal: false
    }
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logAnalytics.properties.customerId
        sharedKey: logAnalytics.listKeys().primarySharedKey
      }
    }
  }
}

// ── Backend (internal, port 8000) ─────────────────────────────────────────────

resource backend 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${prefix}-backend'
  location: location
  properties: {
    managedEnvironmentId: caEnv.id
    configuration: {
      ingress: {
        external: false
        targetPort: 8000
        transport: 'http'
      }
      secrets: [
        { name: 'openai-key', value: openAiKey }
      ]
    }
    template: {
      containers: [
        {
          name: 'backend'
          image: '${acrRegistry}/copilot-backend:${imageTag}'
          resources: { cpu: json('1.0'), memory: '1Gi' }
          env: [
            { name: 'AZURE_OPENAI_ENDPOINT', value: openAiEndpoint }
            { name: 'AZURE_OPENAI_API_KEY', secretRef: 'openai-key' }
            { name: 'LANGSMITH_TRACING', value: 'false' }
          ]
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 3 }
    }
  }
}

// ── Frontend (external, port 80) ──────────────────────────────────────────────

resource frontend 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${prefix}-frontend'
  location: location
  properties: {
    managedEnvironmentId: caEnv.id
    configuration: {
      ingress: {
        external: true
        targetPort: 80
        transport: 'http'
      }
    }
    template: {
      containers: [
        {
          name: 'frontend'
          image: '${acrRegistry}/copilot-frontend:${imageTag}'
          resources: { cpu: json('0.5'), memory: '256Mi' }
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 2 }
    }
  }
}

// ── MCP Codebase (internal, port 8001) ───────────────────────────────────────

resource mcpCodebase 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${prefix}-mcp-codebase'
  location: location
  properties: {
    managedEnvironmentId: caEnv.id
    configuration: {
      ingress: {
        external: false
        targetPort: 8001
        transport: 'http'
      }
    }
    template: {
      containers: [
        {
          name: 'mcp-codebase'
          image: '${acrRegistry}/copilot-mcp-codebase:${imageTag}'
          resources: { cpu: json('0.5'), memory: '512Mi' }
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 2 }
    }
  }
}

// ── MCP Confluence (internal, port 8002) ─────────────────────────────────────

resource mcpConfluence 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${prefix}-mcp-confluence'
  location: location
  properties: {
    managedEnvironmentId: caEnv.id
    configuration: {
      ingress: {
        external: false
        targetPort: 8002
        transport: 'http'
      }
    }
    template: {
      containers: [
        {
          name: 'mcp-confluence'
          image: '${acrRegistry}/copilot-mcp-confluence:${imageTag}'
          resources: { cpu: json('0.5'), memory: '256Mi' }
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 2 }
    }
  }
}

// ── MCP Jira (internal, port 8003) ───────────────────────────────────────────

resource mcpJira 'Microsoft.App/containerApps@2023-05-01' = {
  name: '${prefix}-mcp-jira'
  location: location
  properties: {
    managedEnvironmentId: caEnv.id
    configuration: {
      ingress: {
        external: false
        targetPort: 8003
        transport: 'http'
      }
    }
    template: {
      containers: [
        {
          name: 'mcp-jira'
          image: '${acrRegistry}/copilot-mcp-jira:${imageTag}'
          resources: { cpu: json('0.5'), memory: '256Mi' }
        }
      ]
      scale: { minReplicas: 1, maxReplicas: 2 }
    }
  }
}

// ── Outputs ───────────────────────────────────────────────────────────────────

output frontendUrl string = frontend.properties.configuration.ingress.fqdn
output backendFqdn string = backend.properties.configuration.ingress.fqdn
```

- [ ] **Step 2: Validate syntax**

```bash
az bicep build --file infra/container-apps.bicep
rm -f infra/container-apps.json
```

Expected: exits 0.

- [ ] **Step 3: Commit**

```bash
git add infra/container-apps.bicep
git commit -m "[SPEC-26] add infra/container-apps.bicep: Container Apps environment + 5 app definitions"
```

---

## Task 5: Write infra/main.bicep and run full validation

**Files:**
- Create: `infra/main.bicep`

`main.bicep` is the entry point for `az deployment group create`. It declares all top-level parameters, calls the three module files, and surfaces the key deployment outputs.

- [ ] **Step 1: Create infra/main.bicep**

```bicep
@description('Resource prefix applied to every resource name (e.g. "copilot")')
param prefix string = 'copilot'

@description('Azure region for all resources')
param location string = resourceGroup().location

@description('Azure OpenAI endpoint URL')
param openAiEndpoint string

@description('Azure OpenAI API key')
@secure()
param openAiKey string

@description('Azure Container Registry hostname (e.g. myregistry.azurecr.io)')
param acrRegistry string

@description('Docker image tag to deploy across all container apps')
param imageTag string = 'latest'

// ── VNet, subnets, NSGs, NAT Gateway ─────────────────────────────────────────

module vnet './vnet.bicep' = {
  name: 'vnet'
  params: {
    prefix: prefix
    location: location
  }
}

// ── Azure OpenAI private endpoint + DNS zone ──────────────────────────────────

module openai './openai.bicep' = {
  name: 'openai'
  params: {
    prefix: prefix
    location: location
    peSubnetId: vnet.outputs.peSubnetId
    vnetId: vnet.outputs.vnetId
  }
}

// ── Container Apps environment + application definitions ──────────────────────

module containerApps './container-apps.bicep' = {
  name: 'containerApps'
  params: {
    prefix: prefix
    location: location
    appSubnetId: vnet.outputs.appSubnetId
    openAiEndpoint: openAiEndpoint
    openAiKey: openAiKey
    acrRegistry: acrRegistry
    imageTag: imageTag
  }
}

// ── Deployment outputs ────────────────────────────────────────────────────────

output frontendUrl string = containerApps.outputs.frontendUrl
output backendFqdn string = containerApps.outputs.backendFqdn
output natGatewayIp string = vnet.outputs.natGatewayIp
```

- [ ] **Step 2: Run full validation — the spec's primary acceptance criterion**

```bash
az bicep build --file infra/main.bicep
```

Expected: exits 0. This resolves all three module files and compiles to ARM JSON. If any module has a type mismatch or undefined output reference, this will fail here.

- [ ] **Step 3: Confirm the ARM output is valid JSON**

```bash
python -c "import json,sys; json.load(open('infra/main.json')); print('Valid ARM JSON')"
```

Expected output: `Valid ARM JSON`

- [ ] **Step 4: Remove build artefacts (never commit generated ARM JSON)**

```bash
rm -f infra/main.json infra/vnet.json infra/openai.json infra/container-apps.json
```

- [ ] **Step 5: Commit**

```bash
git add infra/main.bicep
git commit -m "[SPEC-26] add infra/main.bicep: orchestrator — az bicep build passes"
```

---

## Task 6: Write infra/deploy.sh

**Files:**
- Create: `infra/deploy.sh`

`deploy.sh` wraps `az deployment group create`. It parses `--resource-group` and `--location` flags (matching the acceptance criterion's invocation format), reads sensitive values from environment variables, and prints the deployment outputs (frontend URL, NAT Gateway IP) on success.

- [ ] **Step 1: Create infra/deploy.sh**

```bash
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
```

- [ ] **Step 2: Make the script executable**

```bash
chmod +x infra/deploy.sh
```

- [ ] **Step 3: Smoke-test argument parsing (no Azure call)**

```bash
# Should print usage and exit 1
bash infra/deploy.sh --location eastus 2>&1 | grep "Usage:" && echo "PASS: missing --resource-group caught"

# Should fail on missing env vars, not on arg parsing
AZURE_OPENAI_ENDPOINT="" AZURE_OPENAI_API_KEY="" ACR_NAME="" \
  bash infra/deploy.sh --resource-group test-rg 2>&1 | grep "AZURE_OPENAI_ENDPOINT" && echo "PASS: env var guard works"
```

Expected:
```
PASS: missing --resource-group caught
PASS: env var guard works
```

- [ ] **Step 4: Commit**

```bash
git add infra/deploy.sh
git commit -m "[SPEC-26] add infra/deploy.sh: flag-based CLI wrapper for az deployment group create"
```

---

## Task 7: Write docs/deployment.md

**Files:**
- Create: `docs/deployment.md`

The runbook is the human-readable companion to the Bicep templates. It covers prerequisites, a numbered deployment walkthrough, post-deployment verification steps (the acceptance criteria checklist), how to redeploy a single service, and rollback.

- [ ] **Step 1: Create docs/deployment.md**

```markdown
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
```

- [ ] **Step 2: Commit**

```bash
git add docs/deployment.md
git commit -m "[SPEC-26] add docs/deployment.md: architecture overview, deployment runbook, verification checklist"
```

---

## Task 8: Pre-merge check, merge to main, and README update

**Files:**
- Modify: `README.md`

- [ ] **Step 1: Run the pre-merge check**

```bash
bash scripts/pre-merge-check.sh
```

Expected: `=== All checks passed ===`

(The pre-merge check does not test Bicep — infrastructure specs have no automated tests per the spec document. The `az bicep build` validation in Task 5 is the spec's defined test gate.)

- [ ] **Step 2: Merge to main**

```bash
git checkout main
git merge spec/26-vnet-deployment
```

- [ ] **Step 3: Update README.md — Specs Status table**

Find the SPEC-26 row and change status from `⏳ Not Started` to `✅ Complete`:

```markdown
| SPEC-26 | Private VNet Deployment | spec/26-vnet-deployment | ✅ Complete |
```

- [ ] **Step 4: Append to README.md Changelog**

Add at the bottom of the Changelog section:

```markdown
### SPEC-26 — Private VNet Deployment (merged: 2026-05-18)
- Added `infra/vnet.bicep`: VNet (10.0.0.0/16), 3 subnets (app/data/pe), 3 NSGs, NAT Gateway with static public IP
- Added `infra/openai.bicep`: private endpoint for Azure OpenAI, private DNS zone + VNet link + DNS zone group
- Added `infra/container-apps.bicep`: Log Analytics workspace, Container Apps Environment in app-subnet, 5 container apps (frontend external, backend+MCP internal)
- Added `infra/main.bicep`: orchestrator — `az bicep build --file infra/main.bicep` passes, produces valid ARM JSON
- Added `infra/deploy.sh`: `bash infra/deploy.sh --resource-group <rg> --location eastus` CLI wrapper
- Added `docs/deployment.md`: architecture diagram, prerequisites, numbered runbook, post-deployment checklist (5 acceptance criteria), rollback procedure
- Updated `.env.example`: added `AZURE_SUBSCRIPTION_ID` and `ACR_NAME`
- `az bicep build`: exits 0 — all Bicep syntax valid
```

- [ ] **Step 5: Commit and finish**

```bash
git add README.md
git commit -m "[SPEC-26] update README: mark complete, add changelog entry"
git push origin main 2>/dev/null || echo "No remote configured — push skipped"
```

---

## Self-Review

### Spec coverage check

| Requirement | Task |
|-------------|------|
| Bicep templates: VNet, subnets, NSGs, private endpoint, NAT Gateway | Tasks 2–5 |
| Container Apps environment definition | Task 4 |
| Private DNS zone for Azure OpenAI | Task 3 |
| `infra/deploy.sh` | Task 6 |
| `docs/deployment.md` — architecture + runbook | Task 7 |
| `az bicep build --file infra/main.bicep` exits 0 (AC-6) | Task 5 |
| `deploy.sh --resource-group <rg> --location eastus` runs without error (AC-1) | Task 6 |
| No public endpoint on MCP servers (AC-4) | Task 4 — `external: false` |
| Atlassian egress via fixed NAT IP (AC-5) | Task 2 — NAT Gateway |
| `.env.example` updated | Task 1 |

All acceptance criteria are covered.

### Placeholder scan

No TBD, TODO, or "similar to Task N" references. All code blocks are complete.

### Type consistency

- `vnet.bicep` outputs: `vnetId`, `appSubnetId`, `dataSubnetId`, `peSubnetId`, `natGatewayIp` — all consumed correctly by `main.bicep` and `openai.bicep`.
- `container-apps.bicep` outputs: `frontendUrl`, `backendFqdn` — both surfaced by `main.bicep`.
- `deploy.sh` flag `--resource-group` matches acceptance criterion AC-1 invocation.
