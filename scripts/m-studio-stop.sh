#!/usr/bin/env bash
# m-studio-stop.sh -- stop media-services, unless that could lose a render.
#
# Only a running media-services can download a finished video, and its link does not last. So
# this refuses while a video is rendering or an mstudio command is paying for something.
# media-services' own stop script stops it regardless.
#
# Usage: ./scripts/m-studio-stop.sh

set -uo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MEDIA_DIR="${MEDIA_SERVICES_DIR:-$REPO_DIR/../media-services}"
URL="${MSTUDIO_MEDIA_URL:-http://127.0.0.1:8410}"
STOP="$MEDIA_DIR/scripts/media-services-stop.sh"

echo "=== m-studio ==="

if [ ! -x "$STOP" ]; then
  echo "There is no $STOP"
  echo "Set MEDIA_SERVICES_DIR to its folder."
  exit 1
fi

if pgrep -f "bin/mstudio (shoot|refs make|vo) " > /dev/null 2>&1; then
  echo "Not stopped: an mstudio command is still rendering. Let it finish, or press Ctrl-C in"
  echo "its window, then run this again."
  exit 1
fi

if curl -sf -m 5 "$URL/api/narrate/options" > /dev/null 2>&1; then
  if ! history="$(curl -sf -m 10 "$URL/api/imagine/video/history")"; then
    echo "Not stopped: media-services did not say whether a video is rendering."
    echo "To stop it anyway:  \"$STOP\""
    exit 1
  fi
  if grep -qE '"status": ?"pending"' <<< "$history"; then
    echo "Not stopped: a video is still rendering, and stopping now could lose it."
    echo "To stop it anyway:  \"$STOP\""
    exit 1
  fi
fi

"$STOP"
