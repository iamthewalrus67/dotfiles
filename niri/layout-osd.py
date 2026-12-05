#!/usr/bin/env python3
"""Centered keyboard-layout popup for niri ("🇺🇦 UA").

A tiny GTK3 layer-shell window that stays running, follows `niri msg --json event-stream`,
and shows the new layout for OSD_MS after every switch (each switch restarts the timer).
Styled by ~/.config/niri/osd.css, rendered per theme by theme/apply.sh and re-read on every show.
Started via layout-osd.sh (which handles the process group / pidfile for reload.sh).
"""
import json
import os
import subprocess

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

OSD_MS = int(os.environ.get("LAYOUT_OSD_MS", "200"))  # env override is for testing
CSS_PATH = os.path.expanduser("~/.config/niri/osd.css")

FLAGS = [
    ("Ukrain", "🇺🇦", "UA"),
    ("English (US)", "🇺🇸", "US"),
    ("English (UK)", "🇬🇧", "UK"),
    ("German", "🇩🇪", "DE"),
    ("Polish", "🇵🇱", "PL"),
]


def label_for(name):
    for needle, flag, code in FLAGS:
        if needle in name:
            return flag, code
    return "⌨", name


class Osd:
    def __init__(self):
        self.names = []
        self.hide_id = 0
        self.css = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), self.css, Gtk.STYLE_PROVIDER_PRIORITY_USER
        )

        self.win = Gtk.Window()
        self.win.set_name("osd")
        visual = Gdk.Screen.get_default().get_rgba_visual()
        if visual:
            self.win.set_visual(visual)
        self.win.set_app_paintable(True)

        GtkLayerShell.init_for_window(self.win)
        GtkLayerShell.set_layer(self.win, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_namespace(self.win, "layout-osd")
        GtkLayerShell.set_keyboard_mode(self.win, GtkLayerShell.KeyboardMode.NONE)
        GtkLayerShell.set_exclusive_zone(self.win, -1)
        # No anchors → the compositor centers the surface on the output.

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=14)
        box.set_name("osd-box")
        self.flag = Gtk.Label()
        self.flag.set_name("osd-flag")
        self.code = Gtk.Label()
        self.code.set_name("osd-code")
        box.pack_start(self.flag, False, False, 0)
        box.pack_start(self.code, False, False, 0)
        self.win.add(box)

        self.proc = subprocess.Popen(
            ["niri", "msg", "--json", "event-stream"],
            stdout=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        GLib.io_add_watch(
            self.proc.stdout, GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP, self.on_line
        )

    def on_line(self, stream, condition):
        if condition & GLib.IO_HUP:
            Gtk.main_quit()
            return False
        line = stream.readline()
        if not line:
            Gtk.main_quit()
            return False
        try:
            ev = json.loads(line)
        except ValueError:
            return True
        if "KeyboardLayoutsChanged" in ev:
            self.names = ev["KeyboardLayoutsChanged"]["keyboard_layouts"]["names"]
        elif "KeyboardLayoutSwitched" in ev:
            idx = ev["KeyboardLayoutSwitched"]["idx"]
            name = self.names[idx] if 0 <= idx < len(self.names) else "?"
            self.show(*label_for(name))
        return True

    def show(self, flag, code):
        try:
            self.css.load_from_path(CSS_PATH)
        except GLib.Error:
            pass
        self.flag.set_text(flag)
        self.code.set_text(code)
        self.win.show_all()
        if self.hide_id:
            GLib.source_remove(self.hide_id)
        self.hide_id = GLib.timeout_add(OSD_MS, self.hide)

    def hide(self):
        self.win.hide()
        self.hide_id = 0
        return False


if __name__ == "__main__":
    Osd()
    Gtk.main()
