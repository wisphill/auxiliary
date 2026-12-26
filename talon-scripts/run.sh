#!/usr/bin/env bash
set -euo pipefail

case "${1:-}" in
  bootstrap|campaigns|sellers|session|seller-campaigns|seller-fill)
    script="talon_${1//-/_}.py"
    shift
    ;;
  *)
    echo "Usage: $0 {bootstrap|campaigns|sellers|session|seller-campaigns|seller-fill} [args...]" >&2
    case "${1:-}" in -h|--help) exit 0 ;; *) exit 2 ;; esac
    ;;
esac

# Preserve the caller's working directory for --export and --config.
exec python3 -B "$(dirname "$0")/$script" "$@"
