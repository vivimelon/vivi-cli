# vivi-cli / codex: Codex setup

> **This folder is the OpenAI Codex setup only.** It matches the Claude look in [`../claude/`](../claude/), with purple accents instead of crimson.

## Install
```bash
~/vivi-cli/codex/install.sh
```
Copies `home/.codex/` into `~/.codex`, adds the `[tui]`/`[features]` settings if missing, installs the Gothic footer, and backs up anything it replaces. Never touches tokens in your `config.toml`. Restart Codex afterwards.

Needs from the Claude setup (or install yourself): kitty, JetBrainsMono Nerd Font, `jq`, `paplay`, `notify-send`.

## What's inside
| Path | What it does |
|---|---|
| `home/.codex/` | Gothic theme, purple custom footer (`scripts/gothic-statusline.py`), notify hooks, `$latest` skill, AGENTS.md (answer style + image previews) |
| `home/.local/share/sounds/claude/` | Bell sounds the notify hook plays |
| `install-codex-statusline.py` | Installs the footer only: `python3 ~/vivi-cli/codex/install-codex-statusline.py` |
| `patches/purple-codex.py` | Source patch for purple prompts/thinking animation (needs a custom Codex build; not built) |
| `tests/` | Tests for the footer: `python3 -m unittest discover -s codex/tests` |
| `codex-config.full.toml` | Full reference config; HyperDX token replaced with `__HYPERDX_TOKEN__` |
| `docs/CODEX-APPEARANCE.md` | Exact styling support, install and build steps |

## Notification sounds
Same bells as Claude: one deep toll when **done**, two higher tolls when **waiting**. Wired in `~/.codex/hooks.json` (Stop + PermissionRequest). **Approve the hooks once in Codex** on a new machine or they stay silent.

## Images and purple Codex styling
- Claude keeps its crimson input, activity and model accents. Codex's custom footer and theme use purple.
- Codex can't show pasted images inline like Claude does; you only see an `[Image #1]` chip, but the image *is* attached and Codex sees it. AGENTS.md tells Codex not to open images in its sidebar (you want inline thumbnails, which Codex doesn't support yet).
- Purple typed/sent prompts and thinking animation require a custom Codex build. A source patch with compatibility checks is included; it has not been compiled or installed here.
- See [Codex appearance and previews](docs/CODEX-APPEARANCE.md) for exact support, installation and build steps.

Not included on purpose: chat history, memory, logins, the HyperDX token (paste it into `~/.codex/config.toml` yourself).
