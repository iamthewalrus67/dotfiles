#!/usr/bin/env python3
"""Centered on-screen popup for niri: keyboard layout ("🇺🇦 UA"), volume and brightness.

A tiny GTK3 layer-shell window that stays running and
  * follows `niri msg --json event-stream` and shows the new layout for OSD_MS after every switch;
  * reads lines from the FIFO $XDG_RUNTIME_DIR/niri-osd-$WAYLAND_DISPLAY.fifo (osd-send.sh):
        level <icon> <percent> [muted]     e.g. from volume.sh / brightness.sh
        text <icon> <label...>
    and shows them for LEVEL_MS.
Each new event restarts the timer. Styled by ~/.config/niri/osd.css, rendered per theme by
theme/apply.sh and re-read on every show. Started via layout-osd.sh (which handles the
process group / pidfile for reload.sh).
"""
import json
import os
import subprocess

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, GLib, Gtk, GtkLayerShell  # noqa: E402

OSD_MS = int(os.environ.get("LAYOUT_OSD_MS", "200"))  # env overrides are for testing
LEVEL_MS = int(os.environ.get("LEVEL_OSD_MS", "1000"))
FIFO = os.path.join(
    os.environ.get("XDG_RUNTIME_DIR", "/tmp"),
    "niri-osd-%s.fifo" % os.environ.get("WAYLAND_DISPLAY", "wayland-0"),
)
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
        self.bar = Gtk.LevelBar()
        self.bar.set_name("osd-bar")
        self.bar.set_min_value(0)
        self.bar.set_max_value(100)
        for name in ("low", "high", "full"):  # no color thresholds, one fill color
            self.bar.remove_offset_value(name)
        self.bar.set_valign(Gtk.Align.CENTER)
        self.bar.set_size_request(220, 10)
        box.pack_start(self.flag, False, False, 0)
        box.pack_start(self.bar, False, False, 0)
        box.pack_start(self.code, False, False, 0)
        self.win.add(box)

        # Other scripts talk to us through a FIFO. Opening it read-write means we never
        # see EOF when a writer closes it, and writers never block while we're running.
        try:
            os.mkfifo(FIFO, 0o600)
        except FileExistsError:
            pass
        self.fifo = os.open(FIFO, os.O_RDWR | os.O_NONBLOCK)
        self.fifo_buf = b""
        GLib.io_add_watch(self.fifo, GLib.PRIORITY_DEFAULT, GLib.IO_IN, self.on_fifo)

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

    def on_fifo(self, fd, condition):
        try:
            self.fifo_buf += os.read(fd, 4096)
        except BlockingIOError:
            return True
        *lines, self.fifo_buf = self.fifo_buf.split(b"\n")
        for raw in lines:
            parts = raw.decode(errors="replace").split()
            if len(parts) >= 3 and parts[0] == "level" and parts[2].isdigit():
                muted = "muted" in parts[3:]
                pct = max(0, min(100, int(parts[2])))
                self.show(parts[1], "Muted" if muted else f"{pct}%", pct, muted, LEVEL_MS)
            elif len(parts) >= 3 and parts[0] == "text":
                self.show(parts[1], " ".join(parts[2:]), ms=LEVEL_MS)
        return True

    def show(self, flag, code, level=None, muted=False, ms=OSD_MS):
        try:
            self.css.load_from_path(CSS_PATH)
        except GLib.Error:
            pass
        self.flag.set_text(flag)
        self.code.set_text(code)
        ctx = self.win.get_style_context()
        for cls, on in (("level", level is not None), ("muted", muted)):
            (ctx.add_class if on else ctx.remove_class)(cls)
        if level is not None:
            self.bar.set_value(level)
        self.win.resize(1, 1)  # shrink back after a wider popup
        self.win.show_all()
        self.bar.set_visible(level is not None)
        if self.hide_id:
            GLib.source_remove(self.hide_id)
        self.hide_id = GLib.timeout_add(ms, self.hide)

    def hide(self):
        self.win.hide()
        self.hide_id = 0
        return False


if __name__ == "__main__":
    Osd()
    Gtk.main()
