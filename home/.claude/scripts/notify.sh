#!/usr/bin/env bash
# Desktop alert for Claude Code hooks: $1 = done | waiting
in=$(cat); dir=$(jq -r '.cwd // empty' <<<"$in" 2>/dev/null); dir=${dir##*/}
msg=$(jq -r '.message // empty' <<<"$in" 2>/dev/null)
if [ "$1" = waiting ]; then
  notify-send -a "Claude Code" -i dialog-question "Claude needs you" "${msg:-Waiting for your input}${dir:+ ($dir)}"
  paplay $HOME/.local/share/sounds/claude/bell-waiting.wav 2>/dev/null &
else
  notify-send -a "Claude Code" -i emblem-ok-symbolic "Claude is done" "Finished${dir:+ in $dir}"
  paplay $HOME/.local/share/sounds/claude/bell-done.wav 2>/dev/null &
fi
exit 0
