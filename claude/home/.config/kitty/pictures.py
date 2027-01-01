# Picture tray: slides up over the bottom of the window with your latest pictures
# (screenshots, downloads, copied images) and copied text, with All / Text / Pics at the top (or Tab). Click one or more, press Add,
# and they are pasted into the window underneath. Hovering a picture shows a magnifier; that
# opens it large. Nothing covers the chat unless the magnifier is clicked.
# Opened by the picture icon in Claude's
# prompt box (see tab_bar.py).
import json
import os
import re
import select
import shutil
import struct
import subprocess
import sys
import termios
import threading
import time
import tty
from base64 import standard_b64encode
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha1

HOME = os.path.expanduser('~')
CACHE = f'{HOME}/.cache/picture-tray'
COPIED, THUMBS = f'{CACHE}/copied', f'{CACHE}/thumbs'
SOURCES = [  # folder, icon
    (f'{HOME}/Pictures/Screenshots', '\U000f0100'),
    (f'{HOME}/Downloads', '\U000f01da'),
    (COPIED, '\U000f018f'),
]
TYPES = ('.png', '.jpg', '.jpeg', '.webp', '.gif')
TEXT_ICON = '\U000f014d'  # copied text, kept as .txt files in COPIED
MAX_ITEMS, KEEP_COPIED, KEEP_DAYS = 100, 40, 7  # 40 pictures, 40 texts; texts go after a week
MAX_SCALE = 4  # screen pixels per picture pixel


def fg(h):
    return '\033[38;2;%d;%d;%dm' % tuple(bytes.fromhex(h))


BG = '\033[48;2;28;22;32m'
CRIMSON, BONE, ASH, LINE = fg('E0475E'), fg('D9CFC1'), fg('8A7E88'), fg('4A3A46')
CHIP = '\033[48;2;74;58;70m'  # the filter in use
BUTTON = '\033[48;2;122;15;34m' + fg('F2E8DA') + '\033[1m'
RESET = '\033[0m'
EVENT = re.compile(rb'\x1b\[<(\d+);(\d+);(\d+)([Mm])|\x1b[\[O]([A-D])|(\x1b|[\r\n\t q])')


FILTERS = ('All', lambda p: True), ('Text', lambda p: p.is_text), ('Pics', lambda p: not p.is_text)

LENS_COLS, LENS_ROWS, LENS_ID = 2, 1, 900001
NAV_ID = 900011  # the ‹ and › arrows
LENS_REACH = 4, 2  # clickable area in the picture's corner, roomier than the icon


TILE = [480, 320]  # pixels, set to fit the window by Tray.measure
CELL = [10, 20]


class Pic:
    def __init__(self, path, icon, t):
        self.path, self.icon, self.time = path, icon, t
        self.lock = threading.Lock()
        self.id, self.thumb, self.size, self.right = 0, None, (1, 1), 0
        self.is_text = path.endswith('.txt')


def png_size(path):
    try:
        with open(path, 'rb') as f:
            head = f.read(24)
        return struct.unpack('>II', head[16:24]) if head[:4] == b'\x89PNG' else None
    except OSError:
        return None


def pixels(path):
    return subprocess.run(['magick', 'identify', '-format', '%#', path], capture_output=True, text=True).stdout


def remove(path):
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass  # another open tray, or the desktop add-on, was faster


def drop_copies_of_screenshots(pics):
    """GNOME also copies each screenshot to the clipboard; don't show it twice."""
    shots = [p for p in pics if p.path.startswith(SOURCES[0][0])][:8]
    sizes = {p.path: png_size(p.path) for p in shots}
    seen_file = f'{CACHE}/not-screenshots.json'
    try:
        with open(seen_file) as f:
            seen = set(json.load(f))
    except (OSError, ValueError):
        seen = set()
    keep = []
    for p in pics:
        name = os.path.basename(p.path)
        if p.path.startswith(COPIED) and not p.is_text and name not in seen:
            size = png_size(p.path)
            same = [s for s in shots if size and sizes[s.path] == size]
            mine = pixels(p.path) if same else ''
            if mine and any(pixels(s.path) == mine for s in same):
                open(p.path.rsplit('.', 1)[0] + '.dup', 'w').close()  # remembered, so it isn't saved again
                remove(p.path)
                continue
            seen.add(name)
        keep.append(p)
    with open(seen_file, 'w') as f:
        json.dump(sorted(seen), f)
    return keep


def find_pictures():
    pics = []
    for folder, icon in SOURCES:
        try:
            for e in os.scandir(folder):
                text = folder == COPIED and e.name.endswith('.txt')
                if (text or e.name.lower().endswith(TYPES)) and e.is_file():
                    s = e.stat()
                    # a download can carry the website's date, so use when it arrived
                    pics.append(Pic(e.path, TEXT_ICON if text else icon, s.st_ctime if folder.endswith('Downloads') else s.st_mtime))
        except OSError:
            pass
    pics.sort(key=lambda p: p.time, reverse=True)
    copied = [p for p in pics if p.path.startswith(COPIED)]
    texts = [p for p in copied if p.is_text]
    old = [p for p in texts if time.time() - p.time > KEEP_DAYS * 86400]
    for p in {*[p for p in copied if not p.is_text][KEEP_COPIED:], *texts[KEEP_COPIED:], *old}:
        remove(p.path)
        pics.remove(p)
    return drop_copies_of_screenshots(pics[:MAX_ITEMS])


def make_thumb(p):
    with p.lock:  # it may be wanted now while already being made ahead of time
        if not p.thumb:
            try:
                _make_thumb(p)
            except (OSError, subprocess.SubprocessError):
                pass  # the file just went away: its tile stays empty


def read_text(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        return ''.join(c for c in f.read() if c in '\n\t' or c >= ' ' and not '\x7f' <= c <= '\x9f')


def draw_text(path, out, width, line_height, lines, *how):
    """The start of a copied text, as a picture."""
    text = '\n'.join(read_text(path).strip('\n').expandtabs(4)[:lines * 120].split('\n')[:lines])
    pad, tmp = line_height // 2, f'{out}.{os.getpid()}.tmp'
    subprocess.run(['magick', '-background', '#2A222E', '-fill', '#D9CFC1', '-size', f'{width - 2 * pad}x',
                    '-define', 'pango:markup=false', '-define', 'pango:wrap=word-char', '-pointsize', str(line_height / 1.85),
                    'pango:@-', '-bordercolor', '#2A222E', '-border', str(pad), *how, '-strip', f'png:{tmp}'],
                   input=text.encode(), stderr=subprocess.DEVNULL, timeout=20)
    os.replace(tmp, out)


def _make_thumb(p):
    """Every tile is exactly the same size, so nothing shifts while scrolling. Edges
    are trimmed when that loses little; otherwise the whole picture sits on a plain tile."""
    w, h = TILE
    key = sha1(f'{p.path}{os.path.getmtime(p.path)}'.encode()).hexdigest()
    out = f'{THUMBS}/{key}-{w}x{h}.png'
    if p.is_text and not os.path.exists(out):
        draw_text(p.path, out, w, round(CELL[1] * 1.7), 20, '-gravity', 'NorthWest', '-extent', f'{w}x{h}')
    elif not os.path.exists(out):
        tmp = f'{out}.{os.getpid()}.tmp'

        def magick(source, *how):
            subprocess.run(['magick', source, *how, '-strip', f'png:{tmp}'], stderr=subprocess.DEVNULL, timeout=20)
        magick(p.path + '[0]', '-auto-orient', '-thumbnail', f'{w}x{h}^')  # just covers the tile
        size = png_size(tmp)
        if not size:
            return
        trim = size[0] * size[1] <= w * h * 1.2
        magick(f'png:{tmp}', *(() if trim else ('-thumbnail', f'{w}x{h}')),
               '-background', '#2A222E', '-gravity', 'center', '-extent', f'{w}x{h}', '-flatten')
        os.replace(tmp, out)
    size = png_size(out)
    if size:
        p.thumb, p.size = out, size


def full_png(p):
    """The whole picture as a PNG, the format kitty can show."""
    size = png_size(p.path)
    if size:
        return p.path, size
    out = f'{p.thumb[:-4]}-full.png'
    if p.is_text:
        if not os.path.exists(out):
            draw_text(p.path, out, 100 * CELL[0], CELL[1], 150)
    elif not os.path.exists(out):
        tmp = f'{out}.{os.getpid()}.tmp'
        subprocess.run(['magick', p.path + '[0]', '-auto-orient', '-resize', '3840x3840>', f'png:{tmp}'],
                       stderr=subprocess.DEVNULL, timeout=20)
        os.replace(tmp, out)
    return out, png_size(out)


def ago(t):
    s = max(0, time.time() - t)
    for unit, n in (('d', 86400), ('h', 3600), ('m', 60)):
        if s >= n:
            return f'{int(s // n)}{unit} ago'
    return 'just now'


class Tray:
    def __init__(self, base, cell):
        self.base, self.cell = base, cell
        self.w, self.h = shutil.get_terminal_size()
        self.everything, self.filter = [], 0
        self.pics, self.first, self.cur = [], 0, 0  # what the filter lets through
        self.picked = []     # Pics, in the order they were picked; kept when the filter changes
        self.shown = 0       # rows of the tray above the bottom edge
        self.placed = set()
        self.next_id = 1
        self.out = []
        self.pool = ThreadPoolExecutor(8)
        self.hover = None    # picture number under the mouse
        self.on_lens = False
        self.lens_sent, self.nav_sent = False, set()
        self.jobs = {}       # picture path -> its full-size PNG, being prepared
        self.big = None      # the open large view: a dict, see open_view
        self.lens = [self.lens_image(on) for on in (False, True)]
        self.measure()

    def measure(self):
        CELL[:] = self.cell
        # whole pictures plus about half of the next one, to show there is more
        self.per = max(1, round((self.w - 2) / 24 - 0.4))
        self.tw = max(12, int((self.w - 2) / (self.per + 0.4)))
        self.ih = max(3, round((self.tw - 3) * self.cell[0] * 0.625 / self.cell[1]))
        self.height = min(self.h - 1, self.ih + 5)  # rule, header, gap, pictures, label, gap
        self.ih = max(1, self.height - 5)
        TILE[:] = 2 * (self.tw - 3) * self.cell[0], 2 * self.ih * self.cell[1]  # 2x, to stay sharp

    def visible(self):
        return list(enumerate(self.pics))[self.first:self.first + self.per]

    def peeking(self):
        """The next picture, cut off at the right edge, and the columns it has."""
        i, room = self.first + self.per, self.w - 2 - self.per * self.tw
        return (i, self.pics[i], room) if i < len(self.pics) and room >= 3 else None

    def tiles(self):
        out = [(slot, i, p, self.tw - 3) for slot, (i, p) in enumerate(self.visible())]
        peek = self.peeking()
        return out + [(self.per, *peek)] if peek else out

    def add_label(self):
        return f'  Add {len(self.picked)}  ' if self.picked else ''

    def tray_line(self, n):
        w = self.w
        if n == 0:
            return LINE + '▔' * w
        if n == 1:
            left = '  ' + ' '.join(f' {name} ' for name, _ in FILTERS) + ' '
            tabs = '  ' + ' '.join(f'{CHIP}{BONE}\033[1m {name} {RESET}{BG}' if k == self.filter else f'{ASH} {name} '
                                   for k, (name, _) in enumerate(FILTERS)) + ' '
            last = min(len(self.pics), self.first + self.per)
            count = f'  {self.first + 1}–{last} of {len(self.pics)}'
            hint = f'{count}   click to pick' if self.pics else '  none yet'
            room = w - len(left) - 16
            hint = hint if len(hint) <= room else count if self.pics and room >= len(count) else ''
            label = self.add_label()
            gap = ' ' * (w - len(left) - len(hint) - len(label) - 5)
            return f'{tabs}{ASH}{hint}{gap}{BUTTON}{label}{RESET}{BG}{ASH}  ✕  '
        if n == 3 + self.ih:
            s = ' '
            for slot, i, p, room in self.tiles():
                on, peek = p in self.picked, slot == self.per
                mark = f'{self.picked.index(p) + 1} ' if on else ''
                color = CRIMSON + '\033[1m' if on else BONE if i == self.cur else ASH
                text = f'{"● " if on else ""}{mark}{p.icon}  {ago(p.time)}'[:room if peek else self.tw - 2]
                s += f' {color}{text}\033[22m' + ' ' * (0 if peek else self.tw - 1 - len(text))
            return s
        if 3 <= n < 3 + self.ih:
            s = ' '
            for i, p in self.visible():
                s += (CRIMSON + '▌' if p in self.picked else LINE + '▏' if i == self.cur else ' ') + ' ' * (self.tw - 1)
            return s
        return ''

    def flush(self):
        sys.stdout.write('\033[?2026h' + ''.join(self.out) + '\033[?2026l')
        sys.stdout.flush()
        self.out = []

    def row(self, y):
        """Draw screen row y (from 0): the tray, or the chat behind it."""
        top = self.h - self.shown
        if y >= top:
            self.out.append(f'\033[{y + 1};1H{BG}\033[K{self.tray_line(y - top)}{RESET}')
        else:
            line = self.base[y] if y < len(self.base) else ''
            self.out.append(f'\033[{y + 1};1H{RESET}\033[K{line}{RESET}')

    def images(self):
        top, now = self.h - self.shown + 3, set()
        for slot, i, p, room in self.tiles():
            rows_free = self.h - top
            if not p.thumb or rows_free < 1:
                continue
            if not p.id:
                p.id, self.next_id = self.next_id, self.next_id + 1
                name = standard_b64encode(p.thumb.encode()).decode()
                self.out.append(f'\033_Ga=t,t=f,f=100,q=2,i={p.id};{name}\033\\')
            (iw, ih), cols, rows = p.size, self.tw - 3, self.ih
            vis, seen = min(rows, rows_free), min(cols, room)
            self.out.append(f'\033[{top + 1};{2 + slot * self.tw + 1}H'
                            f'\033_Ga=p,q=2,C=1,p=1,i={p.id},c={seen},r={vis},x=0,y=0,w={max(1, iw * seen // cols)},h={max(1, ih * vis // rows)}\033\\')
            now.add(p.id)
            p.right = 1 + slot * self.tw + cols  # last column it covers, from 0
        if self.shown == self.height:
            for n, (there, x) in enumerate(((self.first > 0, 0), (self.first + self.per < len(self.pics), self.w - 2))):
                if there:
                    if n not in self.nav_sent:
                        name = standard_b64encode(self.nav_image(n).encode()).decode()
                        self.out.append(f'\033_Ga=t,t=f,f=100,q=2,i={NAV_ID + n};{name}\033\\')
                        self.nav_sent.add(n)
                    # halfway down the tiles, to the pixel
                    down, extra = divmod((self.ih - 1) * self.cell[1] // 2, self.cell[1])
                    self.out.append(f'\033[{top + down + 1};{x + 1}H'
                                    f'\033_Ga=p,q=2,C=1,p=1,z=6,Y={extra},i={NAV_ID + n}\033\\')
                    now.add(NAV_ID + n)
        for gone in self.placed - now:
            self.out.append(f'\033_Ga=d,d=i,q=2,i={gone},p=1\033\\')
        self.placed = now

    # --- the magnifier on the picture under the mouse ---

    def lens_image(self, lit):
        cw, ch = self.cell
        out = f'{CACHE}/lens-small-{cw}x{ch}-{int(lit)}.png'
        if not os.path.exists(out):
            w, h = LENS_COLS * cw * 4, LENS_ROWS * ch * 4  # drawn at 4x, for smooth edges
            x, y, rad = w / 2, h / 2, min(w, h) * 0.46
            a, b = rad * 0.38, rad * 0.14
            back, ink = ('#E0475E', '#FFF6EA') if lit else ('#0E0B10A0', '#D9CFC1C0')
            subprocess.run(['magick', '-size', f'{w}x{h}', 'xc:none', '-fill', back, '-draw', f'circle {x},{y} {x + rad},{y}',
                            '-fill', 'none', '-stroke', ink, '-strokewidth', str(rad * 0.15),
                            '-draw', f'circle {x - b},{y - b} {x - b + a},{y - b}',
                            '-draw', f'stroke-linecap round line {x - b + a * .75},{y - b + a * .75} '
                                     f'{x + rad * .5},{y + rad * .5}',
                            '-resize', '50%', f'png:{out}'], stderr=subprocess.DEVNULL, timeout=20)
        return out

    def nav_image(self, right):
        cw, ch = self.cell
        out = f'{CACHE}/nav-exact-{cw}x{ch}-{right}.png'
        if not os.path.exists(out):
            w, h = 8 * cw, 4 * ch
            x, y, rad = w / 2, h / 2, min(w, h) * 0.48
            d = rad * 0.22 * (1 if right else -1)
            subprocess.run(['magick', '-size', f'{w}x{h}', 'xc:none', '-fill', '#7A0F22', '-draw',
                            f'circle {x},{y} {x + rad},{y}', '-fill', 'none', '-stroke', '#F2E8DA',
                            '-strokewidth', str(rad * 0.18), '-draw',
                            f'stroke-linecap round stroke-linejoin round polyline {x - d},{y - rad * .45} '
                            f'{x + d},{y} {x - d},{y + rad * .45}',
                            '-resize', '25%', f'png:{out}'], stderr=subprocess.DEVNULL, timeout=20)
        return out

    def lens_spot(self):
        p = self.pics[self.hover]
        return p.right - LENS_COLS + 1, self.h - self.shown + 3

    def draw_lens(self):
        if self.hover is None or not self.pics[self.hover].id:
            self.out.append(f'\033_Ga=d,d=i,q=2,i={LENS_ID}\033\\')
            return
        x, y = self.lens_spot()
        for n, path in enumerate(self.lens):
            if not self.lens_sent:
                name = standard_b64encode(path.encode()).decode()
                self.out.append(f'\033_Ga=t,t=f,f=100,q=2,i={LENS_ID + n};{name}\033\\')
        self.lens_sent = True
        self.out.append(f'\033_Ga=d,d=i,q=2,i={LENS_ID + (not self.on_lens)}\033\\'
                        f'\033[{y + 1};{x + 1}H\033_Ga=p,q=2,C=1,p=1,z=5,i={LENS_ID + self.on_lens},'
                        f'c={LENS_COLS},r={LENS_ROWS}\033\\')

    def mouse_at(self, x, y):
        i = self.picture_at(x, y)
        if i is not None and not self.pics[i].id:
            i = None
        was, self.hover = (self.hover, self.on_lens), i
        self.on_lens = False
        if i is not None:
            lx, ly = self.lens_spot()
            right, (cols, rows) = lx + LENS_COLS, LENS_REACH
            self.on_lens = right - cols <= x < right and ly <= y < ly + rows
            self.prepare(self.pics[i])
        if was != (self.hover, self.on_lens):
            if was[0] is not None:
                self.out.append(''.join(f'\033_Ga=d,d=i,q=2,i={LENS_ID + n}\033\\' for n in (0, 1)))
            self.draw_lens()

    # --- the large view ---

    def prepare(self, p):
        if p.path not in self.jobs:
            self.jobs[p.path] = self.pool.submit(full_png, p)
        return self.jobs[p.path]

    def open_view(self, i, x, y):
        try:
            path, size = self.prepare(self.pics[i]).result()
        except Exception:
            return
        cw, ch = self.cell
        fit = min(self.w * cw / size[0], (self.h - 1) * ch / size[1], 1 if self.pics[i].is_text else 2)
        self.big = {'i': i, 'id': self.next_id, 'size': size, 'fit': fit, 'scale': max(fit, 1), 'mouse': (x, y)}
        self.next_id += 1
        for n in self.placed:
            self.out.append(f'\033_Ga=d,d=i,q=2,i={n},p=1\033\\')
        self.placed = set()
        self.hover = None
        self.draw_lens()
        self.out.append(f'\033_Ga=d,d=i,q=2,i={LENS_ID + 1}\033\\')
        for y in range(self.h):
            self.out.append(f'\033[{y + 1};1H{BG}\033[K')
        name = standard_b64encode(path.encode()).decode()
        self.out.append(f'\033_Ga=t,t=f,f=100,q=2,i={self.big["id"]};{name}\033\\')
        self.draw_view()

    def pick_label(self):
        return '  Unpick  ' if self.pics[self.big['i']] in self.picked else '  Pick this one  '

    def draw_view(self):
        b, (cw, ch), (iw, ih) = self.big, self.cell, self.big['size']
        s, rows_free = b['scale'], self.h - 1
        cols = max(1, min(self.w, round(iw * s / cw)))
        rows = max(1, min(rows_free, round(ih * s / ch)))
        w, h = min(iw, round(cols * cw / s)), min(ih, round(rows * ch / s))
        lx = max(0, min(1, b['mouse'][0] / max(1, self.w - 1)))
        ly = max(0, min(1, b['mouse'][1] / max(1, rows_free - 1)))
        self.out.append(f'\033_Ga=d,d=i,q=2,i={b["id"]}\033\\'
                        f'\033[{(rows_free - rows) // 2 + 1};{(self.w - cols) // 2 + 1}H\033_Ga=p,q=2,C=1,p=1,'
                        f'i={b["id"]},c={cols},r={rows},x={round((iw - w) * lx)},y={round((ih - h) * ly)},'
                        f'w={max(1, w)},h={max(1, h)}\033\\')
        hint = '  click: close   scroll: zoom' + ('   move the mouse: look around' if w < iw * 0.98 or h < ih * 0.98 else '')
        label = self.pick_label()
        hint = hint[:max(0, self.w - len(label) - 2)]
        gap = ' ' * (self.w - len(hint) - len(label) - 2)
        self.out.append(f'\033[{self.h};1H{BG}{ASH}{hint}{gap}{BUTTON}{label}{RESET}{BG}  {RESET}')

    def close_view(self):
        self.out.append(f'\033_Ga=d,d=I,q=2,i={self.big["id"]}\033\\')
        self.big = None
        for y in range(self.h - self.shown):
            self.row(y)
        self.draw()

    def view_event(self, button, x, y, kind, key):
        b = self.big
        if key:
            if key not in (b'\x1b', b'q') and self.pics[b['i']] not in self.picked:
                self.toggle(b['i'])
            self.close_view()
        elif kind and int(button) & 32:
            if b['mouse'] != (x, y):
                b['mouse'] = (x, y)
                self.draw_view()
        elif kind == b'M' and button in (b'64', b'65'):
            b['scale'] = max(b['fit'], min(MAX_SCALE, b['scale'] * (1.25 if button == b'64' else 0.8)))
            self.draw_view()
        elif kind == b'M' and button == b'0':
            if y == self.h - 1 and self.w - 2 - len(self.pick_label()) <= x < self.w - 2:
                self.toggle(b['i'])
            self.close_view()

    def picture_at(self, x, y):
        n, slot = y - (self.h - self.shown), (x - 1) // self.tw
        i = self.first + slot
        return i if 3 <= n <= 3 + self.ih and 0 <= slot < self.per and i < len(self.pics) else None

    def draw(self):
        for y in range(self.h - self.shown, self.h):
            self.row(y)
        self.images()
        self.flush()

    def slide(self, up):
        frames = 9
        for f in range(1, frames + 1):
            began = time.monotonic()
            t = 1 - (1 - f / frames) ** 3 if up else (f / frames) ** 2
            before = self.shown
            self.shown = round(self.height * (t if up else 1 - t))
            for y in range(self.h - max(before, self.shown), self.h):
                self.row(y)
            self.images()
            self.flush()
            time.sleep(max(0, 0.016 - (time.monotonic() - began)))

    def load_thumbs(self):
        todo = [p for _, _, p, _ in self.tiles() if not p.thumb]
        list(self.pool.map(make_thumb, todo))
        # have the next page ready before it is asked for
        for p in self.pics[self.first + self.per:self.first + 2 * self.per]:
            if not p.thumb:
                self.pool.submit(make_thumb, p)

    def move(self, step):
        self.cur = max(0, min(len(self.pics) - 1, self.cur + step))
        old = self.first
        if self.cur < self.first:
            self.first = self.cur
        elif self.cur >= self.first + self.per:
            self.first = self.cur - self.per + 1
        if old != self.first:
            self.load_thumbs()

    def scroll(self, step):
        self.first = max(0, min(max(0, len(self.pics) - self.per), self.first + step))
        self.cur = max(self.first, min(self.first + self.per - 1, self.cur))
        self.load_thumbs()

    def toggle(self, i):
        p = self.pics[i]
        self.picked.remove(p) if p in self.picked else self.picked.append(p)

    def show_only(self, k):
        self.filter = k % len(FILTERS)
        self.pics = [p for p in self.everything if FILTERS[self.filter][1](p)]
        self.first = self.cur = 0
        self.hover, self.on_lens = None, False
        self.out.append(''.join(f'\033_Ga=d,d=i,q=2,i={LENS_ID + n}\033\\' for n in (0, 1)))
        self.load_thumbs()

    def filter_at(self, x):
        start = 2
        for k, (name, _) in enumerate(FILTERS):
            if start <= x < start + len(name) + 2:
                return k
            start += len(name) + 3
        return None

    def click(self, x, y, last):
        """x, y from 0. Returns 'close', 'add' or the picture clicked."""
        n = y - (self.h - self.shown)
        if n < 0:
            return 'close'
        if n <= 1:
            if x >= self.w - 5:
                return 'close'
            if (k := self.filter_at(x)) is not None:
                self.show_only(k)
                return None
            return 'add' if self.picked and x >= self.w - 5 - len(self.add_label()) else None
        middle = abs(n - 3 - self.ih // 2) <= 1
        if x >= 1 + self.per * self.tw and self.first + self.per < len(self.pics):
            self.scroll(self.per)  # the half-hidden picture, or its arrow
            return None
        if x <= 2 and middle and self.first > 0:
            self.scroll(-self.per)
            return None
        i = self.picture_at(x, y)
        if i is None:
            return None
        self.cur = i
        if self.on_lens and self.hover == i:
            self.open_view(i, x, y)
            return None
        if last and last[0] == i and time.monotonic() - last[1] < 0.35:  # double click: just this one
            if self.pics[i] not in self.picked:
                self.toggle(i)
            return 'add'
        self.toggle(i)
        return i

    def run(self, fd):
        for d in (COPIED, THUMBS):
            os.makedirs(d, mode=0o700, exist_ok=True)
        for y in range(self.h):
            self.row(y)
        self.flush()
        self.everything = find_pictures()
        self.show_only(0)
        self.slide(True)
        last = None
        while True:
            ready = select.select([fd], [], [], 0.5)[0]
            if not ready:
                if tuple(shutil.get_terminal_size()) != (self.w, self.h):
                    return []  # the window changed size: get out of the way
                continue
            data = os.read(fd, 4096)
            if not data:
                return []
            changed = False
            for m in EVENT.finditer(data):
                button, mx, my, kind, arrow, key = m.groups()
                done = None
                x, y = (int(mx) - 1, int(my) - 1) if kind else (0, 0)
                if self.big:
                    self.view_event(button, x, y, kind, key)
                    last = None
                    continue
                if kind and (int(button) & 32 or button == b'0'):
                    self.mouse_at(x, y)
                    if int(button) & 32:
                        continue
                changed = True
                if key in (b'\x1b', b'q'):
                    done = 'close'
                elif key == b'\t':
                    self.show_only(self.filter + 1)
                elif key == b' ' and self.pics:
                    self.toggle(self.cur)
                elif key in (b'\r', b'\n') and (self.pics or self.picked):
                    if not self.picked:
                        self.toggle(self.cur)
                    done = 'add'
                elif arrow:
                    self.move({b'A': -self.per, b'B': self.per, b'C': 1, b'D': -1}[arrow])
                elif kind == b'M' and button in (b'64', b'65', b'66', b'67'):
                    self.scroll(1 if button in (b'65', b'67') else -1)
                    self.draw()
                    self.mouse_at(x, y)
                    self.draw_lens()
                elif kind == b'M' and button == b'0':
                    done = self.click(x, y, last)
                    last = (done, time.monotonic()) if isinstance(done, int) else None
                if done in ('close', 'add'):
                    self.hover = None
                    self.out.append(''.join(f'\033_Ga=d,d=i,q=2,i={LENS_ID + n}\033\\' for n in (0, 1)))
                    self.slide(False)
                    return [p.path for p in self.picked] if done == 'add' else []
            if changed and not self.big:
                self.draw()
            elif self.out:
                self.flush()


def main(args):
    with open(args[1]) as f:
        given = json.load(f)
    os.unlink(args[1])
    os.makedirs(CACHE, mode=0o700, exist_ok=True)
    fd = sys.stdin.fileno()
    saved = termios.tcgetattr(fd)
    try:
        tty.setraw(fd)
        sys.stdout.write('\033]2;Pictures\033\\\033[?1049h\033[?25l\033[?7l\033[?1003h\033[?1006h')
        return Tray(given['lines'], given['cell']).run(fd)
    finally:
        sys.stdout.write('\033_Ga=d,d=A,q=2\033\\\033[?1006l\033[?1003l\033[?7h\033[?25h\033[?1049l')
        sys.stdout.flush()
        termios.tcsetattr(fd, termios.TCSAFLUSH, saved)


def handle_result(args, answer, target_window_id, boss):
    window = boss.window_id_map.get(target_window_id)
    if answer and window is not None:
        # one paste per picture; Claude turns each path into an [Image]
        for n, path in enumerate(answer):
            if path.endswith('.txt'):
                try:
                    window.paste_text(read_text(path) + ('\n' if n + 1 < len(answer) else ''))
                except OSError:
                    pass
                continue
            window.paste_text(re.sub(r'([^\w@%+=:,./-])', r'\\\1', path))
