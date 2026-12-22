#!/usr/bin/env bash
# Gothic terminal + Claude Code + Codex setup. Safe to re-run; backs up any file it replaces (*.bak-<date>).
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"; STAMP=$(date +%F-%H%M)
echo "Copying config files into $HOME ..."
cd "$SRC/home"
find . -type f | while read -r f; do
  dest="$HOME/${f#./}"; mkdir -p "$(dirname "$dest")"
  [ -e "$dest" ] && ! cmp -s "$f" "$dest" && cp "$dest" "$dest.bak-$STAMP"
  cp "$f" "$dest"
done
sed -i "s#__HOME__#$HOME#g" "$HOME/.claude/settings.json"
chmod +x "$HOME"/.claude/scripts/*.sh "$HOME"/.codex/scripts/*.sh
rm -f "$HOME/.codex/config.snippet.toml"

# Codex: add [tui]/[features] only if missing (never overwrites your config.toml)
CFG="$HOME/.codex/config.toml"; touch "$CFG"
grep -q '^\[tui\]' "$CFG" || sed -n '/^\[tui\]/,/^$/p' "$SRC/home/.codex/config.snippet.toml" >> "$CFG"
grep -q '^\[features\]' "$CFG" || sed -n '/^\[features\]/,$p' "$SRC/home/.codex/config.snippet.toml" >> "$CFG"

# Shell: eza/bat/fzf/starship aliases
grep -q 'starship init bash' "$HOME/.bashrc" || { echo; echo '# gothic-setup'; cat "$SRC/shell/bashrc-snippet.sh"; } >> "$HOME/.bashrc"

# Firefox: copy userChrome into every profile
for p in "$HOME"/.mozilla/firefox/*.default* "$HOME"/.config/mozilla/firefox/*.default*; do
  [ -d "$p" ] && mkdir -p "$p/chrome" && cp "$SRC"/firefox-chrome/* "$p/chrome/" && \
    echo 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);' >> "$p/user.js"
done

# GNOME look (skipped if not on GNOME). Wallpaper is never touched.
if command -v gsettings >/dev/null && gsettings list-schemas | grep -q org.gnome.desktop.interface; then
  gsettings set org.gnome.desktop.interface color-scheme prefer-dark
  gsettings set org.gnome.desktop.interface accent-color red 2>/dev/null || true
  gsettings set org.gnome.desktop.sound theme-name gothic
  [ -d "$HOME/.local/share/icons/Papirus-Dark-Carmine" ] || [ -d /usr/share/icons/Papirus-Dark ] && \
    gsettings set org.gnome.desktop.interface icon-theme Papirus-Dark 2>/dev/null || true
  [ -d "$HOME/.local/share/icons/Bibata-Modern-Classic" ] && gsettings set org.gnome.desktop.interface cursor-theme Bibata-Modern-Classic || true
  gsettings set org.gnome.shell.extensions.user-theme name Gothic 2>/dev/null || true
fi
echo "Done. Still manual (needs sudo / downloads) - see README: packages, kitty as default terminal, icons, cursor, boot screen, GNOME extensions."
