"""Works out what a settings file means: which files, edits and desktop settings. Changes nothing itself."""
import importlib.util
import json
import os
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

from . import config, theme
from .config import ROOT

CLAUDE, CODEX = ROOT / 'claude/home', ROOT / 'codex/home'
TEXT = {'.conf', '.css', '.json', '.jsonc', '.js', '.ts', '.tsx', '.py', '.sh', '.toml', '.theme', '.tmTheme', '.md', '.txt', '.yml', '.service', '.timer', ''}
# Never recoloured: other people's code, and files whose colours aren't the theme's
KEEP_COLOURS = ('tilingshell@', 'icons/', 'make-colors.js', '/tools/', '.test.ts')
SHELL_EXT = '.local/share/gnome-shell/extensions'
MEDIA_KEYS = '/org/gnome/settings-daemon/plugins/media-keys/custom-keybindings'
IFACE = '/org/gnome/desktop/interface'

ANSWERS = {
    'default': '',
    'short': "## How to answer me\n\n- Lead with the answer or result in one line, then details. Use short bullets over "
             "paragraphs, and keep it brief: I'll ask for more if I need it.\n",
    'teach': "## How to answer me\n\n- Use plain, simple language. When a technical word is needed, explain it in a few words.\n"
             "- Say why, not just what, so I learn as we go. Use a small real example when it helps.\n",
}


WIDGETS = ('## Widgets\n\n'
           'When the `mcp__widgets__show` tool is available, use it without being asked whenever seeing beats reading: comparing options (instead of a table), '
           'a list to tick off (packing, to-dos, steps to follow), numbers worth a chart, a choice for me to make, a quiz, or how something works (a drawing or short animation). Load it with ToolSearch first. '
           'It replaces the text, so don\'t repeat it. At most one per reply. Short answers, code, work reports and ordinary talk stay plain text.\n')


@dataclass
class Plan:
    files: dict = field(default_factory=dict)       # path -> (bytes, mode), or ('link', target)
    edits: dict = field(default_factory=dict)       # path -> function(current text) -> new text; always run
    dconf: dict = field(default_factory=dict)       # GNOME setting -> value
    dconf_once: dict = field(default_factory=dict)  # extension -> settings loaded only when it is first switched on
    extensions: list = field(default_factory=list)  # GNOME add-ons to switch on
    shortcuts: list = field(default_factory=list)   # (id, name, command, keys)
    services: list = field(default_factory=list)    # systemd user services
    theirs: list = field(default_factory=list)      # folders to skip if they were there before vivi-cli
    notes: list = field(default_factory=list)       # things to tell the person
    trust: bool = False
    desktop: bool = False


def has_gnome():
    forced = os.environ.get('VIVI_DESKTOP')
    if forced is not None:
        return forced == '1'
    return 'GNOME' in os.environ.get('XDG_CURRENT_DESKTOP', '').upper() and bool(shutil.which('dconf'))


def extension_installed(uuid, home):
    return any((d / uuid / 'metadata.json').exists() for d in
               (home / SHELL_EXT, Path('/usr/share/gnome-shell/extensions'), Path('/usr/local/share/gnome-shell/extensions')))


def build(cfg, home=None):
    home = home or Path.home()
    p = Plan()
    look, agents, term, tabs, sh, cl, desk, typing = (cfg[s] for s in (
        'look', 'agents', 'terminal', 'tabs', 'shell', 'claude', 'desktop', 'typing'))
    th = theme.load(look['theme'], look['accent'])
    paint = theme.Recolour(th)
    claude, codex, kitty = agents['claude'], agents['codex'], term['enabled']
    gnome = p.desktop = has_gnome()

    def render(path, *subs):
        data = path.read_bytes()
        if path.suffix in TEXT and not any(k in str(path) for k in KEEP_COLOURS):
            text = data.decode()
            if path.name == 'starship.toml':  # it also holds other people's palettes: only touch ours
                head, mark, ours = text.partition('[palettes.gothic]')
                text = head + mark + paint.text(ours)
            else:
                text = paint.text(text, whole_line=path.suffix == '.py')
            for pattern, new in subs:
                text, n = re.subn(pattern, lambda m: new, text, flags=re.M)
                if not n:
                    raise AssertionError(f'{path}: nothing matches {pattern}')
            data = text.encode()
        return data

    def put(rel, *subs, root=CLAUDE, to=None):
        """Install a file, or everything in a folder, at the same place in the home folder."""
        src = root / rel
        for f in sorted(src.rglob('*')) if src.is_dir() else [src]:
            if f.is_dir() and not f.is_symlink() or '__pycache__' in f.parts or '.claude-plugin/types' in str(f):
                continue
            inside = f.relative_to(src) if src.is_dir() else None
            dest = home / (to or rel) / inside if inside else home / (to or rel)
            if f.is_symlink():
                p.files[dest] = ('link', os.readlink(f))
            else:
                p.files[dest] = (render(f, *subs), 0o755 if os.access(f, os.X_OK) else 0o644)

    yes = {True: 'yes', False: 'no'}
    mods = []

    p.files[home / '.local/bin/vivi-cli'] = ('link', str(ROOT / 'vivi'))

    # ── Terminal ──
    if kitty:
        conf = [(r'^font_family .*$', f'font_family      family="{term["font"]}" style=Medium'),
                (r'^font_size .*$', f'font_size        {float(term["font_size"])}'),
                (r'^background_opacity .*$', f'background_opacity   {float(term["opacity"])}'),
                (r'^cursor_shape .*$', f'cursor_shape          {term["cursor"]}')]
        put('.config/kitty/kitty.conf', *conf)
        if term['extra'].strip():
            path = home / '.config/kitty/kitty.conf'
            p.files[path] = (p.files[path][0] + f'\n# Your own lines (extra in config.toml)\n{term["extra"].strip()}\n'.encode(), 0o644)
        for f in ('tab_bar.py', 'split.py', 'next_attention.py', 'window_title_bar.py'):
            put(f'.config/kitty/{f}')
        text = (CLAUDE / '.config/kitty/tabs.conf').read_text()
        for key, value in tabs.items():
            if key != 'icons':
                value = yes[value] if isinstance(value, bool) else str(value)
                text = re.sub(rf'^({key} +)\S+( *)', lambda m: m[1] + value + ' ' * max(1, len(m[0]) - len(m[1]) - len(value)), text, flags=re.M)
        text += ''.join(f'topic {code} {words}\n' for code, words in tabs['icons'].items())
        p.files[home / '.config/kitty/tabs.conf'] = (text.encode(), 0o644)
        put('.local/share/fonts/NotoSymbols2')
        p.theirs.append(home / '.local/share/fonts/NotoSymbols2')
        if term['default_terminal']:
            put('.config/xdg-terminals.list')
        if term['dropdown']:
            put('.config/kitty/quick-access-terminal.conf')
            put('.local/bin/quick-terminal')
        if term['picture_tray']:
            put('.config/kitty/pictures.py')
            if claude:
                mods.append('picture-button')
        if gnome and (term['dropdown'] or term['picture_tray'] or tabs['split_buttons']):
            p.extensions.append('quick-terminal@vivi')

    # ── Shell ──
    shell = shell_file(cfg, th)
    rc_line = ('# >>> vivi-cli >>>\n[ -r ~/.config/vivi-cli/shell.sh ] && . ~/.config/vivi-cli/shell.sh\n# <<< vivi-cli <<<\n')
    if shell:
        p.files[home / '.config/vivi-cli/shell.sh'] = (shell.encode(), 0o644)
    old = (ROOT / 'claude/shell/bashrc-snippet.sh').read_text()
    login_shell = Path(os.environ.get('SHELL', 'bash')).name
    for name in ('.bashrc', '.zshrc'):
        wanted = rc_line if shell and (name == '.bashrc' or login_shell == 'zsh' or (home / name).exists()) else ''
        p.edits[home / name] = lambda text, w=wanted: shell_line(text, w, old)
    if shell and login_shell not in ('bash', 'zsh'):
        p.notes.append(f'Your shell is {login_shell}. The prompt and shortcuts are written for bash and zsh, so they only work there.')
    if sh['prompt']:
        put('.config/starship.toml')

    # ── Claude Code ──
    if claude:
        put('.claude/themes/gothic.json', (r'"name": "Gothic"', f'"name": {json.dumps(th.name, ensure_ascii=False)}'),
            (r'"base": "dark"', f'"base": "{th.mode}"'), to=f'.claude/themes/{th.slug}.json')
        if cl['status_line']:
            put('.claude/scripts/statusline.sh')
        if cl['latest_command']:
            put('.claude/commands/latest.md')
        if cl['coloured_messages']:
            mods.append('red-prompts')
        if cl['chat_cards']:
            mods.append('chat-cards')
            put('.claude/scripts/chat-card.py')
        if cl['prompt_list']:
            mods.append('prompt-list')
        if cl['file_cards']:
            mods.append('file-cards')
            put('.claude/scripts/file-card.py')
        if cl['widgets']:
            mods.append('widgets')
            put('.claude/scripts/widget-draw.py')
            p.files[home / '.claude/scripts/widget-theme.json'] = (json.dumps(theme.for_widgets(th), indent=1).encode() + b'\n', 0o644)
        if cl['desktop_app_look']:
            if th.dark:
                mods.append('gothic-look')
            else:
                p.notes.append('The Claude desktop app look only works with dark themes, so it is left out.')
        notify_script(p, put, home, '.claude/scripts/notify.sh', CLAUDE, 'bell', cfg['sounds']['claude'], '.local/share/sounds/claude')
        if not cl['ask_to_trust_folders']:
            put('.local/bin/trust-folders')
            p.trust = True
    order = ('red-prompts', 'gothic-look', 'picture-button', 'chat-cards', 'prompt-list', 'file-cards', 'widgets')
    mods = sorted(mods, key=order.index)
    for mod in mods:
        put(f'.claude/my-mods/{mod}')
    p.edits[home / '.claude/settings.json'] = lambda text: claude_settings(text, cfg, th, mods, home)
    answers = ANSWERS.get(agents['answers'], f'## How to answer me\n\n{agents["answers"].strip()}\n')
    p.edits[home / '.claude/CLAUDE.md'] = lambda text: block(
        block(text, 'vivi-cli:answers', answers if claude else '', ANSWERS.values()), 'vivi-cli:widgets', WIDGETS if claude and cl['widgets'] else '')

    # ── Codex and Grok ──
    if codex:
        put('.codex/themes/gothic.tmTheme', root=CODEX, to=f'.codex/themes/{th.slug}.tmTheme')
        put('.codex/scripts/gothic-statusline.py', root=CODEX)
        put('.codex/hooks.json', root=CODEX)
        put('.codex/skills/latest', root=CODEX)
        notify_script(p, put, home, '.codex/scripts/notify.sh', CODEX, 'violin', cfg['sounds']['codex'], '.local/share/sounds/codex')
        p.notes.append('Codex: restart it, then approve the sound hooks once when it asks.')
    p.edits[home / '.codex/config.toml'] = lambda text: codex_settings(text, codex, th, home)
    preview = re.search(r'<!-- vivi-image-preview:start -->\n(.*?)<!-- vivi-image-preview:end -->',
                        (CODEX / '.codex/AGENTS.md').read_text(), re.S)[1]
    p.edits[home / '.codex/AGENTS.md'] = lambda text: block(
        block(text, 'vivi-cli:answers', answers if codex else '', ANSWERS.values()), 'vivi-image-preview', preview if codex else '')
    if agents['grok']:
        put('statusline.sh', root=ROOT / 'grok', to='.grok/statusline.sh')

    # ── Desktop ──
    if desk['system_info']:
        put('.config/btop/themes/gothic.theme', to=f'.config/btop/themes/{th.slug}.theme')
        put('.config/fastfetch')
        p.edits[home / '.config/btop/btop.conf'] = lambda text: re.sub(r'(?m)^color_theme = .*$', f'color_theme = "{th.slug}"', text)
    if desk['firefox']:
        profiles = [d for base in ('.mozilla/firefox', '.config/mozilla/firefox') for d in (home / base).glob('*.default*') if (d / 'prefs.js').exists()]
        for d in profiles:
            for css in ('userChrome.css', 'userContent.css'):
                p.files[d / 'chrome' / css] = (render(ROOT / 'claude/firefox-chrome' / css), 0o644)
            pref = 'user_pref("toolkit.legacyUserProfileCustomizations.stylesheets", true);\n'
            p.edits[d / 'user.js'] = lambda text: text if 'legacyUserProfileCustomizations' in text else text + pref
        if not profiles:
            p.notes.append('Firefox: no profile found. Open Firefox once, then run: vivi apply')
    if gnome:
        desktop(p, cfg, th, put, home)
    elif any(desk[k] for k in ('colours', 'folder_icons', 'cursor', 'alert_sounds', 'tiling', 'blur', 'screens')) or typing['fix_it_key']:
        p.notes.append('This computer does not run GNOME, so the [desktop] and [typing] settings are skipped.')
    return p


def notify_script(p, put, home, rel, root, built_in, pack, folder):
    files = config.sound_files(pack)
    name = pack if pack in config.sound_packs() else 'custom'
    put(rel, (rf'sound={built_in}-', f'sound={name}-'), root=root)
    for kind, src in files.items():
        p.files[home / folder / f'{name}-{kind}.wav'] = (src.read_bytes(), 0o644)


def desktop(p, cfg, th, put, home):
    desk, typing, keys = cfg['desktop'], cfg['typing'], cfg['shortcuts']
    bin_ = home / '.local/bin'

    def add_on(uuid, package=None):
        if package and not extension_installed(uuid, home):
            p.notes.append(f'{package} is not installed. Run: vivi tools')
        else:
            p.extensions.append(uuid)

    def shortcut(key, name, command):
        if keys[key]:
            p.shortcuts.append((key, name, str(command), config.accelerator(keys[key])))

    if cfg['terminal']['enabled']:
        add_on('ignore-tab-drags@vivi')
        kitty = bin_ / 'kitty'
        shortcut('open_terminal', 'Open Terminal (kitty)', kitty if kitty.exists() else shutil.which('kitty') or kitty)
        if cfg['terminal']['dropdown']:
            shortcut('dropdown_terminal', 'Drop-down terminal', bin_ / 'quick-terminal')
    if desk['colours']:
        put('.config/gtk-3.0/gtk.css')
        put('.config/gtk-4.0/gtk.css')
        put('.local/share/themes/Gothic', *([] if th.dark else [(r'gnome-shell-dark\.css', 'gnome-shell-light.css')]),
            to=f'.local/share/themes/{th.name}')
        p.dconf[f'{IFACE}/color-scheme'] = f"'prefer-{th.mode}'"
        p.dconf[f'{IFACE}/accent-color'] = f"'{theme.gnome_accent(th['accent'])}'"
        uuid = 'user-theme@gnome-shell-extensions.gcampax.github.com'
        add_on(uuid, 'User Themes (for the top bar colours)')
        if uuid in p.extensions:
            p.dconf['/org/gnome/shell/extensions/user-theme/name'] = f"'{th.name}'"
    if desk['folder_icons']:
        folder_icons(p, th, home)
    if desk['cursor']:
        put('.local/share/icons/Bibata-Modern-Classic')
        p.theirs.append(home / '.local/share/icons/Bibata-Modern-Classic')
        p.dconf[f'{IFACE}/cursor-theme'] = "'Bibata-Modern-Classic'"
    if desk['alert_sounds']:
        put('.local/share/sounds/gothic')
        p.dconf['/org/gnome/desktop/sound/theme-name'] = "'gothic'"
    if desk['tiling']:
        uuid = 'tilingshell@ferrarodomenico.com'
        put(f'{SHELL_EXT}/{uuid}')
        p.theirs.append(home / SHELL_EXT / uuid)
        add_on(uuid)
        p.dconf_once[uuid] = 'tilingshell'
    if desk['blur']:
        add_on('blur-my-shell@aunetx', 'Blur my Shell')
        p.dconf_once['blur-my-shell@aunetx'] = 'blur-my-shell'
    if desk['screens']:
        put('.local/bin/screens')
        add_on('screen-edge-slide@vivi')
        for key, name, arg in (('laptop_left', 'Laptop is left of the monitor', 'left'), ('laptop_right', 'Laptop is right of the monitor', 'right'),
                               ('laptop_above', 'Laptop is above the monitor', 'above'), ('laptop_below', 'Laptop is below the monitor', 'below'),
                               ('screen_bigger', 'Laptop screen: everything bigger', 'bigger'),
                               ('screen_smaller', 'Laptop screen: everything smaller', 'smaller'),
                               ('screen_normal', 'Laptop screen: normal size', 'normal')):
            shortcut(key, name, f'{bin_}/screens {arg}')
    if typing['fix_it_key']:
        for rel in ('.local/bin/fixit', '.local/share/fixit', '.config/systemd/user/fixit.service'):
            put(rel)
        if shutil.which('espanso') or (home / '.config/espanso').exists():
            put('.config/espanso/match/fixit.yml')
        add_on('fix-it@vivi')
        p.services.append('fixit.service')
        shortcut('fix_typos', 'Fix typos in selected text', bin_ / 'fixit')
    if typing['hide_espanso_flash']:
        add_on('hide-espanso-flash@vivi')
    if typing['weekly_typos']:
        for rel in ('.local/bin/weekly-typos', '.config/systemd/user/weekly-typos.service', '.config/systemd/user/weekly-typos.timer'):
            put(rel)
        if (home / '.local/share/autocorrect/never-fix.txt').exists():
            p.services.append('weekly-typos.timer')
        else:
            p.notes.append('Weekly typos needs Espanso and two word lists first: see claude/README.md, "Typing help".')
    for uuid in p.extensions:
        if uuid.endswith('@vivi'):
            put(f'{SHELL_EXT}/{uuid}')


def folder_icons(p, th, home):
    """An icon theme that is Papirus with folders in one colour. Only links, so it stays tiny."""
    system = Path('/usr/share/icons/Papirus')
    colour = th.folders if list(system.glob(f'48x48/places/folder-{th.folders}.svg')) else 'blue'
    if not system.exists():
        p.notes.append('Papirus icons are not installed. Run: vivi tools')
        return
    base = 'Papirus-Dark' if th.dark else 'Papirus-Light'
    name = f'{base}-{colour.capitalize()}'
    root, sizes = home / '.local/share/icons' / name, ('16x16', '22x22', '24x24', '32x32', '48x48', '64x64', '96x96', '128x128')
    for size in sizes:
        for f in (system / size / 'places').glob(f'folder-{colour}*.svg'):
            rest = f.name.removeprefix(f'folder-{colour}')
            if rest[0] in '-.':
                p.files[root / size / 'places' / ('folder' + rest)] = ('link', str(f))
        for user in (system / size / 'places').glob(f'user-{colour}-*.svg'):
            p.files[root / size / 'places' / user.name.replace(f'-{colour}', '', 1)] = ('link', str(user))
    dirs = [f'{s}/places' for s in sizes]
    index = (f'[Icon Theme]\nName={name}\nComment={base} with {colour} folders (made by vivi-cli)\n'
             f'Inherits={base},Papirus,breeze{"-dark" if th.dark else ""},hicolor\nDirectories={",".join(dirs)}\n\n')
    index += '\n'.join(f'[{d}]\nContext=Places\nSize={d.split("x")[0]}\nScale=1\nType=Fixed\n' for d in dirs)
    p.files[root / 'index.theme'] = (index.encode(), 0o644)
    p.dconf[f'{IFACE}/icon-theme'] = f"'{name}'"


# ── Files people also edit themselves: change our part, leave the rest ──

def shell_file(cfg, th):
    sh, cl = cfg['shell'], cfg['claude']
    source = (ROOT / 'claude/shell/bashrc-snippet.sh').read_text()
    better, trust = re.search(r'(if command -v eza.*?\nfi\n.*?BAT_THEME[^\n]*\n)', source, re.S)[1], 'claude() { trust-folders 2>/dev/null; command claude "$@"; }'
    out = []
    if sh['better_commands']:
        out.append(better if th.dark else better.replace('Catppuccin Mocha', 'Catppuccin Latte'))
        out.append('command -v fzf >/dev/null && eval "$(fzf --"$_vivi_shell")"\n')
    if cfg['agents']['claude']:
        if sh['claude_shortcut']:
            out.append(f"# {sh['claude_shortcut']} opens Claude Code\nalias {sh['claude_shortcut']}='claude'\n")
        if not cl['ask_to_trust_folders']:
            assert trust in source
            out.append(f'# Never ask "Trust this folder?" (see ~/.local/bin/trust-folders)\n{trust}\n')
    if sh['prompt']:
        out.append('command -v starship >/dev/null && eval "$(starship init "$_vivi_shell")"\n')
    if not out:
        return ''
    return ('# Made by vivi-cli from ~/.config/vivi-cli/config.toml. Changes here are overwritten by: vivi apply\n'
            'case $PATH in *"$HOME/.local/bin"*) ;; *) export PATH="$HOME/.local/bin:$PATH" ;; esac\n'
            '_vivi_shell=bash; [ -n "${ZSH_VERSION:-}" ] && _vivi_shell=zsh\n' + ''.join(out) + 'unset _vivi_shell\n')


def shell_line(text, wanted, old_snippet):
    gap = '' if wanted else r'(?:(?<=\n)\n)?'  # taking it out? then the empty line we put above it too
    text, n = re.subn(gap + r'# >>> vivi-cli >>>\n.*?# <<< vivi-cli <<<\n', lambda m: wanted, text, count=1, flags=re.S)
    if n:
        return text
    for old in (old_snippet, *(re.sub(r'(?m)^# Never ask.*\nclaude\(\).*\n', '', old_snippet),)):
        if old in text:  # set up by the installer from before config.toml
            return text.replace(old, wanted, 1)
    if not wanted:
        return text
    return text + ('' if not text or text.endswith('\n') else '\n') + ('\n' if text else '') + wanted


def block(text, name, body, earlier=()):
    """Our own marked part of a notes file such as CLAUDE.md."""
    start, end = f'<!-- {name}:start -->', f'<!-- {name}:end -->'
    marked = re.compile(re.escape(start) + r'\n.*?' + re.escape(end) + r'\n?', re.S)
    found = marked.search(text)
    if not found:
        if body and body.strip() in text:
            return text  # already there, written by hand or by an older version
        for old in earlier:
            if old.strip():
                text = text.replace(old, '', 1)
    if not body:
        return re.sub(r'\n{3,}', '\n\n', marked.sub('', text)).strip('\n') + '\n' if found and marked.sub('', text).strip() else marked.sub('', text).strip('\n') if found else text
    new = f'{start}\n{body}{end}\n'
    if found:
        return text[:found.start()] + new + text[found.end():]
    return (text.rstrip('\n') + '\n\n' if text.strip() else '') + new


def claude_settings(text, cfg, th, mods, home):
    try:
        data = json.loads(text) if text.strip() else {}
    except json.JSONDecodeError as e:
        raise config.ConfigError(f'~/.claude/settings.json has a typo, so I left everything alone: {e}') from None
    before = json.dumps(data, sort_keys=True)
    on, cl = cfg['agents']['claude'], cfg['claude']
    ours = json.loads((CLAUDE / '.claude/settings.json').read_text())

    # Mods: keep any other folders in the list
    env = data.setdefault('env', {})
    root = str(home / '.claude/my-mods') + '/'
    mine = {root + d.name for d in (CLAUDE / '.claude/my-mods').iterdir()}
    now = [d for d in env.get('CLAUDE_CODE_PLUGIN_DIRS', '').split(':') if d]
    dirs = [root + m for m in mods] + [d for d in now if d not in mine]
    env['CLAUDE_CODE_PLUGIN_DIRS'] = ':'.join(dirs)
    if not dirs:
        del env['CLAUDE_CODE_PLUGIN_DIRS']
    if not env:
        del data['env']

    # Alerts: take our old ones out, put today's in, leave other hooks
    hooks = data.setdefault('hooks', {})
    for event in list(hooks):
        for group in hooks[event]:
            group['hooks'] = [h for h in group.get('hooks', []) if '.claude/scripts/notify.sh' not in h.get('command', '')]
        hooks[event] = [g for g in hooks[event] if g['hooks']]
    if on:
        for event, groups in ours['hooks'].items():
            hooks[event] = groups + hooks.get(event, [])
    for event in [e for e in hooks if not hooks[e]]:
        del hooks[event]
    if not hooks:
        del data['hooks']

    def setting(key, wanted, is_ours):
        if wanted is not None:
            data[key] = wanted
        elif key in data and is_ours(data[key]):
            del data[key]
    setting('statusLine', ours['statusLine'] if on and cl['status_line'] else None, lambda v: 'scripts/statusline.sh' in str(v))
    setting('theme', f'custom:{th.slug}' if on else None, lambda v: str(v).removeprefix('custom:') in theme.available())
    setting('preferredNotifChannel', 'notifications_disabled' if on else None, lambda v: v == 'notifications_disabled')
    if on and cl['voice']:
        data.update(voice=data.get('voice', {}) | ours['voice'], voiceEnabled=True)
    elif data.get('voiceEnabled'):
        data['voiceEnabled'] = False
        data['voice'] = data.get('voice', {}) | {'enabled': False}
    for plugin in cl['plugins'] if on else []:
        data.setdefault('enabledPlugins', {})[plugin] = True
    if json.dumps(data, sort_keys=True) == before:
        return text
    return json.dumps(data, indent=2, ensure_ascii=False) + '\n' if data else ''


def _codex_tools():
    spec = importlib.util.spec_from_file_location('codex_statusline', ROOT / 'codex/install-codex-statusline.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def codex_settings(text, on, th, home):
    import tomllib
    try:
        now = tomllib.loads(text)
    except tomllib.TOMLDecodeError as e:
        raise config.ConfigError(f'~/.codex/config.toml has a typo, so I left everything alone: {e}') from None
    server = 'mcp_servers.gothic-statusline'
    if on:
        set_key = _codex_tools().set_key
        snippet = tomllib.loads((CODEX / '.codex/config.snippet.toml').read_text())
        for section, values in snippet.items():
            for key, value in values.items():
                if key not in now.get(section, {}):
                    text = set_key(text, section, key, config.toml(value))
        script = str(home / '.codex/scripts/gothic-statusline.py')
        for section, key, value in (('tui', 'theme', config.toml(th.slug)),
                                    ('tui', 'status_line_provider', '{ server = "gothic-statusline", tool = "gothic_footer" }'),
                                    ('features', 'tui_extensions_statusline', 'true'),
                                    (server, 'command', '"python3"'), (server, 'args', config.toml(['-u', script]))):
            text = set_key(text, section, key, value)
        return text.lstrip('\n')
    if 'gothic-statusline' in text:  # switched off: take our lines out again
        text = re.sub(rf'(?ms)^\[{re.escape(server)}\]\n.*?(?=^\[|\Z)', '', text)
        text = re.sub(r'(?m)^(status_line_provider = \{ server = "gothic-statusline".*|tui_extensions_statusline = true)\n', '', text)
        names = '|'.join(map(re.escape, theme.available()))
        text = re.sub(rf'(?m)^theme = "({names})"\n', '', text)
    return text
