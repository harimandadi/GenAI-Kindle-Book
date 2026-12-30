#!/usr/bin/env bash
# Used by the pipeline (and by hand for the very first release).
#   deploy.sh migrate|app staging|prod <image@digest> <registry>
# Set JWKS_URL for prod.
set -euo pipefail
STEP="${1:?migrate or app}" ENV="${2:?staging or prod}"
IMAGE="${3:?image}" REGISTRY="${4:?registry}"
HERE="$(cd "$(dirname "$0")" && pwd)"
GROUP="rg-loan-$ENV" APP="loan-api-$ENV"
COMMON=(env="$ENV" image="$IMAGE" registry="$REGISTRY"
        jwksUrl="${JWKS_URL:-}")

if [[ "$STEP" == migrate ]]; then
  az deployment group create -g "$GROUP" -n jobs \
    -f "$HERE/jobs.bicep" -p "${COMMON[@]}" -o none
  run=$(az containerapp job start -g "$GROUP" \
    -n "loan-migrate-$ENV" --query name -o tsv)
  for _ in $(seq 60); do           # up to ten minutes
    state=$(az containerapp job execution show -g "$GROUP" \
      -n "loan-migrate-$ENV" --job-execution-name "$run" \
      --query properties.status -o tsv)
    echo "migration: $state"
    case "$state" in
      Succeeded) exit 0 ;;
      Failed|Stopped|Degraded) exit 1 ;;
    esac
    sleep 10
  done
  echo "migration did not finish"; exit 1
fi

OLD=""
if [[ "$ENV" == prod ]]; then      # who is serving now?
  if az containerapp show -g "$GROUP" -n "$APP" -o none 2>/dev/null
  then                             # the one with most of the traffic
    OLD=$(az containerapp revision list -g "$GROUP" -n "$APP" \
      --query "sort_by([?properties.trafficWeight>\`0\`], &properties.trafficWeight)[-1].name" \
      -o tsv)
    [[ -n "$OLD" ]] || { echo "cannot tell what is serving"; exit 1; }
  fi
fi
SUFFIX="r${GITHUB_RUN_NUMBER:-$(date +%s)}-${GITHUB_RUN_ATTEMPT:-1}"
az deployment group create -g "$GROUP" -n app -f "$HERE/app.bicep" \
  -p "${COMMON[@]}" revisionSuffix="$SUFFIX" liveRevision="$OLD" \
  -o none
out() { az deployment group show -g "$GROUP" -n app \
  --query "properties.outputs.$1.value" -o tsv; }
URL=$(out url)
[[ -n "$OLD" ]] && URL=$(out candidateUrl)
NEW=$(out revision)
if [[ "$ENV" == staging ]]; then   # staging moves straight over
  bash "$HERE/release.sh" "$GROUP" "$APP" promote "$NEW"
fi
echo "revision $NEW at $URL"
if [[ -n "${GITHUB_OUTPUT:-}" ]]; then
  { echo "url=$URL"; echo "new=$NEW"; echo "old=$OLD"; } >> "$GITHUB_OUTPUT"
fi
