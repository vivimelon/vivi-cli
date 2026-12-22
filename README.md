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
in two aligned rows with the Claude Gothic colors, icons and spacing. The terminal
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

## Images: Claude vs Codex
- **Claude Code** shows pasted images inline in kitty (its own preview, via kitty's image protocol).
- **Codex CLI (v0.179) cannot.** It has no kitty/sixel image support, so you only see an `[Image #1]` chip. The image *is* still attached and Codex can see it; you just can't.
- Not fixable with a setting. Workaround (not set up yet): a Codex `UserPromptSubmit` hook that pops the image up in a kitty overlay (`kitty @ launch --type=overlay kitten icat --hold <file>`, needs `allow_remote_control socket-only` + `listen_on unix:/tmp/kitty` in kitty.conf).
- Claude plugins: `session-report`, `receipts`, `remember` from claude-plugins-official.

Not included on purpose: chat history, memory, logins, and the HyperDX token (paste it into `~/.codex/config.toml` yourself).
