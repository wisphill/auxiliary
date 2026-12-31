#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
while IFS= read -r -d '' path; do
  [[ -f $path ]] || continue
  case "$path" in
    *.sh|*.bash)
      bash -n "$path"
      if LC_ALL=C grep -q $'\r' "$path"; then echo "Use LF: $path" >&2; exit 1; fi ;;
    *.ps1|*.bat|*.cmd) echo "Use Bash: $path" >&2; exit 1 ;;
  esac
done < <(git ls-files --cached --others --exclude-standard -z)
for tool in proxysql-lab/{start,test}.sh proxy-uat/start.sh proxy-hana/start.sh talon-scripts/{run,seller-run}.sh \
  liquibase-postgres/lb-58135.sh traefik-local/preview.sh dev.toolchain/run.sh; do
  bash "$tool" --help >/dev/null 2>&1
  status=0
  bash "$tool" --unknown >/dev/null 2>&1 || status=$?
  if [[ $status != 2 ]]; then echo "Unexpected usage status $status: $tool" >&2; exit 1; fi
done
[[ $(bash traefik-local/preview.sh url feat/Branch-1) == */feat-branch-1/api/rewards/query ]]
echo 'PASS Bash syntax, help, invalid options and preview URL'
