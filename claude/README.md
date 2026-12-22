# vivi-cli / claude: setup built with Claude Code

> **This folder is the Claude Code setup only.** Everything here was set up from Claude Code sessions: Claude's own config, plus the terminal, desktop and Codex-matching pieces Claude installed. Other agents get their own top-level folders (`codex/`, `grok/`, `hermes/`).

kitty + Claude Code + Codex + Gothic GNOME desktop, all in one place.

Dark plum/crimson "Gothic" terminal and Claude Code, with purple accents for Codex, plus matching GNOME desktop bits. Built on Fedora 44 GNOME (Wayland).

## Quick start (any machine, or ask any agent to "install this repo")
```bash
git clone https://github.com/vivimelon/vivi-cli ~/vivi-cli && ~/vivi-cli/claude/install.sh --system
```
The script copies files into `~`, backs up anything it replaces, and never touches your wallpaper or secrets.

## What `--system` adds
Packages (starship, eza, bat, fzf, jq, fastfetch, btop, Papirus, User Themes, Blur my Shell) and the hexagon_red boot screen. Without the flag, nothing needs sudo.

## What's inside
| Path | What it does |
|---|---|
| `home/.claude/` | Gothic theme, two-row status line, bell sound on done/waiting, `/latest` command, red-prompts mod, answer-style CLAUDE.md |
| `home/.codex/` | Gothic custom MCP footer, theme, hooks, `$latest` skill, AGENTS.md, `config.snippet.toml` |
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

## Gothic Codex footer only

```bash
python3 ~/vivi-cli/install-codex-statusline.py
```

Restart Codex after installing. This enables a local MCP footer with the feather/model,
chat context meter and token counts, 5-hour/week quota meters, reset times and folder,
in two aligned rows with purple Codex accents and the Claude Gothic icons and spacing. The terminal
shortcut block sits at the right edge, with the same labels and indentation as Claude.
It uses the existing Nerd Font and hides the folder when working in your home directory.
If needed, open `/statusline` → **Choose a status line provider** → **Gothic**.

Quota fields show a dash when Codex does not supply them. Bars show **used** percentages.
On narrow terminals the column groups wrap. The provider reads only the snapshot Codex
sends it; it does not read credentials, chat logs or memory files, or make network calls.
The installer backs up changed files and preserves unrelated config, including tokens.

The custom footer does not change Codex's composer borders or the rest of its UI.
To restore the built-in footer, select **Default status line** in `/statusline`.
The config backup can restore the other installer settings.

## After install
- Log out/in (top bar theme, blur, Tiling Shell).
- Open Codex once and approve the notify hooks.
- `/latest` (Claude) and `$latest` (Codex) attach your newest screenshot.

## Notification sounds
- Both Claude Code and Codex play a cathedral bell and show a desktop pop-up: one deep toll when **done**, two higher tolls when **waiting** for you.
- Sounds: `~/.local/share/sounds/claude/bell-{done,waiting}.wav`, played by `~/.claude/scripts/notify.sh` and `~/.codex/scripts/notify.sh` (needs `paplay`, `notify-send`, `jq`).
- Claude: wired in `settings.json` (Stop + Notification hooks). Codex: `~/.codex/hooks.json` (Stop + PermissionRequest); **approve the hooks once in Codex** on a new machine or they stay silent.
- Prefer organ or jazz? Copy `extras/sounds/organ-*.wav` (or `jazz-*`) into `~/.local/share/sounds/claude/` and change `bell-` to `organ-` in both notify.sh files.

## Images and purple Codex styling
- Claude keeps its crimson input, activity and model accents. Codex's custom footer and theme use purple.
- Codex 0.179.0 has a native image sidebar. The included agent instructions ask Codex to inspect attached images and open the newest one there. An `[Image #1]` chip still represents an attached image.
- This gives a sidebar preview; Claude-style inline thumbnails are a different UI feature. No Kitty pop-up hook or remote-control socket is installed.
- Purple typed/sent prompts and thinking animation require a custom Codex build. A source patch with compatibility checks is included; it has not been compiled or installed here.
- See [Codex appearance and previews](docs/CODEX-APPEARANCE.md) for exact support, installation and build steps.

Not included on purpose: chat history, memory, logins, and the HyperDX token (paste it into `~/.codex/config.toml` yourself).
