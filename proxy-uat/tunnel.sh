#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
source ../scripts/docker.sh
files=(-f compose.tunnel.yaml)
for arg in "$@"; do
  case $arg in
    --tailscale) use_tailnet; files+=(-f compose.tunnel.tailscale.yaml) ;;
    -h|--help) echo 'Usage: UAT_BACKEND_HOST=host UAT_BACKEND_PORT=5432 bash tunnel.sh [--tailscale]'; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done
# Only the backend address is needed; client credentials never enter this script.
if [[ -z ${UAT_BACKEND_HOST:-} || -z ${UAT_BACKEND_PORT:-} ]]; then
  envfile=../../rewards-service/.env
  [[ -r $envfile ]] || { echo 'Set UAT_BACKEND_HOST and UAT_BACKEND_PORT.' >&2; exit 1; }
  while IFS= read -r line || [[ -n $line ]]; do
    if [[ $line =~ ^[[:space:]]*POSTGRES_(HOST|PORT)[[:space:]]*[:=][[:space:]]*(.*)$ ]]; then
      key=${BASH_REMATCH[1]}; value=${BASH_REMATCH[2]}
      value=${value%"${value##*[![:space:]]}"}
      case $value in \"*\"|\'*\') value=${value:1:${#value}-2} ;; esac
      case $key in
        HOST) UAT_BACKEND_HOST=${UAT_BACKEND_HOST:-$value} ;;
        PORT) UAT_BACKEND_PORT=${UAT_BACKEND_PORT:-$value} ;;
      esac
    fi
  done < "$envfile"
fi
if [[ ! ${UAT_BACKEND_HOST:-} =~ ^[a-zA-Z0-9.-]+$ || ! ${UAT_BACKEND_PORT:-} =~ ^[1-9][0-9]{0,4}$ ]] || (( 10#${UAT_BACKEND_PORT:-0} > 65535 )); then
  echo 'Check UAT_BACKEND_HOST and UAT_BACKEND_PORT.' >&2; exit 1
fi
export UAT_BACKEND_HOST UAT_BACKEND_PORT
if [[ $docker_cli == docker.exe ]]; then export WSLENV="UAT_BACKEND_HOST:UAT_BACKEND_PORT${WSLENV:+:$WSLENV}"; fi
"$docker_cli" compose "${files[@]}" up -d --force-recreate tunnel
printf 'Tunnel started on port 16135. PostgreSQL authenticates each client.\n'
