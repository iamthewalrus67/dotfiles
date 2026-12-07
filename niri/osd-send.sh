#!/usr/bin/env bash
# Show something in the centered popup (layout-osd.py). Never blocks if the popup isn't running.
#   osd-send.sh level <icon> <percent> [muted]
#   osd-send.sh text <icon> <label...>
fifo="${XDG_RUNTIME_DIR:-/tmp}/niri-osd-${WAYLAND_DISPLAY:-wayland-0}.fifo"
[[ -p $fifo ]] || exit 0
timeout 0.3 bash -c 'printf "%s\n" "$1" > "$2"' _ "$*" "$fifo" 2>/dev/null || true
