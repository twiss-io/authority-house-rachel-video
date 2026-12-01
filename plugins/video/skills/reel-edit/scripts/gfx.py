"""Drawing primitives for the overlay layer (PIL only).

The kit uses macOS system fonts. To use a brand font instead, override an entry
in FONT_FILES from the project file before anything is drawn, e.g.
    e.gfx.FONT_FILES['heavy'] = ('/path/to/Brand-Black.otf', None, None)
"""
import glob
import math
import os
from functools import lru_cache
from PIL import Image, ImageDraw, ImageFont, ImageFilter

W, H = 1080, 1920
FPS = 30
WHITE = (255, 255, 255)

_AVENIR = '/System/Library/Fonts/Avenir Next.ttc'
_NEWYORK = '/System/Library/Fonts/NewYork.ttf'
_NEWYORK_I = '/System/Library/Fonts/NewYorkItalic.ttf'


def _cjk_file():
    # PingFang lives in a hashed asset folder on recent macOS, so look for it instead of hard-coding the path
    for pat in ('/System/Library/AssetsV2/com_apple_MobileAsset_Font*/*/AssetData/PingFang.ttc',
                '/System/Library/Fonts/PingFang.ttc', '/System/Library/Fonts/Hiragino Sans GB.ttc',
                '/System/Library/Fonts/STHeiti Medium.ttc'):
        hits = sorted(glob.glob(pat))
        if hits:
            return hits[0]
    return None


_CJK = _cjk_file()
_CJK_BOLD = {'PingFang.ttc': ('PingFang SC', 'Semibold'), 'Hiragino Sans GB.ttc': ('Hiragino Sans GB', 'W6'),
             'STHeiti Medium.ttc': ('Heiti SC', 'Medium')}
_CJK_MED = {'PingFang.ttc': ('PingFang SC', 'Medium'), 'Hiragino Sans GB.ttc': ('Hiragino Sans GB', 'W3'),
            'STHeiti Medium.ttc': ('Heiti SC', 'Medium')}

# kind -> (file, family, style); family/style None = first face in the file
FONT_FILES = {
    'heavy': (_AVENIR, 'Avenir Next', 'Heavy'),
    'bold': (_AVENIR, 'Avenir Next', 'Bold'),
    'demi': (_AVENIR, 'Avenir Next', 'Demi Bold'),
    'medium': (_AVENIR, 'Avenir Next', 'Medium'),
    'regular': (_AVENIR, 'Avenir Next', 'Regular'),
}
if _CJK:
    FONT_FILES['zh'] = (_CJK,) + _CJK_BOLD[os.path.basename(_CJK)]
    FONT_FILES['zhm'] = (_CJK,) + _CJK_MED[os.path.basename(_CJK)]


@lru_cache(None)
def _face_index(path, family, style):
    if family is None:
        return 0
    for i in range(96):
        try:
            f = ImageFont.truetype(path, 20, index=i)
        except Exception:
            break
        if f.getname() == (family, style):
            return i
    raise KeyError(f'{family} {style} not found in {path}')


@lru_cache(None)
def font(kind, size):
    """kind: heavy | bold | demi | medium | regular (Avenir Next) | zh | zhm (PingFang SC)."""
    if kind not in FONT_FILES:
        raise KeyError(f'no font registered for "{kind}" (CJK fonts need PingFang/Hiragino/Heiti on this Mac)')
    path, family, style = FONT_FILES[kind]
    if not os.path.exists(path):
        raise FileNotFoundError(f'{path} is missing. This kit expects macOS system fonts; override gfx.FONT_FILES["{kind}"] to use another font.')
    return ImageFont.truetype(path, size, index=_face_index(path, family, style))


@lru_cache(None)
def ny(size, weight=560, italic=False):
    """Apple's New York serif (variable font). Used only for emphasised caption words."""
    f = ImageFont.truetype(_NEWYORK_I if italic else _NEWYORK, size)
    f.set_variation_by_axes([max(12, min(256, size)), weight, 0])
    return f


def has_cjk(s):
    return any('⺀' <= c <= '鿿' or '＀' <= c <= '￯' or '　' <= c <= '〿' for c in s)


def shadowed(im, radius=14, offset=(0, 8), alpha=110, pad=None):
    """Return a new image with a soft drop shadow behind `im`."""
    pad = pad or radius * 3
    out = Image.new('RGBA', (im.width + pad * 2, im.height + pad * 2), (0, 0, 0, 0))
    a = im.split()[3].point(lambda v: v * alpha // 255)
    sh = Image.new('RGBA', im.size, (0, 0, 0, 255))
    sh.putalpha(a)
    out.alpha_composite(sh, (pad + offset[0], pad + offset[1]))
    out = out.filter(ImageFilter.GaussianBlur(radius))
    out.alpha_composite(im, (pad, pad))
    return out


def _is_img(p):
    return len(p) == 2 and p[0] == 'img'


def rich_line(parts, gap=0):
    """One line of mixed runs. parts: (text, font, fill, stroke_w, stroke_fill) or ('img', image)."""
    items = []
    for p in parts:
        if _is_img(p):
            im = p[1]
            items.append(('img', im, im.width, im.height, 0))
        else:
            txt, f, fill, sw, sf = p
            asc, desc = f.getmetrics()
            items.append(('txt', (txt, f, fill, sw, sf), f.getlength(txt), asc + desc, asc))
    maxsw = max([p[3] for p in parts if not _is_img(p)] + [0])
    asc = max([it[4] for it in items] + [0])
    hgt = max(it[3] for it in items)
    width = int(sum(it[2] for it in items) + gap * (len(items) - 1)) + maxsw * 2 + 4
    im = Image.new('RGBA', (width, int(hgt) + maxsw * 2 + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = maxsw + 2
    for it in items:
        if it[0] == 'img':
            im.alpha_composite(it[1], (int(x), int((im.height - it[3]) / 2)))
        else:
            txt, f, fill, sw, sf = it[1]
            a, _ = f.getmetrics()
            d.text((x, maxsw + 2 + asc - a), txt, font=f, fill=fill, stroke_width=sw, stroke_fill=sf)
        x += it[2] + gap
    return im


def stack(images, gap=8, align='center', pad=0):
    w = max(i.width for i in images) + pad * 2
    h = sum(i.height for i in images) + gap * (len(images) - 1) + pad * 2
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    y = pad
    for i in images:
        x = pad if align == 'left' else (w - i.width) // 2 if align == 'center' else w - i.width - pad
        out.alpha_composite(i, (x, y))
        y += i.height + gap
    return out


def hstack(images, gap=8, align='center'):
    w = sum(i.width for i in images) + gap * (len(images) - 1)
    h = max(i.height for i in images)
    out = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    x = 0
    for i in images:
        y = (h - i.height) // 2 if align == 'center' else 0
        out.alpha_composite(i, (x, y))
        x += i.width + gap
    return out


def rrect(size, radius, fill, outline=None, width=0, ss=3):
    """Anti-aliased rounded rect via supersampling."""
    w, h = size
    im = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w * ss - 1, h * ss - 1), radius * ss, fill=fill, outline=outline, width=width * ss)
    return im.resize((w, h), Image.LANCZOS)


def rotate(im, deg):
    return im.rotate(deg, resample=Image.BICUBIC, expand=True)


def with_alpha(im, a):
    if a >= 0.999:
        return im
    out = im.copy()
    out.putalpha(im.split()[3].point(lambda v: int(v * a)))
    return out


def scaled(im, s):
    if abs(s - 1) < 0.004:
        return im
    return im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.BILINEAR)


def paste_center(frame, im, cx, cy):
    """Alpha-composite `im` centred on (cx, cy), cropping at the frame edges."""
    x = int(round(cx - im.width / 2))
    y = int(round(cy - im.height / 2))
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(im.width, frame.width - x), min(im.height, frame.height - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    if (sx0, sy0, sx1, sy1) != (0, 0, im.width, im.height):
        im = im.crop((sx0, sy0, sx1, sy1))
    frame.alpha_composite(im, (x + sx0, y + sy0))


def tracked(txt, f, fill, tracking):
    """Letter-spaced text (small caps labels)."""
    widths = [f.getlength(c) for c in txt]
    asc, desc = f.getmetrics()
    w = int(sum(widths) + tracking * (len(txt) - 1)) + 4
    im = Image.new('RGBA', (w, asc + desc + 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x = 2
    for c, cw in zip(txt, widths):
        d.text((x, 2), c, font=f, fill=fill)
        x += cw + tracking
    bb = im.getbbox()
    return im.crop((0, bb[1], im.width, bb[3])) if bb else im


def arrow(size=30, color=WHITE, pad=10):
    """Right-pointing arrow drawn by hand (Avenir has no arrow glyph: "→" renders as a box)."""
    ss = 4
    w, h = int(size * 1.5) + pad * 2, size
    im = Image.new('RGBA', (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = h * ss // 2
    x0, x1 = pad * ss, (w - pad) * ss
    t = max(2, int(size * 0.14)) * ss
    d.line((x0, y, x1 - t, y), fill=color + (255,), width=t)
    a = int(size * 0.32) * ss
    d.polygon([(x1, y), (x1 - a, y - a), (x1 - a, y + a)], fill=color + (255,))
    return im.resize((w, h), Image.LANCZOS)


# ---------------------------------------------------------------- easing
def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out(p):
    p = clamp(p)
    return 1 - (1 - p) ** 3


def ease_in(p):
    p = clamp(p)
    return p ** 3


def ease_io(p):
    p = clamp(p)
    return 3 * p * p - 2 * p * p * p


def back_out(p, s=1.2):
    p = clamp(p)
    p -= 1
    return p * p * ((s + 1) * p + s) + 1


class El:
    """An overlay element with an in and out animation.

    anim_in:  rise (fade + 28 px upward drift, the default look) | fade | left | right | up | down
    anim_out: fade | left | right | up | down
    The slide-ins overshoot very slightly; there is deliberately no bounce, pop or stamp.
    """

    def __init__(self, img, t0, t1, pos, anim_in='rise', anim_out='fade', din=0.4, dout=0.22, z=0):
        self.img = img
        self.t0, self.t1, self.pos = t0, t1, pos
        self.ai, self.ao, self.din, self.dout = anim_in, anim_out, din, dout
        self.z = z

    def draw(self, frame, t):
        if t < self.t0 or t >= self.t1:
            return
        cx, cy = self.pos
        a = 1.0
        pin = (t - self.t0) / self.din
        pout = (self.t1 - t) / self.dout
        if pin < 1:
            if self.ai == 'fade':
                a = ease_out(pin)
            elif self.ai == 'rise':
                a = ease_out(pin)
                cy += 28 * (1 - ease_out(pin))
            elif self.ai in ('left', 'right', 'up', 'down'):
                k = 1 - back_out(pin, 1.2)
                dx, dy = {'left': (-700, 0), 'right': (700, 0), 'up': (0, 500), 'down': (0, -500)}[self.ai]
                cx += dx * k
                cy += dy * k
                a = clamp(pin * 3)
        if pout < 1:
            if self.ao == 'fade':
                a *= clamp(pout)
            elif self.ao in ('left', 'right', 'up', 'down'):
                k = ease_in(1 - pout)
                dx, dy = {'left': (-800, 0), 'right': (800, 0), 'up': (0, -600), 'down': (0, 600)}[self.ao]
                cx += dx * k
                cy += dy * k
                a *= clamp(pout * 2)
        paste_center(frame, with_alpha(self.img, a), cx, cy)
