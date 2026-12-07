#!/usr/bin/env bash
# Starts the centered keyboard-layout popup (layout-osd.py) for niri.
# Runs in its own process group and records it, so reload.sh can stop the whole thing
# (python + its `niri msg` event stream) without pattern-matching command lines.
set -uo pipefail

PIDFILE="${XDG_RUNTIME_DIR:-/tmp}/niri-layout-osd-${WAYLAND_DISPLAY:-wayland-0}.pid"
if [[ "$(ps -o pgid= $$ | tr -d ' ')" != "$$" ]]; then
    exec setsid "$0" "$@"
fi
echo $$ > "$PIDFILE"

exec python3 -I "$(dirname "$(readlink -f "$0")")/layout-osd.py"
