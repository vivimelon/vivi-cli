#!/usr/bin/env bash
# Claude Code status line — Gothic (crimson / bone / ash), laid out as an aligned grid (see 'grid:' below)
in=$(cat)
j(){ jq -r "$1 // empty" <<<"$in" 2>/dev/null; }
c(){ printf '\033[38;2;%sm%s\033[0m' "$1" "$2"; }
CRIMSON='214;51;77'; BONE='217;207;193'; GOLD='201;163;90'; ASH='110;98;108'; DIM='58;48;56'; VIOLET='134;130;192'
GAP='   '
vlen(){ printf '%s' "$1" | sed 's/\x1b\[[0-9;]*m//g' | wc -m; }
padr(){ local n=$(( $2 - $(vlen "$1") )); printf '%s%*s' "$1" $(( n>0?n:0 )) ''; }   # pad to width

model=$(j '.model.display_name'); effort=$(j '.effort.level')
raw=$(j '.workspace.current_dir'); dir=${raw/#$HOME/\~}
branch=$(git -C "$raw" branch --show-current 2>/dev/null)
ctx=$(j '.context_window.used_percentage')
fh=$(j '.rate_limits.five_hour.used_percentage'); fr=$(j '.rate_limits.five_hour.resets_at')
wk=$(j '.rate_limits.seven_day.used_percentage'); wr=$(j '.rate_limits.seven_day.resets_at')

# icons (Nerd Font): feather = model, candle = chat memory burning down,
# hourglass = 5-hour window, waning moon = week, castle = folder
I_MODEL=$'\U000f06d3'; I_CHAT=$'\U000f05e2'; I_5H=$'\U000f051f'; I_WEEK=$'\U000f0f65'; I_DIR=$'\U000f011a'

lvl(){ local u=$1; [ "$u" -ge 85 ] && echo "$CRIMSON" && return; [ "$u" -ge 60 ] && echo "$GOLD" && return; echo "$BONE"; }
# meter <icon> <label> <used%>: fixed widths so meters stack exactly
meter(){
  local used=${3%.*} w=8 fill col s=''
  fill=$(( (used*w+50)/100 )); col=$(lvl "$used")
  for ((i=0;i<w;i++)); do [ $i -lt $fill ] && s+=$(c "$col" '━') || s+=$(c "$DIM" '━'); done
  printf '%s %s %s %s' "$(c "$col" "$1")" "$(c "$ASH" "$(printf '%-4s' "$2")")" "$s" "$(c "$col" "$(printf '%3s%%' "$used")")"
}
tok(){ local n=$1; if [ "$n" -ge 1000000 ]; then printf '%s' "$(awk -v n=$n 'BEGIN{v=n/1e6; printf (v==int(v)?"%dM":"%.1fM"), v}')"; else printf '%dk' $(( (n+500)/1000 )); fi; }

# chat detail: tokens in memory, and roughly where it auto-compresses
ctok=$(j '.context_window.total_input_tokens'); csize=$(j '.context_window.context_window_size')
cdet=''
if [ -n "$ctok" ] && [ -n "$ctx" ]; then
  cdet="$(tok "$ctok")"
  if [ "${ctx%.*}" -ge 10 ]; then          # limit Claude Code measures against (compression point)
    lim=$(( ctok * 100 / ${ctx%.*} )); lim=$(( (lim + 25000) / 50000 * 50000 ))
    cdet+=" / ~$(tok "$lim")"
  elif [ -n "$csize" ]; then cdet+=" / $(tok "$csize") max"; fi
fi
rdet=''
[ -n "$fr" ] && rdet="↻ $(date -d "@$fr" '+%-I:%M%P' | sed 's/:00//')"
[ -n "$wr" ] && rdet+="${rdet:+ · }$(date -d "@$wr" '+%a')"

# grid:  A               B                 C (details)        D
#   bat model·effort   candle chat meter   tokens / limit     castle folder (if not home)
#   hourglass 5h       moon week meter     ↻ resets
a1="$(c "$CRIMSON" "$I_MODEL $model")"; [ -n "$effort" ] && a1+="$(c "$ASH" " · $effort")"
b1=''; [ -n "$ctx" ] && b1="$(meter "$I_CHAT" chat "$ctx")"
c1="$(c "$ASH" "$cdet")"
d1=''; if [ -n "$raw" ] && [ "$raw" != "$HOME" ]; then d1="$(c "$ASH" "$I_DIR") $(c "$BONE" "${raw##*/}")"; [ -n "$branch" ] && d1+="$(c "$ASH" ' on ')$(c "$VIOLET" "$branch")"; fi
a2=''; [ -n "$fh" ] && a2="$(meter "$I_5H" 5h "$fh")"
b2=''; [ -n "$wk" ] && b2="$(meter "$I_WEEK" week "$wk")"
c2="$(c "$ASH" "$rdet")"

mx(){ local a b; a=$(vlen "$1"); b=$(vlen "$2"); echo $(( a>b?a:b )); }
wa=$(mx "$a1" "$a2"); wb=$(mx "$b1" "$b2"); wc=$(mx "$c1" "$c2")
l1="$(padr "$a1" $wa)$GAP$(padr "$b1" $wb)  $(padr "$c1" $wc)"; [ -n "$d1" ] && l1+="$GAP$d1"
l2="$(padr "$a2" $wa)$GAP$(padr "$b2" $wb)  $c2"
[ -z "$a2$b2" ] && l2=''

# --- right-aligned shortcut block (second row indented under the first key) ---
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
key(){ printf '%s %s' "$(c "$BONE" "$1")" "$(c "$ASH" "$2")"; }
DOT="$(c "$DIM" ' · ')"
PRE='ctrl+shift  '
R1="$(c "$ASH" "$PRE")$(key T 'new tab')$DOT$(key Enter 'split')"
R2="$(printf '%*s' ${#PRE} '')$(key W 'close pane')$DOT$(key '←/→' 'switch tab')"
wr_=$(( $(vlen "$R1") > $(vlen "$R2") ? $(vlen "$R1") : $(vlen "$R2") ))
R1=$(padr "$R1" $wr_); R2=$(padr "$R2" $wr_)

W=$(width); M=4   # M: columns Claude Code keeps free at the right edge
pad(){ printf '%s%*s%s' "$1" $(( W - $(vlen "$1") - $(vlen "$2") - M )) '' "$2"; }
fits(){ [ "$W" -gt $(( $(vlen "$1") + $(vlen "$2") + M + 3 )) ]; }

# Hide the hints with "shortcut_hints no" in ~/.config/kitty/tabs.conf
hints=$(awk '$1=="shortcut_hints"{print $2}' "$HOME/.config/kitty/tabs.conf" 2>/dev/null)
if [ "$hints" != no ] && fits "$l1" "$R1" && fits "$l2" "$R2"; then
  printf '%s\n%s' "$(pad "$l1" "$R1")" "$(pad "$l2" "$R2")"
else
  printf '%s' "$l1"; [ -n "$l2" ] && printf '\n%s' "$l2"
fi
exit 0
