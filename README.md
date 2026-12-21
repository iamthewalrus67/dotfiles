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
Rendered configs (swaync, layout popup, fuzzel, swaylock, foot/kitty/zellij colors, starship prompt, waybar style, niri colors) are gitignored —
run `theme/apply.sh` after a fresh clone (the niri install script does it).

Wallpapers: drop images (jpg/png/webp/svg) into `~/Pictures/Wallpapers` and pick one with
**Super+Shift+W** (thumbnails; remembered per theme; "Theme default" goes back to the theme's own). CLI:
`theme/wallpaper.sh <file>|random|default`. The folder is outside the repo, so downloaded
art never gets committed.

## Shell

`zsh/rc.zsh` holds the shared shell setup, no oh-my-zsh: starship prompt (themed),
history, completion menu, keys (↑/↓ search what's typed, Ctrl+←/→ words, Ctrl+X Ctrl+E edit
in nvim), zsh-autosuggestions, zsh-syntax-highlighting, and:

| Command | What |
|---|---|
| `z <part of dir>` / `zi` | jump to a visited directory (zoxide) / pick one with fzf |
| `l`, `ll`, `lt` | eza listing with git status and icons / long / tree |
| `bat <file>` | cat with syntax colors (theme colors); also used for `man` |
| `fd <pattern>` | fast find that skips .gitignored files |
| Ctrl+R / Ctrl+T / Alt+C | fzf: history / insert a file (bat preview) / cd into a dir (tree preview) |
| `nvim **<Tab>` | fzf completion for paths |

`~/.zshrc` stays local and untracked (machine paths, secrets) and just sources it; the niri
install script adds that line.
