#!/usr/bin/env bash
# Centered "🇺🇦 UA" popup whenever the keyboard layout changes.
# Listens to niri's event stream; mako shows it in the middle (see [app-name=layout-osd] in mako config).
set -uo pipefail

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
            # Reuse the same notification so fast toggling doesn't stack popups.
            id=$(notify-send -a layout-osd -p -r "$id" -t 800 "$(flag "${names[$idx]:-?}")")
        done
    }
