#!/usr/bin/env bash
# Grok status line — Gothic (crimson / bone / old gold)
in=$(cat)
j(){ jq -r "$1 // empty" <<<"$in" 2>/dev/null; }
c(){ printf '\033[38;2;%sm%s\033[0m' "$1" "$2"; }
CRIMSON='214;51;77'; BONE='217;207;193'; GOLD='201;163;90'
VIOLET='134;130;192'; ASH='110;98;108'; MOSS='143;174;124'
SEP="$(c "$ASH" '   ')"
model=$(j '.model.display_name'); effort=$(j '.effort.level')
raw=$(j '.workspace.current_dir'); dir=${raw/#$HOME/\~}
cost=$(j '.cost.total_cost_usd'); ctx=$(j '.context_window.used_percentage')
branch=$(j '.worktree.branch'); [ -z "$branch" ] && branch=$(git -C "$raw" branch --show-current 2>/dev/null)
l="$(c "$CRIMSON" "$model")"
[ -n "$effort" ] && l+="$(c "$ASH" " · $effort")"
[ -n "$dir" ] && l+="$SEP$(c "$BONE" " $dir")"
[ -n "$branch" ] && l+="$SEP$(c "$VIOLET" " $branch")"
if [ -n "$ctx" ]; then
  p=${ctx%.*}; col=$MOSS; [ "$p" -ge 50 ] && col=$GOLD; [ "$p" -ge 80 ] && col=$CRIMSON
  l+="$SEP$(c "$col" "󰍛 ctx ${p}%")"
fi
[ -n "$cost" ] && l+="$SEP$(c "$GOLD" "$(printf '$%.2f' "$cost")")"

# --- right-aligned shortcut hints -------------------------------------------
width(){
  local w=${COLUMNS:-} p=$$ t
  if [ -z "$w" ]; then
    while [ "$p" -gt 1 ]; do
      t=$(readlink "/proc/$p/fd/0" 2>/dev/null)
      case "$t" in /dev/pts/*|/dev/tty*) w=$(stty -F "$t" size 2>/dev/null | cut -d' ' -f2); break;; esac
      p=$(awk '{print $4}' "/proc/$p/stat" 2>/dev/null); [ -z "$p" ] && break
    done
  fi
  echo "${w:-0}"
}
vlen(){ printf '%s' "$1" | sed 's/\x1b\[[0-9;]*m//g' | wc -m; }
key(){ printf '%s %s' "$(c "$GOLD" "$1")" "$(c "$BONE" "$2")"; }
DOT="$(c "$ASH" ' · ')"
R="$(c "$ASH" 'Ctrl+Shift +') $(key T 'new tab')$DOT$(key Enter 'split')$DOT$(key W 'close pane')$DOT$(key '←/→' 'switch tab')"
W=$(width)
# right-align if it fits, else put the shortcuts on their own line below
lw=$(vlen "$l"); rw=$(vlen "$R")
if [ "$W" -gt $(( lw + rw + 3 )) ]; then
  out="$l$(printf '%*s' $(( W - lw - rw - 1 )) '')$R"; below=''
else
  out="$l"; below="$R"
fi
[ -n "$below" ] && out+=$'\n'"$below"
printf '%s\n' "$out"
exit 0
