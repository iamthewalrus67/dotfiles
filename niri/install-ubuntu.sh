#!/usr/bin/env bash
# Build and install niri + companions on Ubuntu 24.04 (GNOME stays as the fallback session).
# Safe to re-run: clones are reused, tags re-checked-out, symlinks refreshed.
#
#   ~/dotfiles/niri/install-ubuntu.sh            # everything
#   ~/dotfiles/niri/install-ubuntu.sh niri       # just one step: apt|niri|xwls|waybar|cargo|fonts|links
set -euo pipefail

NIRI_TAG=v26.04
XWLS_TAG=v0.8.3
WAYBAR_TAG=0.16.0
WLCP_TAG=v0.5.0
NERD_FONTS_TAG=v3.4.0
SRC="$HOME/src"
DOTFILES="$(cd "$(dirname "$0")/.." && pwd)"

log() { printf '\n\033[1;32m==> %s\033[0m\n' "$*"; }

clone_at() { # repo dir tag
    if [[ ! -d "$2/.git" ]]; then git clone "$1" "$2"; fi
    git -C "$2" fetch --tags --quiet
    git -C "$2" checkout --quiet "$3"
}

step_apt() {
    log "apt packages"
    sudo apt-get update
    sudo apt-get install -y \
        `# niri build deps (official list for 24.04)` \
        gcc clang libudev-dev libgbm-dev libxkbcommon-dev libegl1-mesa-dev libwayland-dev \
        libinput-dev libdbus-1-dev libsystemd-dev libseat-dev libpipewire-0.3-dev \
        libpango1.0-dev libdisplay-info-dev \
        `# xwayland-satellite` \
        xwayland libxcb1-dev libxcb-cursor-dev \
        `# waybar build deps (spdlog, gtk-layer-shell are too old here -> meson subprojects)` \
        meson ninja-build cmake git scdoc wayland-protocols libgtkmm-3.0-dev libjsoncpp-dev \
        libsigc++-2.0-dev libdbusmenu-gtk3-dev libnl-3-dev libnl-genl-3-dev libupower-glib-dev \
        libpulse-dev libevdev-dev libplayerctl-dev libxkbregistry-dev \
        `# runtime companions` \
        swaybg swaylock swayidle fuzzel foot zsh-autosuggestions zsh-syntax-highlighting fzf zoxide eza bat fd-find grim slurp wf-recorder libgtk-4-dev libadwaita-1-dev sway-notification-center gir1.2-gtklayershell-0.1 brightnessctl playerctl pavucontrol \
        cliphist wl-clipboard lxpolkit blueman wlsunset libnotify-bin wdisplays wl-mirror
}

step_niri() {
    log "niri $NIRI_TAG"
    clone_at https://github.com/niri-wm/niri.git "$SRC/niri" "$NIRI_TAG"
    (cd "$SRC/niri" && cargo build --release --locked)
    local r="$SRC/niri/resources"
    sudo install -Dm755 "$SRC/niri/target/release/niri" /usr/local/bin/niri
    sudo install -Dm755 "$r/niri-session"               /usr/local/bin/niri-session
    sudo install -Dm644 "$r/niri-portals.conf"          /usr/local/share/xdg-desktop-portal/niri-portals.conf
    sudo install -Dm644 "$r/niri-shutdown.target"       /etc/systemd/user/niri-shutdown.target
    sed 's#/usr/bin/niri#/usr/local/bin/niri#g' "$r/niri.service" | sudo tee /etc/systemd/user/niri.service >/dev/null
    # GDM reliably reads /usr/share/wayland-sessions; use an absolute Exec path.
    sed 's#^Exec=.*#Exec=/usr/local/bin/niri-session#' "$r/niri.desktop" | sudo tee /usr/share/wayland-sessions/niri.desktop >/dev/null
    systemctl --user daemon-reload
}

step_xwls() {
    log "xwayland-satellite $XWLS_TAG"
    clone_at https://github.com/Supreeeme/xwayland-satellite.git "$SRC/xwayland-satellite" "$XWLS_TAG"
    cargo install --locked --path "$SRC/xwayland-satellite"
    # niri spawns it from PATH; ~/.cargo/bin isn't on the session PATH, so link it.
    sudo ln -sf "$HOME/.cargo/bin/xwayland-satellite" /usr/local/bin/xwayland-satellite
}

step_waybar() {
    log "waybar $WAYBAR_TAG"
    clone_at https://github.com/Alexays/Waybar.git "$SRC/waybar" "$WAYBAR_TAG"
    cd "$SRC/waybar"
    if [[ ! -d build ]]; then
        meson setup build --prefix=/usr/local --buildtype=release --default-library=static \
            -Dcava=disabled -Dmpd=disabled -Djack=disabled -Dgps=disabled -Dwwan=disabled \
            -Dsndio=disabled -Dtests=disabled -Dman-pages=disabled
    fi
    ninja -C build
    # Skip subprojects: they are static and would otherwise drop headers/.pc files in /usr/local.
    sudo meson install -C build --skip-subprojects
    sudo ldconfig
    cd - >/dev/null
}

step_cargo() {
    log "cargo tools"
    # Not on crates.io; install from the upstream repo.
    cargo install --locked --git https://github.com/Linus789/wl-clip-persist --tag "$WLCP_TAG"
    sudo ln -sf "$HOME/.cargo/bin/wl-clip-persist" /usr/local/bin/wl-clip-persist
    # Terminal tabs/panes inside foot (not packaged for Ubuntu 24.04).
    cargo install --locked zellij
    sudo ln -sf "$HOME/.cargo/bin/zellij" /usr/local/bin/zellij
    # Screenshot annotation (Mod+Alt+S); needs libgtk-4-dev + libadwaita-1-dev from apt.
    cargo install --locked satty
    sudo ln -sf "$HOME/.cargo/bin/satty" /usr/local/bin/satty
    # Shell prompt (zsh/rc.zsh).
    cargo install --locked starship
}

step_fonts() {
    log "JetBrainsMono Nerd Font"
    # Text + icons from one font, so bar icons line up with the text.
    local dir="$HOME/.local/share/fonts/JetBrainsMonoNerdFont" tmp
    if ! fc-list | grep -q "JetBrainsMono Nerd Font"; then
        tmp=$(mktemp -d)
        curl -fsSL -o "$tmp/JetBrainsMono.tar.xz" \
            "https://github.com/ryanoasis/nerd-fonts/releases/download/$NERD_FONTS_TAG/JetBrainsMono.tar.xz"
        mkdir -p "$dir"
        tar -xJf "$tmp/JetBrainsMono.tar.xz" -C "$dir" --wildcards \
            'JetBrainsMonoNerdFont-*.ttf' 'JetBrainsMonoNerdFontMono-*.ttf' 'OFL.txt'
        rm -rf "$tmp"
        fc-cache -f "$dir" >/dev/null
    fi
}

step_links() {
    log "dotfile symlinks"
    for app in niri fuzzel swaylock swaync foot zellij; do
        local dst="$HOME/.config/$app"
        if [[ -e "$dst" && ! -L "$dst" ]]; then
            echo "!! $dst exists and is not a symlink; leaving it alone" >&2
            continue
        fi
        ln -sfn "$DOTFILES/$app" "$dst"
    done
    # ~/.zshrc stays local (secrets); it only needs to source the tracked part.
    grep -qs "dotfiles/zsh/rc.zsh" "$HOME/.zshrc" ||
        printf '\n[[ -r ~/dotfiles/zsh/rc.zsh ]] && source ~/dotfiles/zsh/rc.zsh\n' >> "$HOME/.zshrc"
    mkdir -p "$HOME/Pictures/Screenshots"
    "$DOTFILES/theme/apply.sh"
    niri validate -c "$DOTFILES/niri/config.kdl"
}

mkdir -p "$SRC"
steps=("$@")
[[ ${#steps[@]} -eq 0 ]] && steps=(apt niri xwls waybar cargo fonts links)
for s in "${steps[@]}"; do "step_$s"; done

log "done — log out and pick 'niri' on the login screen. Checklist: $DOTFILES/niri/CHECKLIST.md"
