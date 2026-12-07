#!/usr/bin/env bash
# Screenshot straight into satty for arrows, text, blur and crop. In satty, Ctrl+C copies the
# result and Ctrl+S saves it to ~/Pictures/Screenshots.
#   annotate.sh          # Mod+Alt+S: pick a region (Esc cancels)
#   annotate.sh screen   # Mod+Alt+Shift+S: the focused monitor
set -u
# cargo installs to ~/.cargo/bin, which isn't on the niri session PATH.
satty=$(command -v satty || echo "$HOME/.cargo/bin/satty")
mkdir -p "$HOME/Pictures/Screenshots"
if [[ ${1:-region} == screen ]]; then
    args=(-o "$(niri msg --json focused-output | jq -r .name)")
else
    g=$(slurp -d) || exit 0
    args=(-g "$g")
fi
grim "${args[@]}" - | "$satty" --filename - \
    --output-filename "$HOME/Pictures/Screenshots/annotated-%Y%m%d-%H%M%S.png" \
    --copy-command wl-copy --early-exit
