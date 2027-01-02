"""What you see when you type "vivi-cli": a moving picture next to your settings.

Pictures are plain text files in art/. How they work is explained at the top of art/watermelon.txt.
"""
import getpass
import os
import re
import select
import shutil
import sys
import termios
import time
import tty

from . import config, plan, theme
from .apply import Applier
from .wizard import width

GAP = 3
ROOM = 44  # letters the settings need to be readable next to the picture


class Art:
    """One picture file: colours, and frames as (how long, lines)."""

    def __init__(self, text, th):
        self.about, self.speed, self.colours, self.frames = '', 8.0, {}, []
        self.main = th['accent']
        lines = [re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', '', line).expandtabs(4).rstrip() for line in text.split('\n')]
        first = next((i for i, line in enumerate(lines) if re.fullmatch(r'---( *\d+)?', line)), None)
        if first is None:  # just a drawing
            self.frames = [(1, lines)]
        else:
            for line in lines[:first]:
                self.setting(line, th)
            for line in lines[first:]:
                if re.fullmatch(r'---( *\d+)?', line):
                    self.frames.append((max(1, int(line[3:] or 1)), []))
                else:
                    self.frames[-1][1].append(line)
        # Same size for every frame, without the empty space around the drawing
        full = [row for _, rows in self.frames for row in rows if row]
        left = min((len(r) - len(r.lstrip()) for r in full), default=0)
        used = [i for _, rows in self.frames for i, row in enumerate(rows) if row]
        top, end = (min(used), max(used) + 1) if used else (0, 0)
        self.h, self.w = end - top, max((sum(map(width, r[left:])) for r in full), default=0)
        self.frames = [(n, [(rows[i][left:] if i < len(rows) else '') for i in range(top, end)]) for n, rows in self.frames]
        self.ticks = [i for i, (n, _) in enumerate(self.frames) for _ in range(n)]

    def setting(self, line, th):
        if m := re.match(r'colou?r (\S) *= *(\S+)(?: +on +(\S+))?\s*$', line):
            self.colours[m[1]] = tuple(self.colour(c, th) for c in (m[2], m[3]))
        elif m := re.match(r'speed: *([\d.]+)', line):
            self.speed = min(30.0, max(0.5, float(m[1])))
        elif m := re.match(r'about: *(.+)', line):
            self.about = m[1]
        elif line and not line.startswith('#'):
            raise config.ConfigError(f'This line in your picture is not clear to me: {line[:60]}')

    @staticmethod
    def colour(word, th):
        if word is None or theme.HEX.fullmatch(word):
            return word
        if word in th.colours:
            return th[word]
        raise config.ConfigError(f'"{word}" is not a colour. Use "#RRGGBB" or one of: {", ".join(th.colours)}')

    def paint(self, ch):
        """(ink, background or None) for one letter."""
        return self.colours.get(ch, (self.main, None))

    def at(self, seconds):
        """The frame to show after this many seconds."""
        return self.frames[self.ticks[int(seconds * self.speed) % len(self.ticks)]][1]


def load_art(name, th):
    path = config.art_file(name)
    if path is None:
        return None
    try:
        return Art(path.read_text(), th)
    except (OSError, UnicodeDecodeError):
        raise config.ConfigError(f'I can\'t read the picture {path}. It should be a plain text file.') from None


def facts(cfg):
    """Your setup in a few short lines: [(name, value)]."""
    def on(section, names):
        return [label for key, label in names.items() if cfg[section][key]]
    term, agents, sounds = cfg['terminal'], cfg['agents'], cfg['sounds']
    th = theme.load(cfg['look']['theme'])
    helpers = on('agents', {'claude': 'Claude', 'codex': 'Codex', 'grok': 'Grok'})
    play = [sounds[k] if sounds[k] in config.sound_packs() else 'my own' for k in ('claude', 'codex') if agents[k]]
    out = [('Theme', th.name + (f' with {cfg["look"]["accent"]}' if cfg['look']['accent'] else '')),
           ('Terminal', f'text size {term["font_size"]}' + (f', {round(term["opacity"] * 100)}% solid' if term['opacity'] < 1 else '') if term['enabled'] else 'left alone'),
           ('Assistants', ', '.join(helpers) or 'none'),
           ('Answers', {'default': 'as they come', 'short': 'short and to the point', 'teach': 'teach me'}.get(agents['answers'], agents['answers'])),
           ('Sounds', ', '.join(dict.fromkeys('silent' if p == 'none' else p for p in play)) or 'none')]
    if plan.has_gnome():
        desk = on('desktop', {
            'colours': 'colours', 'folder_icons': 'folders', 'cursor': 'pointer', 'alert_sounds': 'alerts', 'tiling': 'layouts', 'blur': 'blur',
            'firefox': 'Firefox', 'system_info': 'btop', 'screens': 'screen keys'})
        out.append(('Desktop', (', '.join(desk[:3]) + (f' +{len(desk) - 3}' if len(desk) > 3 else '')) or 'left alone'))
    return out


def summary(cfg, th, room):
    """Lines made of (text, colour, bold) pieces, each at most `room` letters."""
    extras = ('status_line', 'coloured_messages', 'chat_cards', 'prompt_list', 'file_cards', 'widgets', 'desktop_app_look', 'latest_command', 'voice')
    rows = facts(cfg)
    if cfg['agents']['claude']:
        rows.insert(5, ('Extras', f'{sum(cfg["claude"][k] for k in extras)} of {len(extras)} on'))
    if plan.has_gnome():
        keys = [(cfg['shortcuts']['dropdown_terminal'], 'drop-down', cfg['terminal']['enabled'] and cfg['terminal']['dropdown']),
                (cfg['shortcuts']['fix_typos'], 'typos', cfg['typing']['fix_it_key'])]
        keys = ', '.join(f'{k} {what}' for k, what, used in keys if k and used)
        if keys:
            rows.append(('Keys', keys))
    title = f"{getpass.getuser()}'s vivi-cli"
    out = [[(title, th['accent'], True)], [('─' * len(title), th['muted'], False)]]
    for name, value in rows:
        value = ' '.join(value.split())
        if len(value) > room - 12:
            value = value[:room - 13].rstrip(' ,') + '…'
        out.append([(f'{name:<12}', th['accent'], True), (value, None, False)])
    out.append([])
    if not config.PATH.exists():
        out.append([('Not set up yet. Start with  ', None, False), ('vivi setup', th['accent'], True)])
    elif Applier(dry=True).state['config'] != config.PATH.read_text():
        out.append([('Changed but not used yet  ', th['yellow'], False), ('vivi apply', th['accent'], True)])
    else:
        out.append([('Change it   ', th['muted'], False), ('vivi setup', None, False)])
    out += [[], [('███', th[c], False) for c in theme.COLOURS if c != 'accent' or th['accent'] != th['red']]]
    cut = []
    for line in out:  # nothing runs past the edge of a small window
        left, kept = room, []
        for text, colour, bold in line:
            kept.append((text[:left], colour, bold))
            left -= len(kept[-1][0])
        cut.append(kept)
    return cut


def ink(text, colour, back=None, bold=False, plain=False):
    if plain or not text:
        return text
    codes = (['1'] if bold else []) + [f'{n};2;{";".join(map(str, theme.rgb(c)))}' for n, c in ((38, colour), (48, back)) if c]
    return f'\033[{";".join(codes)}m{text}\033[0m' if codes else text


def compose(art, rows, info, beside, plain):
    """The whole block as lines: picture and settings side by side, or one under the other."""
    drawn = []
    for row in rows:
        line, n = '', 0
        for part in re.findall(r'((.)\2*)', row):  # runs of the same letter share a colour code
            line += part[0] if part[1] == ' ' else ink(part[0], *art.paint(part[1]), bold=True, plain=plain)
            n += sum(map(width, part[0]))
        drawn.append((line, n))
    told = [''.join(ink(t, c, bold=b, plain=plain) for t, c, b in line) for line in info]
    if not art:
        return [' ' + t for t in told]
    if not beside:
        return [' ' + d for d, _ in drawn] + [''] + [' ' + t for t in told]
    h = max(len(drawn), len(told))
    down, drop = (h - len(told)) // 2, (h - len(drawn)) // 2
    out = []
    for y in range(h):
        line, n = drawn[y - drop] if 0 <= y - drop < len(drawn) else ('', 0)
        text = told[y - down] if 0 <= y - down < len(told) else ''
        out.append(' ' + line + (' ' * (art.w - n + GAP) + text if text else ''))
    return out


def show(cfg, out=sys.stdout):
    th = theme.load(cfg['look']['theme'], cfg['look']['accent'])
    art = load_art(cfg['greeting']['art'], th)
    size = shutil.get_terminal_size((100, 30))
    live = out.isatty()
    plain = not live or 'NO_COLOR' in os.environ
    if art and art.w + 2 > size.columns:
        art = None  # no room for the picture at all
    beside = bool(art) and size.columns >= art.w + GAP + ROOM + 1
    room = size.columns - 2 - (art.w + GAP if beside else 0)
    info = summary(cfg, th, max(24, room))

    def block(seconds):
        return compose(art, art.at(seconds) if art else [], info, beside, plain)
    lines = block(0)
    print('\n' + '\n'.join(lines) + '\n', file=out, flush=True)
    seconds = cfg['greeting']['seconds']
    if live and art and len(art.ticks) > 1 and seconds and len(lines) + 2 < size.lines and os.environ.get('TERM') != 'dumb':
        play(out, block, len(lines), 1 / art.speed, seconds, size)


def play(out, block, height, pause, seconds, size):
    """Redraw in place. Stops as soon as you type, and leaves what you typed for the command line."""
    fd = sys.stdin.fileno() if sys.stdin.isatty() else None
    old = termios.tcgetattr(fd) if fd is not None else None
    start = time.monotonic()
    shown = None
    try:
        if old:
            tty.setcbreak(fd, termios.TCSANOW)
        out.write('\033[?25l\033[?7l')
        while (now := time.monotonic() - start) < seconds:
            if shutil.get_terminal_size() != size:
                shown = None
                break  # the window changed size: redrawing in place would smear
            lines = block(now)
            if lines != shown:
                out.write(f'\033[?2026h\033[{height + 1}A\r' + ''.join(f'{line}\033[K\n' for line in lines) + '\n\033[?2026l')
                out.flush()
                shown = lines
            if select.select([fd] if old else [], [], [], pause)[0]:
                break
        if shown is not None:  # finish on the first picture
            out.write(f'\033[{height + 1}A\r' + ''.join(f'{line}\033[K\n' for line in block(0)) + '\n')
    except KeyboardInterrupt:
        pass
    finally:
        out.write('\033[?7h\033[?25h')
        out.flush()
        if old:
            termios.tcsetattr(fd, termios.TCSADRAIN, old)
