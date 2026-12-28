#!/usr/bin/env bash
set -euo pipefail
docker_cli=docker
if ! docker compose version >/dev/null 2>&1; then
  if [[ -n ${WSL_DISTRO_NAME:-} ]] && docker.exe compose version >/dev/null 2>&1; then
    docker_cli=docker.exe
  else
    echo 'Install Docker with Compose v2 or enable Docker Desktop WSL integration.' >&2
    exit 1
  fi
fi

docker_path() {
  if [[ $docker_cli == docker.exe ]]; then wslpath -m "$1"; else printf '%s\n' "$1"; fi
}

use_tailnet() {
  local addr= pattern='^100\.([0-9]+)\.([0-9]+)\.([0-9]+)$'
  if [[ $docker_cli == docker.exe ]]; then
    addr=$(netsh.exe interface ipv4 show addresses Tailscale | tr -d '\r' |
      awk '$NF ~ /^100\.[0-9]+\.[0-9]+\.[0-9]+$/ && !seen++ {print $NF}')
  else
    addr=$(tailscale ip -4 2>/dev/null || true)
    if [[ -z $addr ]] && command -v ip >/dev/null; then
      addr=$(ip -4 -o addr show dev tailscale0 2>/dev/null | awk '{split($4,a,"/"); print a[1]}' || true)
    fi
  fi
  if [[ ! $addr =~ $pattern ]] || (( BASH_REMATCH[1] < 64 || BASH_REMATCH[1] > 127 || BASH_REMATCH[2] > 255 || BASH_REMATCH[3] > 255 )); then
    echo 'No active Tailscale IPv4 address. Check the Tailscale CLI and interface.' >&2
    return 1
  fi
  export TAILSCALE_IP="$addr"
  if [[ $docker_cli == docker.exe ]]; then export WSLENV="TAILSCALE_IP${WSLENV:+:$WSLENV}"; fi
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then exec "$docker_cli" "$@"; fi
