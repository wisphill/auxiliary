#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
bash run.sh test -count=1
cd test-data
for code in 401 502 503; do
  bash ../run.sh wrap api.example.invalid "$code" -- make abc "EXPECTED=$code"
done
status=0
bash ../run.sh wrap api.example.invalid 502 -- bash -c 'exit 17' || status=$?
[[ $status == 17 ]]
cd go
before=$(go env GOFLAGS)
result=$(bash ../../run.sh go-shell api.example.invalid 502 <<'EOF'
set -euo pipefail
make abc
export AUX_MOCK_STATUS=401
make abc
export AUX_MOCK_STATUS=503
make abc
EOF
)
[[ $(go env GOFLAGS) == "$before" ]]
[[ $(printf '%s\n' "$result" | grep -E '^[0-9]+$') == $'502\n204\n401\n204\n503\n204' ]]
echo 'PASS Go shell and unrelated loopback requests'

# Isolate the test rule from the developer's active sessions.
fixture=$(mktemp -d "${TMPDIR:-/tmp}/api-rule.XXXXXXXX")
trap 'rm -r "$fixture"' EXIT
cp ../../rule.sh "$fixture/"
ln -s "$PWD/../../run.sh" "$fixture/run.sh"
ln -s "$PWD/../../internal" "$fixture/internal"
cp ../../go.mod "$fixture/"
result=$(LOOPBACK_ONLY=1 bash "$fixture/rule.sh" shell 127.0.0.1 <<'EOF'
set -euo pipefail
rule.sh on 502
make abc
rule.sh on 503
make abc
rule.sh off
make abc
EOF
)
[[ $(printf '%s\n' "$result" | grep -E '^[0-9]+$') == $'502\n503\n204' ]]
echo 'PASS live rule changes and disabled rule'
