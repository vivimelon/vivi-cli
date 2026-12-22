# vivi-cli: my preferred CLI setup

kitty + Claude Code + Codex + Gothic GNOME desktop, all in one place.

Dark plum/crimson "Gothic" look for the terminal, Claude Code and Codex, plus matching GNOME desktop bits. Built on Fedora 44 GNOME (Wayland).

## Quick start (any machine, or ask any agent to "install this repo")
```bash
git clone https://github.com/vivimelon/vivi-cli ~/vivi-cli && ~/vivi-cli/install.sh --system
```
The script copies files into `~`, backs up anything it replaces, and never touches your wallpaper or secrets.

## What `--system` adds
Packages (starship, eza, bat, fzf, jq, fastfetch, btop, Papirus, User Themes, Blur my Shell) and the hexagon_red boot screen. Without the flag, nothing needs sudo.

## What's inside
| Path | What it does |
|---|---|
| `home/.claude/` | Gothic theme, two-row status line, bell sound on done/waiting, `/latest` command, red-prompts mod, answer-style CLAUDE.md |
| `home/.codex/` | Matching Codex theme, hooks, `$latest` skill, AGENTS.md, `config.snippet.toml` (status line + memories) |
| `home/.config/` | kitty (font 15), starship prompt, fastfetch, btop theme, GTK colours, kitty as default terminal |
| `home/.local/share/` | Gothic GNOME shell theme, bell sound theme, Claude notification bells |
| `firefox-chrome/` | Firefox userChrome/userContent |
| `shell/bashrc-snippet.sh` | eza/bat/fzf/starship aliases |
| `home/.local/share/icons/` | Bibata cursor, Papirus-Dark-Carmine icons (links into Papirus, so install the package) |
| `home/.local/share/fonts/` | Noto Symbols 2 (the installer downloads JetBrainsMono Nerd Font) |
| `home/.local/share/gnome-shell/extensions/` | Tiling Shell |
| `gnome/` | Extension settings (blur, tiling layouts, user theme), Ctrl+Alt+T → kitty, pre-rice settings for undo |
| `system/plymouth/hexagon_red/` | Boot screen (adi1090x community theme) |
| `codex-config.full.toml` | Full Codex config; HyperDX token replaced with `__HYPERDX_TOKEN__` |
| `extras/` | Organ and jazz notification sounds, Grok status line |
| `docs/TERMINAL-HANDOVER.md` | Full original step-by-step guide |

## After install
- Log out/in (top bar theme, blur, Tiling Shell).
- Open Codex once and approve the notify hooks.
- `/latest` attaches your newest screenshot; kitty shows images inline.
- Claude plugins: `session-report`, `receipts`, `remember` from claude-plugins-official.

Not included on purpose: chat history, memory, logins, and the HyperDX token (paste it into `~/.codex/config.toml` yourself).
