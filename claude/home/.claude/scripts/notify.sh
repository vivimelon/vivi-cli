#!/usr/bin/env bash
# Desktop alert for Claude Code hooks: $1 = done | waiting
# Sent through kitty itself, so clicking it jumps to the exact window/tab it came from.
in=$(cat)
dir=$(jq -r '.cwd // empty' <<<"$in" 2>/dev/null); dir=${dir##*/}
msg=$(jq -r '.message // (if .tool_name then "Wants to use " + .tool_name else empty end)' <<<"$in" 2>/dev/null)

# Permission prompts alert instantly (PermissionRequest); Claude's own copy comes ~6s later, so skip that repeat.
if [ "$1" = waiting ]; then
  read -r event type sid < <(jq -r '"\(.hook_event_name // "-") \(.notification_type // "-") \(.session_id // "none")"' <<<"$in" 2>/dev/null)
  stamp="${XDG_RUNTIME_DIR:-/tmp}/claude-notify-$sid"
  if [ "$event" = PermissionRequest ]; then
    touch "$stamp"
  elif [ "$type" = permission_prompt ] && [ -e "$stamp" ] && [ $(( $(date +%s) - $(stat -c %Y "$stamp") )) -lt 10 ]; then
    exit 0
  fi
fi

if [ "$1" = waiting ]; then
  title="Claude needs you"; body="${msg:-Waiting for your input}${dir:+ ($dir)}"
  kicon=question; icon=dialog-question; sound=bell-waiting
else
  title="Claude is done"; body="Finished${dir:+ in $dir}"
  kicon=info; icon=emblem-ok-symbolic; sound=bell-done
fi

# Bell first, fully detached: otherwise Claude waits on it before finishing the turn.
setsid -f paplay "$HOME/.local/share/sounds/claude/$sound.wav" </dev/null >/dev/null 2>&1

# Hooks have no terminal of their own, so find the one Claude is running in.
tty="" p=$PPID
if [ -n "$KITTY_WINDOW_ID" ]; then
  while [ "${p:-0}" -gt 1 ]; do
    read -r pp t < <(ps -o ppid=,tty= -p "$p")
    case $t in pts/*) tty=/dev/$t; break ;; esac
    p=$pp
  done
fi

kitten=$(command -v kitten || echo "$HOME/.local/bin/kitten")
if [ -w "$tty" ] && code=$("$kitten" notify --only-print-escape-code -a "Claude Code" -n "$kicon" -s silent -- "$title" "$body" 2>/dev/null) && [ -n "$code" ]; then
  printf '%s' "$code" >"$tty"
else
  notify-send -a "Claude Code" -i "$icon" "$title" "$body" >/dev/null 2>&1
fi
exit 0
