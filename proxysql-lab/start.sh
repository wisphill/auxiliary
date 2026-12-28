#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "$*" in
  ''|--tailscale) ;;
  -h|--help) echo 'Usage: bash start.sh [--tailscale]'; exit 0 ;;
  *) echo 'Expected --tailscale or no arguments' >&2; exit 2 ;;
esac
source ../scripts/docker.sh
files=(-f compose.yaml)
if [[ ${1:-} == --tailscale ]]; then
  use_tailnet
  files+=(-f compose.tailscale.yaml)
fi
exec "$docker_cli" compose "${files[@]}" up -d --wait
