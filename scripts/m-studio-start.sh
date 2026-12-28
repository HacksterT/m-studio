#!/usr/bin/env bash
# m-studio-start.sh -- get the studio ready to work, and open media-services.
#
# m-studio is a command and has no server. What it needs running is media-services, which
# makes every render. If that is already up it is left alone: a restart is not needed, and
# could interrupt a render. To restart it, use media-services' own start script.
#
# Usage: ./scripts/m-studio-start.sh

set -uo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MEDIA_DIR="${MEDIA_SERVICES_DIR:-$REPO_DIR/../media-services}"
URL="${MSTUDIO_MEDIA_URL:-http://127.0.0.1:8410}"

echo "=== m-studio ==="

if [ ! -x "$REPO_DIR/.venv/bin/mstudio" ]; then
  echo "Installing the mstudio command..."
  (cd "$REPO_DIR" && uv sync) || { echo "uv sync failed."; exit 1; }
fi

if curl -sf -m 5 "$URL/api/narrate/options" > /dev/null 2>&1; then
  echo "media-services is already running, and was left alone."
  open "$URL"
else
  start="$MEDIA_DIR/scripts/media-services-start.sh"
  if [ ! -x "$start" ]; then
    echo "media-services is not running, and there is no $start"
    echo "Set MEDIA_SERVICES_DIR to its folder."
    exit 1
  fi
  "$start" || { echo "media-services did not start, so nothing can be rendered."; exit 1; }
fi

echo "The studio is ready. In a terminal:  cd \"$REPO_DIR\" && uv run mstudio --help"
