#!/usr/bin/env bash
# Toggle a dropdown under the bar (dropdown.py): wifi | bluetooth.
# Clicking the same bar item again closes it; clicking the other one switches.
mode=${1:-wifi}
pidfile="${XDG_RUNTIME_DIR:-/tmp}/niri-dropdown-${WAYLAND_DISPLAY:-wayland-0}.pid"
if [[ -s $pidfile ]]; then
    read -r pid open_mode < "$pidfile"
    if kill "$pid" 2>/dev/null; then
        rm -f "$pidfile"
        [[ $open_mode == "$mode" ]] && exit 0
    fi
fi
python3 -I "$(dirname "$(readlink -f "$0")")/dropdown.py" "$mode" &
pid=$!
echo "$pid $mode" > "$pidfile"
wait "$pid"
# Only clean up if no other dropdown has replaced us in the meantime.
[[ $(cut -d' ' -f1 "$pidfile" 2>/dev/null) == "$pid" ]] && rm -f "$pidfile"
