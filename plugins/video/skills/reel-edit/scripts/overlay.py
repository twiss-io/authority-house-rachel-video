"""House-style overlay components: bold type straight on the footage, one highlight colour, no cards.

Everything here returns an RGBA image (or a list of them, for build-up "states").
`tn` is the tone: 'white' (white type, dark halo) or 'ink' (dark type, light halo).
Pick it with engine.tone(), which samples the footage behind the text.

Run-lists: a line of text is a list of runs, each one of
    'plain text' | ('hl', 'text on the yellow chip') | ('dim', 'text at 60%') |
    ('ghost', 'invisible text that still takes up space') | ('img', image)
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import gfx
from gfx import El, font, rich_line, stack, hstack, rrect, shadowed, rotate, with_alpha, clamp, ease_io, arrow, WHITE

HL = (255, 221, 74)        # the one highlight colour
INKC = (20, 19, 18)        # dark type and text on the highlight chip
SOFT = (255, 229, 163)     # emphasised caption words
SHADOW = (10, 9, 8)
LEFT = 64                  # left margin for top text
TOP = 330                  # top of the main overlay text block
CHAPTER_TOP = 236          # top of the chapter label
HALO_PAD = 46              # transparent padding halo() adds on every side


def halo(fill_im, tn='white', k=1.0):
    """Soft glow so type reads on footage: dark behind white type, light behind dark type. No box."""
    pad = HALO_PAD
    out = Image.new('RGBA', (fill_im.width + pad * 2, fill_im.height + pad * 2), (0, 0, 0, 0))
    base = Image.new('RGBA', out.size, (0, 0, 0, 0))
    base.alpha_composite(fill_im, (pad, pad))
    a = base.split()[3]
    col = SHADOW if tn == 'white' else (255, 255, 255)
    kk = k * (1.0 if tn == 'white' else 0.9)
    far = a.filter(ImageFilter.GaussianBlur(18)).point(lambda v: min(255, int(v * 1.1 * kk)))
    near = a.filter(ImageFilter.GaussianBlur(3)).point(lambda v: min(255, int(v * 0.8 * kk)))
    for layer, off in ((far, (0, 5)), (near, (0, 2))):
        sh = Image.new('RGBA', out.size, col + (255,))
        sh.putalpha(layer)
        out.alpha_composite(sh, off)
    out.alpha_composite(fill_im, (pad, pad))
    return out


def tcol(tn, a=255):
    return (WHITE if tn == 'white' else INKC) + (a,)


def hl_chip(txt, f):
    """Dark text on the yellow highlight chip."""
    t = rich_line([(txt, f, INKC, 0, None)])
    padx = int(f.size * 0.17)
    bg = rrect((t.width + padx * 2, t.height + 2), int(f.size * 0.13), HL + (255,))
    bg.alpha_composite(t, (padx, 1))
    return bg


def line(runs, size, tn='white', kind='heavy'):
    f = font(kind, size)
    parts = []
    for r in runs:
        if isinstance(r, str):
            parts.append((r, f, tcol(tn), 0, None))
        elif r[0] == 'hl':
            parts.append(('img', hl_chip(r[1], f)))
        elif r[0] == 'dim':
            parts.append((r[1], f, tcol(tn, 150), 0, None))
        elif r[0] == 'ghost':
            parts.append((r[1], f, (0, 0, 0, 0), 0, None))
        elif r[0] == 'img':
            parts.append(('img', r[1]))
        else:
            raise ValueError(f'unknown run {r!r}')
    return rich_line(parts)


def lines(rows, gap=-10):
    return stack(rows, gap=gap, align='left')


def spacer(h):
    return Image.new('RGBA', (10, h), (0, 0, 0, 0))


def headline(rows, size=80, tn='white', kind='heavy', gap=-10):
    """One or more lines of big type. rows: a run-list, or a list of run-lists."""
    if rows and isinstance(rows[0], (str, tuple)):
        rows = [rows]
    return halo(lines([line(r, size, tn, kind) for r in rows], gap=gap), tn)


def build_up(blocks, tn='white', gap=-10):
    """States that accumulate: state k shows blocks[0..k]. Each block is a list of row images (from line()/spacer())."""
    out, rows = [], []
    for b in blocks:
        rows = rows + list(b)
        out.append(halo(lines(rows, gap=gap), tn))
    return out


def tick_mark(size, tn='white'):
    ss = 4
    im = Image.new('RGBA', (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = [(0.10, 0.55), (0.38, 0.82), (0.92, 0.20)]
    d.line([(x * size * ss, y * size * ss) for x, y in pts], fill=tcol(tn), width=int(size * ss * 0.16), joint='curve')
    return im.resize((size, size), Image.LANCZOS)


def checklist_states(items, tn='white', punch=None, size=60, punch_size=72):
    """Ticked items appearing one by one. With `punch` (a run-list) a last state dims the list and adds the verdict."""
    out = []
    for k in range(1, len(items) + 1):
        rows = [line([('img', tick_mark(int(size * 2 / 3), tn)), '  ' + c], size, tn) for c in items[:k]]
        out.append(halo(lines(rows, gap=-12), tn))
    if punch:
        rows = [line([('img', with_alpha(tick_mark(int(size * 2 / 3), tn), 0.55)), ('dim', '  ' + c)], size, tn) for c in items]
        rows += [spacer(22), line(punch, punch_size, tn)]
        out.append(halo(lines(rows, gap=-12), tn))
    return out


def chain_states(names, tn='white', punch=None, size=58):
    """A -> B -> C built up one link at a time (later links are reserved invisibly so nothing shifts)."""
    ar = arrow(int(size * 0.59), WHITE if tn == 'white' else INKC, 16)
    blank = Image.new('RGBA', ar.size, (0, 0, 0, 0))
    out = []
    for k in range(1, len(names) + 1):
        runs = []
        for i, nm in enumerate(names):
            if i:
                runs.append(('img', ar if i < k else blank))
            runs.append(nm if i < k else ('ghost', nm))
        out.append(halo(lines([line(runs, size, tn)]), tn))
    if punch:
        runs = []
        for i, nm in enumerate(names):
            if i:
                runs.append(('img', ar))
            runs.append(nm)
        out.append(halo(lines([line(runs, size, tn), spacer(20), line(punch, size, tn)], gap=-10), tn))
    return out


def option_text(n, title, sub, tn='white'):
    """Numbered option: big number on the highlight chip, title, one line of detail."""
    chip = hl_chip(str(n), font('heavy', 96))
    txt = lines([line([title], 76, tn), line([sub], 38, tn, 'bold')], gap=-12)
    return halo(hstack([chip, txt], gap=30), tn)


def progress_states(rows, labels, tn='white', source=None, n=20, width=720, size=80):
    """A headline over a bar that fills left to right (use with engine.filling()). Returns n images, empty to full.

    rows: list of run-lists for the headline; labels: evenly spaced marks along the bar;
    source: optional small attribution line. Cite a real source and look it up first.
    """
    out = []
    for p in np.linspace(0, 1, n):
        bar = Image.new('RGBA', (width, 86), (0, 0, 0, 0))
        d = ImageDraw.Draw(bar)
        d.rounded_rectangle((0, 10, width, 16), 3, fill=tcol(tn, 110))
        fw = int(width * clamp(p))
        if fw > 8:
            d.rounded_rectangle((0, 7, fw, 19), 6, fill=HL + (255,))
        for i, lab in enumerate(labels):
            x = width * i / max(1, len(labels) - 1)
            xx = clamp(x - 9, 0, width - 18)
            d.ellipse((xx, 4, xx + 18, 22), fill=(HL + (255,)) if p * width >= x - 1 else tcol(tn))
            tw = font('bold', 30).getlength(lab)
            d.text((clamp(x - tw / 2, 0, width - tw), 40), lab, font=font('bold', 30), fill=tcol(tn))
        body = [line(r, size, tn) for r in rows] + [spacer(40), bar]
        if source:
            body.append(line([('dim', source)], 23, tn, 'bold'))
        out.append(halo(lines(body, gap=-12), tn))
    return out


def photo_insert(im, radius=20, border=8, rot=0.0):
    """A real screenshot or product photo as a white-bordered print with a soft shadow."""
    im = im.convert('RGBA')
    w, h = im.width + border * 2, im.height + border * 2
    bg = rrect((w, h), radius + border, (255, 255, 255, 255))
    inner = im.copy()
    inner.putalpha(rrect(im.size, radius, (255, 255, 255, 255)).split()[3])
    bg.alpha_composite(inner, (border, border))
    out = shadowed(bg, 22, (0, 14), 110, pad=60)
    return rotate(out, rot) if rot else out


def marker_ellipse(size, box, color=(255, 255, 255, 255), width=7, seed=3):
    """Slightly imperfect hand-drawn loop, for circling something on a photo insert. size: canvas; box: x0,y0,x1,y1."""
    ss = 3
    im = Image.new('RGBA', (size[0] * ss, size[1] * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    r = np.random.default_rng(seed)
    x0, y0, x1, y1 = box
    cx, cy, rx, ry = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2
    pts = []
    n = 90
    for i in range(n + 9):
        th = -2.6 + 2 * math.pi * i / n
        wob = 1 + 0.035 * math.sin(th * 3 + 1.3) + 0.012 * r.standard_normal()
        grow = 1 + 0.06 * i / n
        pts.append(((cx + rx * wob * grow * math.cos(th)) * ss, (cy + ry * wob * grow * math.sin(th)) * ss))
    d.line(pts, fill=color, width=width * ss, joint='curve')
    return im.resize(size, Image.LANCZOS)


def chapter_label(n, txt, tn='white'):
    """Small numbered chapter label: '01' on the chip + letter-spaced caps."""
    num = hl_chip(f'{n:02d}', font('heavy', 27))
    t = gfx.tracked(txt.upper(), font('heavy', 28), tcol(tn), 5)
    return halo(hstack([num, t], gap=16), tn, k=1.6 if tn == 'white' else 1.0)


def share_pointer(label='Share'):
    """Highlight chip + fat arrow pointing right, for nudging toward the app's share button on the right rail."""
    ss = 3
    L, Hh, th = 150, 96, 30
    im = Image.new('RGBA', (L * ss, Hh * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    y = Hh * ss // 2

    def shape(grow, col):
        d.line((22 * ss, y, (L - 44) * ss, y), fill=col, width=(th + grow * 2) * ss)
        d.ellipse(((22 - th / 2 - grow) * ss, y - (th / 2 + grow) * ss, (22 + th / 2 + grow) * ss, y + (th / 2 + grow) * ss), fill=col)
        a = 40 + grow
        d.polygon([((L - 4 + grow) * ss, y), ((L - 56 - grow) * ss, y - a * ss), ((L - 56 - grow) * ss, y + a * ss)], fill=col)

    shape(6, INKC + (255,))
    shape(0, HL + (255,))
    arr = im.resize((L, Hh), Image.LANCZOS)
    return halo(hstack([hl_chip(label, font('heavy', 50)), arr], gap=14), 'white', k=0.9)


class Nudge(El):
    """An element that drifts 16 px right and back, 1.5 times a second (for pointers)."""

    def draw(self, frame, t):
        base = self.pos
        self.pos = (base[0] + 16 * (0.5 + 0.5 * math.sin((t - self.t0) * 2 * math.pi * 1.5)), base[1])
        super().draw(frame, t)
        self.pos = base


class Filling(El):
    """Steps through a list of images between t_fill0 and t_fill1 (e.g. progress_states)."""

    def __init__(self, cards, t_fill0, t_fill1, *a, **kw):
        super().__init__(cards[0], *a, **kw)
        self.cards, self.f0, self.f1 = cards, t_fill0, t_fill1

    def draw(self, frame, t):
        if t < self.t0 or t >= self.t1:
            return
        p = ease_io((t - self.f0) / max(0.2, self.f1 - self.f0))
        self.img = self.cards[int(round(clamp(p) * (len(self.cards) - 1)))]
        super().draw(frame, t)
