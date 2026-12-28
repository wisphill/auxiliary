#!/usr/bin/env bash
set -euo pipefail
set +x
umask 077
cd "$(dirname "$0")"
check_only=false
tailnet=false
for arg in "$@"; do
  case $arg in
    --check-only) check_only=true ;;
    --tailscale) tailnet=true ;;
    -h|--help) echo 'Usage: bash start.sh [--tailscale] [--check-only]'; exit 0 ;;
    *) echo "Unknown option: $arg" >&2; exit 2 ;;
  esac
done
source ../scripts/docker.sh
files=(-f compose.yaml)
if $tailnet; then
  use_tailnet
  files+=(-f compose.tailscale.yaml)
fi
compose() { "$docker_cli" compose "${files[@]}" "$@"; }

# Read literal values only. Never execute the service's .env.
envfile=../../rewards-service/.env
[[ -r $envfile ]] || { echo "Cannot read $envfile" >&2; exit 1; }
pattern='^[[:space:]]*POSTGRES_(HOST|PORT|USER|PWD|DBNAME|SSLMODE)[[:space:]]*[:=][[:space:]]*(.*)$'
host= port= user= password= db= mode=
read_settings() {
  while IFS= read -r line || [[ -n $line ]]; do
    [[ $line =~ $pattern ]] || continue
    key=${BASH_REMATCH[1]}
    value=${BASH_REMATCH[2]}
    value=${value%"${value##*[![:space:]]}"}
    case $value in \"*\"|\'*\') value=${value:1:${#value}-2} ;; esac
    case $key in
      HOST) host=$value ;; PORT) port=$value ;; USER) user=$value ;;
      PWD) password=$value ;; DBNAME) db=$value ;; SSLMODE) mode=$value ;;
    esac
  done < "$1"
}
read_settings "$envfile"
if [[ ! $host =~ ^[a-zA-Z0-9.-]+$ || ! $port =~ ^[1-9][0-9]{0,4}$ || $port -gt 65535 ||
      ! $user =~ ^[a-zA-Z0-9_.-]+$ || ! $db =~ ^[a-zA-Z0-9_.-]+$ || -z $password || $mode != require ]]; then
  echo 'Check POSTGRES settings (SSL mode require is mandatory).' >&2
  exit 1
fi

sg_user= sg_db= sg_password=
load_sg() {
  # Shadow the main settings. Additional accounts cannot change the backend.
  local host= port= mode= user= db= password=
  read_settings sg.env
  if [[ -z $password ]]; then
    echo 'SG disabled: fill in POSTGRES_PWD in proxy-uat/sg.env to enable it.' >&2
    return
  fi
  if [[ $user != ezrxplussg_db_uat || $db != ezrxplussg-pgsqldb-uat ]]; then
    echo 'Check SG username and database against sg.env.example.' >&2
    exit 1
  fi
  sg_user=$user
  sg_db=$db
  sg_password=$password
}
if [[ -f sg.env ]]; then load_sg; fi
if [[ -n $sg_user && $user == "$sg_user" ]]; then
  echo 'SG is already the primary user. Remove the duplicate configuration.' >&2
  exit 1
fi

render_user() {
  local escaped=${2//\\/\\\\}
  escaped=${escaped//\"/\\\"}
  printf '{username="%s";password="%s";default_hostgroup=10;active=1;use_ssl=1}' "$1" "$escaped"
}

render_config() {
  cat proxy.template.cnf
  printf '\npgsql_servers=({address="%s";port=%s;hostgroup=10;use_ssl=1;max_connections=5})\n' "$host" "$port"
  printf 'pgsql_users=('
  render_user "$user" "$password"
  if [[ -n $sg_user ]]; then
    printf ',\n'
    render_user "$sg_user" "$sg_password"
  fi
  printf ')\n'
}

if ! $check_only; then
  compose up -d --force-recreate proxy
  render_config | compose exec -T proxy sh -ec 'umask 077; cat > /run/proxy-uat/input; mv /run/proxy-uat/input /run/proxy-uat/proxy.cnf'
  for attempt in {1..20}; do
    if compose exec -T proxy mariadb --skip-ssl -h 127.0.0.1 -P6032 -uadmin -padmin -N \
        -e 'SELECT 1 FROM runtime_pgsql_query_rules WHERE active=1 AND rule_id=10' 2>/dev/null | tr -d '\r' | grep -qx 1; then
      break
    fi
    if [[ $attempt == 20 ]]; then echo 'ProxySQL did not become ready' >&2; exit 1; fi
    sleep 0.5
  done
fi
check_account() {
  printf 'Checking %s on %s\n' "$1" "$2"
  printf '%s\n' "$1" "$2" "$3" | compose run --rm --no-deps -T check
}
check_account "$user" "$db" "$password"
if [[ -n $sg_user ]]; then check_account "$sg_user" "$sg_db" "$sg_password"; fi
