#!/usr/bin/env bash
# Mod+Return: a new foot window from the foot server (started by niri at login).
# The server reads foot.ini only once, so the current theme colors (rendered by
# theme/apply.sh) are passed per window. That way a theme switch applies to new
# windows without restarting the server and losing open terminals.
args=()
section=
while IFS= read -r line; do
    case $line in
        '#'* | '') ;;
        '['*']') section=${line:1:-1} ;;
        *=*) args+=(-o "$section.$line") ;;
    esac
done < ~/.config/foot/colors.ini 2>/dev/null

# -N: return as soon as the window is open (not when its shell exits).
footclient -N "${args[@]}" "$@" 2>/dev/null && exit
command -v foot >/dev/null && exec foot "$@"
exec kitty "$@"
