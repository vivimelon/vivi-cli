#!/usr/bin/env bash
# Desktop alert for Codex hooks: $1 = done | waiting
# Sent through kitty itself, so clicking it jumps to the window/tab Codex is running in.
in=$(cat)
cwd=$(jq -r '.cwd // empty' <<<"$in" 2>/dev/null)
id=$(jq -r '.session_id // empty' <<<"$in" 2>/dev/null)
log=$(jq -r '.transcript_path // empty' <<<"$in" 2>/dev/null)

# Codex desktop app? It has its own alerts, which stay quiet while you are looking at it.
# Ringing here as well meant a sound every time, even with the app in front of you.
p=$PPID
while [ "${p:-0}" -gt 1 ]; do
  case $(readlink "/proc/$p/exe" 2>/dev/null) in /usr/lib/chatgpt/*) exit 0 ;; esac
  p=$(ps -o ppid= -p "$p" | tr -d ' ')
done

# Background jobs (Codex tidying its memory, or scripted "codex exec" runs) are not your chats.
case $cwd in "$HOME/.codex/memories"*) exit 0 ;; esac
if [ -r "$log" ]; then
  [ "$(head -n 1 "$log" | jq -r '.payload.originator // empty' 2>/dev/null)" = codex_exec ] && exit 0
  # Approvals set to automatic review: Codex answers these itself, so nothing is waiting on you.
  if [ "$1" = waiting ]; then
    reviewer=$(grep -F '"type":"turn_context"' "$log" | tail -n 1 | jq -r '.payload.approvals_reviewer // empty' 2>/dev/null)
    [ "$reviewer" = auto_review ] && exit 0
  fi
fi

# The chat's own name, as Codex saved it
name=$([ -n "$id" ] && grep -F "\"$id\"" "$HOME/.codex/session_index.jsonl" 2>/dev/null | tail -n 1 | jq -r '.thread_name // empty' 2>/dev/null)
name=${name:-Codex}
msg=$(jq -r '.message // (if .tool_name then "Wants to use " + .tool_name else empty end)' <<<"$in" 2>/dev/null)

if [ "$1" = waiting ]; then
  title="$name needs you"; body="${msg:-Waiting for your input}"
  kicon=question; icon=dialog-question; sound=violin-waiting
else
  title="$name"; body="Codex finished"
  kicon=info; icon=emblem-ok-symbolic; sound=violin-done
fi

in_kitty() { grep -qz '^KITTY_WINDOW_ID=' "/proc/$1/environ" 2>/dev/null; }

# 1) Codex running directly in a terminal: use that terminal.
tty="" p=$PPID
while [ "${p:-0}" -gt 1 ]; do
  read -r pp t < <(ps -o ppid=,tty= -p "$p")
  case $t in pts/*) in_kitty "$p" && tty=/dev/$t; break ;; esac
  p=$pp
done

# 2) Hooks run by Codex's shared background server, which has no terminal: pick the open
#    Codex window in the same folder. If several match, take the one that drew to screen last.
if [ -z "$tty" ]; then
  best=0
  while read -r p t; do
    case $t in pts/*) ;; *) continue ;; esac
    [ "$(readlink "/proc/$p/cwd")" = "$cwd" ] && in_kitty "$p" || continue
    m=$(stat -c %Y "/dev/$t" 2>/dev/null || echo 0)
    [ "$m" -gt "$best" ] && best=$m tty=/dev/$t
  done < <(ps -C codex -o pid=,tty=)
fi

# Looking at this very chat? Then stay quiet. (kitty's tab_bar.py notes the pane in front of you.)
if [ -n "$tty" ]; then
  for p in $(ps -t "${tty#/dev/}" -o pid=); do
    env=$(tr '\0' '\n' <"/proc/$p/environ" 2>/dev/null)
    wid=$(sed -n 's/^KITTY_WINDOW_ID=//p' <<<"$env"); kpid=$(sed -n 's/^KITTY_PID=//p' <<<"$env")
    [ -n "$wid" ] && [ -n "$kpid" ] && break
  done
  [ -n "$wid" ] && [ "$(cat "${XDG_RUNTIME_DIR:-/tmp}/kitty-looking-at-$kpid" 2>/dev/null)" = "$wid" ] && exit 0
fi

# Sound fully detached, so Codex never waits on it.
setsid -f paplay "$HOME/.local/share/sounds/codex/$sound.wav" </dev/null >/dev/null 2>&1

kitten=$(command -v kitten || echo "$HOME/.local/bin/kitten")
if [ -w "$tty" ] && code=$("$kitten" notify --only-print-escape-code -a "Codex" -n "$kicon" -s silent -- "$title" "$body" 2>/dev/null) && [ -n "$code" ]; then
  printf '%s' "$code" >"$tty"
else
  notify-send -a "Codex" -i "$icon" "$title" "$body" >/dev/null 2>&1
fi
exit 0
