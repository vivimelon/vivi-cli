#!/usr/bin/env bash
# Desktop alert for Codex hooks: $1 = done | waiting
# Sent through kitty itself, so clicking it jumps to the window/tab Codex is running in.
in=$(cat)
cwd=$(jq -r '.cwd // empty' <<<"$in" 2>/dev/null); dir=${cwd##*/}
msg=$(jq -r '.message // (if .tool_name then "Wants to use " + .tool_name else empty end)' <<<"$in" 2>/dev/null)

if [ "$1" = waiting ]; then
  title="Codex needs you"; body="${msg:-Waiting for your input}${dir:+ ($dir)}"
  kicon=question; icon=dialog-question; sound=violin-waiting
else
  title="Codex is done"; body="Finished${dir:+ in $dir}"
  kicon=info; icon=emblem-ok-symbolic; sound=violin-done
fi

# Sound first, fully detached, so Codex never waits on it.
setsid -f paplay "$HOME/.local/share/sounds/codex/$sound.wav" </dev/null >/dev/null 2>&1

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

kitten=$(command -v kitten || echo "$HOME/.local/bin/kitten")
if [ -w "$tty" ] && code=$("$kitten" notify --only-print-escape-code -a "Codex" -n "$kicon" -s silent -- "$title" "$body" 2>/dev/null) && [ -n "$code" ]; then
  printf '%s' "$code" >"$tty"
else
  notify-send -a "Codex" -i "$icon" "$title" "$body" >/dev/null 2>&1
fi
exit 0
