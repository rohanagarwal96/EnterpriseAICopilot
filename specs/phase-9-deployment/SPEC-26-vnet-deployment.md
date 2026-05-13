# SPEC-26: Private VNet Deployment

## Goal
Define the Azure infrastructure required to run this project in a private,
tenant-isolated environment. Azure OpenAI is accessed via a private endpoint
(no public internet traffic), MCP servers run as internal services, and
Atlassian Cloud is reached through a controlled egress path.

## Dependencies
- SPEC-27 (production Docker Compose — provides the container definitions deployed here)
- All feature specs complete

## Scope
- Azure Bicep templates for: VNet, subnets, NSGs, private endpoint for Azure OpenAI, NAT Gateway
- Azure Container Apps environment definition
- Private DNS zone for Azure OpenAI private endpoint
- Infrastructure deployment script `infra/deploy.sh`
- Documentation: architecture diagram description and deployment runbook in `docs/deployment.md`

## Out of Scope
- CI/CD pipeline automation
- Kubernetes (Container Apps handles orchestration)
- Monitoring dashboards (Azure Monitor is the destination — setup is manual)
- SSL certificate provisioning (Container Apps handles this)

## Acceptance Criteria
1. `bash infra/deploy.sh --resource-group <rg> --location eastus` completes without error
2. After deployment, `curl https://<container-app-url>/health` returns 200
3. Azure OpenAI calls from the backend do NOT appear in the public internet (verified via NSG flow logs)
4. MCP servers are not reachable from outside the VNet (no public endpoint)
5. Atlassian API calls route through the NAT Gateway with a fixed outbound IP
6. `az bicep build --file infra/main.bicep` produces valid ARM JSON without errors

## Technical Design

### Network Architecture
```
Azure VNet (10.0.0.0/16)
├── app-subnet (10.0.1.0/24)
│   └── Container Apps Environment
│       ├── backend (port 8000)
│       ├── frontend (port 3000)
│       ├── mcp-codebase (port 8001, internal only)
│       ├── mcp-confluence (port 8002, internal only)
│       └── mcp-jira (port 8003, internal only)
├── data-subnet (10.0.2.0/24)
│   ├── Qdrant (private)
│   ├── Redis (private)
│   └── Postgres (private)
└── pe-subnet (10.0.3.0/24)
    └── Private Endpoint → Azure OpenAI
```

### Azure OpenAI Private Endpoint (infra/openai.bicep)
```bicep
resource privateEndpoint 'Microsoft.Network/privateEndpoints@2023-04-01' = {
  name: '${prefix}-openai-pe'
  location: location
  properties: {
    subnet: { id: peSubnet.id }
    privateLinkServiceConnections: [{
      name: 'openai-connection'
      properties: {
        privateLinkServiceId: openAIAccount.id
        groupIds: ['account']
      }
    }]
  }
}

resource privateDnsZone 'Microsoft.Network/privateDnsZones@2020-06-01' = {
  name: 'privatelink.openai.azure.com'
  location: 'global'
}
```

### NAT Gateway (infra/vnet.bicep)
All outbound traffic from the app-subnet routes through a NAT Gateway with a
static public IP. This IP is what Atlassian sees — add it to Atlassian's
IP allowlist for additional security.

### NSG Rules
- app-subnet: Allow inbound 443 from internet (frontend only), deny all other inbound
- data-subnet: Allow inbound only from app-subnet, deny all internet
- pe-subnet: Allow inbound only from app-subnet, deny all internet
- All subnets: Allow outbound to pe-subnet and NAT Gateway only

### infra/deploy.sh
```bash
#!/usr/bin/env bash
set -e

RESOURCE_GROUP=${1:?Usage: deploy.sh <resource-group> <location>}
LOCATION=${2:-eastus}
PREFIX="copilot"

az group create --name $RESOURCE_GROUP --location $LOCATION

az deployment group create \
  --resource-group $RESOURCE_GROUP \
  --template-file infra/main.bicep \
  --parameters prefix=$PREFIX location=$LOCATION \
               openAiEndpoint=$AZURE_OPENAI_ENDPOINT \
               openAiKey=$AZURE_OPENAI_API_KEY
```

### docs/deployment.md
Full runbook covering:
1. Prerequisites (Azure CLI, Bicep, Docker)
2. Step-by-step deployment
3. Post-deployment verification
4. How to update a single service
5. Rollback procedure

## Test Plan
Infrastructure specs are validated by:
- `az bicep build` linting (no real deployment required)
- A checklist in `docs/deployment.md` for manual post-deployment verification

No automated tests for infra specs — document the manual verification steps clearly.

## Files Created / Modified
```
infra/
├── main.bicep              (new — orchestrates all modules)
├── vnet.bicep              (new — VNet, subnets, NSGs, NAT Gateway)
├── openai.bicep            (new — private endpoint + DNS zone)
├── container-apps.bicep    (new — Container Apps environment)
└── deploy.sh               (new)
docs/
└── deployment.md           (new — architecture + runbook)
```
