"""The vivi command."""
import json
import os
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from . import config, greeting, theme, tools
from .apply import Applier
from .config import ConfigError

HELP = """
  {b}vivi setup{r}              the guided setup: pick a theme, sounds and extras. Run it any time
  {b}vivi edit{r}               open your settings file ({path})
  {b}vivi apply{r}              use your settings file. Add --dry-run to only look
  {b}vivi set{r} look.theme nord   change one setting and apply it
  {b}vivi get{r} [look.theme]   show a setting, or all of them

  {b}vivi-cli{r}                your setup at a glance, with a picture you can change (also: vivi hello)
  {b}vivi themes{r}             see the themes. Add your own: copy one from themes/ to ~/.config/vivi-cli/themes/
  {b}vivi undo{r}               take back the last change
  {b}vivi doctor{r}             check what's missing or out of step
  {b}vivi tools{r}              install missing programs (asks for your password)
  {b}vivi boot-screen{r}        the red hexagon start-up screen (Fedora, asks for your password)
  {b}vivi uninstall{r}          take everything out and put your old files back
"""
COLOUR = sys.stdout.isatty() and 'NO_COLOR' not in os.environ


def ink(text, colour, bold=False):
    if not COLOUR:
        return text
    return f'\033[{"1;" if bold else ""}38;2;{";".join(map(str, theme.rgb(colour)))}m{text}\033[0m'


def short(path):
    return str(path).replace(str(Path.home()), '~', 1)


def groups(paths):
    """Hundreds of icon links are one line to a person."""
    out = {}
    for path in paths:
        parts = Path(short(path)).parts
        for folder in ('icons', 'extensions', 'my-mods', 'sounds', 'fonts', 'themes'):
            if folder in parts[:-1] and parts.index(folder) + 2 < len(parts):
                key = str(Path(*parts[:parts.index(folder) + 2])) + '/'
                break
        else:
            key = short(path)
        out[key] = out.get(key, 0) + 1
    return [f'{k}  ({n} files)' if n > 1 else k for k, n in out.items()]


def report(a, p, cfg, dry=False):
    th = theme.load(cfg['look']['theme'], cfg['look']['accent']) if cfg else theme.load('gothic')
    good, warn, dim = th['green'], th['yellow'], th['muted']
    changed, removed = groups(a.changed), groups(a.removed)
    total = len(a.changed) + len(a.removed) + len(a.desktop_changes)
    if not total:
        print(ink('✓', good, True), 'Everything already matches your settings.')
    else:
        print(ink('✓' if not dry else '·', good, True), 'This would change:' if dry else 'Done. Changed:')
        for mark, items in (('+', changed), ('-', removed)):
            for line in items[:None if dry else 12]:
                print('   ', ink(mark, good if mark == '+' else warn), line)
            if not dry and len(items) > 12:
                print('   ', ink(f'… and {len(items) - 12} more', dim))
        if a.desktop_changes:
            n = len(a.desktop_changes)
            print('   ', ink('+', good), f'{n} desktop setting{"s" * (n != 1)}')
    for path, copy in a.kept:
        print(ink('!', warn, True), f'You had edited {short(path)} by hand. ' + ('That version would be saved first.' if dry else f'Your version is saved: {short(copy)}'))
    for line in a.failed:
        print(ink('!', th['red'], True), line)
    if not any('/.codex/' in str(f) for f in a.changed):
        p.notes = [n for n in p.notes if not n.startswith('Codex:')]
    for line in dict.fromkeys(p.notes if total else []):
        print(ink('→', th['accent'], True), line)
    if total and not dry:
        if any('.config/kitty' in str(f) or 'shell.sh' in str(f) for f in a.changed):
            print(ink('→', th['accent'], True), 'Open a new terminal tab to see the prompt and shortcuts. Restart Claude for its theme.')
        print(ink('  Not what you wanted?  vivi undo', dim))


def apply(cfg, dry=False):
    a = Applier(dry=dry)
    p = a.apply(cfg)
    report(a, p, cfg, dry)
    return a


def read_value(text, like):
    """'true', '15' or 'nord' as typed, in the type the setting wants."""
    if isinstance(like, str):
        return text
    try:
        return tomllib.loads(f'v = {text}')['v']
    except tomllib.TOMLDecodeError:
        return text


def find(cfg, name):
    section, _, key = name.partition('.')
    if not key:  # "theme" alone is fine when only one section has it
        hits = [s for s in cfg if name in cfg[s]]
        if len(hits) != 1:
            raise ConfigError(f'Write it like look.theme. {"Could be: " + ", ".join(f"{s}.{name}" for s in hits) if hits else ""}'.strip())
        section, key = hits[0], name
    if key not in cfg.get(section, {}):
        every = [f'{s}.{k}' for s in cfg for k in cfg[s]]
        raise ConfigError(f'There is no setting "{name}".{config._suggest(name, every) if len(name) > 3 else ""}'.split(' You can use:')[0])
    return section, key


def cmd_set(args):
    if len(args) < 2:
        raise ConfigError('Write it like: vivi set look.theme nord')
    cfg = config.load()
    section, key = find(cfg, args[0])
    like = config.defaults()[section][key]
    cfg[section][key] = config.check(section, key, read_value(' '.join(args[1:]), like), like, 'vivi set')
    config.save(cfg)
    print(f'{section}.{key} = {config.toml(cfg[section][key])}')
    apply(cfg)


def cmd_get(args):
    cfg = config.load()
    if args:
        section, key = find(cfg, args[0])
        print(config.toml(cfg[section][key]) if not isinstance(cfg[section][key], dict) else cfg[section][key])
        return
    base = config.defaults()
    for section, values in cfg.items():
        print(f'[{section}]')
        for key, value in values.items():
            print(f'  {key} = {config.toml(value) if not isinstance(value, dict) else value}' + ('' if value == base[section][key] else '   (yours)'))


def cmd_themes():
    now = config.load()['look']
    for slug in theme.available():
        th = theme.load(slug)
        row = ' '.join(ink('●', th[c]) for c in theme.COLOURS)
        print(f'  {ink("▌", th["accent"])} {slug:<20} {row}  {th.mode}{"   ← yours" if slug == now["theme"] else ""}')
    print('\n  Use one:   vivi set look.theme nord')


def cmd_doctor():
    cfg, ok = config.load(), True

    def line(good, text):
        print(ink('✓', '#93B57F', True) if good else ink('!', '#D9B26A', True), text)
        return good
    ok &= line(config.PATH.exists(), f'settings file: {short(config.PATH)}' + ('' if config.PATH.exists() else ' is missing. Run: vivi setup'))
    for name, why, _ in tools.missing(cfg):
        ok &= line(False, f'{name} is missing ({why})')
    if shutil.which('gnome-shell') and any(cfg['desktop'].values()):
        version = subprocess.run(['gnome-shell', '--version'], capture_output=True, text=True).stdout.split()[-1]
        ok &= line(version.startswith('50'), f'GNOME {version}' + ('' if version.startswith('50') else ': the small @vivi add-ons are made for 50 and may not load'))
    a = Applier(dry=True)
    a.apply(cfg)
    behind = len(a.changed) + len(a.removed) + len(a.desktop_changes)
    ok &= line(not behind, f'{behind} things differ from your settings. Look: vivi apply --dry-run' if behind else 'everything matches your settings')
    if tools.missing(cfg):
        print('\n  Install what is missing:  vivi tools')
    return ok


def cmd_tools(yes=False):
    items = tools.missing(config.load())
    if not items:
        print('Nothing is missing.')
        return
    for name, why, package in items:
        print(f'  {name:<26} {why}' + ('' if package else '   (install this one yourself)'))
    if not yes and input('\nInstall them? You may be asked for your password. [Y/n] ').strip().lower() not in ('', 'y', 'yes'):
        return
    failed = tools.install(items)
    print('\nAll installed.' if not failed else '\nCould not install: ' + ', '.join(failed))


def cmd_setup(args):
    preset = args[args.index('--preset') + 1] if '--preset' in args[:-1] else None
    cfg = config.load_preset(preset) if preset else config.load()
    if not config.PATH.exists() and not preset:  # first time: don't switch off what someone already uses
        try:
            cfg['claude']['voice'] = bool(json.loads((Path.home() / '.claude/settings.json').read_text()).get('voiceEnabled'))
        except (OSError, ValueError):
            pass
    if '--yes' not in args:
        from .wizard import Wizard
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            raise ConfigError('The setup needs a terminal. Without one: vivi setup --preset vivi --yes')
        cfg, choice = Wizard(cfg, first=not config.PATH.exists()).run()
        if cfg is None:
            print('Nothing was changed. Come back any time with: vivi setup')
            return
    config.save(cfg)
    print(ink('✓', '#93B57F', True), f'Settings saved in {short(config.PATH)}')
    if '--yes' not in args and choice == 'save':
        print('  Use them when you are ready:  vivi apply')
        return
    if '--yes' not in args and tools.missing(cfg):
        print('\nSome programs are missing:')
        cmd_tools()
        print()
    apply(cfg)
    print('\n  Change anything later:  vivi setup   or   vivi edit')


def main():
    args = sys.argv[1:]
    command, rest = (args[0], args[1:]) if args else ('hello', []) if Path(sys.argv[0]).name == 'vivi-cli' else ('help' if config.PATH.exists() else 'setup', [])
    try:
        if command == 'setup':
            cmd_setup(rest)
        elif command == 'apply':
            apply(config.load(), '--dry-run' in rest)
        elif command == 'edit':
            if not config.PATH.exists():
                config.save(config.defaults())
            subprocess.run([*(os.environ.get('VISUAL') or os.environ.get('EDITOR') or 'nano').split(), str(config.PATH)])
            config.load()
            if input('Use these settings now? [Y/n] ').strip().lower() in ('', 'y', 'yes'):
                apply(config.load())
        elif command == 'set':
            cmd_set(rest)
        elif command == 'get':
            cmd_get(rest)
        elif command == 'hello':
            greeting.show(config.load())
        elif command == 'themes':
            cmd_themes()
        elif command == 'undo':
            a = Applier()
            when = a.undo()
            print(f'Took back the change from {when} ({len(a.changed)} files).' if when else 'There is nothing to take back.')
        elif command == 'doctor':
            sys.exit(0 if cmd_doctor() else 1)
        elif command == 'tools':
            cmd_tools('--yes' in rest)
        elif command == 'boot-screen':
            sys.exit(0 if tools.boot_screen() else 1)
        elif command == 'uninstall':
            if '--yes' in rest or input('Take vivi-cli out and put your old files back? [y/N] ').strip().lower() in ('y', 'yes'):
                a = Applier()
                report(a, a.apply(None), None)
                print(f'  Your settings file is still there: {short(config.PATH)}')
        elif command in ('help', '-h', '--help'):
            print(HELP.format(b='\033[1m' if COLOUR else '', r='\033[0m' if COLOUR else '', path=short(config.PATH)))
        else:
            raise ConfigError(f'I don\'t know "vivi {command}". See: vivi help')
    except (ConfigError, theme.ThemeError) as e:
        sys.exit(f'{ink("!", "#F2697D", True)} {e}')
    except (KeyboardInterrupt, EOFError):
        sys.exit('\nStopped.')
