if command -v eza >/dev/null; then
  # Run by a script or an agent, a bare eza waits forever for names to be piped in; give it this folder instead.
  eza() {
    local arg here=(.)
    [ -t 0 ] && here=()
    for arg; do [[ $arg == -* ]] || here=(); done
    command eza "$@" "${here[@]}"
  }
  alias ls='eza --icons=auto --group-directories-first'
  alias ll='eza -l --icons=auto --git --group-directories-first'
  alias la='eza -la --icons=auto --git --group-directories-first'
  alias lt='eza --tree --level=2 --icons=auto'
fi
command -v bat >/dev/null && alias cat='bat --paging=never --style=plain' && export BAT_THEME="Catppuccin Mocha"
# cc opens Claude Code (typed by hand only; scripts still get the C compiler, /usr/bin/cc)
alias cc='claude'
# Never ask "Trust this folder?" (see ~/.local/bin/trust-folders)
claude() { trust-folders 2>/dev/null; command claude "$@"; }
command -v fzf >/dev/null && eval "$(fzf --bash)"
command -v starship >/dev/null && eval "$(starship init bash)"
