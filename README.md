# vivi-cli

A terminal and AI assistant setup you can make your own: themes, tabs that show what Claude is doing, sounds, a status line, and matching desktop colours. One settings file, one guided setup, and everything can be undone.

![The guided setup in four themes](docs/setup.png)

## Start
```bash
git clone https://github.com/vivimelon/vivi-cli ~/vivi-cli && ~/vivi-cli/install.sh
```
The guided setup opens. Pick things with the arrow keys or the mouse and watch the preview change. **Nothing on your computer changes until the last step.**

You need Linux and Python 3.11 or newer. The terminal part works on any desktop; the desktop part needs GNOME (the small add-ons are made for GNOME 50). Missing programs are listed, and installed only if you say yes. Tried on clean Fedora 44, Ubuntu 24.04 and Arch. Ubuntu 24.04 has no `fastfetch`, and its ImageMagick is too old for the picture tray.

## Say hello
Type `vivi-cli` to see your setup at a glance. It stops as soon as you start typing.

![A capybara eating a watermelon next to a summary of the setup](docs/hello.gif)

**Use your own picture:** pictures are plain text files. Copy [`art/capybara.txt`](art/capybara.txt) to `~/.config/vivi-cli/art/my-art.txt` (how it works is explained at the top), or use any drawing made of letters:
```bash
vivi set greeting.art my-art        # or: capybara, watermelon, none, ~/some-file.txt
vivi set greeting.seconds 0         # a still picture
```

## Change it later
| You want to… | Type |
|---|---|
| Click through the setup again | `vivi setup` |
| Edit the settings file | `vivi edit` |
| Change one thing | `vivi set look.theme nord` |
| See your setup at a glance | `vivi-cli` |
| See the themes | `vivi themes` |
| Take back the last change | `vivi undo` |
| Check if something is missing | `vivi doctor` |
| Take everything out | `vivi uninstall` |

## The settings file
Everything is in `~/.config/vivi-cli/config.toml`, and every line says what it does:
```toml
[look]
theme = "gothic"            # see them all with: vivi themes
accent = ""                 # your own main colour, like "#FF8800". "" = the theme's own

[terminal]
font_size = 13              # bigger number, bigger letters

[sounds]
claude = "bell"             # "bell", "organ", "jazz", "violin", "none", or a folder of yours
```
Save, then run `vivi apply`. A typo is explained in plain words, and nothing changes until it's fixed. See every setting in [`config.default.toml`](config.default.toml).

**Ready-made setups:** `vivi setup --preset minimal`, `everything`, or `vivi` (the setup this project started from). They're short files in [`presets/`](presets/). Add `--yes` to skip the questions.

## Make your own theme
Copy any file from [`themes/`](themes/) to `~/.config/vivi-cli/themes/my-theme.toml`, change the 13 colours, then `vivi set look.theme my-theme`. The terminal, Claude, Codex, the prompt, GNOME and Firefox all follow.

## Is it safe?
- Files it replaces are kept. `vivi undo` takes back the last change, `vivi uninstall` puts the old files back.
- In files you also edit yourself (`.bashrc`, `CLAUDE.md`, Claude's and Codex's settings) it only changes its own lines.
- Changed one of its files by hand? Your version is saved before it's replaced, and you're told where.
- Your wallpaper, logins, chats and keys are never touched.
- Want to look first? `vivi apply --dry-run`

## For people changing the code
| Path | What it is |
|---|---|
| `config.default.toml` | Every setting, its default and its explanation |
| `themes/`, `presets/`, `art/` | Colours, ready-made setups and pictures |
| `vivi_cli/wizard.py` | The guided setup. A new question is one more `Row` or `Step` |
| `vivi_cli/plan.py` | Turns settings into files and desktop settings. A new feature goes here |
| `vivi_cli/apply.py` | Writes, undoes and uninstalls |
| `vivi_cli/greeting.py` | What `vivi-cli` shows |
| `vivi_cli/theme.py` | Swaps the Gothic colours in the files for another theme's |
| [`claude/`](claude/), [`codex/`](codex/), [`grok/`](grok/) | The files themselves, one folder per assistant. Real files in Gothic colours, no placeholders |
| `tests/run.sh` | All tests, in pretend home folders (about 20 seconds) |

Rule: **don't mix assistants.** Put a change in the folder of the assistant it belongs to.

## Made with
[kitty](https://sw.kovidgoyal.net/kitty/), [Starship](https://starship.rs), [Tiling Shell](https://github.com/domferr/tilingshell), [Blur my Shell](https://github.com/aunetx/blur-my-shell), [Bibata](https://github.com/ful1e5/Bibata_Cursor), [Papirus](https://github.com/PapirusDevelopmentTeam/papirus-icon-theme), [adi1090x's boot screens](https://github.com/adi1090x/plymouth-themes), and the colours of Tokyo Night, Catppuccin, Nord, Gruvbox, Rosé Pine and Dracula.
