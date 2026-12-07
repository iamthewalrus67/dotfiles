#!/usr/bin/env bash
# Re-applies the display mode when a monitor is plugged in or unplugged (started at login).
# Unplugging while in "external only" turns the laptop panel back on; plugging back in
# restores the mode picked with Mod+P (joined by default; external only if the lid is shut).
set -u
here=$(dirname "$(readlink -f "$0")")
connected() { niri msg --json outputs | jq -r 'keys | join(",")'; }

last=$(connected)
udevadm monitor --udev --subsystem-match=drm | while read -r line; do
    [[ $line == *" change "* ]] || continue
    # One plug produces a burst of events: wait until it's quiet, then let niri settle.
    while read -r -t 1 _; do :; done
    now=$(connected)
    # Only act when the set of monitors changed (turning outputs on/off can also emit events).
    [[ $now != "$last" ]] || continue
    last=$now
    "$here/display-mode.sh" hotplug
done
