#!/usr/bin/env bash
# m-studio-start.sh -- build and start (or restart) the studio page, and open it.
#
# It starts nothing else. The page shows whether media-services is connected, and works without
# it apart from making new pictures, clips and voiceover. One that is busy with a job is left
# running and only opened, since a restart could interrupt something that is paid for.
#
# Usage: scripts/m-studio-start.sh        STUDIO_NO_OPEN=1 skips opening the browser.

set -uo pipefail

# A double-clicked .command gets a short PATH.
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin"

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOG="$REPO/logs/m-studio.log"
PID_FILE="$REPO/logs/m-studio.pid"
PYTHON="$REPO/.venv/bin/python"
MODEL="${MEDIA_SERVICES_DIR:-$REPO/../media-services}/data/models/faster-whisper-small"

unset VIRTUAL_ENV
mkdir -p "$REPO/logs"
cd "$REPO" || exit 1
echo "=== m-studio ==="

if ! "$PYTHON" -c "import mstudio, fastapi, faster_whisper" > /dev/null 2>&1; then
  echo "Installing the studio..."
  uv sync --group captions || { echo "uv sync failed."; exit 1; }
fi
PORT="${MSTUDIO_PORT:-$("$PYTHON" -c "from mstudio.server import PORT; print(PORT)")}"
URL="http://127.0.0.1:$PORT"

show() { [ "${STUDIO_NO_OPEN:-0}" = "1" ] || open "$URL"; }

if curl -sf -m 3 "$URL/api/job" 2> /dev/null | grep -q '"running":true'; then
  echo "The studio is busy with a job, so it was not restarted."
  show
  exit 0
fi
"$REPO/scripts/m-studio-stop.sh" --quiet || exit 1

if [ ! -d ui/node_modules ] || [ ui/package-lock.json -nt ui/node_modules/.package-lock.json ]; then
  echo "Installing what the page is built with..."
  (cd ui && npm ci --no-audit --no-fund) || { echo "npm ci failed."; exit 1; }
fi
echo "Building the page..."
(cd ui && npm run build) >> "$LOG" 2>&1 || { tail -20 "$LOG"; echo "The build failed."; exit 1; }

# The speech model that times captions, if media-services has it. Nothing is downloaded.
[ -z "${MSTUDIO_WHISPER_DIR:-}" ] && [ -f "$MODEL/model.bin" ] && export MSTUDIO_WHISPER_DIR="$MODEL"

nohup "$REPO/.venv/bin/mstudio" serve --port "$PORT" >> "$LOG" 2>&1 &
PID=$!
echo "$PID" > "$PID_FILE"
for _ in $(seq 1 40); do
  if curl -sf -m 2 "$URL/api/job" > /dev/null 2>&1; then
    echo "The studio is up:  $URL"
    show
    exit 0
  fi
  kill -0 "$PID" 2> /dev/null || break
  sleep 0.5
done
echo "The studio did not start. The end of $LOG:"
tail -20 "$LOG"
rm -f "$PID_FILE"
exit 1
