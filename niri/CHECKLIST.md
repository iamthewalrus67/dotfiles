# niri session — must-work checklist

Tick each item after logging into the **niri** session. "Provided by" is what makes it work in this setup.

## Input
- [ ] **Keyboard layout switch** us ⇄ ua with Alt+Shift — niri `xkb { layout "us,ua"; options "grp:alt_shift_toggle" }`. Test: type in foot, switch, type Ukrainian.
- [ ] **Layout indicator** in the bar — waybar `niri/language`.
- [ ] **Layout switch popup** (flag + code, centered) on `Super+Space` / Alt+Shift — `niri/layout-osd.py` (GTK layer-shell popup).
- [ ] **Layout switch works in X11 apps** too — xwayland-satellite follows the compositor keymap.
- [ ] **Touchpad**: tap-to-click, natural scroll; **mouse**: flat accel — niri `input`.
- [ ] **Media keys**: volume ±/mute/mic-mute (`pactl`), play/pause/next (`playerctl`).
- [ ] **Brightness keys** on the laptop panel — `niri/brightness.sh` via logind, no root needed (an external DP monitor is not controlled by this).
- [ ] **Volume/brightness popup**: centered level bar on volume, mute, mic-mute and brightness keys (`volume.sh`, `osd-send.sh`).
- [ ] **Power menu**: Mod+Shift+E (fuzzel) or ⏻ on the bar: lock / suspend / log out / reboot / shut down.
- [ ] **Caffeine**: ☕ on the bar; while on, no auto-lock / screen-off.
- [ ] **Screen recording**: Mod+Alt+R region, Mod+Alt+Shift+R screen; red REC timer on the bar, click or press again to stop → ~/Videos/Recordings.
- [ ] **Annotated screenshot**: Mod+Alt+S region, Mod+Alt+Shift+S screen → satty (Ctrl+C copy, Ctrl+S save).
- [ ] **Wi-Fi dropdown**: click the network item on the bar → networks, click to connect (password asked inline), on/off switch. Esc / click outside closes.
- [ ] **Bluetooth dropdown**: click the Bluetooth item → paired + nearby devices, click to connect / disconnect / pair, on/off switch (rfkill). Right-click → blueman-manager.
- [ ] **Monitor hotplug**: unplug in "External only" → panel turns back on; plug in → last Mod+P mode returns.
- [ ] **Power mode** (power saver / balanced / performance) — power-profiles-daemon; bar icon opens a dropdown, `Mod+Shift+B` picker (`niri/power-profile.sh`).

## Clipboard
- [ ] **Terminal**: Mod+Return = foot + zellij (Ctrl+Shift+T new tab, Ctrl+PageUp/Down or Alt+1..9 switch, Ctrl+Shift+W close, Ctrl+Shift+B show/hide the tab bar, Ctrl+Shift+E scrollback in nvim: select with v/V, y copies and returns, Ctrl+Shift+S session menu, Ctrl+Shift+G then p/t/n/s/h for zellij pane/tab/resize/scroll/move modes; plain Ctrl/Alt+letter keys all go to the app); Mod+Shift+Return = plain foot.
- [ ] **Copy/paste between Wayland apps** (foot ⇄ Chrome ⇄ VS Code) — built into niri.
- [ ] **Copy/paste Wayland ⇄ X11 apps** — xwayland-satellite clipboard sync.
- [ ] **Clipboard survives closing the source app** — `wl-clip-persist` (built with cargo).
- [ ] **Clipboard history** with `Mod+V` — `cliphist` + fuzzel.
- [ ] **Middle-click primary selection** — built into niri.
- [ ] **nvim `"+y` / `"+p`** — `wl-copy`/`wl-paste` (wl-clipboard).

## Screen
- [ ] **Screenshot** of a region, screen, or window → clipboard + `~/Pictures/Screenshots` — niri built-in (`Print` screen, `Ctrl+Shift+Print` region, `Alt+Print` window).
- [ ] **Screen sharing** in Chrome/Meet/Teams/Zoom (whole screen and one window) — `xdg-desktop-portal-gnome` + `niri-portals.conf`.
- [ ] **Monitor hotplug** (dock / DP-1 + laptop panel) — niri `output` blocks. Lid close with external monitor turns the panel off.
- [ ] **Display mode switcher** `Mod+P` / Fn display key: joined, external only, built-in only, mirror (wl-mirror) — `niri/display-mode.sh`. Lid open keeps "external only".
- [ ] **Display settings** `Mod+Ctrl+P` (or the last Mod+P entry) — `niri/displays.py`: pick a refresh rate (e.g. 100 Hz), Apply → "Keep changes?" reverts after 15 s if ignored; drag screens to arrange; Save writes `~/.config/niri/outputs.kdl` and survives a re-login.
- [ ] **Night light** (optional) — `wlsunset`.

## Session / system
- [ ] **Notifications** — SwayNC (`notify-send test`); **Super+N** opens the notification center (history, clear all, media), **Super+Shift+N** / right-click the bar bell toggles Do Not Disturb.
- [ ] **Lock screen** `Mod+Shift+Escape`, after 10 min idle, and before suspend (incl. lid close when undocked) — swaylock + swayidle.
- [ ] **Suspend/resume** returns to a locked session with a working display.
- [ ] **Logout / reboot / shutdown** — `Mod+Shift+E` quits niri; power via `systemctl`.
- [ ] **Polkit prompts** (GUI apps asking for admin) — `lxpolkit`.
- [ ] **Keyring**: Chrome/VS Code secrets, Wi-Fi passwords, and the **SSH agent** (`SSH_AUTH_SOCK=/run/user/1000/keyring/ssh`) — gnome-keyring, unlocked by GDM login.
- [ ] **Network / Wi-Fi / VPN** tray icon — `nm-applet --indicator`.
- [ ] **Bluetooth** (headset for calls) — `blueman-applet`, or GNOME Settings (`gnome-control-center bluetooth`).
- [ ] **Audio device switching** (headset ⇄ speakers) — `pavucontrol`; waybar pulseaudio click opens it.
- [ ] **USB drives** auto-mount — gvfs/udisks via nautilus.
- [ ] **Tray icons** (Slack, Teams, nm-applet) — waybar `tray`.
- [ ] **Battery** status and low-battery warning — waybar `battery`.

## Apps
- [ ] **File-chooser dialogs** (upload in Chrome, save-as in VS Code) — portal FileChooser (gnome/gtk).
- [ ] **Dark theme** follows GNOME settings in GTK/libadwaita/Chrome apps — portal Settings + gsettings.
- [ ] **Electron apps** (VS Code, Claude desktop, Slack) run natively and sharp — `ELECTRON_OZONE_PLATFORM_HINT=auto`.
- [ ] **X11-only apps** (Java tools, FPGA IDEs such as Efinity) open and accept input — xwayland-satellite on `$PATH`.
- [ ] **Launcher** `Mod+D` — fuzzel. **Emoji picker** `Mod+G` — `niri/emoji.sh`.
- [ ] **Consistent cursor theme and size** across Wayland and X11 apps — niri `cursor` block.

## Autostart gap
- [ ] Anything that only starts from GNOME's XDG autostart (`/etc/xdg/autostart`, `~/.config/autostart`) — e.g. corporate VPN/agent tray apps — is **not** started by niri. Add needed ones as `spawn-at-startup` in `config.kdl`.

## Fallback
- [ ] **GNOME session** still logs in and behaves normally.
