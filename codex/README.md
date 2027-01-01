# vivi-cli / codex: Codex setup

> **This folder is the OpenAI Codex setup only.** It matches the Claude look in [`../claude/`](../claude/), with purple accents instead of crimson.

## Install
```bash
vivi set agents.codex true
```
Adds the theme, footer and alerts to `~/.codex` in your theme's colours, and leaves the rest of your `config.toml` alone. Restart Codex afterwards. See the [main README](../README.md).

Needs from the Claude setup (or install yourself): kitty, JetBrainsMono Nerd Font, `jq`, `paplay`, `notify-send`.

## What's inside
| Path | What it does |
|---|---|
| `home/.codex/` | Gothic theme, purple custom footer (`scripts/gothic-statusline.py`), notify hooks, `$latest` skill, AGENTS.md (answer style + image previews) |
| `home/.local/share/sounds/codex/` | Codex's violin notification sounds |
| `extras/sounds/` | Original violin recordings, license, and reproducible sound renderer |
| `install-codex-statusline.py` | Installs the footer only: `python3 ~/vivi-cli/codex/install-codex-statusline.py` |
| `build-terminal.py` | Builds, tests and installs purple prompts/activity and inline image thumbnails |
| `patches/` | Version-checked source patch for the custom Codex terminal UI |
| `tests/` | Tests for the footer: `python3 -m unittest discover -s codex/tests` |
| `codex-config.full.toml` | Full reference config; HyperDX token replaced with `__HYPERDX_TOKEN__` |
| `docs/CODEX-APPEARANCE.md` | Exact styling support, install and build steps |

## Notification sounds
Codex uses recorded violin cues: a gentle descending phrase when **done**, and two higher rising notes when **waiting**. Wired in `~/.codex/hooks.json` (Stop + PermissionRequest). **Approve the hooks once in Codex** on a new machine or they stay silent. The WAVs and their source/attribution are included; FFmpeg is needed only to regenerate them.

Alerts are sent through kitty, so clicking one jumps to Codex's tab. Codex's background server has no terminal, so `notify.sh` picks the open Codex window in the same folder; with several in one folder it takes the one that drew to screen last, which can be the wrong one.

`notify.sh` stays silent for:
- the chat you are looking at in kitty
- the Codex **desktop app**, which has its own alerts (silent while the app is focused; Settings > Notifications)
- background work: memory tidying and `codex exec` runs
- approvals set to automatic review, since Codex answers those itself

## Images and purple Codex styling
- Claude keeps its crimson input, activity and model accents. Codex's custom footer and theme use purple.
- Optional, and always purple whatever your theme: run `python3 ~/vivi-cli/codex/build-terminal.py` for the custom UI: purple typed/sent text and activity, plus thumbnails beneath messages with local image attachments.
- AGENTS.md prohibits automatic sidebar previews. Inline thumbnails use the terminal renderer and bounded image cache; unavailable images retain a text label.
- The theme/footer installer alone cannot change the input text or add thumbnails. Restart Codex after installing the custom build.
- See [Codex appearance and previews](docs/CODEX-APPEARANCE.md) for exact support, installation and build steps.

Not included on purpose: chat history, memory, logins, the HyperDX token (paste it into `~/.codex/config.toml` yourself).
