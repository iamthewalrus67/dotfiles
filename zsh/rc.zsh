# Tracked shell setup, sourced at the end of ~/.zshrc. ~/.zshrc itself stays local (untracked)
# because it holds machine-specific paths and secrets. No oh-my-zsh: the few parts of it that
# were used (history, completion, keys, titles, ls aliases) live here.
#
#   prompt     starship, colors follow the desktop theme (starship/starship.toml, by theme/apply.sh)
#   plugins    zsh-autosuggestions (→ accepts), zsh-syntax-highlighting   (apt)
#   fzf        Ctrl+R history, Ctrl+T files, Alt+C cd, **<Tab> completion (apt)
#   tools      z / zi (zoxide), ls / l / lt (eza), bat, fd   (apt)
#   ssh        sends TERM=xterm-256color from foot, so remote hosts get colors

dotfiles=${${(%):-%x}:A:h:h}

# --- History: big, shared between terminals, timestamps, no duplicates or space-prefixed commands.
HISTFILE=~/.zsh_history
HISTSIZE=50000
SAVEHIST=50000
setopt extended_history hist_expire_dups_first hist_ignore_all_dups hist_ignore_space \
       hist_verify share_history

# --- General
setopt auto_cd auto_pushd pushd_ignore_dups pushd_minus   # `..` / a bare dir name cds; cd -<Tab>
setopt interactive_comments long_list_jobs no_beep

# --- Completion: menu you can arrow through, case-insensitive, colored like ls.
# LS_COLORS for completion colors (dircolors only knows TERM=xterm*, not foot).
(( $+commands[dircolors] )) && eval "$(TERM=xterm-256color dircolors -b)"
autoload -Uz compinit
# Rebuild the completion cache at most once a day; otherwise trust it (fast startup).
_stale=(~/.zcompdump(N.mh+24))
if [[ ! -f ~/.zcompdump || -n $_stale ]]; then compinit; else compinit -C; fi
unset _stale
setopt complete_in_word always_to_end auto_menu
zstyle ':completion:*' menu select
zstyle ':completion:*' matcher-list 'm:{a-zA-Z}={A-Za-z}' 'r:|=*' 'l:|=* r:|=*'
zstyle ':completion:*' list-colors ${(s.:.)LS_COLORS}
zstyle ':completion:*' special-dirs true
zstyle ':completion:*:descriptions' format '%F{yellow}-- %d --%f'
zstyle ':completion:*' use-cache on
zstyle ':completion:*' cache-path ~/.cache/zsh

# --- Keys: emacs-style line editing (explicit, since EDITOR=nvim would pick vi mode).
export EDITOR=nvim VISUAL=nvim
bindkey -e
autoload -Uz up-line-or-beginning-search down-line-or-beginning-search edit-command-line
zle -N up-line-or-beginning-search
zle -N down-line-or-beginning-search
zle -N edit-command-line
bindkey '^[[A' up-line-or-beginning-search     # ↑/↓ search history for what's already typed
bindkey '^[OA' up-line-or-beginning-search
bindkey '^[[B' down-line-or-beginning-search
bindkey '^[OB' down-line-or-beginning-search
for k in '^[[H' '^[OH' '^[[1~'; do bindkey $k beginning-of-line; done   # Home
for k in '^[[F' '^[OF' '^[[4~'; do bindkey $k end-of-line; done         # End
unset k
bindkey '^[[3~' delete-char
bindkey '^[[1;5C' forward-word                           # Ctrl+→
bindkey '^[[1;5D' backward-word                          # Ctrl+←
bindkey '^[[3;5~' kill-word                              # Ctrl+Delete
bindkey '^H' backward-kill-word                          # Ctrl+Backspace
bindkey '^[[Z' reverse-menu-complete                     # Shift+Tab
bindkey '^X^E' edit-command-line                         # Ctrl+X Ctrl+E: edit in nvim
bindkey ' ' magic-space

# --- Window title: current directory at the prompt, the command while it runs.
_title_precmd() { print -Pn '\e]0;%~\a'; }
_title_preexec() { print -rn -- $'\e]0;'"${1[1,80]}"$'\a'; }
autoload -Uz add-zsh-hook
add-zsh-hook precmd _title_precmd
add-zsh-hook preexec _title_preexec

# --- Aliases
# eza: directories first, git status column, icons from the Nerd Font.
if (( $+commands[eza] )); then
    alias ls='eza --group-directories-first'
    alias l='eza -la --git --group-directories-first --icons=auto'
    alias ll='eza -l --git --group-directories-first --icons=auto'
    alias la='l'
    alias lsa='l'
    alias lt='eza --tree --level=2 --group-directories-first --icons=auto'
else
    alias ls='ls --color=auto'
    alias l='ls -lah' ll='ls -lh' la='ls -lAh' lsa='ls -lah'
fi
alias grep='grep --color=auto' diff='diff --color=auto'
alias md='mkdir -p'
# Ubuntu ships bat and fd as batcat / fdfind (name clashes with other packages).
(( $+commands[batcat] && ! $+commands[bat] )) && alias bat=batcat
(( $+commands[fdfind] && ! $+commands[fd] )) && alias fd=fdfind
# bat in the terminal's own 16 colors, so it follows the desktop theme.
export BAT_THEME=ansi
# man pages through bat: colored headings and options.
if (( $+commands[batcat] || $+commands[bat] )); then
    export MANPAGER="sh -c 'col -bx | ${commands[bat]:-batcat} -l man -p'"
    export MANROFFOPT=-c
fi

# --- zoxide: `z proj` jumps to the best-matching directory you've visited, `zi` picks with fzf.
(( $+commands[zoxide] )) && eval "$(zoxide init zsh)"

# --- fzf: Ctrl+R history, Ctrl+T files, Alt+C cd, `vim **<Tab>` fuzzy completion.
# fd lists files (fast, skips .gitignored), bat / eza preview them.
if (( $+commands[fzf] )); then
    _fd=${commands[fd]:-${commands[fdfind]}}
    _bat=${commands[bat]:-${commands[batcat]}}
    if [[ -n $_fd ]]; then
        export FZF_DEFAULT_COMMAND="$_fd --type f --hidden --follow --exclude .git"
        export FZF_CTRL_T_COMMAND=$FZF_DEFAULT_COMMAND
        export FZF_ALT_C_COMMAND="$_fd --type d --hidden --follow --exclude .git"
        _fzf_compgen_path() { "$_fd" --hidden --follow --exclude .git . "$1"; }
        _fzf_compgen_dir() { "$_fd" --type d --hidden --follow --exclude .git . "$1"; }
    fi
    export FZF_DEFAULT_OPTS='--height 40% --layout reverse --border'
    [[ -n $_bat ]] && export FZF_CTRL_T_OPTS="--preview '$_bat --color=always --style=numbers --line-range :200 {}'"
    (( $+commands[eza] )) && export FZF_ALT_C_OPTS="--preview 'eza --tree --level=2 --color=always --icons=always {}'"
    for f in /usr/share/doc/fzf/examples/key-bindings.zsh /usr/share/doc/fzf/examples/completion.zsh; do
        [[ -r $f ]] && source $f
    done
    unset f
fi

# Remote machines rarely have foot's terminfo (TERM=foot → no colors, broken keys over ssh).
# foot is xterm-compatible, so present it as xterm-256color to them; locally TERM stays foot.
if [[ $TERM == foot* ]]; then
    ssh() { TERM=xterm-256color command ssh "$@"; }
fi

# --- Prompt
if (( $+commands[starship] )); then
    export STARSHIP_CONFIG="$dotfiles/starship/starship.toml"
    eval "$(starship init zsh)"
fi

# Grey suggestions from history; → or End accepts, Alt+→ accepts one word.
if [[ -r /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh ]]; then
    ZSH_AUTOSUGGEST_HIGHLIGHT_STYLE="fg=8"
    ZSH_AUTOSUGGEST_STRATEGY=(history completion)
    source /usr/share/zsh-autosuggestions/zsh-autosuggestions.zsh
fi

# Must be sourced last.
[[ -r /usr/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh ]] &&
    source /usr/share/zsh-syntax-highlighting/zsh-syntax-highlighting.zsh

unset dotfiles
