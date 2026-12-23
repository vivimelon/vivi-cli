#!/usr/bin/env python3
"""Turn a wallpaper into an ASCII-art SVG: make-roses.py <image> <mod folder>"""
import sys, json, colorsys
from PIL import Image, ImageOps, ImageFilter, ImageChops
from xml.sax.saxutils import escape
src, mod = sys.argv[1:3]
CW, CH = 8, 15; W, H = 1920, 1200; C, R = W//CW, H//CH
big = ImageOps.fit(Image.open(src).convert('RGB'), (W, H))
im = big.resize((C, R), Image.LANCZOS)
# Brightness evened out region by region, so petals in the dark roses show too.
cr, cg, cb = big.split()
val = ImageChops.lighter(ImageChops.lighter(cr, cg), cb).filter(ImageFilter.GaussianBlur(2))
lo = val.resize((480, 300)).filter(ImageFilter.MinFilter(41)).filter(ImageFilter.GaussianBlur(22)).resize((C, R))
hi = val.resize((480, 300)).filter(ImageFilter.MaxFilter(41)).filter(ImageFilter.GaussianBlur(22)).resize((C, R))
val = val.resize((C, R), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.2, 130, 0))
RAMP = " .,:;-~=+*xoX#%@"
# colour layers: name -> (dim, mid, bright), all from the Gothic palette
PAL = {'red': ('#5a1424', '#a3172f', '#e0475e'), 'violet': ('#3f2a52', '#6d4a86', '#c07fc8'),
       'bone': ('#2b2229', '#4a3f48', '#8a7e88')}
layers = {}
for y in range(R):
    for x in range(C):
        r, g, b = (v/255 for v in im.getpixel((x, y)))
        h, s, v = colorsys.rgb_to_hsv(r, g, b)
        q, a, z = (i.getpixel((x, y))/255 for i in (val, lo, hi))
        local = min(1, max(0, (q - a) / max(.22, z - a)))
        t = min(1, (.72*local + .28*q) * (1.12 if s > .55 else .8))
        t = max(0, t - .1) / .9
        ch = RAMP[min(len(RAMP)-1, int(t*len(RAMP)))]
        if ch == ' ': continue
        hue = 'violet' if s > .2 and .68 < h < .88 else 'red' if s > .45 and (h > .88 or h < .06) else 'bone'
        col = PAL[hue][0 if t < .27 else 1 if t < .58 else 2]
        layers.setdefault(col, {}).setdefault(y, {})[x] = ch
out = []
for col, rows in layers.items():
    out.append(f'<g fill="{col}">')
    for y, cells in rows.items():
        # Plain spaces only: the app rewrites a no-break space as '&nbsp;', which
        # breaks the SVG and its 131,072 limit. A long gap starts a new <text>.
        xs, runs = sorted(cells), []
        for x in xs:
            if runs and x - runs[-1][1] <= 40: runs[-1][1] = x
            else: runs.append([x, x])
        for a, z in runs:
            t = ''.join(cells.get(i, ' ') for i in range(a, z+1))
            out.append(f'<text x="{a*CW}" y="{y*CH+12}" textLength="{len(t)*CW}">{escape(t)}</text>')
    out.append('</g>')
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" preserveAspectRatio="xMidYMid slice">'
       '<style>text{white-space:pre}</style>' f'<rect width="{W}" height="{H}" fill="#0e0b10"/>'
       '<g font-family="JetBrainsMono Nerd Font Mono, JetBrains Mono, monospace" font-size="13.3" font-weight="700" style="font-variant-ligatures:none">'
       + ''.join(out) + '</g></svg>')
open(f'{mod}/hooks/roses.ts', 'w').write(
    '// Made by tools/make-roses.py from the wallpaper.\nexport const ROSES = ' + json.dumps(svg, ensure_ascii=False) + '\n')
if len(sys.argv) > 3:
    open(sys.argv[3], 'w').write(svg)
print('svg characters', len(svg), 'text rows', svg.count('<text'))
assert '\u00a0' not in svg and len(svg) < 120000, 'the app would drop this scene'
