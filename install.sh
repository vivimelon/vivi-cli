#!/usr/bin/env bash
# vivi-cli: kitty + Claude Code + Codex + Gothic GNOME setup.
# Safe to re-run. Replaced files are backed up as *.bak-<date>. Wallpaper is never touched.
#   ./install.sh            user-level setup (no sudo)
#   ./install.sh --system   also installs packages and the boot screen (asks for sudo)
set -euo pipefail
SRC="$(cd "$(dirname "$0")" && pwd)"; STAMP=$(date +%F-%H%M)

if [ "${1:-}" = "--system" ]; then
  echo "== Packages (Fedora) =="
  sudo dnf install -y starship eza bat fzf jq fastfetch btop papirus-icon-theme \
    gnome-shell-extension-user-theme gnome-shell-extension-blur-my-shell plymouth-plugin-script || true
  echo "== Boot screen: hexagon_red =="
  sudo cp -r "$SRC/system/plymouth/hexagon_red" /usr/share/plymouth/themes/
  sudo plymouth-set-default-theme -R hexagon_red
fi

echo "== kitty =="
command -v kitty >/dev/null || [ -x "$HOME/.local/bin/kitty" ] || {
  curl -L https://sw.kovidgoyal.net/kitty/installer.sh | sh /dev/stdin launch=n
  mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
  ln -sf "$HOME/.local/kitty.app/bin/kitty" "$HOME/.local/kitty.app/bin/kitten" "$HOME/.local/bin/"
  cp "$HOME"/.local/kitty.app/share/applications/kitty*.desktop "$HOME/.local/share/applications/"
}

echo "== JetBrainsMono Nerd Font =="
FD="$HOME/.local/share/fonts/JetBrainsMonoNerd"
[ -d "$FD" ] || { mkdir -p "$FD"; curl -L https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.tar.xz | tar -xJ -C "$FD"; }

echo "== Config files into $HOME =="
cd "$SRC/home"
find . \( -type f -o -type l \) | while read -r f; do
  dest="$HOME/${f#./}"; mkdir -p "$(dirname "$dest")"
  if [ -f "$dest" ] && [ ! -L "$dest" ] && ! cmp -s "$f" "$dest"; then cp "$dest" "$dest.bak-$STAMP"; fi
  cp -a "$f" "$dest"
done
fc-cache -f >/dev/null 2>&1 || true
sed -i "s#__HOME__#$HOME#g" "$HOME/.claude/settings.json"
chmod +x "$HOME"/.claude/scripts/*.sh "$HOME"/.codex/scripts/*.sh
rm -f "$HOME/.codex/config.snippet.toml"

echo "== Codex config =="
CFG="$HOME/.codex/config.toml"; touch "$CFG"
grep -q '^\[tui\]' "$CFG" || sed -n '/^\[tui\]/,/^$/p' "$SRC/home/.codex/config.snippet.toml" >> "$CFG"
grep -q '^\[features\]' "$CFG" || sed -n '/^\[features\]/,$p' "$SRC/home/.codex/config.snippet.toml" >> "$CFG"
python3 "$SRC/install-codex-statusline.py"
echo "   (full original config, token removed: codex-config.full.toml)"

echo "== Shell aliases =="
grep -q 'starship init bash' "$HOME/.bashrc" || { echo; echo '# vivi-cli'; cat "$SRC/shell/bashrc-snippet.sh"; } >> "$HOME/.bashrc"

echo "== Firefox =="
for p in "$HOME"/.mozilla/firefox/*.default* "$HOME"/.config/mozilla/firefox/*.default*; do
  [ -d "$p" ] || continue
  mkdir -p "$p/chrome"; cp "$SRC"/firefox-chrome/* "$p/chrome/"
  grep -qs legacyUserProfileCustomizations "$p/user.js" || \
    echo 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);' >> "$p/user.js"
done

if command -v gsettings >/dev/null && gsettings list-schemas | grep -q org.gnome.shell; then
  echo "== GNOME look, extensions, Ctrl+Alt+T =="
  gsettings set org.gnome.desktop.interface color-scheme prefer-dark
  gsettings set org.gnome.desktop.interface accent-color red 2>/dev/null || true
  gsettings set org.gnome.desktop.interface icon-theme Papirus-Dark-Carmine
  gsettings set org.gnome.desktop.interface cursor-theme Bibata-Modern-Classic
  gsettings set org.gnome.desktop.sound theme-name gothic
  dconf load /org/gnome/shell/extensions/ < "$SRC/gnome/extensions.dconf"
  sed "s#__HOME__#$HOME#g" "$SRC/gnome/keybindings.dconf" | dconf load /org/gnome/settings-daemon/plugins/media-keys/
  for e in user-theme@gnome-shell-extensions.gcampax.github.com blur-my-shell@aunetx tilingshell@ferrarodomenico.com; do
    gnome-extensions enable "$e" 2>/dev/null || \
      gsettings set org.gnome.shell enabled-extensions "$(gsettings get org.gnome.shell enabled-extensions | sed "s/]$/, '$e']/; s/\[, /[/")"
  done
fi
echo
echo "Done. Log out and back in for the top bar, blur and tiling. Open Codex once to approve its sound hooks."
[ "${1:-}" = "--system" ] || echo "Run './install.sh --system' for packages and the boot screen."
