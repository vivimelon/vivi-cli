#!/usr/bin/python3 -I
"""Draws the pictures in the widgets mod: charts from numbers, drawings from SVG, and short animations.

widget-draw.py '{"type": "chart" | "drawing" | "big" | "saved", ...}'
  -> {"file", "width", "height"}, plus {"frames", "fps"} when it moves ("file" then has %d for the frame number)
A mistake in the request goes to stderr in one line, with exit code 2, so Claude can fix it.
Pictures are kept in ~/.cache/widgets for 30 days. Nothing here goes online: outside files and links in a drawing are ignored.
"""
import hashlib
import json
import math
import os
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor

HOME = os.path.expanduser('~')
CACHE = os.path.join(os.environ.get('XDG_CACHE_HOME') or HOME + '/.cache', 'widgets')
SAVED = os.path.join(os.environ.get('XDG_DATA_HOME') or HOME + '/.local/share', 'vivi-widgets')
THEME = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'widget-theme.json')
VERSION, KEEP_DAYS, WIDE, FPS = 2, 30, 1100, 20
MOST_SECONDS, MOST_SVG = 8, 30_000
SVG = '{http://www.w3.org/2000/svg}'
ET.register_namespace('', SVG[1:-1])
ET.register_namespace('xlink', 'http://www.w3.org/1999/xlink')


class Mistake(Exception):
    pass


def number(v, what):
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        raise Mistake(f'{what} must be a number, not {v!r}')
    return v


def esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


# ── Charts ──

def short(v, unit=''):
    """1234567 -> 1.2M. The unit goes in front if it is money, else behind."""
    a, tail = abs(v), ''
    for size, letter in ((1e9, 'B'), (1e6, 'M'), (1e4, 'k')):
        if a >= size:
            a, tail = a / (1e3 if letter == 'k' else size), letter
            break
    n = f'{a:.1f}' if a < 100 and a != int(a) else f'{a:,.0f}'
    n = f'{a:.2g}' if 0 < a < 0.1 else n.removesuffix('.0')
    sign = '-' if v < 0 else ''
    return f'{sign}{unit}{n}{tail}' if unit in ('₹', '$', '€', '£', '¥') else f'{sign}{n}{tail}{unit if unit[:1] in "%°" else " " + unit}'


def scale(low, high):
    """Round numbers for the side of a chart."""
    if low == high:
        high = low + 1
    rough = (high - low) / 4
    size = 10 ** math.floor(math.log10(rough))
    step = next(size * m for m in (1, 2, 2.5, 5, 10) if size * m >= rough * 0.999)
    first, last = math.floor(low / step + 1e-9), math.ceil(high / step - 1e-9)
    return [round(i * step, 10) for i in range(first, last + 1)]


def cut(s, most):
    s = str(s)
    return s if len(s) <= most else s[:max(1, most - 1)] + '…'


def chart(d, c):
    kind = d.get('kind', 'bar')
    if kind not in ('bar', 'bars', 'line', 'area', 'pie', 'donut', 'scatter'):
        raise Mistake(f'chart kind {kind!r} is not one of bar, bars, line, area, pie, donut, scatter')
    unit, colours = str(d.get('unit') or ''), c['chart']
    series = d.get('series')
    if not series and isinstance(d.get('values'), list):
        series = [{'name': '', 'values': d['values']}]
    if not isinstance(series, list) or not series or any(not isinstance(s, dict) or not s.get('values') for s in series):
        raise Mistake('a chart needs "values": [numbers], or "series": [{"name", "values"}]')
    if len(series) > len(colours):
        raise Mistake(f'a chart takes at most {len(colours)} series; put the rest together as "Other"')
    out, W = [], 640

    def text(x, y, s, colour='muted', anchor='middle', bold=False):
        out.append(f'<text x="{x:.1f}" y="{y:.1f}" text-anchor="{anchor}" fill="{c[colour]}"{" font-weight=\"700\"" if bold else ""}>{esc(s)}</text>')

    def legend(y):
        x = 8
        for i, s in enumerate(series):
            name = cut(s.get('name') or f'Series {i + 1}', 24)
            if x > 8 and x + 30 + len(name) * 9 > W:
                x, y = 8, y + 22
            out.append(f'<rect x="{x}" y="{y - 11}" width="12" height="12" rx="3" fill="{colours[i]}"/>')
            text(x + 19, y, name, 'bright', 'start')
            x += 42 + len(name) * 9
        return y + 14

    if kind in ('pie', 'donut'):
        values, labels = [number(v, 'a value') for v in series[0]['values']], d.get('labels') or []
        if len(labels) != len(values):
            raise Mistake('"labels" and "values" must be the same length')
        if min(values) < 0 or sum(values) <= 0:
            raise Mistake('a pie chart needs positive numbers')
        if len(values) > len(colours):
            raise Mistake(f'a pie takes at most {len(colours)} slices; put the small ones together as "Other"')
        H = max(230, 50 + 42 * len(values))
        cx, cy, r, at, total = 125, H / 2, 100, -math.pi / 2, sum(values)
        for i, v in enumerate(values):
            turn = v / total * 2 * math.pi
            if v == total:
                out.append(f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{colours[i]}"/>')
            elif v:
                x0, y0, x1, y1 = (cx + r * math.cos(at), cy + r * math.sin(at), cx + r * math.cos(at + turn), cy + r * math.sin(at + turn))
                out.append(f'<path d="M{cx} {cy}L{x0:.2f} {y0:.2f}A{r} {r} 0 {int(turn > math.pi)} 1 {x1:.2f} {y1:.2f}Z" fill="{colours[i]}" stroke="{c["surface"]}" stroke-width="3"/>')
            at += turn
        if kind == 'donut':
            out.append(f'<circle cx="{cx}" cy="{cy}" r="58" fill="{c["surface"]}"/>')
            text(cx, cy + 6, short(total, unit), 'bright', bold=True)
        y = cy - 21 * (len(values) - 1) + 5
        for i, (name, v) in enumerate(zip(labels, values)):
            out.append(f'<rect x="270" y="{y - 12}" width="14" height="14" rx="3" fill="{colours[i]}"/>')
            text(296, y, cut(name, 20), 'bright', 'start')
            text(540, y, short(v, unit), 'bright', 'end')
            share = v / total * 100
            text(W - 8, y, '<1%' if 0 < share < 1 else f'{share:.0f}%', 'muted', 'end')
            y += 42
        return W, H, ''.join(out)

    if kind == 'scatter':
        points = [(number(p[0], 'x'), number(p[1], 'y')) for s in series for p in s['values'] if isinstance(p, list) and len(p) == 2]
        if len(points) != sum(len(s['values']) for s in series):
            raise Mistake('scatter values are pairs: [[x, y], ...]')
        flat = [y for _, y in points]
    else:
        labels = [str(x) for x in d.get('labels') or []]
        if any(len(s['values']) != len(labels) for s in series):
            raise Mistake(f'"labels" has {len(labels)} names; every series needs exactly that many values')
        flat = [number(v, 'a value') for s in series for v in s['values'] if v is not None or kind not in ('line', 'area')]
        if not flat:
            raise Mistake('a line needs at least one number')

    if kind == 'bars':  # lying down, for long names
        if len(series) > 1 or min(flat) < 0:
            raise Mistake('"bars" takes one series of positive numbers; use "bar" for the rest')
        name_w = min(240, max(len(cut(x, 25)) for x in labels) * 9.2 + 14)
        most, H = max(flat) or 1, 36 * len(flat) + 12
        for i, (name, v) in enumerate(zip(labels, flat)):
            y, w = 8 + i * 36, max(2, v / most * (W - name_w - 92))
            text(name_w - 12, y + 18, cut(name, 25), 'bright', 'end')
            out.append(f'<path d="M{name_w} {y}h{max(0, w - 4):.1f}q4 0 4 4v18q0 4 -4 4h-{max(0, w - 4):.1f}z" fill="{colours[0]}"/>')
            text(name_w + w + 8, y + 18, short(v, unit), 'bright', 'start')
        return W, H, ''.join(out)

    top = legend(18) + 12 if len(series) > 1 else 24
    H = top + 250
    bottom = H - 34
    named = kind == 'bar' and len(series) == 1 and len(flat) <= 8  # few bars: say each number instead of a scale
    ends = kind in ('line', 'area')
    low, high = (min(flat), max(flat)) if kind in ('line', 'scatter') else (min(0, *flat, 0), max(0, *flat, 0))
    if kind == 'line' and low > 0 and low < high * 0.5:
        low = 0
    ticks = scale(low, high)
    left = 10 if named else max(len(short(t, unit)) for t in ticks) * 9.2 + 18
    right = W - (70 if ends and len(series) == 1 else 12)

    def up(v):
        return bottom - (v - ticks[0]) / (ticks[-1] - ticks[0]) * (bottom - top)
    if not named:
        for t in ticks:
            out.append(f'<line x1="{left}" x2="{right}" y1="{up(t):.1f}" y2="{up(t):.1f}" stroke="{c["border"]}"/>')
            text(left - 10, up(t) + 5, short(t, unit), 'muted', 'end')
    zero = up(min(max(0, ticks[0]), ticks[-1]))

    if kind == 'scatter':
        across = scale(min(p[0] for p in points), max(p[0] for p in points))

        def over(v):
            return left + 8 + (v - across[0]) / (across[-1] - across[0]) * (right - left - 16)
        for t in across:
            text(over(t), H - 10, short(t))
        for i, s in enumerate(series):
            out += [f'<circle cx="{over(x):.1f}" cy="{up(y):.1f}" r="6" fill="{colours[i]}" stroke="{c["surface"]}" stroke-width="2"/>' for x, y in s['values']]
        return W, H, ''.join(out)

    n = len(labels)
    slot = (right - left) / n
    every = max(1, math.ceil(max(len(x) for x in labels) * 9.2 / slot)) if n * max(len(cut(x, 12)) for x in labels) * 9.2 > right - left else 1
    for i, name in enumerate(labels):
        if i % every == 0:
            x = left + slot * (i + .5)
            text(x, H - 10, cut(name, max(3, int(slot * every / 9))))
    if kind == 'bar':
        out.append(f'<line x1="{left}" x2="{right}" y1="{zero:.1f}" y2="{zero:.1f}" stroke="{c["muted"]}"/>')
        wide = min(54, slot * .66 / len(series))
        for k, s in enumerate(series):
            for i, v in enumerate(s['values']):
                x = left + slot * (i + .5) + (k - len(series) / 2) * wide
                h, w = abs(up(v) - zero), max(1, wide - 2)
                r = min(4, h, w / 2)
                way = -1 if v >= 0 else 1
                out.append(f'<path d="M{x:.1f} {zero:.1f}v{way * (h - r):.1f}q0 {way * r} {r} {way * r}h{w - 2 * r:.1f}q{r} 0 {r} {-way * r}v{-way * (h - r):.1f}z" fill="{colours[k]}"/>')
                if named:
                    text(x + w / 2, up(v) + (-9 if v >= 0 else 20), short(v, unit), 'bright', bold=v == max(flat))
    else:
        for k, s in enumerate(series):
            runs, run = [], []
            for i, v in enumerate(s['values']):
                if v is None:
                    runs, run = runs + [run], []
                else:
                    run.append((left + slot * (i + .5), up(v)))
            runs = [r for r in runs + [run] if r]
            for r in runs:
                path = 'L'.join(f'{x:.1f} {y:.1f}' for x, y in r)
                if kind == 'area':
                    out.append(f'<path d="M{r[0][0]:.1f} {zero:.1f}L{path}L{r[-1][0]:.1f} {zero:.1f}Z" fill="{colours[k]}" opacity=".22"/>')
                out.append(f'<path d="M{path}" fill="none" stroke="{colours[k]}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>')
                if len(r) == 1 or n <= 12:
                    out += [f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{colours[k]}" stroke="{c["surface"]}" stroke-width="2"/>' for x, y in r]
            if len(series) == 1 and runs:
                x, y = runs[-1][-1]
                text(x + 10, y + 5, short([v for v in s['values'] if v is not None][-1], unit), 'bright', 'start', True)
    return W, H, ''.join(out)


# ── Drawings ──

def parse(svg, c):
    if not isinstance(svg, str) or not svg.strip():
        raise Mistake('a drawing needs "svg"')
    if len(svg) > MOST_SVG:
        raise Mistake(f'the drawing is too long ({len(svg)} letters, at most {MOST_SVG}); simplify it')
    if re.search(r'<!(DOCTYPE|ENTITY)', svg, re.I):
        raise Mistake('leave DOCTYPE and ENTITY out of the drawing')
    unknown = set(re.findall(r'\$([a-z]+)', svg)) - set(c['names'])
    if unknown:
        raise Mistake(f'unknown colour ${sorted(unknown)[0]}; the names are {", ".join("$" + n for n in c["names"])}')
    svg = re.sub(r'\$([a-z]+)', lambda m: c[m[1]], svg)
    if 'xmlns=' not in svg.split('>', 1)[0]:
        svg = svg.replace('<svg', f'<svg xmlns="{SVG[1:-1]}"', 1)
    if 'xlink:' in svg and 'xmlns:xlink' not in svg:
        svg = svg.replace('<svg', '<svg xmlns:xlink="http://www.w3.org/1999/xlink"', 1)
    try:
        root = ET.fromstring(svg)
    except ET.ParseError as e:
        raise Mistake(f'the SVG has a typo: {e}') from None
    if root.tag != SVG + 'svg':
        raise Mistake('the drawing must be one <svg> element')
    try:
        box = [float(x) for x in re.split(r'[\s,]+', root.get('viewBox', '').strip())]
        _, _, w, h = box
    except ValueError:
        raise Mistake('the <svg> needs a viewBox, like viewBox="0 0 640 300"') from None
    if not (w > 0 and h > 0 and 0.1 <= h / w <= 1.5):
        raise Mistake('the drawing is too tall or too flat; try viewBox="0 0 640 300"')
    for k in ('width', 'height', 'x', 'y'):
        root.attrib.pop(k, None)
    for k, v in (('fill', c['bright']), ('font-family', FONT), ('font-size', '15')):
        root.attrib.setdefault(k, v) if k != 'fill' else None
    for el in root.iter():  # words without a colour would be black, and vanish on a dark theme
        if el.tag == SVG + 'text' and 'fill' not in el.attrib and 'fill' not in el.get('style', ''):
            el.set('fill', c['bright'])
    return root, w, h


FONT = 'JetBrainsMono Nerd Font Mono, JetBrains Mono, Noto Sans CJK JP, monospace'
MOVES = {'x', 'y', 'turn', 'grow', 'fade', 'draw'}


def moves(d, root):
    todo = d.get('move')
    if not todo:
        return []
    if not isinstance(todo, list) or len(todo) > 24:
        raise Mistake('"move" is a list of at most 24 movements')
    ids = {el.get('id'): el for el in root.iter() if el.get('id')}
    for m in todo:
        if not isinstance(m, dict) or m.get('id') not in ids:
            raise Mistake(f'nothing in the drawing has id={m.get("id") if isinstance(m, dict) else m!r}')
        if ids[m['id']] is root or not MOVES & m.keys():
            raise Mistake(f'the movement of {m["id"]} needs one of {", ".join(sorted(MOVES))}')
        for k in MOVES & m.keys():
            if not isinstance(m[k], list) or len(m[k]) < 2:
                raise Mistake(f'{k} is a list of two or more numbers, like [0, 100]')
            [number(v, k) for v in m[k]]
        when = m.get('when', [0, 1])
        if not (isinstance(when, list) and len(when) == 2 and 0 <= number(when[0], 'when') < number(when[1], 'when') <= 1):
            raise Mistake('"when" is [start, end], between 0 and 1')
    if len({m['id'] for m in todo}) != len(todo):
        raise Mistake('each id can move once; put its x, y, turn, grow, fade and draw together')
    return todo


def length(el):
    """How long a shape's outline is, so it can be drawn bit by bit (librsvg does not know pathLength)."""
    kind = el.tag.removeprefix(SVG)

    def n(k, other=0):
        return float(re.match(r'\s*[-+.\deE]+', el.get(k, str(other)))[0])
    if kind == 'line':
        return math.dist((n('x1'), n('y1')), (n('x2'), n('y2')))
    if kind == 'rect':
        return 2 * (n('width') + n('height'))
    if kind in ('circle', 'ellipse'):
        a, b = (n('r'), n('r')) if kind == 'circle' else (n('rx'), n('ry'))
        return math.pi * (3 * (a + b) - math.sqrt((3 * a + b) * (a + 3 * b)))
    if kind in ('polyline', 'polygon'):
        v = [float(x) for x in re.findall(r'[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?', el.get('points', ''))]
        dots = list(zip(v[::2], v[1::2]))
        return sum(map(math.dist, dots, dots[1:] + (dots[:1] if kind == 'polygon' else [])))
    return path_length(el.get('d', ''))


NEEDS = dict(M=2, L=2, H=1, V=1, C=6, S=4, Q=4, T=2, A=7, Z=0)


def path_length(d):
    """The longest single line in a path (each line of a path starts its dashes afresh)."""
    parts = re.findall(r'[a-zA-Z]|[-+]?(?:\d*\.\d+|\d+\.?)(?:[eE][-+]?\d+)?', d)
    x = y = sx = sy = total = best = 0
    hx = hy = None  # the last handle, for the smooth curves S and T
    op, was, i = '', '', 0
    while i < len(parts):
        if parts[i].isalpha():
            op, i = parts[i], i + 1
            if op.upper() not in NEEDS:
                raise Mistake(f'a path has an unknown command {op!r}')
        up, need = op.upper(), NEEDS.get(op.upper(), 0)
        if not op or (need == 0 and i < len(parts) and not parts[i].isalpha()):
            raise Mistake('a path has numbers where a command should be')
        try:
            v = [float(k) for k in parts[i:i + need]]
        except ValueError:
            v = []
        if len(v) < need:
            raise Mistake(f'a path command {op} misses some numbers')
        i += need
        ox, oy = (x, y) if op.islower() else (0, 0)
        if up == 'M':
            best, total = max(best, total), 0
            x = sx = v[0] + ox
            y = sy = v[1] + oy
            op = 'l' if op == 'm' else 'L'
        elif up in 'LHVZ':
            to = {'L': lambda: (v[0] + ox, v[1] + oy), 'H': lambda: (v[0] + ox, y), 'V': lambda: (x, v[0] + oy), 'Z': lambda: (sx, sy)}[up]()
            total += math.dist((x, y), to)
            x, y = to
        elif up == 'A':
            to = (v[5] + ox, v[6] + oy)
            chord, r = math.dist((x, y), to), (abs(v[0]) + abs(v[1])) / 2
            if r and chord:  # exact for circles, close for ovals
                turn = 2 * math.asin(min(1, chord / 2 / r))
                total += max(chord, r * (2 * math.pi - turn if v[3] else turn))
            else:
                total += chord
            x, y = to
        else:
            dots = [(v[k] + ox, v[k + 1] + oy) for k in range(0, need, 2)]
            if up in 'ST':
                dots.insert(0, (2 * x - hx, 2 * y - hy) if hx is not None and was in ('CS' if up == 'S' else 'QT') else (x, y))
            hx, hy = dots[-2]
            dots, spot = [(x, y), *dots], (x, y)
            for k in range(1, 25):
                row, t = dots, k / 24
                while len(row) > 1:
                    row = [(a + (c - a) * t, b + (e - b) * t) for (a, b), (c, e) in zip(row, row[1:])]
                total += math.dist(spot, row[0])
                spot = row[0]
            x, y = dots[-1]
        was = up
    return max(best, total)


def value(stops, t, smooth):
    """Where a movement is at time t (0 to 1), going through all its stops."""
    at = min(1, max(0, t)) * (len(stops) - 1)
    i = min(int(at), len(stops) - 2)
    part = at - i
    if smooth:
        part = part * part * (3 - 2 * part)
    return stops[i] + (stops[i + 1] - stops[i]) * part


def frame_svg(text, todo, centres, t):
    """The drawing at time t: everything that moves is wrapped in a group that is shifted, turned, faded..."""
    root = ET.fromstring(text)
    parents = {child: parent for parent in root.iter() for child in parent}
    ids = {el.get('id'): el for el in root.iter() if el.get('id')}
    for m in todo:
        start, end = m.get('when', [0, 1])
        now = (t - start) / (end - start)
        smooth = not m.get('steady')
        el, parent = ids[m['id']], parents[ids[m['id']]]
        g = ET.Element(SVG + 'g')
        cx, cy = m.get('around') or centres[m['id']]
        change = f'translate({value(m.get("x", [0, 0]), now, smooth):.2f} {value(m.get("y", [0, 0]), now, smooth):.2f})'
        if 'turn' in m:
            change += f' rotate({value(m["turn"], now, smooth):.2f} {cx:.2f} {cy:.2f})'
        if 'grow' in m:
            s = max(0.001, value(m['grow'], now, smooth))
            change += f' translate({cx:.2f} {cy:.2f}) scale({s:.4f}) translate({-cx:.2f} {-cy:.2f})'
        g.set('transform', change)
        if 'fade' in m:
            g.set('opacity', f'{min(1, max(0, value(m["fade"], now, smooth))):.3f}')
        if 'draw' in m:  # a line that draws itself
            p = min(1, max(0, value(m['draw'], now, smooth)))
            for line in el.iter():
                if line.tag.removeprefix(SVG) in ('path', 'line', 'polyline', 'polygon', 'circle', 'ellipse', 'rect'):
                    long = length(line) * 1.01 + .5
                    line.set('stroke-dasharray', f'{p * long:.2f} {2 * long:.2f}')
                    if p == 0:
                        line.set('stroke-opacity', '0')
        spot = list(parent).index(el)
        parent.remove(el)
        g.append(el)
        parent.insert(spot, g)
    return ET.tostring(root, encoding='unicode')


def rsvg():
    try:
        import cairo
        import gi
        gi.require_version('Rsvg', '2.0')
        from gi.repository import Rsvg
        gi.require_foreign('cairo')
    except (ImportError, ValueError):
        raise Mistake('this laptop misses what draws pictures (librsvg for Python); use text, table or cards instead') from None
    return cairo, Rsvg


def paint(text, w, h, back, path):
    cairo, Rsvg = rsvg()
    zoom = WIDE / w
    surface = cairo.ImageSurface(cairo.FORMAT_RGB24, WIDE, max(1, round(h * zoom)))
    ctx = cairo.Context(surface)
    ctx.set_source_rgb(*(int(back[i:i + 2], 16) / 255 for i in (1, 3, 5)))
    ctx.paint()
    area = Rsvg.Rectangle()
    area.x, area.y, area.width, area.height = 0, 0, WIDE, surface.get_height()
    Rsvg.Handle.new_from_data(text.encode()).render_document(ctx, area)
    surface.write_to_png(path)
    return surface.get_height()


def one_frame(job):
    text, todo, centres, t, w, h, back, path = job
    return paint(frame_svg(text, todo, centres, t), w, h, back, path)


def centres_of(text, todo):
    _, Rsvg = rsvg()
    handle, out = Rsvg.Handle.new_from_data(text.encode()), {}
    root = ET.fromstring(text)
    x, y, w, h = (float(v) for v in re.split(r'[\s,]+', root.get('viewBox').strip()))
    page = Rsvg.Rectangle()
    page.x, page.y, page.width, page.height = 0, 0, w, h
    for m in todo:
        _, ink, _ = handle.get_geometry_for_layer('#' + m['id'], page)
        out[m['id']] = (ink.x + ink.width / 2 + x, ink.y + ink.height / 2 + y)
    return out


def fit_words(root, w, h):
    """Claude guesses how wide words are. If some run over the edge, make the page bigger so all of them show."""
    _, Rsvg = rsvg()
    words = [el for el in root.iter(SVG + 'text') if ''.join(el.itertext()).strip()]
    had = [el.get('id') for el in words]
    for i, el in enumerate(words):
        el.set('id', f'vivi-words-{i}')
    handle = Rsvg.Handle.new_from_data(ET.tostring(root))
    page = Rsvg.Rectangle()
    page.x, page.y, page.width, page.height = 0, 0, w, h
    left = top = 0
    right, bottom, edge = w, h, 8
    for i, el in enumerate(words):
        _, ink, _ = handle.get_geometry_for_layer(f'#vivi-words-{i}', page)
        if ink.width and ink.height:
            left, top = min(left, ink.x - edge if ink.x < 0 else 0), min(top, ink.y - edge if ink.y < 0 else 0)
            right = max(right, ink.x + ink.width + edge if ink.x + ink.width > w else w)
            bottom = max(bottom, ink.y + ink.height + edge if ink.y + ink.height > h else h)
        if had[i] is None:
            del el.attrib['id']
        else:
            el.set('id', had[i])
    wide, tall = right - left, bottom - top
    if wide > w * 1.5 or tall > h * 1.5:
        raise Mistake('some words are far outside the drawing; move them in or shorten them')
    x, y = (float(v) for v in re.split(r'[\s,]+', root.get('viewBox').strip())[:2])
    root.set('viewBox', f'{x + left:.1f} {y + top:.1f} {wide:.1f} {tall:.1f}')
    return wide, tall


def saved_path(name):
    if not isinstance(name, str) or not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,39}', name):
        raise Mistake('a saved name is small letters, digits and dashes, like solar-eclipse')
    return os.path.join(SAVED, name + '.json')


def tidy():
    for entry in os.scandir(CACHE):
        if time.time() - entry.stat().st_mtime > KEEP_DAYS * 86400:
            shutil.rmtree(entry.path, ignore_errors=True)


def main(d):
    with open(THEME) as f:
        c = json.load(f)
    c['names'] = [k for k, v in c.items() if isinstance(v, str) and v.startswith('#')]
    if d.get('type') == 'saved':
        try:
            with open(saved_path(d.get('name'))) as f:
                d = json.load(f)
        except OSError:
            raise Mistake(f'there is no saved drawing called {d.get("name")!r}') from None
    keep = d.pop('save', None)
    if keep is not None:
        saved_path(keep)

    name = hashlib.sha256(json.dumps([VERSION, c, d], sort_keys=True).encode()).hexdigest()[:32]
    folder = os.path.join(CACHE, name)
    about = os.path.join(folder, 'about.json')
    try:
        with open(about) as f:
            answer = json.load(f)
        os.utime(folder)
    except (OSError, ValueError):
        todo = []
        if d.get('type') == 'chart':
            w, h, inside = chart(d, c)
            text = f'<svg xmlns="{SVG[1:-1]}" viewBox="0 0 {w} {h:.0f}" font-family="{FONT}" font-size="15">{inside}</svg>'
        elif d.get('type') == 'big':
            words = str(d.get('text', ''))[:24]
            if not words.strip():
                raise Mistake('"big" needs "text"')
            size = min(120, 1000 / sum(1.05 if ord(ch) > 0x1100 else .62 for ch in words) * .62)
            w, h = 640, size * 1.35
            text = (f'<svg xmlns="{SVG[1:-1]}" viewBox="0 0 640 {h:.0f}"><text x="320" y="{size * 1.03:.0f}" text-anchor="middle" font-size="{size:.0f}" '
                    f'font-family="Noto Sans, Noto Sans CJK JP, sans-serif" fill="{c["bright"]}">{esc(words)}</text></svg>')
        elif d.get('type') == 'drawing':
            root, w, h = parse(d.get('svg'), c)
            todo = moves(d, root)
            w, h = fit_words(root, w, h)
            text = ET.tostring(root, encoding='unicode')
        else:
            raise Mistake(f'cannot draw a {d.get("type")!r}')
        os.makedirs(CACHE, mode=0o700, exist_ok=True)
        work = f'{folder}.{os.getpid()}'
        os.makedirs(work, mode=0o700)
        try:
            answer = {'file': os.path.join(folder, '0.png'), 'width': WIDE}
            if todo:
                seconds = min(MOST_SECONDS, max(.5, number(d.get('seconds', 4), 'seconds')))
                count, centres = max(2, round(seconds * FPS)), centres_of(text, todo)
                jobs = [(text, todo, centres, i / (count - 1), w, h, c['surface'], f'{work}/{i}.png') for i in range(count)]
                with ProcessPoolExecutor(min(8, os.cpu_count() or 1)) as pool:
                    answer['height'] = list(pool.map(one_frame, jobs, chunksize=4))[0]
                answer |= {'file': os.path.join(folder, '%d.png'), 'frames': count, 'fps': FPS}
            else:
                answer['height'] = paint(text, w, h, c['surface'], f'{work}/0.png')
            with open(f'{work}/about.json', 'w') as f:
                json.dump(answer, f)
            try:
                os.rename(work, folder)
            except OSError:
                pass  # another chat drew the same thing at the same time
        finally:
            shutil.rmtree(work, ignore_errors=True)
        try:
            tidy()
        except OSError:
            pass
    if keep and d.get('type') == 'drawing':
        os.makedirs(SAVED, mode=0o700, exist_ok=True)
        with open(saved_path(keep), 'w') as f:
            json.dump(d, f, ensure_ascii=False)
    print(json.dumps(answer))


if __name__ == '__main__':
    try:
        main(json.loads(sys.argv[1]))
    except Mistake as e:
        sys.exit(print(e, file=sys.stderr) or 2)
    except Exception as e:  # a drawing librsvg can't read, a full disk...
        sys.exit(print(f'could not draw this: {type(e).__name__}: {e}', file=sys.stderr) or 2)
