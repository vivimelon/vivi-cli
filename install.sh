#!/usr/bin/env bash
# Puts the "vivi" command on your computer and opens the setup. Changes nothing else until you say so.
#   ./install.sh                     click through the setup
#   ./install.sh --preset vivi       start from a ready-made setup (see presets/)
#   ./install.sh --preset vivi --yes no questions at all
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
[ "$(uname -s)" = Linux ] || { echo "vivi-cli is made for Linux." >&2; exit 1; }
command -v python3 >/dev/null || { echo "Install Python 3.11 or newer first." >&2; exit 1; }
mkdir -p "$HOME/.local/bin"
ln -sf "$here/vivi" "$HOME/.local/bin/vivi"
ln -sf "$here/vivi" "$HOME/.local/bin/vivi-cli"
exec "$here/vivi" setup "$@"
