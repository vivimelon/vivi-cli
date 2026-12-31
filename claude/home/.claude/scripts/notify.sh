#!/usr/bin/env bash
# Desktop alert for Claude Code hooks: $1 = done | waiting
# Sent through kitty itself, so clicking it jumps to the exact window/tab it came from.
in=$(cat)
run="${XDG_RUNTIME_DIR:-/tmp}"

# A chat Claude started itself (tests, helpers), or a one-off `claude -p`? Those are not yours: no alert.
p=$PPID
while [ "${p:-0}" -gt 1 ]; do
  if [ "$(cat "/proc/$p/comm" 2>/dev/null)" = claude ]; then
    tr '\0' '\n' <"/proc/$p/environ" 2>/dev/null | grep -qx 'CLAUDE_CODE_CHILD_SESSION=1' && exit 0
    tr '\0' '\n' <"/proc/$p/cmdline" 2>/dev/null | grep -qxE -- '-p|--print' && exit 0
    break
  fi
  p=$(ps -o ppid= -p "$p" | tr -d ' ')
done

# Looking at this very chat? Then stay quiet. (kitty's tab_bar.py notes the pane in front of you.)
if [ -n "$KITTY_WINDOW_ID" ] && [ "$(cat "$run/kitty-looking-at-$KITTY_PID" 2>/dev/null)" = "$KITTY_WINDOW_ID" ]; then
  exit 0
fi

# Running in a hidden tmux nobody is attached to (background tests)? Then stay quiet too.
if [ -n "$TMUX" ] && clients=$(tmux -S "${TMUX%%,*}" list-clients 2>/dev/null) && [ -z "$clients" ]; then
  exit 0
fi

# The chat's own name, as on its tab
log=$(jq -r '.transcript_path // empty' <<<"$in" 2>/dev/null)
name=$(grep -E '^\{"type":"(custom|ai)-title"' "$log" 2>/dev/null | tail -n 1 | jq -r '.customTitle // .aiTitle // empty' 2>/dev/null)
name=${name:-New chat}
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
  title="$name needs you"; body="${msg:-Waiting for your input}"
  kicon=question; icon=dialog-question; sound=bell-waiting
else
  title="$name"
  body=$(jq -r '.last_assistant_message // empty' <<<"$in" 2>/dev/null | grep -m1 . | sed 's/[*`#]//g' | cut -c1-160)
  body="Finished${body:+: $body}"
  kicon=info; icon=emblem-ok-symbolic; sound=bell-done
fi

# Bell first, fully detached: otherwise Claude waits on it before finishing the turn.
setsid -f paplay "$HOME/.local/share/sounds/claude/$sound.wav" </dev/null >/dev/null 2>&1

# Chats with the chat-cards mod show a card you can answer from, so only approvals need this alert.
tool=$(jq -r '.tool_name // empty' <<<"$in" 2>/dev/null)
p=$PPID; cards=
while [ "${p:-0}" -gt 1 ]; do
  [ -e "$run/claude-cards/claude-$p" ] && { cards=1; break; }
  p=$(ps -o ppid= -p "$p" | tr -d ' ')
done
[ -n "$cards" ] && { [ "$1" = done ] || [ "$tool" = AskUserQuestion ]; } && exit 0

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
