// Long-lived resources for ONE environment. An administrator runs
// this once; the pipeline does not have the rights to.
@allowed(['staging', 'prod'])
param env string
param location string = resourceGroup().location
@secure()
param postgresPassword string
param postgresSku string = env == 'prod' ? 'Standard_D2ds_v5' : 'Standard_B2s'
param postgresTier string = env == 'prod' ? 'GeneralPurpose' : 'Burstable'

var suffix = take(uniqueString(resourceGroup().id), 6)
var secretsUser = '4633458b-17de-408a-b874-0445c86b69e6' // built-in role

resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'log-loan-${env}'
  location: location
  properties: { retentionInDays: env == 'prod' ? 90 : 30 }
}

resource environment 'Microsoft.App/managedEnvironments@2025-01-01' = {
  name: 'cae-loan-${env}'
  location: location
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

// The app signs in to Azure as this identity: no passwords
resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-loan-${env}'
  location: location
}

resource vault 'Microsoft.KeyVault/vaults@2023-07-01' = {
  name: 'kv-loan-${env}-${suffix}'
  location: location
  properties: {
    tenantId: subscription().tenantId
    sku: { family: 'A', name: 'standard' }
    enableRbacAuthorization: true
    enablePurgeProtection: true
  }
}

resource readSecrets 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: vault
  name: guid(vault.id, identity.id, secretsUser)
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId(
      'Microsoft.Authorization/roleDefinitions', secretsUser)
  }
}

resource postgres 'Microsoft.DBforPostgreSQL/flexibleServers@2024-08-01' = {
  name: 'pg-loan-${env}-${suffix}'
  location: location
  sku: { name: postgresSku, tier: postgresTier }
  properties: {
    version: '16'
    administratorLogin: 'loanadmin'
    administratorLoginPassword: postgresPassword
    storage: { storageSizeGB: 32 }
    backup: {
      backupRetentionDays: env == 'prod' ? 35 : 7
    }
  }

  resource database 'databases' = {
    name: 'loan'
  }

  // LEARNING SETUP ONLY: any Azure-hosted client can reach the
  // server. Use private networking before real customer data.
  resource azureServices 'firewallRules' = {
    name: 'AllowAzureServices'
    properties: { startIpAddress: '0.0.0.0', endIpAddress: '0.0.0.0' }
  }
}

output vaultName string = vault.name
output identityPrincipalId string = identity.properties.principalId
output postgresHost string = postgres.properties.fullyQualifiedDomainName
