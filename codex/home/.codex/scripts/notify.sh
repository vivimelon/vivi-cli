#!/usr/bin/env bash
# Desktop alert for Codex hooks: $1 = done | waiting
in=$(cat); dir=$(jq -r '.cwd // empty' <<<"$in" 2>/dev/null); dir=${dir##*/}
msg=$(jq -r '.message // empty' <<<"$in" 2>/dev/null)
if [ "$1" = waiting ]; then
  notify-send -a "Codex" -i dialog-question "Codex needs you" "${msg:-Waiting for your input}${dir:+ ($dir)}"
  paplay "$HOME/.local/share/sounds/codex/violin-waiting.wav" 2>/dev/null &
else
  notify-send -a "Codex" -i emblem-ok-symbolic "Codex is done" "Finished${dir:+ in $dir}"
  paplay "$HOME/.local/share/sounds/codex/violin-done.wav" 2>/dev/null &
fi
exit 0
