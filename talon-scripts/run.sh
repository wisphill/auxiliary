#!/usr/bin/env bash
set -euo pipefail

case "${1:-}" in
  seller-run)
    shift
    exec bash "$(dirname "$0")/seller-run.sh" "$@"
    ;;
  seller-resume)
    if [[ $# != 2 || $2 != --apply ]]; then
      echo 'Usage: bash run.sh seller-resume --apply (resumes remote writes)'
      case ${2:-} in -h|--help) exit 0 ;; *) exit 2 ;; esac
    fi
    exec python3 -B "$(dirname "$0")/talon_seller_resume.py"
    ;;
  bootstrap|campaigns|sellers|session|seller-campaigns|seller-fill)
    script="talon_${1//-/_}.py"
    shift
    ;;
  *)
    echo "Usage: $0 {bootstrap|campaigns|sellers|session|seller-campaigns|seller-fill|seller-run|seller-resume} [args...]" >&2
    case "${1:-}" in -h|--help) exit 0 ;; *) exit 2 ;; esac
    ;;
esac

# Preserve the caller's working directory for --export and --config.
exec python3 -B "$(dirname "$0")/$script" "$@"
