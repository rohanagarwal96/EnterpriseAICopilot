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
