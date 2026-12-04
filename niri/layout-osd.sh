#!/usr/bin/env bash
# Centered "🇺🇦 UA" popup whenever the keyboard layout changes.
# Listens to niri's event stream; mako shows it in the middle (see [app-name=layout-osd] in mako config).
set -uo pipefail

# Run in our own process group and record it, so reload.sh can stop the whole
# pipeline (script + niri event-stream + jq) without pattern-matching command lines.
PIDFILE="${XDG_RUNTIME_DIR:-/tmp}/niri-layout-osd.pid"
if [[ "$(ps -o pgid= $$ | tr -d ' ')" != "$$" ]]; then
    exec setsid "$0" "$@"
fi
echo $$ > "$PIDFILE"

flag() {
    case "$1" in
        *Ukrain*)              echo "🇺🇦 UA" ;;
        "English (US)"*)       echo "🇺🇸 US" ;;
        "English (UK)"*)       echo "🇬🇧 UK" ;;
        *German*)              echo "🇩🇪 DE" ;;
        *Polish*)              echo "🇵🇱 PL" ;;
        *)                     echo "⌨ $1" ;;
    esac
}

niri msg --json event-stream |
    jq --unbuffered -c 'select(.KeyboardLayoutsChanged or .KeyboardLayoutSwitched)' |
    {
        names=()
        id=0
        while read -r ev; do
            if jq -e '.KeyboardLayoutsChanged' <<<"$ev" >/dev/null; then
                mapfile -t names < <(jq -r '.KeyboardLayoutsChanged.keyboard_layouts.names[]' <<<"$ev")
                continue
            fi
            idx=$(jq -r '.KeyboardLayoutSwitched.idx' <<<"$ev")
            # Reuse the same notification: each switch replaces it and restarts the 400 ms timer,
            # so it stays up while you keep tapping Space and vanishes right after.
            id=$(notify-send -a layout-osd -p -r "$id" -t 400 "$(flag "${names[$idx]:-?}")")
        done
    }
