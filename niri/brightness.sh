#!/usr/bin/env bash
# Screen brightness via systemd-logind, so no root / video group is needed
# (Ubuntu's brightnessctl writes /sys directly and fails with "Permission denied").
#
#   brightness.sh +5    # up 5%
#   brightness.sh -5    # down 5%
#   brightness.sh 40    # set 40%
set -eu

dev=$(ls /sys/class/backlight | head -n1)
[[ -n "$dev" ]] || exit 0
sys=/sys/class/backlight/$dev
max=$(<"$sys/max_brightness")
cur=$(<"$sys/brightness")

arg=${1:?usage: brightness.sh +N|-N|N}
case $arg in
    [+-]*) pct=$(( (cur * 100 + max / 2) / max $arg )) ;;
    *) pct=$arg ;;
esac
(( pct < 1 )) && pct=1
(( pct > 100 )) && pct=100

busctl call org.freedesktop.login1 /org/freedesktop/login1/session/auto \
    org.freedesktop.login1.Session SetBrightness ssu backlight "$dev" $(( max * pct / 100 ))
"$(dirname "$(readlink -f "$0")")/osd-send.sh" level 󰃠 "$pct"
