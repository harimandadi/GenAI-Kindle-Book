// What the API and the jobs share: the same names and secrets
@export()
func secretList(vaultUri string, identityId string, names array) array =>
  map(names, name => {
    name: name
    keyVaultUrl: '${vaultUri}secrets/${name}'
    identity: identityId
  })

@export()
func environmentList(env string, jwksUrl string) array => concat([
  { name: 'APP_ENV', value: env == 'prod' ? 'production' : 'staging' }
  { name: 'DATABASE_URL', secretRef: 'database-url' }
  { name: 'LANGGRAPH_AES_KEY', secretRef: 'langgraph-aes-key' }
  { name: 'LLM_PROVIDER', value: 'openai' }
  { name: 'OPENAI_API_KEY', secretRef: 'openai-api-key' }
  { name: 'LANGSMITH_TRACING', value: 'true' }
  { name: 'LANGSMITH_API_KEY', secretRef: 'langsmith-api-key' }
  { name: 'LANGSMITH_PROJECT', value: 'loan-assistant-${env}' }
  { name: 'METRICS_ENABLED', value: 'false' }
], empty(jwksUrl) ? [
  { name: 'JWT_SECRET', secretRef: 'jwt-secret' }
] : [
  { name: 'JWKS_URL', value: jwksUrl }
])

@export()
func secretNames(jwksUrl string) array => concat([
  'database-url'
  'langgraph-aes-key'
  'openai-api-key'
  'langsmith-api-key'
], empty(jwksUrl) ? ['jwt-secret'] : [])
