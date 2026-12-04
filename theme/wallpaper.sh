#!/usr/bin/env bash
# Wallpaper picker (Mod+Shift+W). Images come from $WALLPAPER_DIR (default ~/Pictures/Wallpapers),
# which is outside the repo, so downloaded art is never committed.
#
#   wallpaper.sh              fuzzel menu with thumbnails
#   wallpaper.sh <file>       use that image
#   wallpaper.sh random       random image from the folder
#   wallpaper.sh default      back to the current theme's own wallpaper
#
# The choice applies to every theme until you pick "Theme default". Stored in theme/wallpaper (gitignored).
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

DIR="${WALLPAPER_DIR:-$HOME/Pictures/Wallpapers}"
mkdir -p "$DIR"

list() {
    find -L "$DIR" -maxdepth 2 -type f \
        \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.svg' -o -iname '*.webp' \) | sort
}

set_wall() {
    if [[ "$1" == default ]]; then
        rm -f wallpaper
    else
        readlink -f "$1" > wallpaper
    fi
    ./apply.sh >/dev/null
}

case "${1:-menu}" in
    menu)
        cur=$(cat wallpaper 2>/dev/null || true)
        choice=$(
            {
                if [[ -z "$cur" ]]; then echo "Theme default ✓"; else echo "Theme default"; fi
                list | while read -r f; do
                    label="${f#"$DIR"/}"
                    [[ "$f" == "$cur" ]] && label="$label ✓"
                    # rofi/fuzzel dmenu icon protocol: the image itself is the row's thumbnail
                    printf '%s\0icon\x1f%s\n' "$label" "$f"
                done
            } | fuzzel --dmenu --prompt '󰸉  ' --width 50 --lines 8 --line-height 64
        ) || exit 0
        choice="${choice% ✓}"
        if [[ "$choice" == "Theme default" ]]; then
            set_wall default
        else
            set_wall "$DIR/$choice"
        fi
        ;;
    random)
        f=$(list | shuf -n1)
        if [[ -z "$f" ]]; then
            notify-send -a niri "No images in $DIR"
            exit 1
        fi
        set_wall "$f"
        ;;
    default)
        set_wall default
        ;;
    *)
        [[ -f "$1" ]] || { echo "no such file: $1" >&2; exit 1; }
        set_wall "$1"
        ;;
esac
