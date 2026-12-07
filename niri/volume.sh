#!/usr/bin/env bash
# Volume / mute keys with the centered popup (osd-send.sh). Caps output volume at 100%.
#   volume.sh up|down|mute|mic-mute
set -u
here=$(dirname "$(readlink -f "$0")")
step=5

sink_vol() { pactl get-sink-volume @DEFAULT_SINK@ | grep -oE '[0-9]+%' | head -n1 | tr -d %; }
muted() { pactl "get-$1-mute" "@DEFAULT_${1^^}@" | grep -q yes; }

case "${1:-}" in
    up)
        pactl set-sink-mute @DEFAULT_SINK@ 0
        v=$(sink_vol)
        pactl set-sink-volume @DEFAULT_SINK@ "$(( v + step > 100 ? 100 : v + step ))%"
        ;;
    down) pactl set-sink-volume @DEFAULT_SINK@ "-${step}%" ;;
    mute) pactl set-sink-mute @DEFAULT_SINK@ toggle ;;
    mic-mute)
        pactl set-source-mute @DEFAULT_SOURCE@ toggle
        if muted source; then "$here/osd-send.sh" text 󰍭 Mic off; else "$here/osd-send.sh" text 󰍬 Mic on; fi
        exit 0
        ;;
    *) echo "usage: volume.sh up|down|mute|mic-mute" >&2; exit 2 ;;
esac

v=$(sink_vol)
if muted sink; then
    "$here/osd-send.sh" level 󰝟 "$v" muted
else
    icon=󰕾; (( v < 66 )) && icon=󰖀; (( v < 33 )) && icon=󰕿
    "$here/osd-send.sh" level "$icon" "$v"
fi
