#!/usr/bin/env bash
set -euo pipefail
umask 077
if [[ $# != 1 || $1 != --apply ]]; then
  echo 'Usage: bash seller-run.sh --apply (writes to Talon Test application 34)'
  case ${1:-} in -h|--help) exit 0 ;; *) exit 2 ;; esac
fi
cd "$(dirname "$0")"
state="$HOME/.config/talon-loadtest"
mkdir -p "$state"
# Hold one advisory lock across all retries, including the delay between runs.
exec 9>>"$state/philtest-fill.supervisor"
python3 -c 'import fcntl; fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)'
for attempt in 1 2 3 4 5; do
  if python3 -uB talon_seller_fill.py --apply >>"$state/philtest-fill.log" 2>&1; then
    exit 0
  else
    status=$?
  fi
  case $status in 137|143) ;; *) exit "$status" ;; esac
  if [[ $attempt == 5 ]]; then exit "$status"; fi
  sleep 45
done
