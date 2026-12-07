#!/usr/bin/env python3
"""Wi-Fi / Bluetooth dropdowns under the bar (click the bar item again, Esc, or click anywhere
else to close: an invisible full-screen layer behind the panel catches that click, like a menu).

    dropdown.py wifi        networks from nmcli; click to connect / disconnect, password inline
    dropdown.py bluetooth   devices from bluetoothctl; click to connect / disconnect / pair

GTK3 layer-shell panel anchored top-right, with an on/off switch, a list, a status line and a
settings button. Styled by ~/.config/niri/dropdown.css (rendered per theme by theme/apply.sh).
Started through dropdown.sh, which also closes an already-open dropdown.
"""
import os
import re
import subprocess
import sys

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GtkLayerShell", "0.1")
from gi.repository import Gdk, Gio, GLib, Gtk, GtkLayerShell  # noqa: E402

CSS_PATH = os.path.expanduser("~/.config/niri/dropdown.css")
TOP_MARGIN = 42  # bar: 6px margin + 30px height + gap
RIGHT_MARGIN = 10


def run_sync(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def notify(message, app):
    subprocess.Popen(["notify-send", "-a", app, "-t", "2500", message])


# --------------------------------------------------------------------------- panel


class Panel:
    """Window, click catcher, header switch, list, status line, footer button."""

    title = ""
    settings_label = ""
    settings_cmd = []

    def __init__(self):
        css = Gtk.CssProvider()
        try:
            css.load_from_path(CSS_PATH)
        except GLib.Error:
            pass
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER
        )
        self.busy = False
        self.catcher = self.make_click_catcher()

        self.win = Gtk.Window()
        self.win.set_name("dropdown")
        GtkLayerShell.init_for_window(self.win)
        GtkLayerShell.set_layer(self.win, GtkLayerShell.Layer.OVERLAY)
        GtkLayerShell.set_namespace(self.win, "dropdown")
        GtkLayerShell.set_anchor(self.win, GtkLayerShell.Edge.TOP, True)
        GtkLayerShell.set_anchor(self.win, GtkLayerShell.Edge.RIGHT, True)
        GtkLayerShell.set_margin(self.win, GtkLayerShell.Edge.TOP, TOP_MARGIN)
        GtkLayerShell.set_margin(self.win, GtkLayerShell.Edge.RIGHT, RIGHT_MARGIN)
        GtkLayerShell.set_keyboard_mode(self.win, GtkLayerShell.KeyboardMode.ON_DEMAND)
        self.win.connect("key-press-event", self.on_key)

        outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        outer.set_name("dropdown-box")
        self.win.add(outer)

        head = Gtk.Box(spacing=8)
        title = Gtk.Label(label=self.title, xalign=0)
        title.get_style_context().add_class("title")
        self.spinner = Gtk.Spinner()
        self.switch = Gtk.Switch()
        self.switch.set_active(self.powered())
        self.switch.connect("notify::active", self.on_switch)
        head.pack_start(title, True, True, 0)
        head.pack_start(self.spinner, False, False, 0)
        head.pack_start(self.switch, False, False, 0)
        outer.pack_start(head, False, False, 0)

        self.listbox = Gtk.ListBox()
        self.listbox.set_selection_mode(Gtk.SelectionMode.NONE)
        self.listbox.connect("row-activated", lambda _l, row: self.on_row(row))
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_min_content_height(300)
        scroll.set_max_content_height(420)
        scroll.set_min_content_width(360)
        scroll.add(self.listbox)
        outer.pack_start(scroll, True, True, 0)

        self.status = Gtk.Label(xalign=0)
        self.status.set_line_wrap(True)
        self.status.set_max_width_chars(40)
        self.status.get_style_context().add_class("status")
        outer.pack_start(self.status, False, False, 0)

        settings = Gtk.Button(label=self.settings_label)
        settings.get_style_context().add_class("footer")
        settings.connect("clicked", self.open_settings)
        outer.pack_start(settings, False, False, 0)

        self.fill()
        self.win.show_all()
        self.status.hide()
        if self.switch.get_active():
            self.scan()

    # --- to implement per mode
    def powered(self):
        raise NotImplementedError

    def set_power(self, on, done):
        raise NotImplementedError

    def items(self):
        """[(section or None, icon, label, extras[str], active, data)]"""
        raise NotImplementedError

    def scan(self):
        pass

    def on_row(self, row):
        pass

    off_text = "Off"
    empty_text = "Searching…"

    # --- list
    def fill(self):
        for child in self.listbox.get_children():
            self.listbox.remove(child)
        self.extra_row = None
        if not self.switch.get_active():
            self.add_note(self.off_text)
            return
        entries = self.items()
        if not entries:
            self.add_note(self.empty_text)
        section = None
        for sec, icon, label, extras, active, data in entries:
            if sec and sec != section:
                section = sec
                head = Gtk.ListBoxRow()
                head.set_activatable(False)
                lab = Gtk.Label(label=sec, xalign=0)
                lab.get_style_context().add_class("section")
                head.add(lab)
                self.listbox.add(head)
            row = Gtk.ListBoxRow()
            row.data = data
            box = Gtk.Box(spacing=10)
            ic = Gtk.Label(label=icon)
            ic.get_style_context().add_class("icon")
            name = Gtk.Label(label=label, xalign=0)
            name.set_ellipsize(3)
            box.pack_start(ic, False, False, 0)
            box.pack_start(name, True, True, 0)
            for text in extras:
                ex = Gtk.Label(label=text)
                ex.get_style_context().add_class("dim")
                box.pack_start(ex, False, False, 0)
            if active:
                row.get_style_context().add_class("active")
                mark = Gtk.Label(label="")
                mark.get_style_context().add_class("check")
                box.pack_start(mark, False, False, 0)
            row.add(box)
            self.listbox.add(row)
        self.listbox.show_all()

    def add_note(self, text):
        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        label = Gtk.Label(label=text, xalign=0)
        label.get_style_context().add_class("dim")
        row.add(label)
        self.listbox.add(row)
        self.listbox.show_all()

    def on_switch(self, switch, _param):
        on = switch.get_active()
        self.set_status("Turning on…" if on else "Turning off…")

        def done(ok, out):
            self.status.hide()
            self.fill()
            if on:
                self.scan()

        self.set_power(on, done)

    # --- helpers
    def run(self, cmd, callback, stdin=None):
        self.busy = True
        self.spinner.start()
        flags = Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_MERGE
        if stdin is not None:
            flags |= Gio.SubprocessFlags.STDIN_PIPE
        proc = Gio.Subprocess.new(cmd, flags)

        def finished(p, res):
            _, out, _ = p.communicate_utf8_finish(res)
            self.busy = False
            self.spinner.stop()
            callback(p.get_successful(), out or "")

        proc.communicate_utf8_async(stdin, None, finished)

    def set_status(self, text):
        self.status.set_text(text)
        self.status.show()

    def finish(self, ok, out, message, app):
        if ok:
            notify(message, app)
            self.quit()
        else:
            lines = [l for l in out.strip().splitlines() if l.strip()]
            self.set_status(lines[-1] if lines else "Failed")

    def open_settings(self, _button):
        subprocess.Popen(self.settings_cmd, start_new_session=True)
        self.quit()

    def make_click_catcher(self):
        win = Gtk.Window()
        visual = Gdk.Screen.get_default().get_rgba_visual()
        if visual:
            win.set_visual(visual)
        win.set_app_paintable(True)
        GtkLayerShell.init_for_window(win)
        GtkLayerShell.set_layer(win, GtkLayerShell.Layer.TOP)
        GtkLayerShell.set_namespace(win, "dropdown-catcher")
        for edge in (GtkLayerShell.Edge.TOP, GtkLayerShell.Edge.BOTTOM,
                     GtkLayerShell.Edge.LEFT, GtkLayerShell.Edge.RIGHT):
            GtkLayerShell.set_anchor(win, edge, True)
        GtkLayerShell.set_exclusive_zone(win, -1)
        GtkLayerShell.set_keyboard_mode(win, GtkLayerShell.KeyboardMode.NONE)
        win.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)
        win.connect("button-press-event", lambda *_: self.quit())

        def draw(_w, cr):
            cr.set_source_rgba(0, 0, 0, 0)
            cr.set_operator(1)  # SOURCE: fully transparent
            cr.paint()
            return False

        win.connect("draw", draw)
        win.show_all()
        return win

    def on_key(self, _win, event):
        if event.keyval == Gdk.KEY_Escape:
            self.quit()
            return True
        return False

    def quit(self):
        Gtk.main_quit()


# --------------------------------------------------------------------------- Wi-Fi

SIGNAL_ICONS = ["󰤟", "󰤢", "󰤥", "󰤨"]


def split_terse(line):
    """nmcli -t escapes ':' inside fields as '\\:'."""
    fields, cur, esc = [], "", False
    for ch in line:
        if esc:
            cur += ch
            esc = False
        elif ch == "\\":
            esc = True
        elif ch == ":":
            fields.append(cur)
            cur = ""
        else:
            cur += ch
    fields.append(cur)
    return fields


class Wifi(Panel):
    title = "Wi-Fi"
    settings_label = "󰒓  Network settings"
    settings_cmd = ["nm-connection-editor"]
    off_text = "Wi-Fi is off"

    def powered(self):
        return run_sync("nmcli", "radio", "wifi").strip() == "enabled"

    def set_power(self, on, done):
        self.run(["nmcli", "radio", "wifi", "on" if on else "off"], done)

    def items(self):
        self.saved = set()
        for line in run_sync("nmcli", "-t", "-f", "NAME,TYPE", "con", "show").splitlines():
            f = split_terse(line)
            if len(f) >= 2 and f[1] == "802-11-wireless":
                self.saved.add(f[0])  # NetworkManager names profiles after the SSID by default
        best = {}
        out = run_sync("nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "dev", "wifi", "list", "--rescan", "no")
        for line in out.splitlines():
            f = split_terse(line)
            if len(f) < 4 or not f[3]:
                continue
            in_use, signal, security, ssid = f[0] == "*", int(f[1] or 0), f[2], f[3]
            old = best.get(ssid)
            if old is None or in_use or (signal > old[1] and not old[3]):
                best[ssid] = (ssid, signal, security, in_use or (old[3] if old else False))
        rows = []
        for ssid, signal, security, in_use in sorted(best.values(), key=lambda n: (not n[3], -n[1])):
            secured = bool(security) and security != "--"
            rows.append((None, SIGNAL_ICONS[min(3, signal // 25)], ssid, ["󰌾"] if secured else [],
                         in_use, (ssid, security, in_use)))
        return rows

    def scan(self):
        self.spinner.start()
        # The rescan returns before results land; give NetworkManager a moment, then refill.
        self.run(["nmcli", "dev", "wifi", "rescan"],
                 lambda ok, out: GLib.timeout_add(1500, self.after_scan))

    def after_scan(self):
        if not self.busy and self.extra_row is None:
            self.fill()
        return False

    def on_row(self, row):
        if self.busy or not hasattr(row, "data"):
            return
        ssid, security, in_use = row.data
        if in_use:
            self.set_status(f"Disconnecting from {ssid}…")
            self.run(["nmcli", "con", "down", "id", ssid],
                     lambda ok, out: self.finish(ok, out, f"Disconnected from {ssid}", "Network"))
            return
        secured = bool(security) and security != "--"
        if ssid in self.saved or not secured:
            self.connect(ssid, security)
        elif "802.1X" in security:
            self.set_status("Enterprise (802.1X) network: set it up once in Network settings.")
        else:
            self.ask_password(ssid, security)

    def connect(self, ssid, security, password=None):
        self.set_status(f"Connecting to {ssid}…")
        cmd = ["nmcli", "--wait", "30"]
        if password is not None:
            cmd.append("--ask")  # password goes in on stdin, not on the command line
        cmd += ["dev", "wifi", "connect", ssid]

        def finished(ok, out):
            if ok:
                self.finish(True, out, f"Connected to {ssid}", "Network")
            elif "Secrets were required" in out or "password" in out.lower():
                if "802.1X" in security:
                    self.set_status("Enterprise (802.1X) network: set it up once in Network settings.")
                else:
                    self.ask_password(ssid, security, retry=password is not None)
            else:
                self.finish(False, out, "", "Network")

        self.run(cmd, finished, stdin=(password + "\n") if password is not None else None)

    def ask_password(self, ssid, security, retry=False):
        self.set_status("Wrong password, try again." if retry else f"Password for {ssid}:")
        if self.extra_row is not None:
            self.extra_row.get_child().grab_focus()
            return
        row = Gtk.ListBoxRow()
        row.set_activatable(False)
        entry = Gtk.Entry()
        entry.set_visibility(False)
        entry.set_placeholder_text("Password")
        entry.connect("activate", lambda e: self.connect(ssid, security, e.get_text()))
        row.add(entry)
        self.listbox.prepend(row)
        self.extra_row = row
        row.show_all()
        entry.grab_focus()


# --------------------------------------------------------------------------- Bluetooth

BT_ICONS = {
    "audio-headset": "󰋋", "audio-headphones": "󰋋", "audio-card": "󰓃",
    "input-mouse": "󰍽", "input-keyboard": "󰌌", "input-gaming": "󰊴", "input-tablet": "󰓶",
    "phone": "󰏲", "computer": "󰟀", "camera-video": "󰄀", "printer": "󰐪",
}
MAC_RE = re.compile(r"^Device ((?:[0-9A-F]{2}:){5}[0-9A-F]{2}) (.*)$")


def bt_blocked():
    """Soft-blocked by rfkill (the usual "Bluetooth off" state) or no adapter at all."""
    out = run_sync("rfkill", "list", "bluetooth")
    return "Soft blocked: yes" in out or "Hard blocked: yes" in out


class Bluetooth(Panel):
    title = "Bluetooth"
    settings_label = "󰒓  Bluetooth settings"
    settings_cmd = ["blueman-manager"]
    off_text = "Bluetooth is off"
    empty_text = "No devices yet; searching…"

    def powered(self):
        return not bt_blocked() and "Powered: yes" in run_sync("bluetoothctl", "show")

    def set_power(self, on, done):
        # rfkill is what GNOME's toggle uses; /dev/rfkill is writable for the logged-in user.
        if on:
            cmd = ["sh", "-c", "rfkill unblock bluetooth && sleep 1.5 && bluetoothctl power on"]
        else:
            cmd = ["sh", "-c", "bluetoothctl power off; rfkill block bluetooth"]
        self.run(cmd, done)

    def items(self):
        paired, nearby = [], []
        for line in run_sync("bluetoothctl", "devices").splitlines():
            m = MAC_RE.match(line.strip())
            if not m:
                continue
            mac, name = m.groups()
            info = run_sync("bluetoothctl", "info", mac)
            get = lambda key: (re.search(rf"^\s*{key}: (.*)$", info, re.M) or [None, ""])[1]
            if get("Paired") != "yes" and (not name or name.replace("-", ":") == mac):
                continue  # unnamed nearby device: just noise
            icon = BT_ICONS.get(get("Icon"), "󰂯")
            connected = get("Connected") == "yes"
            extras = []
            bat = re.search(r"\((\d+)\)", get("Battery Percentage"))
            if bat:
                extras.append(f"{bat.group(1)}%")
            row = (icon, get("Alias") or name, extras, connected, (mac, get("Alias") or name, get("Paired") == "yes", connected))
            (paired if get("Paired") == "yes" else nearby).append(row)
        paired.sort(key=lambda r: (not r[3], r[1].lower()))
        nearby.sort(key=lambda r: r[1].lower())
        return [("My devices",) + r for r in paired] + [("Nearby",) + r for r in nearby]

    def scan(self):
        self.spinner.start()
        self.run(["bluetoothctl", "--timeout", "8", "scan", "on"], lambda ok, out: self.after_scan())
        GLib.timeout_add(3000, self.after_scan)  # show early finds while the scan still runs

    def after_scan(self):
        self.fill()
        return False

    def on_row(self, row):
        if not hasattr(row, "data"):
            return
        mac, name, paired, connected = row.data
        if connected:
            self.set_status(f"Disconnecting {name}…")
            self.run(["bluetoothctl", "disconnect", mac],
                     lambda ok, out: self.finish(ok and "Successful" in out, out, f"Disconnected {name}", "Bluetooth"))
        elif paired:
            self.set_status(f"Connecting to {name}…")
            self.run(["bluetoothctl", "connect", mac],
                     lambda ok, out: self.finish(ok and "Connection successful" in out, out, f"Connected to {name}", "Bluetooth"))
        else:
            # A PIN / passkey confirmation, if the device asks for one, comes from blueman-applet.
            self.set_status(f"Pairing with {name}… confirm on the device if asked.")
            script = f"bluetoothctl pair {mac} && bluetoothctl trust {mac} && bluetoothctl connect {mac}"
            self.run(["sh", "-c", script],
                     lambda ok, out: self.finish(ok, out, f"Paired with {name}", "Bluetooth"))


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "wifi"
    {"wifi": Wifi, "bluetooth": Bluetooth}[mode]()
    Gtk.main()
