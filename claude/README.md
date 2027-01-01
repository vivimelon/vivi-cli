# vivi-cli / claude: setup built with Claude Code

> **This folder is the Claude Code setup only.** Everything here was set up from Claude Code sessions: Claude's own config plus the terminal and desktop it runs in. Codex's matching setup is in [`../codex/`](../codex/), Grok's in [`../grok/`](../grok/).

kitty + Claude Code + Gothic GNOME desktop.

Dark plum/crimson "Gothic" terminal and Claude Code, plus matching GNOME desktop bits. Built on Fedora 44 GNOME (Wayland).

## Quick start (any machine, or ask any agent to "install this repo")
```bash
git clone https://github.com/vivimelon/vivi-cli ~/vivi-cli && ~/vivi-cli/claude/install.sh --system
```
The script copies files into `~`, backs up anything it replaces, and never touches your wallpaper or secrets.

## What `--system` adds
Packages (starship, eza, bat, fzf, jq, fastfetch, btop, Papirus, User Themes, Blur my Shell) and the hexagon_red boot screen. Without the flag, nothing needs sudo.

## What's inside
| Path | What it does |
|---|---|
| `home/.claude/` | Gothic theme, two-row status line, bell sound on done/waiting, `/latest` command, red-prompts mod, gothic-look mod (colours + ASCII roses for the Claude desktop app), answer-style CLAUDE.md |
| `home/.config/` | kitty (font 15, Chrome-like tabs, drop-down terminal), starship prompt, fastfetch, btop theme, GTK colours, kitty as default terminal |
| `home/.local/share/` | Gothic GNOME shell theme, bell sound theme, Claude notification bells |
| `firefox-chrome/` | Firefox userChrome/userContent |
| `shell/bashrc-snippet.sh` | eza/bat/fzf/starship aliases, `cc` to open Claude, and no "Trust this folder?" question (`~/.local/bin/trust-folders`) |
| `home/.local/share/icons/` | Bibata cursor, Papirus-Dark-Carmine icons (links into Papirus, so install the package) |
| `home/.local/share/fonts/` | Noto Symbols 2 (the installer downloads JetBrainsMono Nerd Font) |
| `home/.local/share/gnome-shell/extensions/` | Tiling Shell, Quick Terminal (top-bar button), Ignore Tab Drags, Screen Edge Slide |
| `gnome/` | Extension settings (blur, tiling layouts, user theme), Ctrl+Alt+T → kitty, Super+T → drop-down terminal, Super+Ctrl+arrows → laptop position, Super+Ctrl+=/-/0 → size, pre-rice settings for undo |
| `system/plymouth/hexagon_red/` | Boot screen (adi1090x community theme) |
| `extras/` | Organ and jazz notification sounds |
| `docs/TERMINAL-HANDOVER.md` | Full original step-by-step guide |

## After install
- Log out/in (top bar theme, blur, Tiling Shell).
- `/latest` attaches your newest screenshot.

## kitty tabs
- Each tab shows an icon for what the session is about, picked from words in its title. Gold icon = Claude is working.
- Close with ✕ or middle-click, drag to reorder, **+** for a new tab, double-click to rename.
- Change icons in the `TOPICS` list at the top of `~/.config/kitty/tab_bar.py`, then press Ctrl+Shift+F5.
- kitty has no close button of its own: `tab_bar.py` hooks into kitty's internals (made for 0.51.1), so a kitty update may break ✕. Middle-click is built in.
- The `ignore-tab-drags@vivi` extension stops Tiling Shell popping up while you drag a tab.

## Drop-down terminal
- Super+T or the top-bar button slides a terminal down (`quick-terminal@vivi`, settings in `~/.config/kitty/quick-access-terminal.conf`).
- Super+F fixes typos with Claude Haiku in the text box you are in, or just in the selected text. `fixit.service` keeps Claude warm (`~/.local/bin/fixit --serve`; turn on with `systemctl --user enable --now fixit`), the `fix-it@vivi` GNOME add-on copies and pastes. Without the add-on it needs a selection and pastes through Espanso (installed separately). Wording rules: `~/.local/share/fixit/prompt.txt`.
- Espanso opens a small rainbow window for a split second every time it starts (to ask which keys are held down). The `hide-espanso-flash@vivi` GNOME add-on keeps it out of sight.
- Sundays at 11:00 (or at next start-up) Claude Sonnet reads the last 30 days of messages typed to Claude Code and adds common typos to Espanso's `my-words.yml` (`~/.local/bin/weekly-typos`; turn on with `systemctl --user enable --now weekly-typos.timer`). Log: `~/.local/share/autocorrect/weekly.log`. Trial run: `weekly-typos --try`. Undo one: `weekly-typos --forget WORD`. Needs Espanso, `hunspell`, and `never-fix.txt` and `word-frequency.txt` in `~/.local/share/autocorrect/` (not in this repo).
- The picture icon in Claude's prompt box slides up a tray of recent screenshots, downloads, copied images and copied text (`picture-button` mod draws it, kitty `tab_bar.py` catches the click, `pictures.py` is the tray). Needs ImageMagick (`magick`). Picking a text pastes the words themselves. All / Text / Pics at the top (or Tab) filters the tray. The `quick-terminal@vivi` add-on saves what you copy in `~/.cache/picture-tray/copied`, on this computer only: the last 40 pictures and 40 texts, texts for 7 days. Anything a password manager marks as secret is skipped.
- Jump back to anything you asked (`prompt-list` mod): a ☰ list button and two small arrows above the typing box, or Ctrl+Up for the top of the prompt you just sent (again for the one above) and Ctrl+Down for the next. The buttons are only drawn by the mod; kitty `tab_bar.py` catches the click and presses the key. Alt+Up or `/prompts` opens a searchable list. Haiku writes the short titles. Needs `jq`.
- Right-click the `+` to split: a second kitty window with its own tabs opens beside this one (`tab_bar.py`, `split.py`; placed by the `quick-terminal@vivi` GNOME add-on; tab name length in `tabs.conf`).
- Finished chats and questions show a small card you can reply from, only when you're not looking at that chat (`chat-cards` mod, `scripts/chat-card.py`; needs python3-gobject and GTK 3). Chats Claude starts itself (tests, helpers, `claude -p`) never alert or show a card.
- The `@vivi` extensions are marked for GNOME 50; on another version, edit `shell-version` in their `metadata.json`.

## Screens: laptop position and size
- Super+Ctrl+←/→/↑/↓ tells GNOME the laptop is left of, right of, above or below the external monitor.
- Super+Ctrl+= / - makes everything on the laptop screen bigger or smaller, Super+Ctrl+0 goes back to 100%. The external monitor is never resized.
- Both run `~/.local/bin/screens`. Works with the laptop alone or any single monitor. Test without applying: `screens left --check`.
- When the two screens differ in size, part of the shared edge has nothing beside it and the mouse gets stuck there. The `screen-edge-slide@vivi` add-on moves it to the nearest spot on the other screen after a small push (`PUSH` in its `extension.js`).
- Changes are temporary on purpose (GNOME asks "Keep changes?" for permanent ones), so press again if replugging or a restart resets them.

## Notification sounds
- Claude Code plays a cathedral bell and show a desktop pop-up: one deep toll when **done**, two higher tolls when **waiting** for you.
- Sounds: `~/.local/share/sounds/claude/bell-{done,waiting}.wav`, played by `~/.claude/scripts/notify.sh` (needs `paplay`, `notify-send`, `jq`).
- Wired in `settings.json`: Stop (done), PermissionRequest (instant "needs you"), Notification (backup for other prompts, about 6s late by design; the 60s idle reminder is left out).
- Alerts are sent through kitty, so clicking one jumps to the tab it came from. Outside kitty it falls back to `notify-send`.
- Prefer organ or jazz? Copy `extras/sounds/organ-*.wav` (or `jazz-*`) into `~/.local/share/sounds/claude/` and change `bell-` to `organ-` in notify.sh.
- Claude Code's own built-in alert is off (`preferredNotifChannel`), so you don't get two.

## Images
- Claude Code shows pasted images inline in kitty. Codex works differently: see [`../codex/`](../codex/).

Not included on purpose: chat history, memory, logins.
