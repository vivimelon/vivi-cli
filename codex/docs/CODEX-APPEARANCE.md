# Codex purple appearance and image previews

Claude keeps crimson. Codex uses `#C07FC8` purple for its custom feather/model
footer, high-usage meter accent, theme accent, and decorative syntax colors.
Red error/deletion colors retain their meaning.

## Install the supported theme and footer

```bash
python3 ~/vivi-cli/codex/install-codex-statusline.py
```

Restart Codex and select Gothic in `/statusline` if necessary. The installer
backs up changed files and preserves unrelated configuration and secrets.

## Images

Codex 0.179.0 includes a native image sidebar. An `[Image #1]` attachment chip
is not evidence that the model failed to receive the image. The repo's
`home/.codex/AGENTS.md` asks the agent to inspect attached images and open the
newest local image using `mcp__codex_tui__open_in_codex`. Opening can be queued
until the conversation is visible. This is a sidebar preview, not a Claude-style
thumbnail embedded in the conversation.

No Kitty remote-control socket or clipboard/chat-log watcher is needed.
The proposed UserPromptSubmit overlay hook was not implemented: the hook's
published input has prompt text, but no structured attachment paths.
If the sidebar tool is unavailable, the agent must report that limitation.

## Purple typed/submitted prompts and thinking animation

The stock CLI does not expose theme settings for these two foregrounds.
The footer/theme installer cannot change them. `patches/purple-codex.py` is a
source-only customization targeting Codex `rust-v0.179.0`: purple draft/sent
prompts, purple activity spinner, and purple thinking shimmer with its brightness
animation retained. It validates source anchors before writing and makes backups.
It does not replace your installed Codex binary.

On a machine with GitHub/crates.io access and the Rust/build prerequisites:

```bash
git clone --depth 1 --branch rust-v0.179.0 https://github.com/openai/codex.git ~/codex-vivi-source
python3 ~/vivi-cli/patches/purple-codex.py ~/codex-vivi-source
cd ~/codex-vivi-source/codex-rs
cargo test -p codex-tui --lib
cargo build --release -p codex-cli
./target/release/codex --version
```

Run that binary explicitly to review the colors before choosing to replace a
launcher. Upstream style snapshot tests may need their expected colors updated.
The source patch has not been compiled or visually verified in this restricted
session: shell network access is unavailable. CLI updates will not carry this
source customization unless it is reapplied and rebuilt against matching source.

References: [CLI theme support](https://learn.chatgpt.com/docs/cli-customization),
[hook input fields](https://learn.chatgpt.com/docs/hooks),
[0.179.0 prompt styles](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/tui/src/style.rs).
