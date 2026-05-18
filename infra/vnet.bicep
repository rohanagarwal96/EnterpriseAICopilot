@description('Resource prefix for all resources')
param prefix string

@description('Azure region for deployment')
param location string

// ── Subnet CIDR allocations ──────────────────────────────────────────────────

var appSubnetPrefix = '10.0.1.0/24'
var dataSubnetPrefix = '10.0.2.0/24'
var peSubnetPrefix = '10.0.3.0/24'

// Outbound rules are intentionally not defined on these NSGs.
// Container Apps requires outbound internet access (Azure management plane, ACR pulls,
// health probes). Outbound egress is controlled at the network level by routing all
// traffic through the NAT Gateway, which provides a fixed public IP for Atlassian allowlisting.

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
          sourceAddressPrefix: appSubnetPrefix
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
          sourceAddressPrefix: appSubnetPrefix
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
          addressPrefix: appSubnetPrefix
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
          addressPrefix: dataSubnetPrefix
          networkSecurityGroup: { id: dataNsg.id }
          privateEndpointNetworkPolicies: 'Disabled'
        }
      }
      {
        // pe-subnet: Azure OpenAI private endpoint
        name: 'pe-subnet'
        properties: {
          addressPrefix: peSubnetPrefix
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
