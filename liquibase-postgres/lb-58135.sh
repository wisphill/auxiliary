#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "${1:-}" in
  status) action=(status --verbose) ;;
  rollback) action=(rollback-count --count=1) ;;
  update) action=(update) ;;
  *) echo "Usage: bash lb-58135.sh status|rollback|update" >&2; exit 2 ;;
esac

xml=$(wslpath -m "$PWD/changelog-58135.xml")
release=$(wslpath -m "$(realpath ../../liquibase/ezrxplus/1.49)")
LIQUIBASE_COMMAND_PASSWORD=$(docker.exe exec ezrx-58135-pg printenv POSTGRES_PASSWORD | tr -d '\r')
export LIQUIBASE_COMMAND_PASSWORD
export WSLENV="LIQUIBASE_COMMAND_PASSWORD/w${WSLENV:+:$WSLENV}"
docker.exe run --rm --network ezrx-58135 -e LIQUIBASE_COMMAND_PASSWORD \
    -v "$xml:/liquibase/changelog/changelog-58135.xml:ro" \
    -v "$release:/liquibase/changelog/1.49:ro" \
    liquibase/liquibase:4.31.1 \
    --search-path=/liquibase/changelog \
    --url=jdbc:postgresql://ezrx-58135-pg:5432/verify_008 \
    --username=postgres --default-schema-name=schema1 --liquibase-schema-name=schema1 \
    --changelog-file=changelog-58135.xml "${action[@]}" --context-filter=uat --label-filter=my
