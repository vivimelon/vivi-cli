# vivi-cli / claude: Claude Code, the terminal and the desktop

> Everything here is switched on and off from your settings file. Start at the [main README](../README.md): you never need to copy files from this folder by hand.

The files in `home/` are real, working files in the Gothic colours. `vivi apply` puts them in your home folder and swaps the colours, sizes and switches for yours.

## What's inside
| Folder | What it does | Settings |
|---|---|---|
| `home/.claude/` | Theme, status line, alerts, `/latest`, and the small add-ons ("mods") in `my-mods/` | `[claude]`, `[sounds]` |
| `home/.config/kitty/` | Terminal window, tabs, splits, drop-down, picture tray | `[terminal]`, `[tabs]` |
| `shell/bashrc-snippet.sh` | Nicer `ls` and `cat`, prompt, `cc` to open Claude | `[shell]` |
| `home/.config/gtk-*`, `home/.local/share/themes/` | Colours for apps and the top bar | `[desktop]` |
| `home/.local/share/icons/` | Bibata mouse pointer (coloured folders are made on your computer, from Papirus) | `[desktop]` |
| `home/.local/share/gnome-shell/extensions/` | GNOME add-ons: Tiling Shell, and the small `@vivi` ones | `[desktop]`, `[typing]` |
| `firefox-chrome/` | Firefox colours | `[desktop] firefox` |
| `gnome/extensions.dconf` | Starting layouts for Tiling Shell and blur, loaded once | `[desktop]` |
| `system/plymouth/` | Red hexagon start-up screen: `vivi boot-screen` | |

## kitty tabs
- Each tab shows an icon for what the session is about, picked from words in its title. Gold icon = Claude is working.
- Close with ✕ or middle-click, drag to reorder, **+** for a new tab, double-click to rename.
- Add your own icons under `[tabs.icons]` in your settings file.
- kitty has no close button of its own: `tab_bar.py` hooks into kitty's internals (made for 0.51.1), so a kitty update may break ✕. Middle-click is built in.
- The `ignore-tab-drags@vivi` extension stops Tiling Shell popping up while you drag a tab.

## Drop-down terminal
- Super+T or the top-bar button slides a terminal down (`quick-terminal@vivi`, settings in `~/.config/kitty/quick-access-terminal.conf`).
- The picture icon in Claude's prompt box slides up a tray of recent screenshots, downloads, copied images and copied text (`picture-button` mod draws it, kitty `tab_bar.py` catches the click, `pictures.py` is the tray). Needs ImageMagick (`magick`). Picking a text pastes the words themselves. All / Text / Pics at the top (or Tab) filters the tray. The `quick-terminal@vivi` add-on saves what you copy in `~/.cache/picture-tray/copied`, on this computer only: the last 40 pictures and 40 texts, texts for 7 days. Anything a password manager marks as secret is skipped.
- Jump back to anything you asked (`prompt-list` mod): a ☰ list button and two small arrows above the typing box, or Ctrl+Shift+Up for the top of the prompt you just sent (again for the one above) and Ctrl+Shift+Down for the next (Ctrl+Up and Ctrl+Down work too). The buttons are only drawn by the mod; kitty `tab_bar.py` catches the click and presses the key. Alt+Up or `/prompts` opens a searchable list. Haiku writes the short titles. Needs `jq`.
- Files named in a reply are underlined and open with one click, and so do web links (`file-cards` mod; Claude Code alone wants Ctrl held). A sound gets a player under the reply: click ▶ to play or pause, or anywhere on its shape to start there. A picture is shown in the chat; click it to open it large. Small copies are kept in `~/.cache/file-cards` for 30 days (`scripts/file-card.py`). Needs `ffmpeg` and ImageMagick. Pictures need kitty or another terminal that can draw them.
- Claude shows widgets by itself when they beat long text (`widgets` mod): cards to compare, steps to tick, choices, quizzes, charts, drawings and short animations, in your theme's colours. Clicking an option sends it to Claude; ticks and quiz answers stay on your computer. Only a short hint in `~/.claude/CLAUDE.md` is always loaded, the rest when a widget is first needed. `scripts/widget-draw.py` makes the pictures without going online and keeps them in `~/.cache/widgets` for 30 days; drawings worth keeping live in `~/.local/share/vivi-widgets`. Needs librsvg and cairo for Python. Pictures need kitty or Ghostty. Switch off: `widgets = false`.
- Right-click the `+` to split: a second kitty window with its own tabs opens beside this one (`tab_bar.py`, `split.py`; placed by the `quick-terminal@vivi` GNOME add-on; tab name length in `tabs.conf`).
- Finished chats and questions show a small card you can reply from, only when you're not looking at that chat (`chat-cards` mod, `scripts/chat-card.py`; needs python3-gobject and GTK 3). Chats Claude starts itself (tests, helpers, `claude -p`) never alert or show a card.
- The `@vivi` extensions are marked for GNOME 50; on another version, edit `shell-version` in their `metadata.json`.

## Typing help
- Super+F fixes typos with Claude Haiku in the text box you are in, or just in the selected text. `fixit.service` keeps Claude ready (`~/.local/bin/fixit --serve`), the `fix-it@vivi` GNOME add-on copies and pastes. Without the add-on it needs a selection and pastes through Espanso (installed separately). Wording rules: `~/.local/share/fixit/prompt.txt`.
- Espanso opens a small rainbow window for a split second every time it starts (to ask which keys are held down). The `hide-espanso-flash@vivi` GNOME add-on keeps it out of sight.
- Sundays at 11:00 (or at next start-up) Claude Sonnet reads the last 30 days of messages typed to Claude Code and adds common typos to Espanso's `my-words.yml` (`~/.local/bin/weekly-typos`). Log: `~/.local/share/autocorrect/weekly.log`. Trial run: `weekly-typos --try`. Undo one: `weekly-typos --forget WORD`. Needs Espanso, `hunspell`, and `never-fix.txt` and `word-frequency.txt` in `~/.local/share/autocorrect/` (not in this repo).

## Screens: laptop position and size
- Super+Ctrl+←/→/↑/↓ tells GNOME the laptop is left of, right of, above or below the external monitor.
- Super+Ctrl+= / - makes everything on the laptop screen bigger or smaller, Super+Ctrl+0 goes back to 100%. The external monitor is never resized.
- Both run `~/.local/bin/screens`. Works with the laptop alone or any single monitor. Test without applying: `screens left --check`.
- When the two screens differ in size, part of the shared edge has nothing beside it and the mouse gets stuck there. The `screen-edge-slide@vivi` add-on moves it to the nearest spot on the other screen after a small push (`PUSH` in its `extension.js`).
- Changes are temporary on purpose (GNOME asks "Keep changes?" for permanent ones), so press again if replugging or a restart resets them.

## Notification sounds
- Claude Code plays a cathedral bell and shows a desktop pop-up: one deep toll when **done**, two higher tolls when **waiting** for you.
- Sounds: `~/.local/share/sounds/claude/bell-{done,waiting}.wav`, played by `~/.claude/scripts/notify.sh` (needs `paplay`, `notify-send`, `jq`).
- Wired in `settings.json`: Stop (done), PermissionRequest (instant "needs you"), Notification (backup for other prompts, about 6s late by design; the 60s idle reminder is left out).
- Alerts are sent through kitty, so clicking one jumps to the tab it came from. Outside kitty it falls back to `notify-send`.
- Prefer something else? `vivi set sounds.claude jazz`, or give a folder with your own `done.wav` and `waiting.wav`.
- Claude Code's own built-in alert is off (`preferredNotifChannel`), so you don't get two.

## Images
- Claude Code shows pasted images inline in kitty. Codex works differently: see [`../codex/`](../codex/).

Not included on purpose: chat history, memory, logins.
