#!/usr/bin/env bash
# New terminal window: foot (from the foot server niri starts at login) running a fresh
# zellij session for tabs/panes.
#
#   term.sh            # Mod+Return: foot + zellij
#   term.sh --plain    # Mod+Shift+Return: foot with just the shell
#   term.sh CMD...     # foot running CMD
#
# The foot server reads foot.ini only once, so the current theme colors (rendered by
# theme/apply.sh) are passed per window. That way a theme switch applies to new windows
# without restarting the server and losing open terminals.
if [[ ${1:-} == --plain ]]; then
    shift
elif [[ $# -eq 0 ]]; then
    zellij=$(command -v zellij || echo "$HOME/.cargo/bin/zellij")
    # zellij config files do not expand ~, so the scrollback editor (Ctrl+Shift+E) comes from here.
    [[ -x $zellij ]] && set -- "$zellij" options --scrollback-editor "$HOME/.config/zellij/scrollback.sh"
fi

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
