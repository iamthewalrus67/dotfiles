#!/usr/bin/env bash
# Wallpaper picker (Mod+Shift+W). Images come from $WALLPAPER_DIR (default ~/Pictures/Wallpapers),
# which is outside the repo, so downloaded art is never committed.
#
#   wallpaper.sh              fuzzel menu with thumbnails
#   wallpaper.sh <file>       use that image
#   wallpaper.sh random       random image from the folder
#   wallpaper.sh default      back to the current theme's own wallpaper
#
# The choice is remembered per theme (theme/wallpaper-<theme>, gitignored); "Theme default" goes
# back to that theme's own wallpaper.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

DIR="${WALLPAPER_DIR:-$HOME/Pictures/Wallpapers}"
mkdir -p "$DIR"

list() {
    find -L "$DIR" -maxdepth 2 -type f \
        \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.svg' -o -iname '*.webp' \) | sort
}

# fuzzel (1.9) only draws PNG/SVG icons and assumes they're square, so every image gets a cached
# PNG thumbnail fitted into a transparent square (whole picture visible, no overlap with the label).
THUMBS="${XDG_CACHE_HOME:-$HOME/.cache}/wallpaper-thumbs"
thumb() {
    local f=$1 out tmp
    mkdir -p "$THUMBS"
    out="$THUMBS/$(printf 'v2:%s:%s' "$f" "$(stat -c %Y "$f")" | md5sum | cut -c1-32).png"
    if [[ ! -s "$out" ]]; then
        tmp="$out.tmp.png"
        gdk-pixbuf-thumbnailer -s 256 "$f" "$tmp" 2>/dev/null &&
            convert "$tmp" -thumbnail 128x128 -background none -gravity center -extent 128x128 "$out" 2>/dev/null
        rm -f "$tmp"
    fi
    [[ -s "$out" ]] && echo "$out"
    return 0
}

override="wallpaper-$(cat current 2>/dev/null || echo gruvbox-material)"

set_wall() {
    if [[ "$1" == default ]]; then
        rm -f "$override"
    else
        readlink -f "$1" > "$override"
    fi
    ./apply.sh >/dev/null
}

case "${1:-menu}" in
    menu)
        cur=$(cat "$override" 2>/dev/null || true)
        choice=$(
            {
                if [[ -z "$cur" ]]; then echo "✓ Theme default"; else echo "Theme default"; fi
                list | while read -r f; do
                    label="${f#"$DIR"/}"
                    [[ "$f" == "$cur" ]] && label="✓ $label"
                    # rofi/fuzzel dmenu icon protocol: the image itself is the row's thumbnail
                    printf '%s\0icon\x1f%s\n' "$label" "$(thumb "$f")"
                done
            } | fuzzel --dmenu --prompt '󰸉  ' --width 50 --lines 8 --line-height 64
        ) || exit 0
        choice="${choice#✓ }"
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
