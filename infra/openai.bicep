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
