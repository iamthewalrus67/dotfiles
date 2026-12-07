#!/usr/bin/env bash
# Power profile (power-profiles-daemon, same backend as GNOME's quick settings).
#
#   power-profile.sh                 # fuzzel picker (Mod+Shift+B, right-click on the bar icon)
#   power-profile.sh next            # cycle power-saver → balanced → performance
#   power-profile.sh power-saver|balanced|performance
set -eu

profiles=(power-saver balanced performance)
declare -A label=([power-saver]="󰾆  Power saver" [balanced]="󰾅  Balanced" [performance]="󰓅  Performance")

cur=$(powerprofilesctl get)
# Only offer what this machine supports (performance needs a capable driver).
supported=" $(powerprofilesctl list | sed -n 's/^[* ] \([a-z-]*\):$/\1/p' | tr '\n' ' ') "
avail=()
for p in "${profiles[@]}"; do [[ $supported == *" $p "* ]] && avail+=("$p"); done

case "${1:-menu}" in
    menu)
        menu=""
        for p in "${avail[@]}"; do
            mark="   "; [[ $p == "$cur" ]] && mark="✓  "
            menu+="$mark${label[$p]}"$'\n'
        done
        choice=$(printf '%s' "$menu" | fuzzel --dmenu --prompt "power  " --lines "${#avail[@]}") || exit 0
        for p in "${avail[@]}"; do
            [[ $choice == *"${label[$p]}" ]] && new=$p
        done
        ;;
    next)
        new=${avail[0]}
        for i in "${!avail[@]}"; do
            [[ ${avail[$i]} == "$cur" ]] && new=${avail[$(( (i + 1) % ${#avail[@]} ))]}
        done
        ;;
    *) new=$1 ;;
esac

[[ -n "${new:-}" && $new != "$cur" ]] || exit 0
powerprofilesctl set "$new"
notify-send -a power -t 1500 -h string:x-canonical-private-synchronous:power-profile \
    "Power profile" "${label[$new]}"
