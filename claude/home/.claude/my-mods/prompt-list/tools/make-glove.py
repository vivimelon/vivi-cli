"""Draws the pointing glove (our own drawing, a nod to old game menus) and writes hooks/glove.ts."""
import base64, io, pathlib, sys
from PIL import Image, ImageDraw
W, H, K = 160, 128, 8                      # 5 cells by 2 rows; drawn 8 times bigger, then shrunk
INK, WHITE = (20, 14, 18, 255), (250, 246, 240, 255)

def shapes(d, grow, fill):
    def pill(x0, y0, x1, y1, r):
        d.rounded_rectangle([(x0 - grow) * K, (y0 - grow) * K, (x1 + grow) * K, (y1 + grow) * K], (r + grow) * K, fill=fill)
    pill(34, 34, 98, 106, 26)              # palm
    pill(66, 37, 154, 61, 12)              # pointing finger
    pill(64, 57, 112, 77, 10)              # three curled fingers
    pill(62, 73, 107, 92, 9.5)
    pill(58, 88, 98, 107, 9.5)
    for i in range(41):                    # thumb: a row of circles from palm to tip
        x, y, r = 56 + i * .4, 52 - i * .75, 14 - i * .05 + grow
        d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=fill)

im = Image.new('RGBA', (W * K, H * K), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
def cuff(grow, fill):
    d.rounded_rectangle([(8 - grow) * K, (30 - grow) * K, (32 + grow) * K, (110 + grow) * K], (11 + grow) * K, fill=fill)
shapes(d, 5, INK); cuff(5, INK)
shapes(d, 0, WHITE); cuff(0, WHITE)
def line(pts, w=4, c=INK):
    d.line([(x * K, y * K) for x, y in pts], fill=c, width=w * K, joint='curve')
    for x, y in (pts[0], pts[-1]): d.ellipse([(x - w / 2) * K, (y - w / 2) * K, (x + w / 2) * K, (y + w / 2) * K], fill=c)
line([(82, 60), (108, 60)]); line([(80, 75), (106, 75)]); line([(76, 90), (98, 90)])     # finger gaps
for y in (56, 70, 84): line([(42, y), (58, y)], 4)                                         # three darts
im = im.resize((W, H), Image.LANCZOS)
b = io.BytesIO(); im.save(b, 'PNG', optimize=True)
root = pathlib.Path(__file__).resolve().parent.parent
(root / 'hooks').mkdir(exist_ok=True)
(root / 'hooks/glove.ts').write_text(f"// Made by tools/make-glove.py\nexport const GLOVE =\n  '{base64.b64encode(b.getvalue()).decode()}'\n")
if len(sys.argv) > 1:                      # preview on the chat's own background
    p = Image.new('RGBA', (900, 300), (14, 11, 16, 255)); p.alpha_composite(im.resize((320, 256)), (10, 20))
    p.alpha_composite(im.resize((90, 76), Image.LANCZOS), (380, 100)); p.alpha_composite(im.resize((48, 38), Image.LANCZOS), (520, 118)); p.save(sys.argv[1])
print(len(b.getvalue()), 'bytes')
