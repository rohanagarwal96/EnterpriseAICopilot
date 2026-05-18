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
