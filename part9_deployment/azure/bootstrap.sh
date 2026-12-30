#!/usr/bin/env bash
# Run ONCE per environment by an administrator, after "az login".
#   ./bootstrap.sh staging        then later:  ./bootstrap.sh prod
# Needs: OPENAI_API_KEY, LANGSMITH_API_KEY and, for prod, a sign-in
# provider (its JWKS_URL is a pipeline variable, not a secret).
set -euo pipefail
ENV="${1:?use: bootstrap.sh staging|prod}"
[[ "$ENV" == staging || "$ENV" == prod ]] || { echo "staging or prod"; exit 1; }
: "${ACR_NAME:?a globally unique registry name, letters and digits}"
: "${GITHUB_SUBJECT:?for example repo:owner@ID/repo@ID, see Chapter 25}"
: "${OPENAI_API_KEY:?}" "${LANGSMITH_API_KEY:?}"
LOCATION="${LOCATION:-centralindia}"
GROUP="rg-loan-$ENV"
HERE="$(cd "$(dirname "$0")" && pwd)"

echo "1. Resource groups and the shared registry"
az group create -n rg-loan-shared -l "$LOCATION" -o none
az acr create -n "$ACR_NAME" -g rg-loan-shared --sku Basic -o none
az group create -n "$GROUP" -l "$LOCATION" -o none

echo "2. Network-facing platform for $ENV (takes several minutes)"
DB_PASSWORD="$(openssl rand -hex 24)"
az deployment group create -g "$GROUP" -n platform \
  -f "$HERE/platform.bicep" \
  -p env="$ENV" postgresPassword="$DB_PASSWORD" -o none
out() { az deployment group show -g "$GROUP" -n platform \
  --query "properties.outputs.$1.value" -o tsv; }
VAULT="$(out vaultName)"
PRINCIPAL="$(out identityPrincipalId)"
HOST="$(out postgresHost)"

echo "3. Let the app pull images"
ACR_ID="$(az acr show -n "$ACR_NAME" --query id -o tsv)"
az role assignment create --assignee-object-id "$PRINCIPAL" \
  --assignee-principal-type ServicePrincipal \
  --role AcrPull --scope "$ACR_ID" -o none

echo "4. Secrets (values are never printed)"
ME="$(az ad signed-in-user show --query id -o tsv)"
VAULT_ID="$(az keyvault show -n "$VAULT" --query id -o tsv)"
az role assignment create --assignee "$ME" \
  --role "Key Vault Secrets Officer" --scope "$VAULT_ID" -o none
sleep 60   # new role assignments take a little time
put() { az keyvault secret set --vault-name "$VAULT" -n "$1" \
  --value "$2" -o none; }
put database-url \
  "postgresql://loanadmin:$DB_PASSWORD@$HOST:5432/loan?sslmode=require"
put langgraph-aes-key "$(openssl rand -hex 16)"
put openai-api-key "$OPENAI_API_KEY"
put langsmith-api-key "$LANGSMITH_API_KEY"
[[ "$ENV" == staging ]] && put jwt-secret "$(openssl rand -hex 32)"

echo "5. A sign-in for the pipeline, without any stored password"
CLIENT_ID="$(az ad app create --display-name "github-loan-$ENV" \
  --query appId -o tsv)"
az ad sp create --id "$CLIENT_ID" -o none
NAMES=("$ENV")
[[ "$ENV" == prod ]] && NAMES=(production production-release)
for name in "${NAMES[@]}"; do
  az ad app federated-credential create --id "$CLIENT_ID" -o none \
    --parameters "{\"name\": \"$name\",
      \"issuer\": \"https://token.actions.githubusercontent.com\",
      \"subject\": \"$GITHUB_SUBJECT:environment:$name\",
      \"audiences\": [\"api://AzureADTokenExchange\"]}"
done
GROUP_ID="$(az group show -n "$GROUP" --query id -o tsv)"
az role assignment create --assignee "$CLIENT_ID" \
  --role Contributor --scope "$GROUP_ID" -o none
if [[ "$ENV" == staging ]]; then   # only staging builds images
  az role assignment create --assignee "$CLIENT_ID" \
    --role AcrPush --scope "$ACR_ID" -o none
fi

echo
echo "Add these as variables on the GitHub environment(s): ${NAMES[*]}"
echo "  AZURE_CLIENT_ID=$CLIENT_ID"
echo "  AZURE_TENANT_ID=$(az account show --query tenantId -o tsv)"
echo "  AZURE_SUBSCRIPTION_ID=$(az account show --query id -o tsv)"
echo "And as a repository variable:  ACR_NAME=$ACR_NAME"
