#!/usr/bin/env bash
# Feeds waybar's custom/power: one JSON line now and after every power-profile change.
# Waybar only stops the process it started, so exit (and stop gdbus) once that parent is gone;
# otherwise every bar restart would leave a copy behind.
parent=$PPID

emit() {
    local p
    p=$(powerprofilesctl get 2>/dev/null) || p=unknown
    printf '{"text":"%s","alt":"%s","class":"%s","tooltip":"Power profile: %s"}\n' "$p" "$p" "$p" "$p"
}

coproc MON { exec gdbus monitor --system --dest net.hadess.PowerProfiles --object-path /net/hadess/PowerProfiles; }
trap 'kill "$MON_PID" 2>/dev/null' EXIT
trap 'exit' TERM INT HUP PIPE

emit
while :; do
    read -r -t 5 line <&"${MON[0]}"
    rc=$?
    if (( rc == 0 )); then
        [[ $line == *ActiveProfile* ]] && emit
    elif (( rc > 128 )); then          # timeout: is waybar still there?
        kill -0 "$parent" 2>/dev/null || exit
    else                               # gdbus ended
        exit
    fi
done
