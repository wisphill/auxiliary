#!/usr/bin/env bash
set -euo pipefail
base=$(cd "$(dirname "$0")" && pwd -P)
local_dir="$base/.local"
state="$local_dir/rule"
dump="$local_dir/mitmproxy.app/Contents/MacOS/mitmdump"
usage() {
  echo 'Usage: bash rule.sh shell HOST | on 200|401|502|503 | off | status'
  echo '       bash rule.sh install | capture HOST PROCESS  (Apple Silicon)'
}
invalid() { usage >&2; exit 2; }
case "${1:-}" in
  -h|--help) usage ;;
  on)
    [[ $# == 2 ]] || invalid
    case "$2" in 200|401|502|503) ;; *) invalid ;; esac
    umask 077
    mkdir -p "$local_dir"
    temp=$(mktemp "$local_dir/rule.XXXXXXXX")
    printf '%s\n' "$2" > "$temp"
    mv -f "$temp" "$state"
    echo "Rule ON: HTTP $2 for active test sessions"
    ;;
  off)
    [[ $# == 1 ]] || invalid
    if [[ -f $state ]]; then unlink "$state"; fi
    echo 'Rule OFF. Requests can reach the real API.'
    ;;
  status)
    [[ $# == 1 ]] || invalid
    if [[ -f $state ]]; then echo "Rule ON: HTTP $(<"$state")"; else echo 'Rule OFF'; fi
    ;;
  shell)
    [[ $# == 2 ]] || invalid
    export AUX_RULE_FILE="$state"
    export PATH="$base:$PATH"
    exec bash "$base/run.sh" go-shell "$2" rule
    ;;
  install)
    [[ $# == 1 ]] || invalid
    if [[ $(uname -s) != Darwin || $(uname -m) != arm64 ]]; then
      echo 'Installer requires Apple Silicon. Use shell HOST for Go.' >&2
      exit 1
    fi
    umask 077
    mkdir -p "$local_dir"
    if [[ ! -x $dump ]]; then
      temp=$(mktemp -d "$local_dir/download.XXXXXXXX")
      curl -qfsSL --retry 2 https://downloads.mitmproxy.org/12.3.2/mitmproxy-12.3.2-macos-arm64.tar.gz -o "$temp/archive"
      echo "4ed01ce49be12ba56c0f07f209fd720bfaeab97309e8567709b02078b2971bd8  $temp/archive" | shasum -a 256 -c -
      tar -xzf "$temp/archive" -C "$temp"
      codesign --verify --deep --strict "$temp/mitmproxy.app"
      mv "$temp/mitmproxy.app" "$local_dir/"
      unlink "$temp/archive"
      rmdir "$temp"
    fi
    "$dump" --version
    ;;
  capture)
    [[ $# == 3 && $2 =~ ^[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)*$ && $3 =~ ^[a-zA-Z0-9_.-]+$ ]] || invalid
    [[ -x $dump ]] || { echo 'Run bash rule.sh install first.' >&2; exit 1; }
    umask 077
    export AUX_RULE_FILE="$state" AUX_RULE_HOST="$2"
    pattern=${2//./\\.}
    exec "$dump" --mode "local:$3" --allow-hosts "(?i)^$pattern:[0-9]+$" \
      --set "confdir=$local_dir/ca" --set flow_detail=0 --set termlog_verbosity=error \
      --set connection_strategy=lazy --set upstream_cert=false -s "$base/rule.py"
    ;;
  *) invalid ;;
esac
