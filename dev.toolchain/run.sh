#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
case "$*" in
  shell|upd|stop|config) ;;
  -h|--help) echo 'Usage: bash run.sh shell|upd|stop|config'; exit 0 ;;
  *) echo 'Expected shell, upd, stop or config' >&2; exit 2 ;;
esac
source ../scripts/docker.sh
if [[ $1 == upd && $(uname -s) == Darwin ]] && command -v colima >/dev/null; then
  COLIMA_IP=${COLIMA_IP:-$(colima status 2>&1 | sed -n 's/.*msg="address: \([^"]*\)".*/\1/p' || true)}
  [[ $COLIMA_IP =~ ^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$ ]] || {
    echo 'Start Colima with --network-address or set COLIMA_IP.' >&2
    exit 1
  }
  sudo mkdir -p /etc/resolver
  printf 'nameserver %s\n' "$COLIMA_IP" | sudo tee /etc/resolver/localstack.dev >/dev/null
  sudo dscacheutil -flushcache
  sudo killall -HUP mDNSResponder
fi
export COLIMA_IP=${COLIMA_IP:-127.0.0.1}
if [[ $docker_cli == docker.exe ]]; then export WSLENV="COLIMA_IP${WSLENV:+:$WSLENV}"; fi
case $1 in
  shell) exec "$docker_cli" compose run --rm go-builder ;;
  upd) exec "$docker_cli" compose up -d ;;
  stop) exec "$docker_cli" compose down ;;
  config) exec "$docker_cli" compose config --quiet ;;
esac
