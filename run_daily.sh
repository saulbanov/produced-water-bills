#!/bin/bash
# Daily job: select -> render -> publish. Runs from the pin; state and logs live in $PWB_DATA.
PIN="$(cd "$(dirname "$0")" && pwd)"
export PWB_DATA="${PWB_DATA:-$HOME/Documents/job-data/produced-water-bills}"
export PWB_TRACKER_VIEWS="${PWB_TRACKER_VIEWS:-$HOME/Documents/job-data/tx-lege-tracker/data/views}"
export PWB_FH_BUILDER="${PWB_FH_BUILDER:-$HOME/Documents/runtime/fh-builder/_builder}"
PY="${PWB_PYTHON:-/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/bin/python3.9}"
mkdir -p "$PWB_DATA"
STATUS="$PWB_DATA/last-run.json"
ts() { date '+%Y-%m-%d %H:%M:%S %Z'; }
log() { echo "$(ts) produced-water-bills: $*"; }
finish() { # $1 status, $2 detail
  printf '{"finished":"%s","status":"%s","detail":"%s","pin":"%s"}\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$1" "$2" "$(git -C "$PIN" rev-parse --short HEAD 2>/dev/null)" > "$STATUS"
  log "$1 $2"; [ "$1" = ok ] && exit 0; [ "$1" = skipped ] && exit 0; exit 1
}
log "start (pin $(git -C "$PIN" rev-parse --short HEAD 2>/dev/null), builder $PWB_FH_BUILDER)"
SB="$PWB_TRACKER_VIEWS/session-bills.json"
[ -f "$SB" ] || { log "SKIPPED — no tracker views at $SB"; finish skipped "no tracker views at $SB"; }
if [ -n "$(find "$SB" -mtime +3 2>/dev/null)" ]; then log "SKIPPED — tracker views older than 3 days ($SB)"; finish skipped "tracker views older than 3 days"; fi
[ -f "$PWB_FH_BUILDER/build.py" ] || { log "SKIPPED — no FH builder at $PWB_FH_BUILDER"; finish skipped "no FH builder at $PWB_FH_BUILDER"; }
log "stage select"; "$PY" "$PIN/select_bills.py" || finish failed "select exit $?"
log "stage render"; "$PY" "$PIN/render.py" || finish failed "render exit $?"
log "stage publish"; "$PY" "$PIN/publish.py" || finish failed "publish exit $?"
finish ok "done"
