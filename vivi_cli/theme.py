"""Themes: load themes/*.toml and recolour files that were written in the Gothic colours.

The files in this repo are real, working files in the Gothic theme. To use another theme, every Gothic
colour found in them is swapped for the matching colour of that theme, so no file needs placeholders.
"""
import os
import re
import tomllib
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NEUTRALS = ('bg', 'surface', 'border', 'muted', 'text', 'bright')
COLOURS = ('accent', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan')
HEX = re.compile(r'#[0-9a-fA-F]{6}')


class ThemeError(Exception):
    pass


# --- colour maths (OKLab: a colour space where "a bit lighter" looks the same for every hue) ---

def rgb(h):
    h = h.lstrip('#')
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def to_hex(c):
    return '#%02X%02X%02X' % tuple(c)


def _linear(v):
    v /= 255
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def to_lab(c):
    r, g, b = map(_linear, c)
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3)
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def from_lab(lab):
    """Back to 0-255 numbers. Too colourful for a screen? Fade it a little until it fits."""
    L, a, b = lab
    for step in range(21):
        k = 1 - step / 20
        l, m, s = ((L + x * a * k + y * b * k) ** 3 for x, y in (
            (0.3963377774, 0.2158037573), (-0.1055613458, -0.0638541728), (-0.0894841775, -1.2914855480)))
        lin = (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
               -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
               -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)
        if all(-0.002 <= v <= 1.002 for v in lin):
            break
    out = (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055 for v in (min(1, max(0, v)) for v in lin))
    return tuple(round(v * 255) for v in out)


def contrast(a, b):
    """1 = invisible, 21 = black on white. 4.5 or more is comfortable to read."""
    la, lb = (0.2126 * _linear(r) + 0.7152 * _linear(g) + 0.0722 * _linear(b_) for r, g, b_ in (a, b))
    return (max(la, lb) + 0.05) / (min(la, lb) + 0.05)


def _chroma(lab):
    return (lab[1] ** 2 + lab[2] ** 2) ** 0.5


def _between(x, xs, ys):
    """Read y off a line drawn through the points (xs, ys)."""
    for (x0, y0), (x1, y1) in zip(zip(xs, ys), zip(xs[1:], ys[1:])):
        if x <= x1:
            break
    t = min(1, max(0, (x - x0) / (x1 - x0)))
    return tuple(p + (q - p) * t for p, q in zip(y0, y1)) if isinstance(y0, tuple) else y0 + (y1 - y0) * t


# --- themes ---

class Theme:
    def __init__(self, slug, data, accent=''):
        self.slug = slug
        missing = [k for k in ('name', 'mode', *NEUTRALS, *COLOURS) if k not in data]
        if missing:
            raise ThemeError(f'themes/{slug}.toml is missing: {", ".join(missing)}')
        self.name, self.mode, self.folders = data['name'], data['mode'], data.get('folders', 'blue')
        self.about = data.get('about', '')
        if self.mode not in ('dark', 'light'):
            raise ThemeError(f'themes/{slug}.toml: mode must be "dark" or "light"')
        self.own_accent = data['accent']
        self.colours = {k: data[k] for k in NEUTRALS + COLOURS}
        if accent:
            self.colours['accent'] = accent
        for key, value in self.colours.items():
            if not isinstance(value, str) or not HEX.fullmatch(value):
                raise ThemeError(f'{key} = {value!r} is not a colour. Write it like "#FF8800".')

    def __getitem__(self, role):
        return self.colours[role]

    @property
    def dark(self):
        return self.mode == 'dark'


# Themes that come with vivi-cli, then your own (any .toml file you put in the second folder)
FOLDERS = (ROOT / 'themes', Path(os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config') / 'vivi-cli' / 'themes')


def available():
    return sorted({p.stem for d in FOLDERS for p in d.glob('*.toml')}, key=lambda s: (s != 'gothic', s))


def load(slug, accent=''):
    if slug not in available():
        raise ThemeError(f'There is no theme called "{slug}". You can pick: {", ".join(available())}')
    path = next(d / f'{slug}.toml' for d in reversed(FOLDERS) if (d / f'{slug}.toml').exists())
    try:
        return Theme(slug, tomllib.loads(path.read_text()), accent)
    except tomllib.TOMLDecodeError as e:
        raise ThemeError(f'{path} has a typo: {e}') from None


# --- recolouring ---

# Words next to a colour that mean "this is a warning red", not "this is the main colour"
ALARM = re.compile(r"error|danger|destructive|removed|blocked|\bred\b|\bcolor[19]\b", re.I)
SPOTS = re.compile(
    r'(?P<hex>(?<![\w&])#[0-9a-fA-F]{6}(?=(?:[0-9a-fA-F]{2})?\b))'
    r"|(?P<bare>(?<=')[0-9a-fA-F]{6}(?='))"
    r'|(?P<num>\b0x[0-9a-fA-F]{6}\b)'
    r'|(?P<css>(?<=rgba\()\d{1,3}, \d{1,3}, \d{1,3})'
    r"|(?P<ansi>(?:(?<=[34]8;2;)|(?<=['\"]))(?!38;2;)\d{1,3};\d{1,3};\d{1,3}(?=['\"m]))")


class Recolour:
    def __init__(self, target, source=None):
        self.source, self.target = source or load('gothic'), target
        self.same = self.source.colours == target.colours
        self.swap = lru_cache(maxsize=None)(self._swap)

    def _swap(self, colour, alarm=False):
        src, dst = self.source, self.target
        families = {k: v for k, v in src.colours.items() if k in COLOURS and k != 'red'}
        exact = next((k for k, v in {**{n: src[n] for n in NEUTRALS}, **families}.items() if rgb(v) == colour), None)
        if exact:
            return rgb(dst['red' if exact == 'accent' and alarm else exact])
        lab = to_lab(colour)
        # Gothic's greys lean plum or cream, so a faint green is a real colour (added lines), not a grey
        if _chroma(lab) < (0.012 if lab[1] < 0 else 0.035):  # greys: find the same place between background and brightest text
            return from_lab(_between(lab[0], [to_lab(rgb(src[n]))[0] for n in NEUTRALS],
                                     [to_lab(rgb(dst[n])) for n in NEUTRALS]))

        def unlike(role):  # how far apart two hues are
            other = to_lab(rgb(src[role]))
            return -(lab[1] * other[1] + lab[2] * other[2]) / (_chroma(lab) * _chroma(other))
        role = min(families, key=unlike)
        new = 'red' if role == 'accent' and alarm else role
        old, base = to_lab(rgb(src[role])), to_lab(rgb(dst[new]))

        def shade(light):
            k = _chroma(lab) / _chroma(old)
            return from_lab((light, base[1] * k, base[2] * k))
        steps = [to_lab(rgb(src['bg']))[0], old[0], 1.0]
        goals = [to_lab(rgb(dst['bg']))[0], base[0], 1.0 if dst.dark else 0.0]
        light = _between(lab[0], steps, goals)
        # Darker shades sit behind bright text (buttons, active tab): keep that text readable
        if lab[0] < old[0] * 0.8:
            edge = goals[0]
            for _ in range(20):
                if contrast(shade(light), rgb(dst['bright'])) >= 4.6:
                    break
                light += (edge - light) * 0.1
        return shade(light)

    def text(self, text, whole_line=False):
        """Recolour a file. whole_line: a word anywhere before the colour on the line counts (Python files)."""
        if self.same:
            return text

        def replace(m):
            kind, found = m.lastgroup, m[0]
            if kind in ('css', 'ansi'):
                colour = tuple(int(n) for n in re.findall(r'\d+', found))
                if max(colour) > 255:
                    return found
            else:
                colour = rgb(found[-6:])
            before = text[max(text.rfind('\n', 0, m.start()) + 1, m.start() - 200):m.start()]
            if not whole_line:
                before = re.split(r'[,;{]', before)[-1]
            new = self.swap(colour, bool(ALARM.search(before)))
            if kind in ('css', 'ansi'):
                return (', ' if kind == 'css' else ';').join(map(str, new))
            digits = to_hex(new)[1:]
            digits = digits.lower() if found[-6:] == found[-6:].lower() else digits
            return {'hex': '#', 'bare': '', 'num': '0x'}[kind] + digits
        return SPOTS.sub(replace, text)

    def hex(self, gothic, alarm=False):
        """One Gothic colour in this theme, as #RRGGBB."""
        return gothic.upper() if self.same else to_hex(self.swap(rgb(gothic), alarm))


def for_widgets(th):
    """The theme for widgets, which sit on `surface`: quiet text and lines made clear enough there, and six chart colours."""
    out, back, bright = dict(th.colours), rgb(th['surface']), to_lab(rgb(th['bright']))

    def stronger(role, goal):
        lab = to_lab(rgb(th[role]))
        for step in range(21):
            new = from_lab(tuple(a + (b - a) * step / 20 for a, b in zip(lab, bright)))
            if contrast(new, back) >= goal:
                break
        return to_hex(new)
    out['muted'], out['border'] = stronger('muted', 5), stronger('border', 1.45)
    # This order keeps neighbours easy to tell apart, also for colour-blind eyes (checked on Gothic, Dracula and Catppuccin Latte)
    cyan = th['red'] if th['cyan'] == th['blue'] else th['cyan']
    out['chart'] = [th['accent'], cyan, *(th[k] for k in ('yellow', 'magenta', 'green', 'blue'))]
    return out


GNOME_ACCENTS = {'blue': '#3584E4', 'teal': '#2190A4', 'green': '#3A944A', 'yellow': '#C88800', 'orange': '#ED5B00',
                 'red': '#E62D42', 'pink': '#D56199', 'purple': '#9141AC', 'slate': '#6F8396'}


def gnome_accent(colour):
    """GNOME only offers nine accent colours: pick the nearest."""
    lab = to_lab(rgb(colour))
    return min(GNOME_ACCENTS, key=lambda n: sum((p - q) ** 2 for p, q in zip(lab[1:], to_lab(rgb(GNOME_ACCENTS[n]))[1:])))
