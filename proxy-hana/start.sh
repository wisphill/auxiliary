#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
tailnet=false
action=start
for arg in "$@"; do
  case $arg in
    --tailscale) tailnet=true ;;
    --check-only) action=check ;;
    --stop) action=stop ;;
    -h|--help) echo 'Usage: bash start.sh [--tailscale] [--check-only | --stop]'; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done
source ../scripts/docker.sh
files=(-f compose.yaml)
if $tailnet && [[ $action != stop ]]; then
  use_tailnet
  files+=(-f compose.tailscale.yaml)
fi
compose() { "$docker_cli" compose "${files[@]}" "$@"; }
if [[ $action == stop ]]; then
  compose down
  exit 0
fi
if [[ $action == start ]]; then
  compose config --quiet
  compose up -d --wait --wait-timeout 45 tunnel
fi
# Probe the target separately: the local listener can accept even when the VPN is down.
compose exec -T tunnel sh -ec 'socat -u OPEN:/dev/null "TCP4:$HANA_HOST:$HANA_PORT,connect-timeout=5"'
compose ps tunnel
