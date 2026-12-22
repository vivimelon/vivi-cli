# Gothic setup: kitty + Claude Code + Codex + GNOME

Dark plum/crimson "Gothic" look for the terminal, Claude Code and Codex, plus matching GNOME desktop bits. Built on Fedora 44 GNOME (Wayland).

## Quick start (any machine, or ask any agent to "install this repo")
```bash
git clone https://github.com/vivimelon/gothic-setup ~/gothic-setup && ~/gothic-setup/install.sh
```
The script copies files into `~`, backs up anything it replaces, and never touches your wallpaper or secrets.

## Install these first (Fedora)
```bash
sudo dnf install kitty starship eza bat fzf jq fastfetch btop papirus-icon-theme \
  gnome-shell-extension-user-theme gnome-shell-extension-blur-my-shell plymouth-plugin-script
```
Font: a Nerd Font (status-line icons). Cursor: Bibata-Modern-Classic. Icons: Papirus-Dark (Carmine folders via `papirus-folders -C carmine`).

## What's inside
| Path | What it does |
|---|---|
| `home/.claude/` | Gothic theme, two-row status line, bell sound on done/waiting, `/latest` command, red-prompts mod, answer-style CLAUDE.md |
| `home/.codex/` | Matching Codex theme, hooks, `$latest` skill, AGENTS.md, `config.snippet.toml` (status line + memories) |
| `home/.config/` | kitty (font 15), starship prompt, fastfetch, btop theme, GTK colours, kitty as default terminal |
| `home/.local/share/` | Gothic GNOME shell theme, bell sound theme, Claude notification bells |
| `firefox-chrome/` | Firefox userChrome/userContent |
| `shell/bashrc-snippet.sh` | eza/bat/fzf/starship aliases |
| `docs/TERMINAL-HANDOVER.md` | Full original step-by-step guide |

## Manual steps after install
- **Kitty on Ctrl+Alt+T**: Settings → Keyboard → Custom Shortcuts → `kitty`.
- **Codex hooks**: open Codex once and approve the notify hooks.
- **Boot screen**: clone `adi1090x/plymouth-themes`, copy `hexagon_red` to `/usr/share/plymouth/themes/`, then `sudo plymouth-set-default-theme -R hexagon_red`.
- **GNOME extensions**: User Themes, Blur my Shell (overview only), Tiling Shell. Log out/in to apply.
- Claude plugins: `session-report`, `receipts`, `remember` from claude-plugins-official.

Not included on purpose: chat history, memory, logins/tokens, MCP server credentials.
