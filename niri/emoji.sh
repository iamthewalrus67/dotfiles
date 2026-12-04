#!/usr/bin/env bash
# Emoji picker: fuzzel menu → clipboard (replaces `rofi -modi emoji`).
# The list is built once from Python's unicodedata and cached.
set -euo pipefail

cache="${XDG_CACHE_HOME:-$HOME/.cache}/emoji-list.txt"

if [[ ! -s "$cache" ]]; then
    mkdir -p "$(dirname "$cache")"
    python3 -I - > "$cache" <<'PY'
import unicodedata
ranges = [(0x2600, 0x27BF), (0x1F300, 0x1F5FF), (0x1F600, 0x1F64F),
          (0x1F680, 0x1F6FF), (0x1F900, 0x1F9FF), (0x1FA70, 0x1FAFF)]
for lo, hi in ranges:
    for cp in range(lo, hi + 1):
        ch = chr(cp)
        name = unicodedata.name(ch, "")
        if name and unicodedata.category(ch) == "So":
            print(f"{ch} {name.lower()}")
PY
fi

choice=$(fuzzel --dmenu --prompt 'emoji> ' < "$cache") || exit 0
printf '%s' "${choice%% *}" | wl-copy
