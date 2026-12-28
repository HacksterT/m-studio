#!/usr/bin/env bash
# m-studio-stop.sh -- stop the studio page. media-services is not touched.
#
# Refuses while the page is busy with a job, which may be something that is paid for. Add
# --force to stop it anyway: a clip already sent is found again the next time the shots are
# rendered. --quiet says nothing when nothing was running.
#
# Usage: scripts/m-studio-stop.sh [--force] [--quiet]

set -uo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PID_FILE="$REPO/logs/m-studio.pid"
SERVER="$REPO/.venv/bin/mstudio serve"
force=0 quiet=0
for word in "$@"; do
  case "$word" in
    --force) force=1 ;;
    --quiet) quiet=1 ;;
    *) echo "Usage: $0 [--force] [--quiet]"; exit 2 ;;
  esac
done

# By its command as well as its number, since a number is used again after a restart. This
# also finds one that was started by hand.
found=""
for pid in $(pgrep -f "$SERVER" 2> /dev/null); do found="$found $pid"; done
if [ -z "$found" ]; then
  rm -f "$PID_FILE"
  [ "$quiet" = 1 ] || echo "The studio was not running."
  exit 0
fi

for pid in $found; do
  port="$(ps -o command= -p "$pid" | sed -n 's/.*--port \([0-9]*\).*/\1/p')"
  if [ "$force" = 0 ] && [ -n "$port" ] \
    && curl -sf -m 3 "http://127.0.0.1:$port/api/job" 2> /dev/null | grep -q '"running":true'; then
    echo "Not stopped: the studio is busy with a job. Let it finish, or stop it anyway with:"
    echo "  \"$REPO/scripts/m-studio-stop.sh\" --force"
    exit 1
  fi
  kill "$pid" 2> /dev/null
  for _ in $(seq 1 20); do
    kill -0 "$pid" 2> /dev/null || break
    sleep 0.25
  done
  kill -0 "$pid" 2> /dev/null && kill -9 "$pid" 2> /dev/null
done
rm -f "$PID_FILE"
echo "The studio is stopped."
exit 0
