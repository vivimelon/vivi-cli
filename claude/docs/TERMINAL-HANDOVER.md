> **Old notes, kept for history.** This is how the setup was first built by hand. Today `install.sh` and `vivi` do all of this: see the [main README](../../README.md).

# Terminal handover: kitty + Gothic theme + Claude Code customisation

**To the agent:** replicate this setup exactly on this Linux (GNOME, x86_64) machine. Everything installs into the user's home, **no sudo**. Write every file below byte-for-byte (replace `$HOME` with the real home path where a literal path is needed, e.g. in `settings.json`). Back up any existing file first (`cp f f.bak-$(date +%F)`). Don't touch anything not listed here.

## What the end result is

- **kitty** terminal (installed in `~/.local/kitty.app`) opened by **Ctrl+Alt+T**, with a Gothic palette (crimson / bone / old gold on near-black `#0E0B10`), **JetBrainsMono Nerd Font Mono Medium 13**, a clickable powerline tab bar at the top, and splits.
- **Shell (bash):** Starship prompt (powerline, Gothic palette), `eza` for `ls` (icons), `bat` for `cat`, `fzf` (Ctrl+R history search). Binaries in `~/.local/bin`.
- **Claude Code:**
  - custom **Gothic** theme (`~/.claude/themes/gothic.json`, `"theme": "custom:gothic"`)
  - 2-line **status line**: model · effort, folder, git branch, ctx %, cost; then 5-hour and weekly plan-usage bars with 12-hour reset times; kitty shortcut hints right-aligned (drop to their own line when the pane is narrow)
  - **desktop notification + sound** when Claude finishes or needs input
  - **red-prompts mod**: your own sent messages drawn in crimson with a `❯` marker, and pasted PNG screenshots shown inline under the message (inline images only work in kitty)
  - `/latest` command: attaches the newest screenshot or download
  - plugins: `session-report`, `receipts`, `remember` (from `claude-plugins-official`)
- **Optional:** Grok CLI status line matching Claude's (only if Grok CLI is installed).

## Decisions already made (don't redo these)

- **Font is JetBrainsMono Nerd Font *Mono*,** not the non-Mono variant (wide letter spacing) and not Victor Mono (tried it: tall narrow cells squished the Claude mascot and Grok logo). No extra line height (`modify_font cell_height` removed).
- **Noto Sans Symbols 2** is installed and mapped for U+23F0–23FF, because no other font had `⏵` (Claude Code's auto-mode `⏵⏵` icon showed as a box).
- **No tmux.** kitty's own tabs/splits are used instead. A right-click/F1 fzf menu was tried and removed (user found it confusing); shortcuts are shown in the status line instead.
- **kitty, not GNOME Terminal,** because GNOME Terminal (VTE 0.68) can't draw inline images.
- Status line uses **12-hour** times, no `†` separators, no "alt+p model" hint. **Alt+P** already opens Claude Code's model picker by default.
- The status line script **must end with `exit 0`**: a non-zero exit (e.g. no usage data yet in a fresh session) makes Claude Code hide the bar.
- The red-prompts mod **must live in a permanent folder** (`~/.claude/my-mods/red-prompts`) loaded via `CLAUDE_CODE_PLUGIN_DIRS` in `settings.json`. A session-scoped `dev-mods/<session-id>/` folder stops loading in the next session.
- The mod only recolours messages **after** they're sent; Claude Code has no hook to recolour text while you're typing it.
- Ignore the `BAT_THEME="Catppuccin Mocha"` name in `.bashrc`: it's left over from a first Catppuccin pass and is intentionally unchanged (bat has no Gothic theme).

## Prerequisites

`curl`, `tar`, `xz`, `jq`, `git`, `fc-cache` (fontconfig), `notify-send` (libnotify-bin), `paplay` (pulseaudio-utils), `xclip` (to paste images into Claude Code on X11). Claude Code installed. Check with `command -v`; if any are missing, ask the user to run `sudo apt install -y <pkg>`.

## Step 1: binaries and fonts (no sudo)

````bash
set -e
mkdir -p ~/.local/bin ~/.local/share/fonts ~/.local/share/applications
D=$(mktemp -d); cd "$D"; mkdir starship eza fzf bat
R="curl -fsSL --retry 5 --retry-all-errors"
latest(){ curl -fsSL https://api.github.com/repos/$1/releases/latest | jq -r .tag_name; }
FZ=$(latest junegunn/fzf); BT=$(latest sharkdp/bat)

$R -o starship.tgz https://github.com/starship/starship/releases/latest/download/starship-x86_64-unknown-linux-musl.tar.gz
$R -o eza.tgz      https://github.com/eza-community/eza/releases/latest/download/eza_x86_64-unknown-linux-musl.tar.gz
$R -o fzf.tgz      https://github.com/junegunn/fzf/releases/download/$FZ/fzf-${FZ#v}-linux_amd64.tar.gz
$R -o bat.tgz      https://github.com/sharkdp/bat/releases/download/$BT/bat-$BT-x86_64-unknown-linux-musl.tar.gz
tar -xzf starship.tgz -C starship; tar -xzf eza.tgz -C eza; tar -xzf fzf.tgz -C fzf; tar -xzf bat.tgz -C bat
install -m755 starship/starship eza/eza fzf/fzf ~/.local/bin/
install -m755 bat/*/bat ~/.local/bin/

# Fonts
$R -o jb.tar.xz https://github.com/ryanoasis/nerd-fonts/releases/latest/download/JetBrainsMono.tar.xz
mkdir -p ~/.local/share/fonts/JetBrainsMonoNerd && tar -xJf jb.tar.xz -C ~/.local/share/fonts/JetBrainsMonoNerd
mkdir -p ~/.local/share/fonts/NotoSymbols2
$R -o ~/.local/share/fonts/NotoSymbols2/NotoSansSymbols2-Regular.ttf \
  https://github.com/notofonts/notofonts.github.io/raw/main/fonts/NotoSansSymbols2/unhinted/ttf/NotoSansSymbols2-Regular.ttf
fc-cache -f ~/.local/share/fonts
fc-match "JetBrainsMono Nerd Font Mono:style=Medium"; fc-list ':charset=23f5' family   # both must resolve

# kitty (official installer, into ~/.local/kitty.app)
$R -o kitty-installer.sh https://sw.kovidgoyal.net/kitty/installer.sh
sh kitty-installer.sh launch=n
ln -sf ~/.local/kitty.app/bin/kitty ~/.local/kitty.app/bin/kitten ~/.local/bin/
cp ~/.local/kitty.app/share/applications/kitty.desktop ~/.local/share/applications/
sed -i "s|Icon=kitty|Icon=$HOME/.local/kitty.app/share/icons/hicolor/256x256/apps/kitty.png|g; s|Exec=kitty|Exec=$HOME/.local/kitty.app/bin/kitty|g" ~/.local/share/applications/kitty.desktop
````

Versions in the reference setup: kitty 0.51.1, starship 1.28.1, eza 0.23.5, bat 0.27.0, fzf 0.76.0. Latest is fine.

## Step 2: GNOME settings

````bash
# Ctrl+Alt+T opens kitty instead of GNOME Terminal
K=org.gnome.settings-daemon.plugins.media-keys
P=/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings/kitty/
gsettings set $K terminal "[]"
L=$(gsettings get $K custom-keybindings)
case "$L" in *kitty*) ;; "@as []") gsettings set $K custom-keybindings "['$P']";; *) gsettings set $K custom-keybindings "${L%]*}, '$P']";; esac
gsettings set $K.custom-keybinding:$P name 'kitty'
gsettings set $K.custom-keybinding:$P command "$HOME/.local/bin/kitty"
gsettings set $K.custom-keybinding:$P binding '<Primary><Alt>t'

# System-wide dark preference (was set in the reference setup)
gsettings set org.gnome.desktop.interface color-scheme prefer-dark
````

Undo the shortcut: `gsettings set org.gnome.settings-daemon.plugins.media-keys terminal "['<Primary><Alt>t']"`.

## Step 3: shell

Append this block to the end of `~/.bashrc` (back it up first):

````bash
# --- Terminal upgrades (added 2026-12-21) ---
export PATH="$HOME/.local/bin:$PATH"
if command -v eza >/dev/null; then
  # Run by a script or an agent, a bare eza waits forever for names to be piped in; give it this folder instead.
  eza() {
    local arg here=(.)
    [ -t 0 ] && here=()
    for arg; do [[ $arg == -* ]] || here=(); done
    command eza "$@" "${here[@]}"
  }
  alias ls='eza --icons=auto --group-directories-first'
  alias ll='eza -l --icons=auto --git --group-directories-first'
  alias la='eza -la --icons=auto --git --group-directories-first'
  alias lt='eza --tree --level=2 --icons=auto'
fi
command -v bat >/dev/null && alias cat='bat --paging=never --style=plain' && export BAT_THEME="Catppuccin Mocha"
# cc opens Claude Code (typed by hand only; scripts still get the C compiler, /usr/bin/cc)
alias cc='claude'
command -v fzf >/dev/null && eval "$(fzf --bash)"
command -v starship >/dev/null && eval "$(starship init bash)"
# --- end terminal upgrades ---
````

Starship config: run `starship preset catppuccin-powerline -o ~/.config/starship.toml`, then **replace the whole file** with the one below (it is that preset with `palette = 'gothic'` and a `[palettes.gothic]` table added at the end; the darkened `yellow`/`lavender` keep bone/dark text readable on the segments, and `crust` is bone because the preset uses it as segment text colour).

Verify: `bash -ic 'type ls cat; starship --version'` loads with no errors.

## Step 4: files to write

### `~/.config/kitty/kitty.conf`

````conf
# Gothic — crimson / bone / old gold on near-black
font_family      family="JetBrainsMono Nerd Font Mono" style=Medium
bold_font        auto
italic_font      auto
font_size        13.0
symbol_map U+23F0-U+23FF Noto Sans Symbols 2

background            #0E0B10
foreground            #D9CFC1
selection_background  #4A1A28
selection_foreground  #F2E8DA
cursor                #E0475E
cursor_text_color     #0E0B10
cursor_shape          beam
url_color             #9A96DA
url_style             curly

color0  #2B2229
color8  #8A7E88
color1  #E0475E
color9  #F2697D
color2  #93B57F
color10 #AECB9A
color3  #D9B26A
color11 #EDCD8C
color4  #9A96DA
color12 #B6B2EC
color5  #C07FC8
color13 #D79EDD
color6  #82B6B2
color14 #A3D2CE
color7  #CEC3B4
color15 #F2E8DA

active_border_color   #A3172F
inactive_border_color #2B2229
tab_bar_style         powerline
tab_powerline_style   angled
active_tab_background   #7A0F22
active_tab_foreground   #F2E8DA
inactive_tab_background #1C1620
inactive_tab_foreground #8A7E88
tab_bar_background      #0E0B10

window_padding_width 6 10
background_opacity   1.0
hide_window_decorations no
confirm_os_window_close 0
enable_audio_bell no
copy_on_select clipboard
# Ctrl+Shift+V pastes text; Claude Code's Ctrl+V pastes images

# ── UI-first: always-visible clickable tab bar ──
enabled_layouts splits,stack
tab_bar_min_tabs 1
tab_bar_edge top
tab_bar_style powerline
tab_powerline_style round
tab_title_template " {index} {title} "
active_tab_foreground   #F2E8DA
active_tab_background   #4A1A28
active_tab_font_style   bold
inactive_tab_foreground #8A7E88
inactive_tab_background #1A141C
tab_bar_background      #0E0B10
active_border_color     #D6334D
inactive_border_color   #2B2229
window_border_width     1px
map ctrl+shift+enter launch --location=split --cwd=current
map ctrl+shift+t new_tab_with_cwd
map ctrl+shift+z toggle_layout stack
````

### `~/.config/starship.toml`

````toml
"$schema" = 'https://starship.rs/config-schema.json'

format = """
[](red)\
$os\
$username\
[](bg:peach fg:red)\
$directory\
[](bg:yellow fg:peach)\
$git_branch\
$git_status\
[](fg:yellow bg:green)\
$c\
$rust\
$golang\
$nodejs\
$bun\
$php\
$java\
$kotlin\
$haskell\
$python\
[](fg:green bg:sapphire)\
$conda\
[](fg:sapphire bg:lavender)\
$time\
[ ](fg:lavender)\
$cmd_duration\
$line_break\
$character"""

palette = 'gothic'

[os]
disabled = false
style = "bg:red fg:crust"

[os.symbols]
Windows = " "
Ubuntu = "󰕈 "
SUSE = " "
Raspbian = "󰐿 "
Mint = "󰣭 "
Macos = "󰀵 "
Manjaro = " "
Linux = "󰌽 "
Gentoo = "󰣨 "
Fedora = "󰣛 "
Alpine = " "
Amazon = " "
Android = " "
AOSC = " "
Arch = "󰣇 "
Artix = "󰣇 "
CachyOS = " "
CentOS = " "
Debian = "󰣚 "
Redhat = "󱄛 "
RedHatEnterprise = "󱄛 "
Void = " "

[username]
show_always = true
style_user = "bg:red fg:crust"
style_root = "bg:red fg:crust"
format = '[$user]($style)'

[directory]
style = "bg:peach fg:crust"
format = "[ $path ]($style)"
truncation_length = 3
truncation_symbol = "…/"

[directory.substitutions]
"Documents" = "󰈙 "
"Downloads" = " "
"Music" = "󰝚 "
"Pictures" = " "
"Developer" = "󰲋 "

[git_branch]
symbol = ""
style = "bg:yellow"
format = '[[ $symbol $branch ](fg:crust bg:yellow)]($style)'

[git_status]
style = "bg:yellow"
format = '[[($all_status$ahead_behind )](fg:crust bg:yellow)]($style)'

[nodejs]
symbol = ""
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[bun]
symbol = ""
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[c]
symbol = " "
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[rust]
symbol = ""
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[golang]
symbol = ""
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[php]
symbol = ""
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[java]
symbol = " "
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[jj_bookmark]
symbol = ""
style = "bg:yellow"
format = '[[ $symbol $bookmark(@$remote)$diverged( \\(+$overflow_count others\\)) ](fg:crust bg:yellow)]($style)'

[jj_status]
style = "bg:yellow"
format = '[[($all )](fg:crust bg:yellow)]($style)'

[kotlin]
symbol = ""
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[haskell]
symbol = ""
style = "bg:green"
format = '[[ $symbol( $version) ](fg:crust bg:green)]($style)'

[python]
symbol = ""
style = "bg:green"
format = '[[ $symbol( $version)(\(#$virtualenv\)) ](fg:crust bg:green)]($style)'

[docker_context]
symbol = ""
style = "bg:sapphire"
format = '[[ $symbol( $context) ](fg:crust bg:sapphire)]($style)'

[conda]
symbol = "  "
style = "fg:crust bg:sapphire"
format = '[$symbol$environment ]($style)'
ignore_base = false

[time]
disabled = false
time_format = "%R"
style = "bg:lavender"
format = '[[  $time ](fg:crust bg:lavender)]($style)'

[line_break]
disabled = true

[character]
disabled = false
success_symbol = '[❯](bold fg:green)'
error_symbol = '[❯](bold fg:red)'
vimcmd_symbol = '[❮](bold fg:green)'
vimcmd_replace_one_symbol = '[❮](bold fg:lavender)'
vimcmd_replace_symbol = '[❮](bold fg:lavender)'
vimcmd_visual_symbol = '[❮](bold fg:yellow)'

[cmd_duration]
show_milliseconds = true
format = " in $duration "
style = "bg:lavender"
disabled = false
show_notifications = true
min_time_to_notify = 45000

[palettes.catppuccin_mocha]
rosewater = "#f5e0dc"
flamingo = "#f2cdcd"
pink = "#f5c2e7"
mauve = "#cba6f7"
red = "#f38ba8"
maroon = "#eba0ac"
peach = "#fab387"
yellow = "#f9e2af"
green = "#a6e3a1"
teal = "#94e2d5"
sky = "#89dceb"
sapphire = "#74c7ec"
blue = "#89b4fa"
lavender = "#b4befe"
text = "#cdd6f4"
subtext1 = "#bac2de"
subtext0 = "#a6adc8"
overlay2 = "#9399b2"
overlay1 = "#7f849c"
overlay0 = "#6c7086"
surface2 = "#585b70"
surface1 = "#45475a"
surface0 = "#313244"
base = "#1e1e2e"
mantle = "#181825"
crust = "#11111b"

[palettes.catppuccin_frappe]
rosewater = "#f2d5cf"
flamingo = "#eebebe"
pink = "#f4b8e4"
mauve = "#ca9ee6"
red = "#e78284"
maroon = "#ea999c"
peach = "#ef9f76"
yellow = "#e5c890"
green = "#a6d189"
teal = "#81c8be"
sky = "#99d1db"
sapphire = "#85c1dc"
blue = "#8caaee"
lavender = "#babbf1"
text = "#c6d0f5"
subtext1 = "#b5bfe2"
subtext0 = "#a5adce"
overlay2 = "#949cbb"
overlay1 = "#838ba7"
overlay0 = "#737994"
surface2 = "#626880"
surface1 = "#51576d"
surface0 = "#414559"
base = "#303446"
mantle = "#292c3c"
crust = "#232634"

[palettes.catppuccin_latte]
rosewater = "#dc8a78"
flamingo = "#dd7878"
pink = "#ea76cb"
mauve = "#8839ef"
red = "#d20f39"
maroon = "#e64553"
peach = "#fe640b"
yellow = "#df8e1d"
green = "#40a02b"
teal = "#179299"
sky = "#04a5e5"
sapphire = "#209fb5"
blue = "#1e66f5"
lavender = "#7287fd"
text = "#4c4f69"
subtext1 = "#5c5f77"
subtext0 = "#6c6f85"
overlay2 = "#7c7f93"
overlay1 = "#8c8fa1"
overlay0 = "#9ca0b0"
surface2 = "#acb0be"
surface1 = "#bcc0cc"
surface0 = "#ccd0da"
base = "#eff1f5"
mantle = "#e6e9ef"
crust = "#dce0e8"

[palettes.catppuccin_macchiato]
rosewater = "#f4dbd6"
flamingo = "#f0c6c6"
pink = "#f5bde6"
mauve = "#c6a0f6"
red = "#ed8796"
maroon = "#ee99a0"
peach = "#f5a97f"
yellow = "#eed49f"
green = "#a6da95"
teal = "#8bd5ca"
sky = "#91d7e3"
sapphire = "#7dc4e4"
blue = "#8aadf4"
lavender = "#b7bdf8"
text = "#cad3f5"
subtext1 = "#b8c0e0"
subtext0 = "#a5adcb"
overlay2 = "#939ab7"
overlay1 = "#8087a2"
overlay0 = "#6e738d"
surface2 = "#5b6078"
surface1 = "#494d64"
surface0 = "#363a4f"
base = "#24273a"
mantle = "#1e2030"
crust = "#181926"

[palettes.ayu_mirage]
rosewater = "#ffdfb3"
flamingo = "#f28779"
pink = "#f27983"
mauve = "#dfbfff"
red = "#ff6666"
maroon = "#f29e74"
peach = "#ffad66"
yellow = "#ffd173"
green = "#d5ff80"
teal = "#95e6cb"
sky = "#5ccfe6"
sapphire = "#73d0ff"
blue = "#80bfff"
lavender = "#b8cfe6"
text = "#cccac2"
subtext1 = "#afb3bb"
subtext0 = "#9da1aa"
overlay2 = "#8a9199"
overlay1 = "#707a8c"
overlay0 = "#576072"
surface2 = "#3f4757"
surface1 = "#282e3b"
surface0 = "#242936"
base = "#1f2430"
mantle = "#1a1f29"
crust = "#171b24"

[palettes.ayu_dark]
rosewater = "#e6c08a"
flamingo = "#f07178"
pink = "#f26d78"
mauve = "#d2a6ff"
red = "#d95757"
maroon = "#f29668"
peach = "#ff8f40"
yellow = "#ffb454"
green = "#aad94c"
teal = "#95e6cb"
sky = "#39bae6"
sapphire = "#59c2ff"
blue = "#73b8ff"
lavender = "#99adbf"
text = "#bfbdb6"
subtext1 = "#9da1aa"
subtext0 = "#848996"
overlay2 = "#6c7380"
overlay1 = "#555e73"
overlay0 = "#41495b"
surface2 = "#2d3442"
surface1 = "#1b1f29"
surface0 = "#161a24"
base = "#141821"
mantle = "#10141c"
crust = "#0d1017"

[palettes.ayu_light]
rosewater = "#d9b077"
flamingo = "#f07171"
pink = "#ff7383"
mauve = "#a37acc"
red = "#e65050"
maroon = "#ed9366"
peach = "#ff7e33"
yellow = "#f2a300"
green = "#86b300"
teal = "#4cbf99"
sky = "#55b4d4"
sapphire = "#399ee6"
blue = "#478acc"
lavender = "#787b80"
text = "#5c6166"
subtext1 = "#656c75"
subtext0 = "#6e7884"
overlay2 = "#778392"
overlay1 = "#828e9f"
overlay0 = "#99a4b2"
surface2 = "#b0b9c4"
surface1 = "#c8ced6"
surface0 = "#e0e4e8"
base = "#fcfcfc"
mantle = "#fafafa"
crust = "#f8f9fa"

# Gothic: blood, crimson, old gold, bruise violet, bone on near-black
[palettes.gothic]
rosewater = "#e8d9c8"
flamingo = "#c98a8f"
pink = "#b66bb7"
mauve = "#8e4a8f"
red = "#7a0f22"
maroon = "#a3172f"
peach = "#a3172f"
yellow = "#6b4a1c"
green = "#4a3f48"
teal = "#5e8a8a"
sky = "#82b3b0"
sapphire = "#3a2a3e"
blue = "#5d5a8c"
lavender = "#2a2030"
text = "#d9cfc1"
subtext1 = "#bdb2a4"
subtext0 = "#a0958a"
overlay2 = "#8a7f86"
overlay1 = "#6e626c"
overlay0 = "#574c55"
surface2 = "#4a3f48"
surface1 = "#2e2530"
surface0 = "#1f1920"
base = "#0e0b10"
mantle = "#0b080c"
crust = "#e8d9c8"
````

### `~/.claude/themes/gothic.json`

````json
{
  "name": "Gothic",
  "base": "dark",
  "overrides": {
    "claude": "#E0475E",
    "claudeShimmer": "#F2697D",
    "text": "#D9CFC1",
    "inverseText": "#0E0B10",
    "inactive": "#8A7E88",
    "inactiveShimmer": "#A39AA1",
    "subtle": "#4A3F48",
    "suggestion": "#B6B2EC",
    "permission": "#C07FC8",
    "permissionShimmer": "#D79EDD",
    "remember": "#D9B26A",
    "success": "#93B57F",
    "error": "#F2697D",
    "warning": "#D9B26A",
    "warningShimmer": "#EDCD8C",
    "merged": "#9A96DA",
    "promptBorder": "#6B2A3A",
    "promptBorderShimmer": "#A3172F",
    "planMode": "#82B6B2",
    "autoAccept": "#C07FC8",
    "bashBorder": "#D9B26A",
    "fastMode": "#EDCD8C",
    "fastModeShimmer": "#F2E8DA",
    "diffAdded": "#1F3320",
    "diffRemoved": "#3D1520",
    "diffAddedDimmed": "#18241A",
    "diffRemovedDimmed": "#2A1219",
    "diffAddedWord": "#2F5230",
    "diffRemovedWord": "#6B2233",
    "userMessageBackground": "#1C1620",
    "userMessageBackgroundHover": "#251D29",
    "bashMessageBackgroundColor": "#1E1A14",
    "memoryBackgroundColor": "#1E1A14",
    "selectionBg": "#4A1A28",
    "rate_limit_fill": "#E0475E",
    "rate_limit_empty": "#2B2229"
  }
}
````

### `~/.claude/scripts/statusline.sh  (chmod +x)`

````bash
#!/usr/bin/env bash
# Claude Code status line — Gothic (crimson / bone / old gold)
in=$(cat)
j(){ jq -r "$1 // empty" <<<"$in" 2>/dev/null; }
c(){ printf '\033[38;2;%sm%s\033[0m' "$1" "$2"; }
CRIMSON='214;51;77'; BLOOD='163;23;47'; BONE='217;207;193'; GOLD='201;163;90'
VIOLET='134;130;192'; ASH='110;98;108'; MOSS='143;174;124'
SEP="$(c "$ASH" '   ')"

model=$(j '.model.display_name'); effort=$(j '.effort.level')
raw=$(j '.workspace.current_dir'); dir=${raw/#$HOME/\~}
cost=$(j '.cost.total_cost_usd'); ctx=$(j '.context_window.used_percentage')
branch=$(git -C "$raw" branch --show-current 2>/dev/null)

# bar <used%> -> "━━━━──── 74% left"
bar(){
  local used=${1%.*} w=10 left fill col s=''
  left=$((100-used)); fill=$(( (left*w+50)/100 ))
  col=$BONE; [ "$left" -lt 50 ] && col=$GOLD; [ "$left" -lt 20 ] && col=$CRIMSON
  for ((i=0;i<w;i++)); do [ $i -lt $fill ] && s+=$(c "$col" '━') || s+=$(c '58;48;56' '━'); done
  printf '%s %s' "$s" "$(c "$col" "${left}%")"
}

# line 1: model, dir, branch, context, cost
l1="$(c "$CRIMSON" "$model")"
[ -n "$effort" ] && l1+="$(c "$ASH" " · $effort")"
l1+="$SEP$(c "$BONE" " $dir")"
[ -n "$branch" ] && l1+="$SEP$(c "$VIOLET" " $branch")"
if [ -n "$ctx" ]; then
  p=${ctx%.*}; col=$MOSS; [ "$p" -ge 50 ] && col=$GOLD; [ "$p" -ge 80 ] && col=$CRIMSON
  l1+="$SEP$(c "$col" "󰍛 ctx ${p}%")"
fi
[ -n "$cost" ] && l1+="$SEP$(c "$GOLD" "$(printf '$%.2f' "$cost")")"


# line 2: 5-hour and weekly plan usage
l2=''
fh=$(j '.rate_limits.five_hour.used_percentage'); fr=$(j '.rate_limits.five_hour.resets_at')
wk=$(j '.rate_limits.seven_day.used_percentage'); wr=$(j '.rate_limits.seven_day.resets_at')
if [ -n "$fh" ]; then
  l2+="$(c "$BLOOD" '5h  ') $(bar "$fh")"
  [ -n "$fr" ] && l2+="$(c "$ASH" "  ↻ $(date -d "@$fr" '+%-I:%M%P' | sed 's/:00//')")"
fi
if [ -n "$wk" ]; then
  [ -n "$l2" ] && l2+="$SEP"
  l2+="$(c "$BLOOD" 'week  ') $(bar "$wk")"
  [ -n "$wr" ] && l2+="$(c "$ASH" "  ↻ $(date -d "@$wr" '+%a %-I:%M%P' | sed 's/:00//')")"
fi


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
lw=$(vlen "$l1"); rw=$(vlen "$R")
if [ "$W" -gt $(( lw + rw + 3 )) ]; then
  out="$l1$(printf '%*s' $(( W - lw - rw - 1 )) '')$R"; below=''
else
  out="$l1"; below="$R"
fi
[ -n "$l2" ] && out+=$'\n'"$l2"
[ -n "$below" ] && out+=$'\n'"$below"
printf '%s' "$out"
exit 0
````

### `~/.claude/scripts/notify.sh  (chmod +x)`

````bash
#!/usr/bin/env bash
# Desktop alert for Claude Code hooks: $1 = done | waiting
in=$(cat); dir=$(jq -r '.cwd // empty' <<<"$in" 2>/dev/null); dir=${dir##*/}
msg=$(jq -r '.message // empty' <<<"$in" 2>/dev/null)
if [ "$1" = waiting ]; then
  notify-send -a "Claude Code" -i dialog-question "Claude needs you" "${msg:-Waiting for your input}${dir:+ ($dir)}"
  paplay /usr/share/sounds/freedesktop/stereo/window-attention.oga 2>/dev/null &
else
  notify-send -a "Claude Code" -i emblem-ok-symbolic "Claude is done" "Finished${dir:+ in $dir}"
  paplay /usr/share/sounds/freedesktop/stereo/complete.oga 2>/dev/null &
fi
exit 0
````

### `~/.claude/commands/latest.md`

````markdown
---
description: Attach my newest screenshot or download (optionally: how many, or "downloads"/"screenshots")
argument-hint: "[n] [screenshots|downloads] [what to do with it]"
---
Newest files (screenshots and downloads, newest first):

!`ls -t ~/Pictures/Screenshots/* ~/Downloads/* 2>/dev/null | head -5`

Open the most recent file from the list above (or the n most recent / only the folder I name in "$ARGUMENTS") with the Read tool. Images and PDFs read directly; for .docx/.xlsx/.pptx use the matching skill. Then do what I asked in "$ARGUMENTS"; if I asked nothing, say in one line what the file is and wait.
````

### `~/.claude/my-mods/red-prompts/.claude-plugin/plugin.json`

````json
{ "name": "red-prompts", "version": "0.2.0", "description": "Draws your own sent messages in Gothic crimson, with pasted images shown inline (kitty)" }
````

### `~/.claude/my-mods/red-prompts/hooks/hooks.json`

````json
{ "modules": ["./register.tsx"] }
````

### `~/.claude/my-mods/red-prompts/hooks/register.tsx`

````tsx
import type { Register } from 'claude-code'

const MARK = '#E0475E'
const INK = '#F2697D'
const MAX_BYTES = 1_900_000 // a tree's Images share 2 MiB
const MAX_COLS = 64

type Pic = { png: string; width: number; height: number } | { alt: string }

// prompt text (images' placeholders stripped) -> its pictures
const pics = new Map<string, Pic[]>()
const keyOf = (t: string) => t.replace(/\[Image #\d+\]/g, '').replace(/\s+/g, ' ').trim().slice(0, 300)

const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
const decodeHead = (b64: string, n: number) => {
  const out: number[] = []
  let buf = 0, bits = 0
  for (const ch of b64.slice(0, Math.ceil((n * 4) / 3) + 4)) {
    const v = B64.indexOf(ch)
    if (v < 0) break
    buf = (buf << 6) | v; bits += 6
    if (bits >= 8) { bits -= 8; out.push((buf >> bits) & 255) }
    if (out.length >= n) break
  }
  return out
}
const pngSize = (b64: string) => {
  const b = decodeHead(b64, 24)
  if (b[0] !== 0x89 || b[1] !== 0x50) return null
  const at = (i: number) => b[i] ?? 0
  const u32 = (i: number) => ((at(i) << 24) | (at(i + 1) << 16) | (at(i + 2) << 8) | at(i + 3)) >>> 0
  return { width: u32(16), height: u32(20) }
}

export const register: Register = on => {
  on('prompt.submit', async ($, e, next) => {
    if (e.origin.kind === 'composer' && e.attachments?.length) {
      const list: Pic[] = []
      for (const a of e.attachments) {
        const name = a.filename ?? a.type
        if (a.type !== 'image' || !a.id) { list.push({ alt: `📎 ${name}` }); continue }
        try {
          let b64 = '', offset: number | undefined, size = 0, type = ''
          do {
            const r = await $.prompt.media({ id: a.id, offset })
            if (r.deny !== undefined || r.unreadable !== undefined) { b64 = ''; break }
            b64 += r.base64; size = r.size; type = r.mediaType; offset = r.next
            if (size > MAX_BYTES) break
          } while (offset !== undefined)
          const dims = type === 'image/png' && size <= MAX_BYTES ? pngSize(b64) : null
          list.push(dims ? { png: b64, ...dims } : { alt: `🖼 ${name} (${type || 'image'}, ${Math.round(size / 1024)} KB)` })
        } catch {
          list.push({ alt: `🖼 ${name}` })
        }
      }
      pics.set(keyOf(e.text), list)
    }
    return next(e)
  })

  on('ui.render', { component: 'UserMessage' }, ($, e, next) => {
    if (e.surface !== 'terminal' || e.props.origin.kind !== 'composer') {
      return next(e)
    }
    const { Box, Text, Image } = $.ui.resolve(e)
    const list = pics.get(keyOf(e.props.text)) ?? []

    return (
      <Box flexDirection="column">
        <Box flexDirection="row" backgroundColor="userMessageBackground" paddingRight={1}>
          <Text color={MARK} bold>{'❯ '}</Text>
          <Text color={INK}>{e.props.text}</Text>
        </Box>
        {list.map((p, i) => {
          if ('alt' in p) return <Text key={`a${i}`} color="#8A7E88">{`  ${p.alt}`}</Text>
          const columns = Math.max(8, Math.min(MAX_COLS, Math.ceil(p.width / 9)))
          const rows = Math.max(3, Math.min(30, Math.round((columns * p.height * 0.45) / p.width)))
          return (
            <Box key={`i${i}`} paddingLeft={2} paddingTop={i === 0 ? 1 : 0}>
              <Image source={{ png: p.png }} columns={columns} rows={rows} alt={`[image ${i + 1}: ${p.width}×${p.height}]`} />
            </Box>
          )
        })}
      </Box>
    )
  })
}
````

The original mod also had a `tsconfig.json` and a `.claude-plugin/types/` folder. Those are type stubs that Claude Code's built-in `plugin-authoring` skill generates for editor type-checking; they aren't needed at runtime. Validate with `claude plugin validate ~/.claude/my-mods/red-prompts` (run from a scratch folder).

## Step 5: Claude Code settings

**Merge** these keys into `~/.claude/settings.json`; don't overwrite the file. Use the literal home path in `CLAUDE_CODE_PLUGIN_DIRS`:

````json
{
  "env": { "CLAUDE_CODE_PLUGIN_DIRS": "/home/<user>/.claude/my-mods/red-prompts" },
  "theme": "custom:gothic",
  "statusLine": { "type": "command", "command": "~/.claude/scripts/statusline.sh", "padding": 0 },
  "hooks": {
    "Stop":         [ { "hooks": [ { "type": "command", "command": "~/.claude/scripts/notify.sh done" } ] } ],
    "Notification": [ { "hooks": [ { "type": "command", "command": "~/.claude/scripts/notify.sh waiting" } ] } ]
  }
}
````

Plugins:

````bash
for p in session-report receipts remember; do claude plugin install $p@claude-plugins-official; done
````

Optional answer-style rule the user also added to `~/.claude/CLAUDE.md`:

````markdown
## How to answer me

- Lead with the answer or result in one line, then details. Use short bullets over paragraphs, and keep it brief: I'll ask for more if I need it.
````

## Step 6 (optional): Grok CLI

Only if `~/.grok` exists. Back up `~/.grok/config.toml`, then append the block below. Grok can't load custom colour themes; `gruvbox-dark-hard` was picked as the closest warm/red built-in. The other option tried was `theme = "terminal"`, which inherits kitty's colours. Grok gets no plan-usage data, so its status line has no 5h/week bars.

````toml
[features]
terminal_theme = true

[ui]
theme = "gruvbox-dark-hard"

[ui.status_line]
type = "command"
command = "~/.grok/statusline.sh"
padding = 1
````

### `~/.grok/statusline.sh  (chmod +x)`

````bash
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
````

## Step 7: verify

1. `echo '{"model":{"display_name":"Opus"},"workspace":{"current_dir":"'$HOME'"},"rate_limits":{"five_hour":{"used_percentage":30},"seven_day":{"used_percentage":10}}}' | COLUMNS=150 ~/.claude/scripts/statusline.sh; echo " exit=$?"` → 2 coloured lines, `exit=0`.
2. `~/.claude/scripts/notify.sh done <<<'{}'` → a "Claude is done" popup with a sound.
3. Press **Ctrl+Alt+T** → kitty opens: near-black background, crimson tab bar at the top, Starship prompt with icons (no boxes).
4. In kitty run `claude`: Gothic colours, status line at the bottom, `⏵⏵` auto-mode icon renders. Send a message → it shows in crimson with `❯`. Paste a screenshot (PrtSc, then **Ctrl+V**) → the image shows inline under the message.
5. If anything doesn't show, fully close all kitty windows and reopen (or Ctrl+Shift+F5 to reload kitty config), and restart `claude`.

## Cheat sheet for the user

| Keys (kitty) | Does |
|---|---|
| Ctrl+Shift+T | new tab (same folder) |
| Ctrl+Shift+Enter | split current pane |
| Ctrl+Shift+Z | zoom/unzoom pane |
| Ctrl+Shift+W | close pane |
| Ctrl+Shift+←/→ | switch tab (or click the tab) |
| Ctrl+Shift+V | paste text (Ctrl+V in Claude Code pastes images) |
| Ctrl+Shift+F5 | reload kitty config |
| Alt+P (Claude) | model picker |
| `/latest [n] [ask]` (Claude) | attach newest screenshot/download |

Selecting text copies it automatically (`copy_on_select clipboard`).
