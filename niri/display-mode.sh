#!/usr/bin/env bash
# GNOME-style display switcher for niri (Super+P): joined / external only / built-in only / mirror.
#
#   display-mode.sh                      # fuzzel menu (last entry opens displays.py)
#   display-mode.sh joined|external|builtin|mirror
#   display-mode.sh lid-close|lid-open   # called from switch-events in config.kdl
#   display-mode.sh hotplug              # called by display-hotplug.sh when a monitor comes or goes
#
# Changes are runtime-only (niri msg output ...); permanent positions live in config.kdl.
# The chosen mode is remembered for the session so opening the lid doesn't undo "external only".
set -euo pipefail

INTERNAL=eDP-1
STATE="${XDG_RUNTIME_DIR:-/tmp}/niri-display-mode"
MIRROR_APP_ID="at.yrlf.wl_mirror"

notify() { notify-send -a "Displays" -t 2500 "$@" 2>/dev/null || true; }

# First connected output that isn't the laptop panel (empty if none).
external() {
    niri msg --json outputs | jq -r --arg i "$INTERNAL" 'keys[] | select(. != $i)' | head -n1
}

stop_mirror() { pkill -f '^wl-mirror' 2>/dev/null || true; }

start_mirror() { # source target
    stop_mirror
    # New windows open on the focused monitor; the window rule makes wl-mirror fullscreen.
    niri msg action focus-monitor "$2"
    wl-mirror "$1" >/dev/null 2>&1 &
    disown
    sleep 0.5
    niri msg action focus-monitor "$1"
}

apply() { # mode [--keep-state]
    local mode=$1 ext
    ext=$(external)
    if [[ -z "$ext" && "$mode" != builtin ]]; then
        notify "No external display connected"
        mode=builtin
    fi

    case "$mode" in
        joined)
            stop_mirror
            niri msg output "$ext" on
            niri msg output "$INTERNAL" on
            ;;
        external)
            stop_mirror
            niri msg output "$ext" on
            niri msg output "$INTERNAL" off
            ;;
        builtin)
            stop_mirror
            niri msg output "$INTERNAL" on
            [[ -n "$ext" ]] && niri msg output "$ext" off
            ;;
        mirror)
            niri msg output "$ext" on
            niri msg output "$INTERNAL" on
            start_mirror "$INTERNAL" "$ext"
            ;;
        *)
            echo "unknown mode: $mode" >&2
            exit 2
            ;;
    esac
    [[ ${2:-} == --keep-state ]] || echo "$mode" > "$STATE"
}

lid_closed() { grep -qs closed /proc/acpi/button/lid/*/state; }

current() { cat "$STATE" 2>/dev/null || echo joined; }

menu() {
    local cur choice
    cur=$(current)
    mark() { [[ "$cur" == "$1" ]] && printf ' ✓' || true; }
    choice=$(printf '%s\n' \
        "󰍺  Joined$(mark joined)" \
        "󰍹  External only$(mark external)" \
        "󰌢  Built-in only$(mark builtin)" \
        "󰆏  Mirror$(mark mirror)" \
        "󰒓  Display settings…" |
        fuzzel --dmenu --prompt '󰍹  ' --lines 5 --width 26) || exit 0
    case "$choice" in
        *Joined*)   apply joined ;;
        *External*) apply external ;;
        *Built-in*) apply builtin ;;
        *Mirror*)   apply mirror ;;
        *settings*) exec python3 -I "$(dirname "$(readlink -f "$0")")/displays.py" ;;
    esac
}

case "${1:-menu}" in
    menu) menu ;;
    lid-close)
        # Docked: turn the panel off. Undocked: logind suspends anyway.
        [[ -n "$(external)" ]] && niri msg output "$INTERNAL" off
        ;;
    lid-open)
        mode=$(current)
        [[ "$mode" == external && -n "$(external)" ]] || apply "$mode"
        ;;
    hotplug)
        if [[ -z "$(external)" ]]; then
            # Undocked: make sure the panel is on (e.g. after "external only"), but keep the
            # chosen mode so plugging back in restores it.
            apply builtin --keep-state
        elif lid_closed; then
            apply external --keep-state
        else
            apply "$(current)"
        fi
        ;;
    *) apply "$1" ;;
esac
