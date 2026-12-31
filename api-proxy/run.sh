#!/usr/bin/env bash
set -euo pipefail
if [[ ${1:-} == wrap || ${1:-} == go-shell ]]; then
  work=$(mktemp -d "${TMPDIR:-/tmp}/api-proxy.XXXXXXXX")
  work=$(cd "$work" && pwd -P)
  trap 'rm -rf "$work"' EXIT
  if [[ $1 == go-shell ]]; then
    if [[ $# != 3 ]]; then
      echo 'Usage: bash run.sh go-shell HOST 200|401|502|503' >&2
      exit 2
    fi
    root=$(go env GOROOT)
    flags=$(go env GOFLAGS)
    cache=$(go env GOMODCACHE)
    if [[ $flags == *-overlay* || $root == "$cache/"* || $work == *[[:space:]]* ]]; then
      echo 'Requires a local Go installation, no existing overlay and TMPDIR without spaces.' >&2
      exit 2
    fi
    (cd "$(dirname "$0")" && go run ./internal/overlay "$root" "$work" "$2" "$3") > "$work/overlay.json"
    export GOFLAGS="${flags:+$flags }-overlay=$work/overlay.json"
    export AUX_MOCK_HOST="$2" AUX_MOCK_STATUS="$3"
    export PS1='[mock $AUX_MOCK_HOST $AUX_MOCK_STATUS] \w $ '
    if [[ $3 == rule ]]; then
      [[ -n ${AUX_RULE_FILE:-} ]] || exit 2
      echo "Go test shell for $2. Use rule.sh on 502, rule.sh off, or exit." >&2
      rule.sh status
    else
      echo "Go mock enabled for $2 -> $3. Type exit to leave." >&2
    fi
    bash --noprofile --norc
    exit 0
  fi
  (cd "$(dirname "$0")" && go build -o "$work/proxy" .)
  "$work/proxy" "$@"
  exit 0
fi
if [[ ${1:-} == ping ]]; then
  shift
  exec curl -q --noproxy '*' --max-time 10 --silent --show-error \
    --output /dev/null --write-out 'HTTP %{http_code}\n' "http://127.0.0.1:${PROXY_PORT:-18080}/" "$@"
fi
cd "$(dirname "$0")"
case "${1:-}" in
  test)
    shift
    exec go test . "$@"
    ;;
  -h|--help)
    echo 'Usage: bash run.sh [-port 18080] [-upstream https://example.com]'
    echo '       bash run.sh go-shell HOST 200|401|502|503'
    echo '       bash run.sh wrap HOST 200|401|502|503 -- COMMAND [ARGS...]'
    echo '       bash run.sh ping [curl options] | test'
    echo 'Set status to 200, 401, 502 or 503 in the status file or X-Mock-Status header.'
    exit 0
    ;;
esac
exec go run . "$@"
