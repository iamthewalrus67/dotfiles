# Tracked shell setup, sourced at the end of ~/.zshrc. ~/.zshrc itself stays local (untracked)
# because it holds machine-specific paths and secrets.
#
#   prompt     starship, colors follow the desktop theme (starship/starship.toml, by theme/apply.sh)
#   plugins    zsh-autosuggestions (→ accepts), zsh-syntax-highlighting   (apt)
#   history    fzf on Ctrl+R (apt)

dotfiles=${${(%):-%x}:A:h:h}

# History: big, shared between terminals, no duplicates or space-prefixed commands.
HISTSIZE=50000
SAVEHIST=50000
setopt hist_ignore_all_dups hist_ignore_space share_history

# fzf: Ctrl+R fuzzy history (also Ctrl+T files / Alt+C cd, but zellij keeps Ctrl+T).
[[ -r /usr/share/doc/fzf/examples/key-bindings.zsh ]] && source /usr/share/doc/fzf/examples/key-bindings.zsh

# Prompt (replaces the oh-my-zsh theme).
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
