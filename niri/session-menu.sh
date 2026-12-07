#!/usr/bin/env bash
# Power menu: lock / suspend / log out / reboot / shut down.
#   session-menu.sh                  # fuzzel menu (Mod+Shift+E)
#   session-menu.sh lock|suspend|logout|reboot|poweroff   # also used by the bar's ⏻ dropdown
set -u

run() {
    case "$1" in
        lock) swaylock -f ;;
        suspend) systemctl suspend ;;  # swayidle locks before sleep
        logout) niri msg action quit --skip-confirmation ;;
        reboot) systemctl reboot ;;
        poweroff) systemctl poweroff ;;
        *) echo "unknown action: $1" >&2; exit 2 ;;
    esac
}

if [[ $# -gt 0 ]]; then
    run "$1"
    exit
fi

choice=$(printf '%s\n' \
    "󰌾  Lock" \
    "󰒲  Suspend" \
    "󰍃  Log out" \
    "󰜉  Reboot" \
    "󰐥  Shut down" |
    fuzzel --dmenu --prompt "󰐥  " --lines 5 --width 22) || exit 0
case "$choice" in
    *Lock*) run lock ;;
    *Suspend*) run suspend ;;
    *"Log out"*) run logout ;;
    *Reboot*) run reboot ;;
    *"Shut down"*) run poweroff ;;
esac
