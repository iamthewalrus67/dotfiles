#!/usr/bin/env bash
# Feeds waybar's custom/power: one JSON line now and after every power-profile change.
emit() {
    local p
    p=$(powerprofilesctl get 2>/dev/null) || p=unknown
    printf '{"text":"%s","alt":"%s","class":"%s","tooltip":"Power profile: %s"}\n' "$p" "$p" "$p" "$p"
}
emit
gdbus monitor --system --dest net.hadess.PowerProfiles --object-path /net/hadess/PowerProfiles |
    while read -r line; do
        [[ $line == *ActiveProfile* ]] && emit
    done
