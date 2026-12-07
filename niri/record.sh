#!/usr/bin/env bash
# Screen recording with wf-recorder; a red "REC 0:12" shows on the bar while it runs.
#   record.sh region   # Mod+Alt+R: pick a region (Esc cancels); again to stop
#   record.sh screen   # Mod+Alt+Shift+R: the focused monitor; again to stop
#   record.sh stop     # also: click the REC indicator
#   record.sh status   # JSON for waybar's custom/recording
# Files go to ~/Videos/Recordings. No audio.
set -u
DIR="$HOME/Videos/Recordings"
STATE="${XDG_RUNTIME_DIR:-/tmp}/niri-recording"   # holds the output file path

recording() { pgrep -x wf-recorder >/dev/null; }
bar() { pkill -RTMIN+9 -x waybar 2>/dev/null || true; }

stop() {
    pkill -INT -x wf-recorder || return 0
    for _ in $(seq 50); do recording || break; sleep 0.1; done
    local file
    file=$(cat "$STATE" 2>/dev/null)
    rm -f "$STATE"
    bar
    notify-send -a Recorder -t 5000 "Recording saved" "${file/#$HOME/\~}"
}

start() {
    local geom=() file
    case "$1" in
        region) local g; g=$(slurp -d) || exit 0; geom=(-g "$g") ;;
        screen) geom=(-o "$(niri msg --json focused-output | jq -r .name)") ;;
    esac
    mkdir -p "$DIR"
    file="$DIR/recording-$(date +%Y%m%d-%H%M%S).mp4"
    echo "$file" > "$STATE"
    setsid -f wf-recorder "${geom[@]}" -c libx264 -p preset=veryfast -p crf=23 -f "$file" \
        >/dev/null 2>&1
    sleep 0.3
    bar
}

case "${1:-region}" in
    region | screen) if recording; then stop; else start "$1"; fi ;;
    stop) stop ;;
    status)
        if recording && [[ -f $STATE ]]; then
            secs=$(( $(date +%s) - $(stat -c %Y "$STATE") ))
            printf '{"text":"󰑋 REC %d:%02d","class":"recording","tooltip":"Recording — click to stop"}\n' \
                $(( secs / 60 )) $(( secs % 60 ))
        else
            echo '{"text":""}'
        fi
        ;;
    *) echo "usage: record.sh region|screen|stop|status" >&2; exit 2 ;;
esac
