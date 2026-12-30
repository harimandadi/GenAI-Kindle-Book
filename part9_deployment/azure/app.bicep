// The API. Each deployment creates a new revision; traffic moves
// only when we say so.
import { secretList, secretNames, environmentList } from 'settings.bicep'

@allowed(['staging', 'prod'])
param env string
param image string // by digest: the same bytes in every environment
param registry string
param revisionSuffix string
param liveRevision string = '' // serving now; empty on first release
param jwksUrl string = ''
param location string = resourceGroup().location

var appName = 'loan-api-${env}'
var suffix = take(uniqueString(resourceGroup().id), 6)

resource environment 'Microsoft.App/managedEnvironments@2025-01-01' existing = {
  name: 'cae-loan-${env}'
}
resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'id-loan-${env}'
}
resource vault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: 'kv-loan-${env}-${suffix}'
}

resource app 'Microsoft.App/containerApps@2025-01-01' = {
  name: appName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${identity.id}': {} }
  }
  properties: {
    environmentId: environment.id
    configuration: {
      activeRevisionsMode: 'Multiple'
      ingress: {
        external: true
        targetPort: 8000
        allowInsecure: false
        traffic: empty(liveRevision) ? [
          { latestRevision: true, weight: 100 }
        ] : [
          { revisionName: liveRevision, weight: 100 }
          { revisionName: '${appName}--${revisionSuffix}', weight: 0, label: 'candidate' }
        ]
      }
      registries: [{ server: registry, identity: identity.id }]
      secrets: secretList(vault.properties.vaultUri, identity.id, secretNames(jwksUrl))
    }
    template: {
      revisionSuffix: revisionSuffix
      containers: [{
        name: 'api'
        image: image
        env: environmentList(env, jwksUrl)
        resources: { cpu: json('1.0'), memory: '2Gi' }
        probes: [
          // Start-up builds the search index, so allow time
          { type: 'Startup', httpGet: { path: '/healthz', port: 8000 }, periodSeconds: 30, failureThreshold: 10 }
          { type: 'Liveness', httpGet: { path: '/healthz', port: 8000 }, periodSeconds: 30 }
          { type: 'Readiness', httpGet: { path: '/readyz', port: 8000 }, periodSeconds: 10 }
        ]
      }]
      // Each replica may open 50 database connections
      scale: {
        minReplicas: env == 'prod' ? 2 : 1
        maxReplicas: env == 'prod' ? 3 : 2
      }
    }
  }
}

output url string = 'https://${app.properties.configuration.ingress.fqdn}'
output candidateUrl string = 'https://${appName}---candidate.${environment.properties.defaultDomain}'
output revision string = '${appName}--${revisionSuffix}'
