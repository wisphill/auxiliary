#!/usr/bin/env bash
set -euo pipefail
case ${1:-} in
  -h|--help) echo 'Usage: bash test.sh (requires the running demo lab)'; exit 0 ;;
  '') ;;
  *) exit 2 ;;
esac
cd "$(dirname "$0")"
source ../scripts/docker.sh
tag="lab-$$-$RANDOM-$RANDOM"
client=$("$docker_cli" compose run -d --rm --no-deps -T client | tr -d '\r')
[[ $client =~ ^[a-f0-9]{12,64}$ ]] || exit 1
trap '"$docker_cli" rm -f "$client" >/dev/null 2>&1 || true' EXIT

query() {
  local sql=$1 expected=$2 status=ok out
  shift 2
  if ! out=$(printf '%s\n' "$sql" | "$docker_cli" exec -i "$@" "$client" \
    psql -X -w -At -v ON_ERROR_STOP=1 2>&1 | tr -d '\r'); then
    status=error
  fi
  if [[ ! "$status $out" =~ $expected ]]; then
    printf 'FAIL %s: %s\n' "$sql" "$out" >&2
    exit 1
  fi
  printf 'PASS %s\n' "$expected"
}
query "SELECT current_user, count(*) FROM demo /* $tag */;" '^ok lab_writer[|]200$'
query 'SELECT 1;' '^error .*(password authentication failed|Access denied)' -e PGPASSWORD=wrong_lab_password
for sql in 'DELETE FROM demo;' 'DELETE FROM demo WHERE 1=1;' 'TRUNCATE demo;' 'UPDATE demo SET label = NULL;'; do
  query "BEGIN; $sql ROLLBACK;" '^error .*LAB_PROXY_BLOCK'
done
query 'BEGIN; DELETE FROM demo WHERE id <= 101; ROLLBACK;' '^error .*LAB_DB_LIMIT'
query 'BEGIN; DELETE FROM demo WHERE id <= 100; ROLLBACK;' '^ok .*DELETE 100'
query $'BEGIN;\nDELETE FROM demo WHERE id = $1\n\\bind 1\n\\g\nROLLBACK;' '^ok .*DELETE 1'
query 'SELECT count(*) FROM demo;' '^ok 200$'
python3 - "$tag" <<'PY'
import json, pathlib, sys, time
for _ in range(10):
    for path in sorted(pathlib.Path('logs').glob('query.*'), reverse=True)[:2]:
        with path.open('rb') as log:
            log.seek(max(0, path.stat().st_size - 262144))
            for line in log:
                if sys.argv[1].encode() not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                if row.get('username') == 'lab_writer' and row.get('server') == 'db:5432' and row.get('client'):
                    print('PASS audit')
                    sys.exit(0)
    time.sleep(.3)
sys.exit('No matching audit event')
PY
