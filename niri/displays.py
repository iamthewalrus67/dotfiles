#!/usr/bin/env python3
"""Display settings for niri: resolution, refresh rate, scale, rotation, VRR and arrangement.

    displays.py            open the window (Mod+Ctrl+P, or "Display settings" in the Mod+P menu)
    displays.py --dry-run  print the niri commands instead of running them

Drag the screens in the preview to arrange them (they snap edge to edge).
Apply changes the running session (niri msg output ...), then asks whether to keep the change
and reverts after 15 s, so a mode the monitor can't show undoes itself.
Save also writes ~/.config/niri/outputs.kdl (machine-local, not in git). config.kdl includes
it before its own output blocks; niri uses the first block that matches, so saved settings win.
External monitors are saved by make/model/serial, so the settings follow the monitor rather
than the port it is plugged into.

Turning screens on or off here is temporary, like the Mod+P display modes (display-mode.sh);
Save never writes "off".
Styled by ~/.config/niri/displays.css (rendered per theme by theme/apply.sh).
"""
import json
import os
import re
import subprocess
import sys
import tempfile

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("PangoCairo", "1.0")
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo  # noqa: E402

APP_ID = "dotfiles.niri.displays"
# DISPLAYS_NIRI_DIR: point at a scratch copy when testing in a nested niri.
NIRI_DIR = os.environ.get("DISPLAYS_NIRI_DIR") or os.path.expanduser("~/.config/niri")
CSS_PATH = os.path.join(NIRI_DIR, "displays.css")
OUTPUTS_KDL = os.path.join(NIRI_DIR, "outputs.kdl")
MODE_SCRIPT = os.path.join(NIRI_DIR, "display-mode.sh")
MODE_STATE = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "niri-display-mode")
DRY_RUN = "--dry-run" in sys.argv

REVERT_SECONDS = 15
SNAP = 64  # logical px: how close an edge must be to snap into alignment
MIN_SHARED_EDGE = 100  # logical px two screens must share so the pointer can cross
SCALES = [1, 1.25, 1.5, 1.75, 2, 2.5, 3]
TRANSFORMS = [
    ("normal", "Normal"),
    ("90", "Rotated 90°"),
    ("180", "Upside down"),
    ("270", "Rotated 270°"),
    ("flipped", "Flipped"),
    ("flipped-90", "Flipped, 90°"),
    ("flipped-180", "Flipped, 180°"),
    ("flipped-270", "Flipped, 270°"),
]
ROTATED = {"90", "270", "flipped-90", "flipped-270"}
IPC_TRANSFORM = {
    "Normal": "normal",
    "_90": "90",
    "_180": "180",
    "_270": "270",
    "Flipped": "flipped",
    "Flipped90": "flipped-90",
    "Flipped180": "flipped-180",
    "Flipped270": "flipped-270",
}
INTERNAL_PREFIXES = ("eDP", "LVDS", "DSI")


def mode_str(mode):
    w, h, r = mode
    return f"{w}x{h}@{r / 1000:.3f}"


def scale_str(scale):
    return f"{round(scale, 3):g}"


def kdl_string(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


# --------------------------------------------------------------------------- model


class Output:
    """One monitor: what niri reports plus the settings being edited."""

    def __init__(self, d):
        self.name = d["name"]
        self.make = d.get("make") or "Unknown"
        self.model = d.get("model") or "Unknown"
        self.serial = d.get("serial")
        self.vrr_supported = bool(d.get("vrr_supported"))

        raw = d.get("modes") or []
        self.modes = []  # (w, h, mHz), duplicates removed
        for m in raw:
            key = (m["width"], m["height"], m["refresh_rate"])
            if key not in self.modes:
                self.modes.append(key)
        pref = [m for m in raw if m.get("is_preferred")]
        self.preferred = (
            (pref[0]["width"], pref[0]["height"], pref[0]["refresh_rate"])
            if pref
            else (self.modes[0] if self.modes else (1920, 1080, 60000))
        )

        cur, logical = d.get("current_mode"), d.get("logical")
        self.on = cur is not None and logical is not None
        if self.on:
            m = raw[cur]
            self.mode = (m["width"], m["height"], m["refresh_rate"])
            self.scale = float(logical["scale"])
            self.transform = IPC_TRANSFORM.get(logical["transform"], "normal")
            self.x, self.y = logical["x"], logical["y"]
        else:
            self.mode, self.scale, self.transform = self.preferred, 1.0, "normal"
            self.x = self.y = None
        self.vrr = bool(d.get("vrr_enabled"))

    @property
    def internal(self):
        return self.name.startswith(INTERNAL_PREFIXES)

    @property
    def title(self):
        if self.internal:
            return "Built-in display"
        name = f"{self.make} {self.model}".strip()
        return name if "Unknown" not in name else self.name

    @property
    def config_name(self):
        """Name for the outputs.kdl block: the connector for the laptop panel, otherwise
        "make model serial" (niri's own matching format) so it follows the monitor."""
        if self.internal or (
            self.make == "Unknown" and self.model == "Unknown" and not self.serial
        ):
            return self.name
        return self.identity

    @property
    def identity(self):
        """niri's "make model serial" string, with Unknown for missing parts."""
        return f"{self.make} {self.model} {self.serial or 'Unknown'}"

    def size(self):
        """Logical size (what positions are measured in)."""
        w, h = self.mode[:2]
        if self.transform in ROTATED:
            w, h = h, w
        return round(w / self.scale), round(h / self.scale)

    def rect(self):
        w, h = self.size()
        return self.x, self.y, w, h

    def settings(self):
        if not self.on:
            return {"on": False}
        return {
            "on": True,
            "mode": self.mode,
            "scale": round(self.scale, 3),
            "transform": self.transform,
            "pos": (self.x, self.y),
            "vrr": self.vrr and self.vrr_supported,
        }

    def resolutions(self):
        res = []
        for w, h, _ in self.modes:
            if (w, h) not in res:
                res.append((w, h))
        return sorted(res, key=lambda r: (r[0] * r[1], r[0]), reverse=True)

    def rates(self, w, h):
        return sorted({r for mw, mh, r in self.modes if (mw, mh) == (w, h)}, reverse=True)


def commands(old, new):
    """niri msg output <name> ... argument lists turning settings `old` into `new`."""
    if not new["on"]:
        return [["off"]] if old["on"] else []
    cmds = []
    if not old["on"]:
        cmds.append(["on"])
        old = {}
    if old.get("mode") != new["mode"]:
        cmds.append(["mode", mode_str(new["mode"])])
    if old.get("scale") != new["scale"]:
        cmds.append(["scale", scale_str(new["scale"])])
    if old.get("transform") != new["transform"]:
        cmds.append(["transform", new["transform"]])
    if old.get("pos") != new["pos"]:
        cmds.append(["position", "set", str(new["pos"][0]), str(new["pos"][1])])
    if old.get("vrr", False) != new["vrr"]:
        cmds.append(["vrr", "on" if new["vrr"] else "off"])
    return cmds


def read_outputs():
    out = subprocess.run(
        ["niri", "msg", "--json", "outputs"], capture_output=True, text=True, check=True
    ).stdout
    return [Output(d) for _, d in sorted(json.loads(out).items())]


# --------------------------------------------------------------------------- geometry


def overlaps(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def shared_edge(a, b):
    """Length of the edge two rects share (0 if they don't touch)."""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    if ax + aw == bx or bx + bw == ax:
        return max(0, min(ay + ah, by + bh) - max(ay, by))
    if ay + ah == by or by + bh == ay:
        return max(0, min(ax + aw, bx + bw) - max(ax, bx))
    return 0


def nearest(v, targets):
    best = min(targets, key=lambda t: abs(v - t))
    return best if abs(v - best) <= SNAP else v


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def snap(o, others):
    """Move `o` to the closest spot touching one of `others` edge to edge."""
    if not others:
        return
    w, h = o.size()
    best = None
    for p in others:
        px, py, pw, ph = p.rect()
        cands = []
        need_v = min(MIN_SHARED_EDGE, h, ph)
        for x in (px + pw, px - w):  # right of / left of p
            y = clamp(o.y, py - h + need_v, py + ph - need_v)
            cands.append((x, nearest(y, [py, py + ph - h, py + (ph - h) // 2])))
        need_h = min(MIN_SHARED_EDGE, w, pw)
        for y in (py + ph, py - h):  # below / above p
            x = clamp(o.x, px - w + need_h, px + pw - need_h)
            cands.append((nearest(x, [px, px + pw - w, px + (pw - w) // 2]), y))
        for x, y in cands:
            if any(overlaps((x, y, w, h), q.rect()) for q in others):
                continue
            d = (x - o.x) ** 2 + (y - o.y) ** 2
            if best is None or d < best[0]:
                best = (d, x, y)
    if best:
        o.x, o.y = best[1], best[2]


def normalize(outputs):
    """Shift everything so the layout starts at 0,0."""
    on = [o for o in outputs if o.on]
    if not on:
        return
    dx, dy = min(o.x for o in on), min(o.y for o in on)
    for o in on:
        o.x -= dx
        o.y -= dy


def tidy(outputs):
    """Re-attach screens that ended up overlapping or floating free after a size change."""
    on = [o for o in outputs if o.on]
    for o in on:
        others = [p for p in on if p is not o]
        if not others:
            continue
        bad = any(overlaps(o.rect(), p.rect()) for p in others) or not any(
            shared_edge(o.rect(), p.rect()) for p in others
        )
        if bad:
            snap(o, others)
    normalize(outputs)


def resize_neighbours(changed, old_rect, outputs):
    """Keep screens that were attached to `changed`'s right or bottom edge attached
    (and centered, if they were) after its size changes."""
    ox, oy, ow, oh = old_rect
    nx, ny, nw, nh = changed.rect()
    for p in outputs:
        if p is changed or not p.on:
            continue
        px, py, pw, ph = p.rect()
        if py == oy + oh:  # below
            p.y = ny + nh
            if abs(px - (ox + (ow - pw) // 2)) <= 1:
                p.x = nx + (nw - pw) // 2
        elif px == ox + ow:  # right of
            p.x = nx + nw
            if abs(py - (oy + (oh - ph) // 2)) <= 1:
                p.y = ny + (nh - ph) // 2


# --------------------------------------------------------------------------- outputs.kdl

HEADER = """\
// Written by niri/displays.py (Display settings → Save). Machine-local, not in git.
// config.kdl includes this before its own output blocks, and niri uses the first block
// that matches a monitor, so these settings win.
"""
BLOCK_RE = re.compile(r'^output\s+("(?:[^"\\]|\\.)*")\s*\{.*?^\}\n?', re.M | re.S)


def render_block(o):
    lines = [f"output {kdl_string(o.config_name)} {{"]
    if not o.internal:
        lines.append(f"    // {o.name} when saved")
    lines.append(f"    mode {kdl_string(mode_str(o.mode))}")
    lines.append(f"    scale {scale_str(o.scale)}")
    if o.transform != "normal":
        lines.append(f"    transform {kdl_string(o.transform)}")
    lines.append(f"    position x={o.x} y={o.y}")
    if o.vrr and o.vrr_supported:
        lines.append("    variable-refresh-rate")
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_outputs_kdl(outputs):
    """Replace or add a block per enabled output; keep blocks of monitors not plugged in."""
    try:
        with open(OUTPUTS_KDL) as f:
            old = f.read()
    except FileNotFoundError:
        old = ""
    blocks = []  # (name, text)
    for m in BLOCK_RE.finditer(old):
        blocks.append((json.loads(m.group(1)), m.group(0).rstrip("\n") + "\n"))
    for o in outputs:
        if not o.on:
            continue
        # niri uses the first block matching a monitor (by connector or by make/model/serial),
        # so the new block takes the place of the first match and any later matches go.
        names = {o.name.lower(), o.config_name.lower(), o.identity.lower()}
        hits = [i for i, (name, _) in enumerate(blocks) if name.lower() in names]
        new = (o.config_name, render_block(o))
        if hits:
            blocks[hits[0]] = new
            blocks = [b for i, b in enumerate(blocks) if i not in hits[1:]]
        else:
            blocks.append(new)
    content = HEADER + "".join("\n" + text for _, text in blocks)

    if DRY_RUN:
        print(f"--- would write {OUTPUTS_KDL}:\n{content}")
        return None

    # Check the new file on its own before niri sees it.
    real_dir = os.path.dirname(os.path.realpath(OUTPUTS_KDL))
    with tempfile.TemporaryDirectory() as tmp:
        new = os.path.join(tmp, "outputs.kdl")
        main = os.path.join(tmp, "config.kdl")
        with open(new, "w") as f:
            f.write(content)
        with open(main, "w") as f:
            f.write(f"include {kdl_string(new)}\n")
        res = subprocess.run(["niri", "validate", "-c", main], capture_output=True, text=True)
        if res.returncode != 0:
            return (res.stderr or res.stdout).strip() or "niri validate failed"
    fd, tmp_path = tempfile.mkstemp(dir=real_dir, prefix=".outputs.", suffix=".kdl")
    with os.fdopen(fd, "w") as f:
        f.write(content)
    os.replace(tmp_path, os.path.join(real_dir, "outputs.kdl"))
    return None


# --------------------------------------------------------------------------- preview


class Preview(Gtk.DrawingArea):
    """The arrangement: one box per enabled screen, drag to move, click to select."""

    PAD = 24

    def __init__(self, app):
        super().__init__()
        self.app = app
        self.set_name("preview")
        self.set_size_request(560, 240)
        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.view = None  # (k, ox, oy, minx, miny), frozen while dragging
        self.drag = None  # (output, start_px, start_py, start_x, start_y)
        self.connect("draw", self.on_draw)
        self.connect("button-press-event", self.on_press)
        self.connect("motion-notify-event", self.on_motion)
        self.connect("button-release-event", self.on_release)

    def enabled(self):
        return [o for o in self.app.outputs if o.on]

    def compute_view(self):
        on = self.enabled()
        W, H = self.get_allocated_width(), self.get_allocated_height()
        if not on:
            return (1, 0, 0, 0, 0)
        minx = min(o.x for o in on)
        miny = min(o.y for o in on)
        maxx = max(o.x + o.size()[0] for o in on)
        maxy = max(o.y + o.size()[1] for o in on)
        bw, bh = max(1, maxx - minx), max(1, maxy - miny)
        k = min((W - 2 * self.PAD) / bw, (H - 2 * self.PAD) / bh)
        ox = (W - bw * k) / 2
        oy = (H - bh * k) / 2
        return (k, ox, oy, minx, miny)

    def to_screen(self, view, x, y):
        k, ox, oy, minx, miny = view
        return ox + (x - minx) * k, oy + (y - miny) * k

    def color(self, cls, prop="color", fallback=(0.8, 0.8, 0.8, 1)):
        ctx = self.get_style_context()
        ctx.save()
        ctx.add_class(cls)
        try:
            if prop == "color":
                c = ctx.get_color(Gtk.StateFlags.NORMAL)
            else:
                c = ctx.get_property(prop, Gtk.StateFlags.NORMAL)
            return (c.red, c.green, c.blue, c.alpha)
        except Exception:
            return fallback
        finally:
            ctx.restore()

    def on_draw(self, _w, cr):
        view = self.view or self.compute_view()
        k = view[0]
        fill = self.color("screen", "background-color", (0.27, 0.25, 0.24, 1))
        fill_sel = self.color("screen-selected", "background-color", (0.66, 0.71, 0.4, 1))
        text = self.color("screen")
        text_sel = self.color("screen-selected")
        border = self.color("screen", "border-top-color", (0.5, 0.5, 0.5, 1))
        if not self.enabled():
            layout = self.create_pango_layout("All screens are off")
            cr.set_source_rgba(*text)
            cr.move_to(self.PAD, self.PAD)
            PangoCairo.show_layout(cr, layout)
            return
        for o in self.enabled():
            sel = o is self.app.selected
            x, y = self.to_screen(view, o.x, o.y)
            w, h = o.size()
            w, h = w * k, h * k
            rounded(cr, x + 2, y + 2, w - 4, h - 4, 6)
            cr.set_source_rgba(*(fill_sel if sel else fill))
            cr.fill_preserve()
            cr.set_source_rgba(*border)
            cr.set_line_width(1)
            cr.stroke()

            wm, hm, r = o.mode
            markup = (
                f"<b>{GLib.markup_escape_text(o.name)}</b>\n"
                f"{GLib.markup_escape_text(o.title)}\n"
                f"{wm}×{hm} · {r / 1000:.0f} Hz"
                + (f" · {scale_str(o.scale)}×" if o.scale != 1 else "")
            )
            layout = self.create_pango_layout("")
            layout.set_markup(markup, -1)
            layout.set_alignment(Pango.Alignment.CENTER)
            layout.set_width(int(max(1, w - 12) * Pango.SCALE))
            layout.set_ellipsize(Pango.EllipsizeMode.END)
            tw, th = layout.get_pixel_size()
            if th < h - 8:
                cr.set_source_rgba(*(text_sel if sel else text))
                cr.move_to(x + 6, y + (h - th) / 2)
                PangoCairo.show_layout(cr, layout)

    def hit(self, px, py):
        view = self.compute_view()
        for o in reversed(self.enabled()):
            x, y = self.to_screen(view, o.x, o.y)
            w, h = o.size()
            if x <= px <= x + w * view[0] and y <= py <= y + h * view[0]:
                return o
        return None

    def on_press(self, _w, ev):
        if ev.button != 1:
            return False
        o = self.hit(ev.x, ev.y)
        if o:
            self.app.select(o)
            self.view = self.compute_view()
            self.drag = (o, ev.x, ev.y, o.x, o.y)
        return True

    def on_motion(self, _w, ev):
        if not self.drag:
            return False
        o, sx, sy, x0, y0 = self.drag
        k = self.view[0]
        o.x = round(x0 + (ev.x - sx) / k)
        o.y = round(y0 + (ev.y - sy) / k)
        self.queue_draw()
        return True

    def on_release(self, _w, ev):
        if not self.drag:
            return False
        o, sx, sy, _, _ = self.drag
        self.drag = None
        self.view = None
        if abs(ev.x - sx) + abs(ev.y - sy) > 2:
            snap(o, [p for p in self.enabled() if p is not o])
            normalize(self.app.outputs)
            self.app.changed()
        self.queue_draw()
        return True


def rounded(cr, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    cr.new_sub_path()
    cr.arc(x + w - r, y + r, r, -1.5708, 0)
    cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
    cr.arc(x + r, y + h - r, r, 1.5708, 3.1416)
    cr.arc(x + r, y + r, r, 3.1416, 4.7124)
    cr.close_path()


# --------------------------------------------------------------------------- window


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID)
        self.win = None
        self.outputs = []
        self.live = {}  # name -> settings currently active in niri
        self.selected = None
        self.updating = False

    # ---- data

    def reload(self, keep_selection=True):
        name = self.selected.name if (keep_selection and self.selected) else None
        try:
            self.outputs = read_outputs()
        except (subprocess.CalledProcessError, FileNotFoundError, json.JSONDecodeError) as e:
            self.outputs = []
            self.set_status(f"Can't read outputs from niri: {e}", error=True)
        self.live = {o.name: o.settings() for o in self.outputs}
        pick = [o for o in self.outputs if o.name == name] or [o for o in self.outputs if o.on]
        self.selected = pick[0] if pick else (self.outputs[0] if self.outputs else None)

    def pending(self):
        return any(o.settings() != self.live.get(o.name) for o in self.outputs)

    # ---- UI

    def do_activate(self):
        if self.win:
            self.win.present()
            return
        css = Gtk.CssProvider()
        try:
            css.load_from_path(CSS_PATH)
        except GLib.Error:
            pass
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_USER
        )

        self.win = Gtk.ApplicationWindow(application=self, title="Displays")
        self.win.set_name("displays")
        self.win.set_default_size(620, -1)
        self.win.connect("key-press-event", self.on_key)
        self.win.connect("focus-in-event", self.on_focus)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_name("displays-box")
        self.win.add(box)

        self.preview = Preview(self)
        frame = Gtk.Frame()
        frame.get_style_context().add_class("preview-frame")
        frame.add(self.preview)
        box.pack_start(frame, True, True, 0)

        self.tabs = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        self.tabs.get_style_context().add_class("tabs")
        box.pack_start(self.tabs, False, False, 0)

        grid = Gtk.Grid(column_spacing=16, row_spacing=10)
        grid.get_style_context().add_class("settings")
        box.pack_start(grid, False, False, 0)
        row = 0

        def add(label, widget):
            nonlocal row
            lbl = Gtk.Label(label=label, xalign=0)
            lbl.get_style_context().add_class("key")
            grid.attach(lbl, 0, row, 1, 1)
            widget.set_hexpand(True)
            grid.attach(widget, 1, row, 1, 1)
            row += 1
            return lbl

        self.on_switch = Gtk.Switch(halign=Gtk.Align.START)
        self.on_switch.connect("notify::active", self.on_enabled)
        add("Enabled", self.on_switch)

        self.res_combo = Gtk.ComboBoxText()
        self.res_combo.connect("changed", self.on_resolution)
        add("Resolution", self.res_combo)

        self.rate_combo = Gtk.ComboBoxText()
        self.rate_combo.connect("changed", self.on_rate)
        add("Refresh rate", self.rate_combo)

        self.scale_combo = Gtk.ComboBoxText()
        self.scale_combo.connect("changed", self.on_scale)
        add("Scale", self.scale_combo)

        self.rot_combo = Gtk.ComboBoxText()
        for tid, label in TRANSFORMS:
            self.rot_combo.append(tid, label)
        self.rot_combo.connect("changed", self.on_transform)
        add("Rotation", self.rot_combo)

        self.vrr_switch = Gtk.Switch(halign=Gtk.Align.START)
        self.vrr_switch.connect("notify::active", self.on_vrr)
        self.vrr_label = add("Variable refresh", self.vrr_switch)

        pos = Gtk.Box(spacing=8)
        self.x_spin = Gtk.SpinButton.new_with_range(-32768, 32767, 1)
        self.y_spin = Gtk.SpinButton.new_with_range(-32768, 32767, 1)
        for lbl, spin in (("x", self.x_spin), ("y", self.y_spin)):
            pos.pack_start(Gtk.Label(label=lbl), False, False, 0)
            spin.connect("value-changed", self.on_position)
            pos.pack_start(spin, False, False, 0)
        add("Position", pos)

        self.status = Gtk.Label(xalign=0, wrap=True)
        self.status.get_style_context().add_class("status")
        box.pack_start(self.status, False, False, 0)

        buttons = Gtk.Box(spacing=8)
        self.reset_btn = Gtk.Button(label="Reset")
        self.reset_btn.set_tooltip_text("Forget unapplied changes")
        self.reset_btn.connect("clicked", lambda _b: self.reset())
        buttons.pack_start(self.reset_btn, False, False, 0)
        self.save_btn = Gtk.Button(label="Save")
        self.save_btn.set_tooltip_text("Apply, then keep these settings after a restart (outputs.kdl)")
        self.save_btn.connect("clicked", lambda _b: self.save())
        buttons.pack_end(self.save_btn, False, False, 0)
        self.apply_btn = Gtk.Button(label="Apply")
        self.apply_btn.get_style_context().add_class("suggested-action")
        self.apply_btn.set_tooltip_text("Use these settings now (until the next login)")
        self.apply_btn.connect("clicked", lambda _b: self.apply())
        buttons.pack_end(self.apply_btn, False, False, 0)
        box.pack_start(buttons, False, False, 0)

        self.reload(keep_selection=False)
        self.refresh()
        if DRY_RUN:
            self.set_status("Dry run: commands are printed, nothing changes.")
        self.win.show_all()

    def on_key(self, _w, ev):
        if ev.keyval == Gdk.KEY_Escape:
            self.win.close()
            return True
        return False

    def on_focus(self, *_):
        # Pick up changes made elsewhere (Mod+P, hotplug) unless there are unapplied edits.
        if not self.pending() and not DRY_RUN:
            self.reload()
            self.refresh()
        return False

    def set_status(self, text, error=False):
        ctx = self.status.get_style_context()
        (ctx.add_class if error else ctx.remove_class)("error")
        self.status.set_text(text)

    def on_tab(self, btn, o):
        # Deferred: select() rebuilds the tab buttons, including the one emitting this signal.
        if btn.get_active() and not self.updating:
            GLib.idle_add(lambda: self.select(o) and False)

    def select(self, o):
        if o is not self.selected:
            self.selected = o
            self.refresh()

    def changed(self):
        """Something was edited: redraw, refresh widgets, update the buttons."""
        self.refresh()

    def refresh(self):
        self.updating = True
        try:
            for child in self.tabs.get_children():
                self.tabs.remove(child)
            group = None
            for o in self.outputs:
                b = Gtk.RadioButton.new_with_label_from_widget(group, f"{o.name} · {o.title}")
                group = group or b
                b.set_mode(False)  # look like a toggle button
                b.set_active(o is self.selected)
                if not o.on:
                    b.get_style_context().add_class("off")
                b.connect("toggled", self.on_tab, o)
                self.tabs.pack_start(b, False, False, 0)
            self.tabs.show_all()

            o = self.selected
            sensitive = o is not None
            for w in (self.on_switch, self.res_combo, self.rate_combo, self.scale_combo,
                      self.rot_combo, self.vrr_switch, self.x_spin, self.y_spin):
                w.set_sensitive(sensitive and (w is self.on_switch or o.on))
            if o:
                self.on_switch.set_active(o.on)

                self.res_combo.remove_all()
                pw, ph, pr = o.preferred
                for w, h in o.resolutions():
                    label = f"{w} × {h}" + ("  (native)" if (w, h) == (pw, ph) else "")
                    self.res_combo.append(f"{w}x{h}", label)
                self.res_combo.set_active_id(f"{o.mode[0]}x{o.mode[1]}")
                self.fill_rates()

                self.scale_combo.remove_all()
                scales = sorted(set(SCALES) | {round(o.scale, 3)})
                for s in scales:
                    self.scale_combo.append(scale_str(s), f"{s * 100:g} %")
                self.scale_combo.set_active_id(scale_str(o.scale))

                self.rot_combo.set_active_id(o.transform)
                self.vrr_switch.set_active(o.vrr)
                self.vrr_switch.set_visible(o.vrr_supported)
                self.vrr_label.set_visible(o.vrr_supported)
                self.x_spin.set_value(o.x or 0)
                self.y_spin.set_value(o.y or 0)
        finally:
            self.updating = False
        busy = self.pending()
        self.apply_btn.set_sensitive(busy)
        self.reset_btn.set_sensitive(busy)
        self.preview.queue_draw()

    def fill_rates(self):
        o = self.selected
        w, h, cur = o.mode
        self.rate_combo.remove_all()
        for r in o.rates(w, h):
            label = f"{r / 1000:.2f} Hz" + ("  (preferred)" if (w, h, r) == o.preferred else "")
            self.rate_combo.append(str(r), label)
        self.rate_combo.set_active_id(str(cur))

    # ---- edits

    def edit(self, fn):
        """Run an edit on the selected output, keeping neighbours attached if its size changes."""
        if self.updating or not self.selected:
            return
        o = self.selected
        old_rect = o.rect() if o.on else None
        fn(o)
        if o.on and old_rect and o.rect()[2:] != old_rect[2:]:
            resize_neighbours(o, old_rect, self.outputs)
            tidy(self.outputs)
        self.changed()

    def on_enabled(self, sw, _p):
        if self.updating:
            return
        o = self.selected
        if not sw.get_active() and sum(p.on for p in self.outputs) <= 1:
            self.set_status("At least one screen has to stay on.", error=True)
            self.refresh()
            return

        def fn(o):
            o.on = sw.get_active()
            if o.on and o.x is None:
                others = [p for p in self.outputs if p.on and p is not o]
                o.x = max((p.x + p.size()[0] for p in others), default=0)
                o.y = min((p.y for p in others), default=0)
            if o.on:
                tidy(self.outputs)
            else:
                normalize(self.outputs)

        self.edit(fn)

    def on_resolution(self, combo):
        rid = combo.get_active_id()
        if self.updating or not rid:
            return

        def fn(o):
            w, h = map(int, rid.split("x"))
            rates = o.rates(w, h)
            r = o.mode[2] if o.mode[2] in rates else rates[0]
            o.mode = (w, h, r)

        self.edit(fn)

    def on_rate(self, combo):
        rid = combo.get_active_id()
        if self.updating or not rid:
            return
        self.edit(lambda o: setattr(o, "mode", (o.mode[0], o.mode[1], int(rid))))

    def on_scale(self, combo):
        sid = combo.get_active_id()
        if self.updating or not sid:
            return
        self.edit(lambda o: setattr(o, "scale", float(sid)))

    def on_transform(self, combo):
        tid = combo.get_active_id()
        if self.updating or not tid:
            return
        self.edit(lambda o: setattr(o, "transform", tid))

    def on_vrr(self, sw, _p):
        self.edit(lambda o: setattr(o, "vrr", sw.get_active()))

    def on_position(self, _spin):
        def fn(o):
            o.x, o.y = int(self.x_spin.get_value()), int(self.y_spin.get_value())

        self.edit(fn)

    def reset(self):
        self.reload()
        self.set_status("")
        self.refresh()

    # ---- apply / save

    def run_changes(self, before, after):
        """Send niri the commands turning `before` into `after` (dicts name -> settings).
        Screens being turned on go first so there is never a moment with none on."""
        order = sorted(after, key=lambda n: (not after[n]["on"], n))
        errors = []
        for name in order:
            for args in commands(before.get(name, {"on": False}), after[name]):
                cmd = ["niri", "msg", "output", name, *args]
                if DRY_RUN:
                    print(" ".join(cmd))
                    continue
                res = subprocess.run(cmd, capture_output=True, text=True)
                if res.returncode != 0:
                    errors.append(f"{' '.join(args)} on {name}: {(res.stderr or res.stdout).strip()}")
        return errors

    def apply(self):
        """Apply pending changes and ask to keep them. Returns True if they were kept."""
        if not self.pending():
            return True
        before = dict(self.live)
        after = {o.name: o.settings() for o in self.outputs}
        errors = self.run_changes(before, after)
        if errors:
            self.run_changes(after, before)
            self.reload()
            self.refresh()
            self.set_status("niri refused: " + "; ".join(errors), error=True)
            return False

        only_moved = all(
            {k: v for k, v in after[n].items() if k != "pos"}
            == {k: v for k, v in before[n].items() if k != "pos"}
            for n in after
        )
        if not only_moved and not self.confirm():
            self.run_changes(after, before)
            if DRY_RUN:
                self.live = before
            self.reload()
            self.refresh()
            self.set_status("Reverted.")
            return False

        if DRY_RUN:
            self.live = after
        else:
            GLib.usleep(200_000)  # let niri settle before reading back
            self.reload()
        self.sync_mode_state()
        self.refresh()
        self.set_status("Applied until the next login. Press Save to keep it.")
        return True

    def confirm(self):
        dlg = Gtk.MessageDialog(
            transient_for=self.win,
            modal=True,
            message_type=Gtk.MessageType.QUESTION,
            buttons=Gtk.ButtonsType.NONE,
            text="Keep these display settings?",
        )
        dlg.add_button("Revert", Gtk.ResponseType.CANCEL)
        keep = dlg.add_button("Keep changes", Gtk.ResponseType.OK)
        keep.get_style_context().add_class("suggested-action")
        left = [REVERT_SECONDS]

        def text():
            dlg.format_secondary_text(f"Reverting in {left[0]} s.")

        def tick():
            left[0] -= 1
            if left[0] <= 0:
                timer[0] = None
                dlg.response(Gtk.ResponseType.CANCEL)
                return False
            text()
            return True

        text()
        timer = [GLib.timeout_add_seconds(1, tick)]
        resp = dlg.run()
        if timer[0] is not None:
            GLib.source_remove(timer[0])
        dlg.destroy()
        return resp == Gtk.ResponseType.OK

    def sync_mode_state(self):
        """Tell display-mode.sh (Mod+P) what is on now, so a later hotplug or lid event keeps
        it. Mirror mode is left alone."""
        internal = [o for o in self.outputs if o.internal]
        external = [o for o in self.outputs if not o.internal]
        if DRY_RUN or not internal or not external:
            return
        try:
            with open(MODE_STATE) as f:
                if f.read().strip() == "mirror":
                    return
        except FileNotFoundError:
            pass
        i_on = any(o.on for o in internal)
        e_on = any(o.on for o in external)
        mode = "joined" if i_on and e_on else ("builtin" if i_on else "external")
        with open(MODE_STATE, "w") as f:
            f.write(mode + "\n")

    def save(self):
        if not self.apply():
            return
        err = write_outputs_kdl(self.outputs)
        if err:
            self.set_status(f"Not saved, niri rejected the file: {err}", error=True)
            return
        if not DRY_RUN:
            # Any change to the output config makes niri drop runtime changes, such as the
            # panel being off in "external only": re-apply the Mod+P display mode.
            GLib.timeout_add(800, self.after_save)
        self.set_status(f"Saved to {OUTPUTS_KDL.replace(os.path.expanduser('~'), '~')}.")

    def after_save(self):
        if os.access(MODE_SCRIPT, os.X_OK):
            subprocess.run([MODE_SCRIPT, "hotplug"], capture_output=True)
        self.reload()
        self.refresh()
        return False


if __name__ == "__main__":
    GLib.set_prgname(APP_ID)
    sys.exit(App().run([a for a in sys.argv if a != "--dry-run"]))
