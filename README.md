# vivi-cli: my preferred CLI setup

One folder per agent. Each folder holds that agent's configuration and its own `README.md` + installer.

| Folder | Agent | Status |
|---|---|---|
| [`claude/`](claude/) | Claude Code: Gothic theme, status line, sounds, kitty, desktop rice | ✅ ready: `claude/install.sh --system` |
| [`codex/`](codex/) | OpenAI Codex: purple Gothic footer, theme, sounds, image previews | ✅ ready: `codex/install.sh` |
| [`grok/`](grok/) | Grok: status line | started |
| `hermes/` | Hermes | coming |

Rule: **don't mix agents.** Put a change in the folder of the agent it belongs to.
