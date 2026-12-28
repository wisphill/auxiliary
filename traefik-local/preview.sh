#!/usr/bin/env bash
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
src=${REWARDS_REPO:-"$here/../../rewards-service"}
root="$HOME/.local/state/rewards-preview"
repo="$root/repo.git"
routes="$here/routes.yml"
base=https://rewards-service.foolosophy.dev
preview_path() { printf '/%s/api/rewards/query' "$1"; }
source "$here/process.sh"
case ${1:-} in
  -h|--help) echo 'Usage: bash preview.sh up BRANCH | down BRANCH | url BRANCH | ls'; exit 0 ;;
  up|down|ls)
    mkdir -p "$root/run"
    exec 9>>"$root/lock"
    python3 -c 'import fcntl; fcntl.flock(9, fcntl.LOCK_EX)'
    ;;
esac
shopt -s nullglob
die() { echo "$*" >&2; exit 1; }
if [[ ${1:-} == ls ]]; then
  for f in "$root"/run/*.info; do
    read -r port unit commit branch < "$f"
    name=$(basename "$f" .info)
    if preview_active "$unit"; then status=active; else status=inactive; fi
    echo "$branch $commit :$port $status $base$(preview_path "$name")"
  done
  exit
fi
if [[ $# != 2 ]]; then
  echo 'Usage: preview.sh up BRANCH | down BRANCH | url BRANCH | ls' >&2
  exit 2
fi
branch=$2
name=$(printf '%s' "$branch" | LC_ALL=C tr 'A-Z' 'a-z' | LC_ALL=C sed -E 's/[^a-z0-9]+/-/g; s/^-//; s/-$//')
[[ -n $name && ${#name} -le 200 ]] || die 'Normalized name must contain 1 to 200 characters'
endpoint=$(preview_path "$name")
if [[ $1 == url ]]; then
  echo "$base$endpoint"
  exit
fi
info="$root/run/$name.info"
probe() {
  curl -fsS --max-time 5 -H 'Content-Type: application/json' -d '{"query":"{ __schema { queryType { name } } }"}' "$1" 2>/dev/null |
    grep -Eq '"name"[[:space:]]*:[[:space:]]*"Query"'
}
render() {
  local f id p service sha ref path
  # Keep the bind-mounted file inode. Only replace generated sections.
  : > "$root/routers"
  : > "$root/services"
  : > "$root/middlewares"
  for f in "$root"/run/*.info; do
    id=$(basename "$f" .info)
    path=$(preview_path "$id")
    read -r p service sha ref < "$f"
    cat >> "$root/routers" <<EOF
    playground-preview-$id:
      rule: "Path(\`$path\`) && Method(\`GET\`) && HeaderRegexp(\`Accept\`, \`text/html\`)"
      priority: 200
      entryPoints: [web]
      middlewares: [playground-path, preview-$id]
      service: preview-$id
    preview-$id:
      rule: "Path(\`$path\`)"
      priority: 150
      entryPoints: [web]
      middlewares: [query-path, preview-$id]
      service: preview-$id
EOF
    cat >> "$root/middlewares" <<EOF
    preview-$id:
      headers:
        customResponseHeaders:
          X-Rewards-Preview: "$id-$sha-$p"
EOF
    cat >> "$root/services" <<EOF
    preview-$id:
      loadBalancer:
        servers:
          - url: "http://host.docker.internal:$p"
EOF
  done
  awk -v dir="$root" '
    /^    # previews begin/{skip=1}
    /^    # previews end/{skip=0;next}
    skip{next}
    {print}
    /^  (routers|services|middlewares):/ {
      count++
      file=dir "/" substr($1,1,length($1)-1)
      n=0
      while ((getline line < file)>0) {
        if (!n++) print "    # previews begin"
        print line
      }
      if(n) print "    # previews end"
    }
    END {if(count!=3 || skip) exit 1}
  ' "$routes" > "$root/generated"
  cat "$root/generated" > "$routes"
}
reload_proxy() {
  # Docker Desktop may not forward file change events from /mnt/c.
  source "$here/../scripts/docker.sh"
  "$docker_cli" restart -t 2 traefik-local-traefik-1 >/dev/null
}
marker() {
  curl -sS --max-time 3 -D - -o /dev/null "http://localhost:8099${endpoint}" |
    tr -d '\r' | grep -i '^X-Rewards-Preview: ' | cut -d' ' -f2
}
discard() {
  rm -f "$root/run/$1" "$root/$1/.env"
  rmdir "$root/$1" 2>/dev/null || true
}
case $1 in
  down)
    [[ -f $info ]] || die "Unknown preview $name"
    read -r port unit sha ref < "$info"
    [[ $branch == "$ref" || $branch == "$name" ]] || die "Path belongs to $ref"
    stop_preview "$unit"
    rm "$info"
    render
    sleep 2
    if marker >/dev/null; then reload_proxy; fi
    discard "$unit"
    exit ;;
  up) ;;
  *) die 'Expected up, down or ls' ;;
esac
git check-ref-format "refs/heads/$branch"
envfile=$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "${REWARDS_ENV:-$src/.env}")
[[ -r $envfile ]] || die 'Missing .env'
if ! command -v go >/dev/null; then
  bins=("$HOME"/go/pkg/mod/golang.org/toolchain@*/bin/go)
  (("${#bins[@]}")) || die 'Install Go'
  export PATH="$(dirname "${bins[${#bins[@]}-1]}"):$PATH"
fi
[[ -d $repo ]] || git init --bare -q "$repo"
git --git-dir="$repo" fetch --no-tags "$(git -C "$src" remote get-url origin)" "refs/heads/$branch"
commit=$(git --git-dir="$repo" rev-parse --short FETCH_HEAD)
old=
if [[ -f $info ]]; then
  read -r prev old hash ref < "$info"
  [[ $ref == "$branch" ]] || die "Normalized path already used by $ref"
fi
port=7101
while grep -qs "^$port " "$root"/run/*.info </dev/null || port_busy "$port"; do
  ((++port < 7200)) || die 'No free ports'
done
unit="rewards-preview-$name-$port"
bin="$root/run/$unit"
tree="$root/tree-$name-$port"
git --git-dir="$repo" worktree add --detach "$tree" FETCH_HEAD
cleanup() {
  git --git-dir="$repo" worktree remove --force "$tree" 2>/dev/null || true
  if [[ ${published:-} != yes ]]; then
    stop_preview "$unit" || true
    discard "$unit"
    if [[ ${changed:-} == yes ]]; then
      if [[ $old ]]; then cp "$root/previous" "$info"; else rm -f "$info"; fi
      render
      reload_proxy
    fi
  fi
}
trap cleanup EXIT
(
  cd "$tree"
  export GOWORK=off GOPRIVATE=dev.azure.com
  # The shared GraphiQL handler hardcodes /query. Redirect its HTTP and
  # WebSocket fetchers in a private build copy, leaving the module cache intact.
  module=dev.azure.com/zuelligpharmadevops/eZRxPlus/_git/common-lib.git
  go mod download "$module"
  lib=$(go list -mod=readonly -m -f '{{.Dir}}' "$module")
  [[ -f "$lib/zgraphql/server.go" ]] || die 'Missing common-lib zgraphql package'
  mkdir .preview-lib
  cp -R "$lib/." .preview-lib/
  chmod -R u+w .preview-lib
  sed -i.bak "s|playground.Handler(\"GraphQL playground\", \"/query\")|playground.Handler(\"GraphQL playground\", \"$endpoint\")|" .preview-lib/zgraphql/server.go
  grep -Fq "$endpoint" .preview-lib/zgraphql/server.go || die 'Unexpected Playground handler'
  cp go.mod preview.mod
  cp go.sum preview.sum
  go mod edit -modfile=preview.mod -replace="$module=./.preview-lib"
  go build -modfile=preview.mod -mod=readonly -o "$bin" ./cmd/server
)
mkdir -p "$root/$unit"
ln -sfn "$envfile" "$root/$unit/.env"
start_preview
for i in {1..30}; do
  preview_active "$unit" || break
  probe "http://localhost:$port/query" && break
  sleep 1
done
probe "http://localhost:$port/query" || die "Check $bin.log or journalctl --user -u $unit"
if [[ $old ]]; then cp "$info" "$root/previous"; fi
changed=yes
echo "$port $unit $commit $branch" > "$info"
render
expected="$name-$commit-$port"
sleep 3
if [[ $(marker || true) != "$expected" ]]; then
  reload_proxy
  sleep 2
fi
[[ $(marker || true) == "$expected" ]] || die 'Traefik still points to another build'
probe "http://localhost:8099${endpoint}" || die 'Traefik route failed'
curl -fsS --max-time 5 -H 'Accept: text/html' "http://localhost:8099${endpoint}" |
  grep -Fq "location.host + \"$endpoint\"" || die 'Playground route failed'
published=yes
if [[ $old ]]; then
  stop_preview "$old"
  discard "$old"
fi
echo "$commit $base$endpoint"
