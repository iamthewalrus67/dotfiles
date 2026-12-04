#!/usr/bin/env bash
# Theme picker (Mod+Shift+T): lists theme/themes/*, applies the chosen one.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

cur=$(cat current 2>/dev/null || echo gruvbox-material)
choice=$(
    for d in themes/*/; do
        n=$(basename "$d")
        if [[ "$n" == "$cur" ]]; then echo "$n ✓"; else echo "$n"; fi
    done | fuzzel --dmenu --prompt '󰏘  ' --lines 6 --width 30
) || exit 0

name="${choice%% *}"
./apply.sh "$name" >/dev/null
notify-send -a niri -t 1500 "Theme: $name"
