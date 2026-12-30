#!/usr/bin/env bash
# Move traffic between revisions of the API.
#   release.sh <group> <app> canary   <new> <old> <percent>
#   release.sh <group> <app> promote  <new>
#   release.sh <group> <app> rollback <old>
set -euo pipefail
GROUP="${1:?group}" APP="${2:?app}" ACTION="${3:?action}" REV="${4:?revision}"
traffic() { az containerapp ingress traffic set -g "$GROUP" -n "$APP" \
  --revision-weight "$@" -o table; }

case "$ACTION" in
  canary)
    OLD="${5:?old revision}" PERCENT="${6:?percent}"
    traffic "$REV=$PERCENT" "$OLD=$((100 - PERCENT))" ;;
  promote)
    PREVIOUS="$(az containerapp revision list -g "$GROUP" -n "$APP" \
      --query "[?properties.trafficWeight>\`0\` && name!='$REV'].name | [0]" \
      -o tsv)"
    traffic "$REV=100"
    # Keep the previous one for rollback; stop anything older
    for name in $(az containerapp revision list -g "$GROUP" -n "$APP" \
        --query "[?properties.active].name" -o tsv); do
      if [[ "$name" != "$REV" && "$name" != "$PREVIOUS" ]]; then
        az containerapp revision deactivate -g "$GROUP" -n "$APP" \
          --revision "$name" -o none
      fi
    done ;;
  rollback)
    az containerapp revision activate -g "$GROUP" -n "$APP" \
      --revision "$REV" -o none
    traffic "$REV=100" ;;
  *) echo "canary, promote or rollback"; exit 1 ;;
esac
