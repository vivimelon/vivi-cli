"""The settings file: read it, check it, and change single lines without losing anyone's comments."""
import difflib
import json
import os
import re
import tomllib
from pathlib import Path

from . import theme

ROOT = theme.ROOT
DEFAULT = ROOT / 'config.default.toml'
PATH = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'vivi-cli' / 'config.toml'
CHOICES = {('terminal', 'cursor'): ('beam', 'block', 'underline')}
LIMITS = {('terminal', 'font_size'): (6, 40), ('terminal', 'opacity'): (0.3, 1.0), ('tabs', 'title_length'): (4, 60), ('greeting', 'seconds'): (0, 60)}
SOUND_DIRS = (ROOT / 'claude/home/.local/share/sounds/claude', ROOT / 'claude/extras/sounds',
              ROOT / 'codex/home/.local/share/sounds/codex')


class ConfigError(Exception):
    pass


def defaults():
    return tomllib.loads(DEFAULT.read_text())


# Pictures that come with vivi-cli, then your own (any .txt file you put in the second folder)
ART_DIRS = (ROOT / 'art', PATH.parent / 'art')


def arts():
    return sorted({p.stem for d in ART_DIRS for p in d.glob('*.txt')}) + ['none']


def art_file(name):
    """The file behind a picture's name, or a file of your own. None for "none"."""
    if name == 'none':
        return None
    return next((d / f'{name}.txt' for d in reversed(ART_DIRS) if (d / f'{name}.txt').is_file()), Path(name).expanduser())


def sound_packs():
    return sorted({p.stem.removesuffix('-done') for d in SOUND_DIRS for p in d.glob('*-done.wav')}) + ['none']


def sound_files(pack):
    """{'done': path, 'waiting': path} for a built-in pack or a folder of your own; {} for "none"."""
    if pack == 'none':
        return {}
    if pack in sound_packs():
        return {k: next(d / f'{pack}-{k}.wav' for d in SOUND_DIRS if (d / f'{pack}-{k}.wav').exists())
                for k in ('done', 'waiting')}
    folder = Path(pack).expanduser()
    return {k: folder / f'{k}.wav' for k in ('done', 'waiting')}


def presets():
    return sorted(p.stem for p in (ROOT / 'presets').glob('*.toml'))


def _suggest(word, options):
    close = difflib.get_close_matches(word, options, 1)
    return f' Did you mean "{close[0]}"?' if close else f' You can use: {", ".join(options)}'


def merge(base, changes, where='config.toml'):
    """Lay someone's settings over the defaults, and explain anything that doesn't fit."""
    out = {section: dict(values) for section, values in base.items()}
    for section, values in changes.items():
        if section not in base:
            raise ConfigError(f'{where}: there is no section [{section}].{_suggest(section, list(base))}')
        if not isinstance(values, dict):
            raise ConfigError(f'{where}: "{section}" should be a section, written [{section}]')
        for key, value in values.items():
            if key not in base[section]:
                raise ConfigError(f'{where}: [{section}] has no setting "{key}".{_suggest(key, list(base[section]))}')
            out[section][key] = check(section, key, value, base[section][key], where)
    return out


def check(section, key, value, like, where='config.toml'):
    name = f'{where}: {key} in [{section}]'
    if isinstance(like, bool):
        if not isinstance(value, bool):
            raise ConfigError(f'{name} should be true or false, not {value!r}')
    elif isinstance(like, (int, float)):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ConfigError(f'{name} should be a number, not {value!r}')
        low, high = LIMITS[section, key]
        if not low <= value <= high:
            raise ConfigError(f'{name} should be between {low} and {high}, not {value}')
    elif isinstance(like, str):
        if not isinstance(value, str):
            raise ConfigError(f'{name} should be text in "quotes", not {value!r}')
    elif isinstance(like, list):
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise ConfigError(f'{name} should be a list, like ["one", "two"]')
    elif isinstance(like, dict):  # [tabs.icons]
        if not isinstance(value, dict):
            raise ConfigError(f'{name} should be its own section')
        for code, words in value.items():
            if not re.fullmatch(r'[0-9a-fA-F]{4,5}', code) or not isinstance(words, str) or not words.strip():
                raise ConfigError(f'{name}: write icons like  "f0070" = "invoice bank"')
    options = CHOICES.get((section, key))
    if options and value not in options:
        raise ConfigError(f'{name} can be: {", ".join(options)}. Not "{value}".')
    if (section, key) == ('look', 'theme') and value not in theme.available():
        raise ConfigError(f'{name}: there is no theme "{value}".{_suggest(value, theme.available())}')
    if (section, key) == ('look', 'accent') and value and not theme.HEX.fullmatch(value):
        raise ConfigError(f'{name} should be a colour like "#FF8800", not "{value}"')
    if section == 'sounds' and value not in sound_packs():
        missing = [str(p) for p in sound_files(value).values() if not p.is_file()]
        if missing:
            raise ConfigError(f'{name}: no sound called "{value}". Built in: {", ".join(sound_packs())}. '
                              'Or give a folder with done.wav and waiting.wav in it.')
    if (section, key) == ('greeting', 'art') and value != 'none' and not art_file(value).is_file():
        raise ConfigError(f'{name}: there is no picture "{value}".{_suggest(value, arts())}. Or give a text file of your own.'.replace('?.', '?'))
    if (section, key) == ('shell', 'claude_shortcut') and value and not re.fullmatch(r'[A-Za-z][\w-]*', value):
        raise ConfigError(f'{name} should be one short word, like "cc"')
    if section == 'shortcuts' and value:
        try:
            accelerator(value)
        except ValueError as e:
            raise ConfigError(f'{name}: {e}') from None
    if isinstance(value, str) and '\n' in value and (section, key) not in (('terminal', 'extra'), ('agents', 'answers')):
        raise ConfigError(f'{name} should be a single line')
    return value


MODIFIERS = {'super': '<Super>', 'win': '<Super>', 'ctrl': '<Control>', 'control': '<Control>', 'alt': '<Alt>', 'shift': '<Shift>'}
KEYS = {'=': 'equal', '-': 'minus', '.': 'period', ',': 'comma', '/': 'slash', ';': 'semicolon', "'": 'apostrophe',
        '`': 'grave', '[': 'bracketleft', ']': 'bracketright', '\\': 'backslash', 'enter': 'Return', 'esc': 'Escape'}


def accelerator(keys):
    """'Super+Ctrl+=' the way people write it, to '<Super><Control>equal' the way GNOME does."""
    *mods, key = [k.strip() for k in keys.split('+')]
    bad = [m for m in mods if m.lower() not in MODIFIERS]
    if bad or not key or not mods:
        raise ValueError(f'"{keys}" is not a shortcut. Write it like "Super+T" or "Ctrl+Alt+T".')
    key = KEYS.get(key.lower(), key)
    if len(key) == 1:
        key = key.lower()
    elif not re.fullmatch(r'[A-Za-z]\w*', key):
        raise ValueError(f'"{key}" is not a key I know')
    return ''.join(MODIFIERS[m.lower()] for m in mods) + (key if len(key) == 1 else key[0].upper() + key[1:]
                                                          if key.lower() in ('left', 'right', 'up', 'down', 'space', 'tab') else key)


def parse(text, where='config.toml'):
    try:
        return merge(defaults(), tomllib.loads(text), where)
    except tomllib.TOMLDecodeError as e:
        raise ConfigError(f'{where} has a typo: {e}. Text needs "quotes"; switches are true or false.') from None


def load(path=None):
    path = path or PATH
    return parse(path.read_text(), str(path)) if path.exists() else defaults()


def load_preset(name):
    if name not in presets():
        raise ConfigError(f'There is no preset "{name}".{_suggest(name, presets())}')
    path = ROOT / 'presets' / f'{name}.toml'
    return parse(path.read_text(), str(path))


def toml(value):
    if isinstance(value, bool):
        return 'true' if value else 'false'
    if isinstance(value, str):
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, list):
        return '[' + ', '.join(map(toml, value)) + ']'
    return str(value)


def _set_line(text, section, key, value):
    """Change one value in the file and leave everything around it as it was."""
    head = re.search(rf'^\[{re.escape(section)}\][^\n]*\n', text, re.M)
    if not head:
        return text.rstrip('\n') + f'\n\n[{section}]\n{key} = {toml(value)}\n'
    end = re.search(r'^\[', text[head.end():], re.M)
    end = head.end() + end.start() if end else len(text)
    body = text[head.end():end]
    start = re.search(rf'^{re.escape(key)}[ \t]*=[ \t]*', body, re.M)
    if not start:
        return text[:head.end()] + f'{key} = {toml(value)}\n' + text[head.end():]
    # The old value may run over several lines (""" or a list): take lines until it reads as a whole
    lines = body[start.start():].splitlines(keepends=True)
    for n in range(1, len(lines) + 1):
        chunk = ''.join(lines[:n])
        try:
            tomllib.loads(chunk)
            break
        except tomllib.TOMLDecodeError:
            continue
    comment = ''
    if n == 1:
        for at in [i for i, c in enumerate(chunk) if c == '#']:  # the first # that isn't inside the quotes
            try:
                tomllib.loads(chunk[:at])
                comment = chunk[at:].rstrip('\n')
                break
            except tomllib.TOMLDecodeError:
                continue
    new = f'{key} = {toml(value)}'
    if comment:
        new = f'{new:<27} {comment}'
    rest = body[start.start() + len(chunk):]
    return text[:head.end()] + body[:start.start()] + new + '\n' + rest + text[end:]


def updated_text(text, cfg):
    """The settings file with only the lines that differ from cfg rewritten."""
    now = parse(text)
    for section, values in cfg.items():
        for key, value in values.items():
            if now[section][key] != value:
                if isinstance(value, dict):
                    for k in set(now[section][key]) | set(value):
                        if value.get(k) is not None:
                            text = _set_line(text, f'{section}.{key}', json.dumps(k), value[k])
                else:
                    text = _set_line(text, section, key, value)
    return text


def save(cfg, path=None):
    path = path or PATH
    text = updated_text(path.read_text() if path.exists() else DEFAULT.read_text(), cfg)
    assert parse(text) == cfg
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + '.new')
    tmp.write_text(text)
    tmp.replace(path)
