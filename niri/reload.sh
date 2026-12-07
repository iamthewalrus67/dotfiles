#!/usr/bin/env bash
# Reload niri's config and restart the helpers it launched at login (Mod+Shift+C).
# Keep the waybar/layout-osd commands in sync with spawn-at-startup in config.kdl.
set -u

niri msg action load-config-file

# waybar: full restart so config-niri.jsonc changes apply too.
pkill -x waybar
setsid -f waybar -c ~/.config/waybar/config-niri.jsonc -s ~/.config/waybar/style-niri.css >/dev/null 2>&1

# Layout popup: kill the script and its event-stream pipeline, then start fresh.
pidfile="${XDG_RUNTIME_DIR:-/tmp}/niri-layout-osd.pid"
[[ -s "$pidfile" ]] && kill -- "-$(cat "$pidfile")" 2>/dev/null
setsid -f ~/.config/niri/layout-osd.sh >/dev/null 2>&1

# foot server: start it if it isn't running (never restart it, that would close every terminal).
pgrep -xf "foot --server" >/dev/null || setsid -f foot --server >/dev/null 2>&1

swaync-client --reload-config >/dev/null 2>&1
swaync-client --reload-css >/dev/null 2>&1

notify-send -a niri -t 1500 "niri reloaded"
