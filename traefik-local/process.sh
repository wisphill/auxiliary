#!/usr/bin/env bash
# Sourced by preview.sh. Keep existing Linux units and support hosts without systemd.
port_busy() {
  python3 - "$1" <<'PY'
import socket, sys
with socket.socket() as sock:
    try:
        sock.bind(('', int(sys.argv[1])))
    except OSError:
        sys.exit(0)
sys.exit(1)
PY
}

start_preview() {
  if command -v systemd-run >/dev/null && systemctl --user show-environment >/dev/null 2>&1; then
    systemd-run --user --collect --unit="$unit" --working-directory="$root/$unit" \
      -E GO_ENV=local -E PORT="$port" "$bin"
  else
    (
      cd "$root/$unit"
      GO_ENV=local PORT="$port" nohup "$bin" </dev/null >"$bin.log" 2>&1 9>&- &
      echo "$!" > "$bin.pid"
    )
  fi
}

owns_pid() {
  local cmd
  [[ $2 =~ ^[0-9]+$ ]] || return 1
  cmd=$(ps -ww -p "$2" -o command= 2>/dev/null) || return 1
  [[ $cmd == "$root/run/$1" ]]
}

preview_active() {
  local file="$root/run/$1.pid"
  if [[ -f $file ]]; then
    owns_pid "$1" "$(cat "$file")"
  else
    systemctl --user is-active -q "$1" 2>/dev/null
  fi
}

stop_preview() {
  local file="$root/run/$1.pid" pid i
  if [[ -f $file ]]; then
    pid=$(cat "$file")
    if owns_pid "$1" "$pid"; then
      kill -TERM "$pid" || return 1
      for i in {1..50}; do
        owns_pid "$1" "$pid" || break
        sleep 0.1
      done
      if owns_pid "$1" "$pid"; then echo "Still running: $1" >&2; return 1; fi
    fi
    rm -f "$file"
  elif command -v systemctl >/dev/null; then
    systemctl --user stop "$1" 2>/dev/null || ! preview_active "$1"
  fi
}
