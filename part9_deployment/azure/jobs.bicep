// Tasks that run and stop: migration and the two scheduled jobs
import { secretList, secretNames, environmentList } from 'settings.bicep'

@allowed(['staging', 'prod'])
param env string
param image string
param registry string
param jwksUrl string = ''
param location string = resourceGroup().location

var suffix = take(uniqueString(resourceGroup().id), 6)
var run = 'python part6_production/'
var jobs = [
  // Preflight runs first, inside the real environment
  {
    name: 'loan-migrate-${env}'
    cron: ''
    command: 'python part9_deployment/ch24_01_preflight.py && ${run}ch18_01_postgres.py migrate'
  }
  // Cron is UTC: 21:00 UTC is 02:30 in India
  { name: 'loan-prune-${env}', cron: '0 21 * * *', command: '${run}ch18_04_jobs.py prune' }
  { name: 'loan-waiting-${env}', cron: '30 3 * * *', command: '${run}ch18_04_jobs.py waiting' }
]

resource environment 'Microsoft.App/managedEnvironments@2025-01-01' existing = {
  name: 'cae-loan-${env}'
}
resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' existing = {
  name: 'id-loan-${env}'
}
resource vault 'Microsoft.KeyVault/vaults@2023-07-01' existing = {
  name: 'kv-loan-${env}-${suffix}'
}

resource job 'Microsoft.App/jobs@2025-01-01' = [for item in jobs: {
  name: item.name
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: { '${identity.id}': {} }
  }
  properties: {
    environmentId: environment.id
    configuration: {
      triggerType: empty(item.cron) ? 'Manual' : 'Schedule'
      manualTriggerConfig: empty(item.cron) ? { parallelism: 1, replicaCompletionCount: 1 } : null
      scheduleTriggerConfig: empty(item.cron) ? null : { cronExpression: item.cron }
      replicaTimeout: 600
      replicaRetryLimit: 0
      registries: [{ server: registry, identity: identity.id }]
      secrets: secretList(vault.properties.vaultUri, identity.id, secretNames(jwksUrl))
    }
    template: {
      containers: [{
        name: 'job'
        image: image
        command: ['sh', '-c', item.command]
        env: environmentList(env, jwksUrl)
        resources: { cpu: json('0.5'), memory: '1Gi' }
      }]
    }
  }
}]
