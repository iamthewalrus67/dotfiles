# Dotfiles

Some of my config files in case I delete my system out of frustration

## Gnome Theme

GTK Theme: Ant Dracula

Icons: Papirus Indigo

## Gnome Shell Extensions

Blur my Shell

Dash to Dock

Transparent Top Bar

Tray Icons: Reloaded

## Themes (niri)

`theme/themes/<name>/palette.env` + optional per-theme template overrides.
Switch with **Super+Shift+T** or `theme/apply.sh <name>` (`gruvbox-material`, `winxp`, `chrome`).
Rendered configs (swaync, layout popup, fuzzel, swaylock, foot/kitty colors, waybar style, niri colors) are gitignored —
run `theme/apply.sh` after a fresh clone (the niri install script does it).

Wallpapers: drop images (jpg/png/webp/svg) into `~/Pictures/Wallpapers` and pick one with
**Super+Shift+W** (thumbnails; "Theme default" goes back to the theme's own). CLI:
`theme/wallpaper.sh <file>|random|default`. The folder is outside the repo, so downloaded
art never gets committed.
