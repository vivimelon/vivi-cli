#!/usr/bin/env bash
# vivi-cli/codex: Codex Gothic setup (theme, purple footer, violin sounds, hooks, $latest, AGENTS.md).
# Safe to re-run; replaced files are backed up as *.bak-<date>. Never touches tokens in config.toml.
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"; STAMP=$(date +%F-%H%M)
cd "$SRC/home"
find . -type f ! -name config.snippet.toml ! -path '*/__pycache__/*' | while read -r f; do
  dest="$HOME/${f#./}"; mkdir -p "$(dirname "$dest")"
  if [ -f "$dest" ] && ! cmp -s "$f" "$dest"; then cp "$dest" "$dest.bak-$STAMP"; fi
  cp "$f" "$dest"
done
chmod +x "$HOME"/.codex/scripts/*.sh "$HOME"/.codex/scripts/*.py 2>/dev/null || true
CFG="$HOME/.codex/config.toml"; touch "$CFG"
grep -q '^\[tui\]' "$CFG" || sed -n '/^\[tui\]/,/^$/p' "$SRC/home/.codex/config.snippet.toml" >> "$CFG"
grep -q '^\[features\]' "$CFG" || sed -n '/^\[features\]/,$p' "$SRC/home/.codex/config.snippet.toml" >> "$CFG"
python3 "$SRC/install-codex-statusline.py"
echo "Done. Restart Codex, approve the sound hooks once, pick Gothic in /statusline if needed."
echo "Full reference config (token removed): codex/codex-config.full.toml"
