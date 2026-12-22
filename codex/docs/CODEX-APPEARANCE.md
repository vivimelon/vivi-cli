# Purple Codex text and inline attachment previews

Codex uses Gothic purple (`#C07FC8`). Claude's configuration lives separately
under `../claude/`.

## Theme and footer

```bash
python3 ~/vivi-cli/codex/install-codex-statusline.py
```

This preserves unrelated configuration and credentials, and installs the theme,
custom footer, and image instructions. It does not rebuild the terminal UI.
The instructions explicitly prohibit automatic sidebar image previews.

## Complete terminal customization

```bash
python3 ~/vivi-cli/codex/build-terminal.py
```

The builder downloads the pinned Codex `rust-v0.179.0` source, applies
`patches/terminal-appearance.patch`, compiles the client with two build jobs,
runs the `vivi_` terminal rendering tests, then installs the tested binary.
It needs GitHub/crates.io access, Rust 1.99.1 (selected by the checkout), a C
compiler, OpenSSL and ALSA development files, and CMake. The existing code-mode and
exec-server helpers are reused from the matching original Codex package;
the build excludes the separate V8 host packages from the workspace.

The custom build supplies:

- Purple text throughout the editable composer, including highlighted elements.
- Purple submitted text, including Markdown, links, and attachment chips.
- Purple activity indicator and shimmer, retaining its brightness animation.
- Thumbnails beneath user messages for each attached local image, using Codex's
  existing bounded decoder and terminal image cache. Kitty graphics support is
  required for the normal local terminal path. Missing, unsupported, or oversized
  images retain a text label. Remote images are not downloaded for thumbnails.

The rendering tests cover multiple attachments, a missing file, denied remote
workspace reads, unchanged selectable text, and purple draft/submitted content.
No clipboard watcher, chat-log watcher, Kitty overlay, or sidebar hook is used.

The custom binary is installed at
`~/.local/share/vivi-codex/0.179.0/bin/codex`. The `~/.local/bin/codex`
launcher points to it; `~/.local/bin/codex-stock` preserves the original binary.
Restart Codex to load the custom UI. The running session cannot hot-reload it.

To restore the original launcher:

```bash
ln -sfn ~/.local/bin/codex-stock ~/.local/bin/codex
```

An upstream Codex update can replace the launcher. Rebuild only against the
pinned version; the patch refuses other source revisions. `dev-small` keeps
this local build's memory and disk requirements below the full release build.
