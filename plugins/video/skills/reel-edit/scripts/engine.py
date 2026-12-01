"""Render engine: cuts + punch-ins + captions + overlays + audio mix, driven by a project file.

    python3 engine.py <project.py> info                 # timeline, cut points, caption match, faces
    python3 engine.py <project.py> stills 1.2,5,9 name  # contact sheet -> <work>/stills/name.jpg
    python3 engine.py <project.py> frame 5.0 name       # one full-resolution frame -> <work>/stills/name.png
    python3 engine.py <project.py> audio                # <work>/mix.wav, mix_nomusic.wav and stems
    python3 engine.py <project.py> video                # <work>/video_only.mp4 (then run finish.sh)

The project file defines RAW, SEGS and build(e); see example_project.py. `e` is this module,
so everything below (at, seg_t, add_tl, add_states, tone, sfx, chapter, ...) is the project's toolbox.
"""
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import gfx                                   # noqa: E402
import synth                                 # noqa: E402
import timeline as TL                        # noqa: E402
from gfx import (W, H, FPS, El, font, rich_line, stack, hstack, with_alpha, paste_center, clamp,   # noqa: E402,F401
                 ease_out, ease_in, ease_io, WHITE, has_cjk, rotate, rrect, arrow)
from overlay import *                        # noqa: E402,F401,F403
from overlay import HL, INKC, SOFT, SHADOW, LEFT, TOP, CHAPTER_TOP, HALO_PAD, Nudge, Filling, chapter_label   # noqa: E402,F401

if len(sys.argv) < 3:
    raise SystemExit(__doc__)

# ------------------------------------------------------------------ project
_ppath = os.path.abspath(sys.argv[1])
_spec = importlib.util.spec_from_file_location('reel_project', _ppath)
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
PDIR = os.path.dirname(_ppath)


def _path(p):
    p = os.path.expanduser(p)
    return p if os.path.isabs(p) else os.path.join(PDIR, p)


RAW = _path(P.RAW)
WORK = _path(getattr(P, 'WORK', 'work'))
SPEED = getattr(P, 'SPEED', 1.06)            # speech speed-up; 1.04-1.08 is inaudible as a speed-up
END_HOLD = getattr(P, 'END_HOLD', 0.9)       # freeze on the last frame so the CTA can be read
GRADE = getattr(P, 'GRADE', 'eq=contrast=1.04:saturation=1.10:brightness=0.005')
CAP_Y = getattr(P, 'CAP_Y', 1345)            # caption centre; clear of the chin and of the app UI at the bottom
BGM_BPM = getattr(P, 'BGM_BPM', 92)
BGM_GAIN = getattr(P, 'BGM_GAIN', 0.27)
MUSIC = getattr(P, 'MUSIC', None)            # path to a licensed track; replaces the built-in loop
if not os.path.exists(RAW):
    raise SystemExit(f'RAW video not found: {RAW}')
os.makedirs(WORK, exist_ok=True)

segs, TOTAL = TL.resolve(P.SEGS, WORK, SPEED, FPS, END_HOLD, getattr(P, 'ALIASES', None))
SEG = {s['id']: s for s in segs}
DUR = TOTAL / FPS


def _probe():
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries',
                          'stream=width,height,color_transfer:stream_side_data=rotation', '-of', 'json', RAW],
                         capture_output=True, text=True, check=True).stdout
    st = json.loads(out)['streams'][0]
    w, h = st['width'], st['height']
    rot = 0
    for sd in st.get('side_data_list', []):
        rot = int(sd.get('rotation', rot) or rot)
    if abs(rot) in (90, 270):
        w, h = h, w
    return w, h, st.get('color_transfer', '')


SRC_W, SRC_H, SRC_TRC = _probe()
_crop_h = min(SRC_H, SRC_W * 16 / 9)
# decode larger than the output when the source allows it, so punch-ins stay sharp
SW, SH = getattr(P, 'DECODE', (1620, 2880) if _crop_h >= 2880 else (1080, 1920))


# ------------------------------------------------------------------ anchors
def seg_t(seg_id, which=0):
    """Output time at which a segment starts (which=0) or ends (which=1)."""
    return SEG[seg_id]['t0'] if which == 0 else SEG[seg_id]['t1']


def at(seg_id, word, nth=0, off=0.0):
    """Output time at which `word` is spoken in a segment (+ off seconds). Anchor overlays and sounds to this."""
    s = SEG[seg_id]
    hits = [c for c in s['words'] if TL.norm(c['text']) == TL.norm(word)]
    if len(hits) <= nth:
        raise SystemExit(f"at('{seg_id}', '{word}'): no such word. Segment words: {' '.join(c['text'] for c in s['words'])}")
    return hits[nth]['to'] + off


def raw_t(seg_id, raw_time):
    """Output time of a moment given in RAW seconds inside a segment."""
    return SEG[seg_id]['t0'] + (raw_time - SEG[seg_id]['src_in']) / SPEED


def span(t0, t1, n=3):
    return [t0 + (t1 - t0) * (i + 0.5) / n for i in range(n)]


# ------------------------------------------------------------------ video IO
_FIT = f'scale={SW}:{SH}:force_original_aspect_ratio=increase:flags=bicubic,crop={SW}:{SH}'
VF = f'setpts=(PTS-STARTPTS)/{SPEED},fps={FPS},{_FIT}' + (f',{GRADE}' if GRADE else '')


def seg_reader(seg, n=None, start_k=0):
    ss = seg['src_in'] + start_k * SPEED / FPS
    n = n or seg['n_out']
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{ss:.4f}', '-i', RAW, '-an', '-vf', VF, '-frames:v', str(n), '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=SW * SH * 3)


def read_frame(proc):
    buf = proc.stdout.read(SW * SH * 3)
    if len(buf) < SW * SH * 3:
        return None
    return Image.frombuffer('RGB', (SW, SH), buf, 'raw', 'RGB', 0, 1)


# ------------------------------------------------------------------ face framing
def _helper(name):
    """Path to a compiled Swift Vision helper (built on first use), or None when swiftc is unavailable."""
    exe = os.path.join(WORK, name)
    if os.path.exists(exe):
        return exe
    if not shutil.which('swiftc'):
        return None
    r = subprocess.run(['swiftc', '-O', os.path.join(HERE, name + '.swift'), '-o', exe], capture_output=True, text=True)
    return exe if r.returncode == 0 else None


def detect_faces():
    cache = os.path.join(WORK, 'faces.json')
    key = json.dumps([(s['id'], round(s['src_in'], 2), round(s['src_out'], 2)) for s in segs])
    if os.path.exists(cache):
        d = json.load(open(cache))
        if d.get('key') == key:
            return d['faces']
    exe = _helper('face')
    if not exe:
        print('note: no Swift compiler, so punch-ins are centred instead of following the face', file=sys.stderr)
        return {s['id']: None for s in segs}
    fd = os.path.join(WORK, 'facef')
    os.makedirs(fd, exist_ok=True)
    for f in os.listdir(fd):
        os.remove(os.path.join(fd, f))
    for i, s in enumerate(segs):
        for j, p in enumerate((0.15, 0.5, 0.85)):
            t = s['src_in'] + (s['src_out'] - s['src_in']) * p
            subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{t:.3f}', '-i', RAW, '-frames:v', '1', '-vf',
                            'scale=540:960:force_original_aspect_ratio=increase,crop=540:960', '-q:v', '4',
                            os.path.join(fd, f'{i:03d}_{j}.jpg')], check=True)
    out = subprocess.run([exe, fd], capture_output=True, text=True, check=True).stdout
    faces = {}
    for ln in out.strip().splitlines():
        r = json.loads(ln)
        if r['faces']:
            faces.setdefault(segs[int(r['f'][:3])]['id'], []).append(max(r['faces'], key=lambda b: b[2] * b[3]))
    res = {}
    for s in segs:
        fs = faces.get(s['id'])
        res[s['id']] = [float(np.median([f[k] for f in fs])) for k in range(4)] if fs and not s.get('noface') else None
    json.dump(dict(key=key, faces=res), open(cache, 'w'))
    return res


FACES = detect_faces()


def crop_box(seg, p, punch=0.0):
    """Source crop box (in SW x SH space) at progress p (0..1) through the segment."""
    z0, z1 = seg.get('zoom', (1.0, 1.06))
    z = z0 + (z1 - z0) * ease_io(p) + punch
    face = FACES.get(seg['id'])
    cw, ch = SW / z, SH / z
    if face:
        # put the face on its target point; move only half-way horizontally to keep the natural composition
        x0 = 0.5 * (face[0] * SW - seg.get('fx', 0.5) * cw) + 0.5 * (SW - cw) / 2
        y0 = face[1] * SH - seg.get('fy', 0.43) * ch
    else:
        x0, y0 = (SW - cw) / 2, (SH - ch) / 2
    x0 = clamp(x0, 0, SW - cw)
    y0 = clamp(y0, 0, SH - ch)
    return (x0, y0, x0 + cw, y0 + ch)


# ------------------------------------------------------------------ captions
# No plate behind the text. Bold white sans with a soft dark halo; emphasised words switch to
# New York italic in soft yellow; words not yet spoken sit at 60%; second-language line beneath.
CAP_SIZE, CAP_SOLO, CAP_WIDTH = 64, 136, 900
_STROKE = 3
_DARK = SHADOW + (255,)
_NONE = (0, 0, 0, 0)


def _caption_chunks():
    chunks = []
    for s in segs:
        groups = {}
        for c in s['words']:
            groups.setdefault((c['line'], c['chunk']), []).append(c)
        keys = sorted(groups)
        for k_i, key in enumerate(keys):
            ws = groups[key]
            t0 = s['t0'] if k_i == 0 else max(s['t0'], ws[0]['to'] - 0.06)
            t1 = s['t1'] if k_i + 1 == len(keys) else max(s['t0'], groups[keys[k_i + 1]][0]['to'] - 0.06)
            chunks.append(dict(seg=s, second=s['lines'][key[0]][0], words=ws, t0=t0, t1=t1))
    return chunks


for _s in segs:
    if not _s.get('cont'):
        _w = _s['words'][0]
        _w['text'] = _w['text'][0].upper() + _w['text'][1:]
CHUNKS = _caption_chunks()
_cap_cache = {}


def bare(fill_im, dark_im, k=1.0):
    """Caption text straight on the footage: soft dark halo + drop shadow, no box."""
    pad = 46
    out = Image.new('RGBA', (fill_im.width + pad * 2, fill_im.height + pad * 2), (0, 0, 0, 0))
    base = Image.new('RGBA', out.size, (0, 0, 0, 0))
    base.alpha_composite(dark_im, (pad, pad))
    a = base.split()[3]
    far = a.filter(ImageFilter.GaussianBlur(16)).point(lambda v: min(255, int(v * 1.25 * k)))
    near = a.filter(ImageFilter.GaussianBlur(3)).point(lambda v: min(255, int(v * 0.95 * k)))
    for layer, off in ((far, (0, 6)), (near, (0, 2))):
        sh = Image.new('RGBA', out.size, _DARK)
        sh.putalpha(layer)
        out.alpha_composite(sh, off)
    out.alpha_composite(fill_im, (pad, pad))
    return out


def _second_font(txt, size):
    return font('zh' if has_cjk(txt) else 'demi', size)


def _pair(txt, f, col):
    return rich_line([(txt, f, col, _STROKE, _NONE)]), rich_line([(txt, f, _DARK, _STROKE, _DARK)])


def render_chunk(ci, upto):
    key = (ci, upto)
    if key in _cap_cache:
        return _cap_cache[key]
    ch = CHUNKS[ci]
    words, second = ch['words'], ch['second']
    fills, darks = [], []
    if ch['seg'].get('swap') and second:
        # the spoken language is the second one: show it big, first language small underneath
        for txt, f in ((second, _second_font(second, 66)), (' '.join(w['text'] for w in words), font('bold', 40))):
            a, b = _pair(txt, f, WHITE)
            fills.append(a)
            darks.append(b)
        gap = 4
    else:
        solo = len(words) == 1 and words[0]['emph']
        size = CAP_SOLO if solo else CAP_SIZE
        fonts = [gfx.ny(int(size * 1.1), 640, True) if w['emph'] else font('bold', size) for w in words]
        toks = [w['text'] for w in words]
        sp_font = font('bold', size)
        space = sp_font.getlength(' ')
        rows, cur, curw = [], [], 0
        for i, wd in enumerate(f.getlength(t) for f, t in zip(fonts, toks)):
            add_w = wd + (space if cur else 0)
            if cur and curw + add_w > CAP_WIDTH:
                rows.append(cur)
                cur, curw = [i], wd
            else:
                cur.append(i)
                curw += add_w
        rows.append(cur)
        if len(rows) == 2 and len(rows[1]) == 1 and len(rows[0]) > 2:   # no orphan word on the second row
            rows[1].insert(0, rows[0].pop())
        for ln in rows:
            pf, pd = [], []
            for j, i in enumerate(ln):
                col = (SOFT if words[i]['emph'] else WHITE) + (255 if i <= upto else 150,)
                pf.append((toks[i], fonts[i], col, _STROKE, _NONE))
                pd.append((toks[i], fonts[i], _DARK, _STROKE, _DARK))
                if j < len(ln) - 1:
                    pf.append((' ', sp_font, col, _STROKE, _NONE))
                    pd.append((' ', sp_font, _DARK, _STROKE, _DARK))
            fills.append(rich_line(pf))
            darks.append(rich_line(pd))
        if second:
            a, b = _pair(second, _second_font(second, 62 if solo else 39), WHITE)
            fills.append(a)
            darks.append(b)
        gap = -10 if solo else -8
    _cap_cache[key] = bare(stack(fills, gap=gap), stack(darks, gap=gap))
    return _cap_cache[key]


def draw_captions(frame, t):
    for ci, ch in enumerate(CHUNKS):
        if ch['t0'] <= t < ch['t1']:
            upto = -1
            for i, w in enumerate(ch['words']):
                if t >= w['to'] - 0.05:
                    upto = i
            im = render_chunk(ci, upto)
            p = (t - ch['t0']) / 0.12
            y = CAP_Y
            if p < 1:
                im = with_alpha(im, 0.35 + 0.65 * ease_out(p))
                y += 8 * (1 - ease_out(p))
            paste_center(frame, im, W / 2, y)
            return


# ------------------------------------------------------------------ tone: dark type on clean bright backgrounds, white elsewhere
_tone_path = os.path.join(WORK, 'tones.json')
_tones = json.load(open(_tone_path)) if os.path.exists(_tone_path) else {}
_tone_key = json.dumps([(s['id'], round(s['src_in'], 2), s['n_out'], s.get('zoom'), s.get('fy'), s.get('fx')) for s in segs])
if _tones.get('key') != _tone_key:
    _tones = {'key': _tone_key}


def _seg_at(f_index):
    for s in segs:
        if s['f0'] <= f_index < s['f0'] + s['n_out']:
            return s, f_index - s['f0']
    return segs[-1], segs[-1]['n_out'] - 1


def base_at(t):
    """The cut and framed footage at output time t, without captions or overlays."""
    seg, k = _seg_at(max(0, min(TOTAL - 1, int(round(t * FPS)))))
    pr = seg_reader(seg, 1, k)
    im = read_frame(pr)
    pr.wait()
    return im.resize((W, H), Image.BICUBIC, box=crop_box(seg, k / max(1, seg['n_out'] - 1)))


def tone(name, times, box):
    """'ink' if the footage inside box (x0,y0,x1,y1) is bright and plain at every sampled time, else 'white'.
    name is a cache key: use a different one for each overlay."""
    if name in _tones:
        return _tones[name]
    means, stds = [], []
    for t in times:
        g = np.asarray(base_at(t).crop(box).convert('L'), dtype=np.float32)
        means.append(g.mean())
        stds.append(max(g.std(), (g < 110).mean() * 400))
    res = 'ink' if (min(means) > 172 and max(stds) < 38) else 'white'
    _tones[name] = res
    json.dump(_tones, open(_tone_path, 'w'))
    return res


# ------------------------------------------------------------------ what the project's build() fills in
ELS = []            # overlay elements
SFX_EVENTS = []     # (name, time, gain)
PUNCH = []          # (time, amount, decay): quick extra zoom on a key word
TRANS = []          # times of zoom-through transitions
VIGNETTE = []       # (t0, t1) soft warm vignette for an emotional beat
BGM_MUTE = []       # (t0, t1) music drops out (before a reveal, or under a sound the client adds later)
BGM_SECTIONS = []   # (time, 'full' | 'light' | 'keys' | 'none') for the built-in loop


def sfx(name, t, gain=1.0):
    """Schedule a sound from synth.py: tick, swipe, whoosh, whoosh_fast, ding_lo, chime, boom, riser, msg, shutter ..."""
    if name not in synth.NAMES:
        raise SystemExit(f'unknown sound "{name}". Available: {", ".join(synth.NAMES)}')
    SFX_EVENTS.append((name, max(0, t), gain))


def add(img, t0, t1, pos, **kw):
    """Show img from t0 to t1 centred on pos. Default animation: rise in over 0.4 s, fade out over 0.22 s."""
    kw.setdefault('anim_in', 'rise')
    kw.setdefault('anim_out', 'fade')
    kw.setdefault('din', 0.4)
    kw.setdefault('dout', 0.22)
    e = El(img, t0, t1, pos, **kw)
    ELS.append(e)
    return e


def _tl(img, x, top):
    return (x - HALO_PAD + img.width / 2, top - HALO_PAD + img.height / 2)


def add_tl(img, t0, t1, x=LEFT, top=TOP, **kw):
    """Place a halo()'d image by the top-left corner of its visible content."""
    return add(img, t0, t1, _tl(img, x, top), **kw)


def add_states(states, times, t_end, x=LEFT, top=TOP):
    """Build-up: each state replaces the previous one at its time with a quick cross-fade."""
    for i, (im, t0) in enumerate(zip(states, times)):
        last = i == len(states) - 1
        t1 = t_end if last else times[i + 1] + 0.14
        add_tl(im, t0, t1, x, top, anim_in='rise' if i == 0 else 'fade', din=0.4 if i == 0 else 0.14, dout=0.25 if last else 0.06, z=1 + i)


def filling(cards, t_show, t_end, t_fill0, t_fill1, x=LEFT, top=TOP, **kw):
    """Show progress_states() from t_show to t_end, filling between t_fill0 and t_fill1."""
    kw.setdefault('anim_in', 'rise')
    kw.setdefault('anim_out', 'fade')
    kw.setdefault('din', 0.4)
    kw.setdefault('dout', 0.25)
    kw.setdefault('z', 2)
    ELS.append(Filling(cards, t_fill0, t_fill1, t_show, t_end, _tl(cards[0], x, top), **kw))


def nudge(img, t0, t1, pos, **kw):
    """A pointer that slides in from the left and keeps nudging right (e.g. share_pointer())."""
    kw.setdefault('anim_in', 'left')
    kw.setdefault('anim_out', 'fade')
    kw.setdefault('din', 0.35)
    kw.setdefault('dout', 0.2)
    kw.setdefault('z', 8)
    ELS.append(Nudge(img, t0, t1, pos, **kw))


def chapter(n, txt, t0, t1):
    """Numbered chapter label at the top left for a whole section."""
    tn = tone(f'chapter{n}', span(t0, min(t1, DUR - 0.1), 5), (50, 222, 560, 274))
    add_tl(chapter_label(n, txt, tn), t0, t1, LEFT, CHAPTER_TOP, anim_in='fade', din=0.35, z=9)


def punch(t, amount=0.035, decay=0.35):
    """Quick extra zoom that decays: 0.03 for a nod, 0.06 for the reveal. More than that looks like a jump."""
    PUNCH.append((t, amount, decay))


def transition(t):
    """Zoom-through with a soft dip to white, centred on a cut at t (e.g. cold-open hook -> main video)."""
    TRANS.append(t)


def vignette(t0, t1):
    VIGNETTE.append((t0, t1))


def mute_music(t0, t1):
    BGM_MUTE.append((t0, t1))


def music(sections):
    """[(time, mode)] for the built-in loop: 'keys' (quiet), 'light', 'full', 'none'."""
    BGM_SECTIONS.extend(sections)


P.build(sys.modules[__name__])
ELS.sort(key=lambda e: e.z)

# ------------------------------------------------------------------ compose
TRANS_OUT, TRANS_IN = 0.24, 0.30
_vig = None


def _vignette_im():
    global _vig
    if _vig is None:
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.sqrt(((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H * 0.45) / (H * 0.62)) ** 2)
        im = np.zeros((H, W, 4), np.uint8)
        im[..., 0] = 30
        im[..., 1] = 12
        im[..., 3] = (np.clip((r - 0.55) * 1.6, 0, 1) * 150).astype(np.uint8)
        _vig = Image.fromarray(im, 'RGBA')
    return _vig


def trans_state(t):
    """(extra zoom, blur radius, white mix) for the zoom-through transitions."""
    for T in TRANS:
        if T - TRANS_OUT <= t < T:
            p = (t - (T - TRANS_OUT)) / TRANS_OUT
            return 0.32 * p ** 2.2, 22 * p ** 1.5, 0.92 * p ** 2
        if T <= t < T + TRANS_IN:
            q = 1 - (t - T) / TRANS_IN
            return 0.22 * q ** 2.2, 20 * q ** 1.5, 0.92 * q ** 2
    return 0.0, 0.0, 0.0


def compose(base_src, seg, k, f_index):
    """base_src: the decoded SW x SH frame for this output frame."""
    t = f_index / FPS
    z = 0.0
    for t0, amt, dec in PUNCH:
        if t0 <= t < t0 + dec * 3:
            z += amt * math.exp(-(t - t0) / dec * 2.5)
    tz, tblur, twhite = trans_state(t)
    z += tz
    p = k / max(1, seg['n_out'] - 1) if seg['n_out'] > 1 else 0
    end = segs[-1]['f0'] + segs[-1]['n_out']
    if f_index >= end:   # end hold: keep pushing in slowly so the freeze doesn't look frozen
        z += 0.05 * ease_out((f_index - end) / max(1, int(END_HOLD * FPS)))
        p = 1.0
    frame = base_src.resize((W, H), Image.BICUBIC, box=crop_box(seg, p, z))
    if tblur > 0.6:
        frame = frame.filter(ImageFilter.GaussianBlur(tblur))
    frame = frame.convert('RGBA')
    for v0, v1 in VIGNETTE:
        if v0 <= t < v1:
            frame.alpha_composite(with_alpha(_vignette_im(), clamp((t - v0) / 0.6) * clamp((v1 - t) / 0.4)))
    for e in ELS:
        e.draw(frame, t)
    draw_captions(frame, t)
    if twhite > 0:
        frame = Image.blend(frame, Image.new('RGBA', (W, H), (255, 255, 255, 255)), twhite)
    return frame.convert('RGB')


def frame_at(f_index):
    """Random access (slow): for stills."""
    s, k = _seg_at(f_index)
    pr = seg_reader(s, 1, k)
    im = read_frame(pr)
    pr.wait()
    return compose(im, s, k, f_index)


def render_video(out_path):
    enc = subprocess.Popen(['ffmpeg', '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{W}x{H}', '-r', str(FPS), '-i', '-',
                            '-c:v', 'libx264', '-preset', 'medium', '-crf', '17', '-pix_fmt', 'yuv420p', '-colorspace', 'bt709',
                            '-color_primaries', 'bt709', '-color_trc', 'bt709', '-movflags', '+faststart', out_path], stdin=subprocess.PIPE)
    f_index = 0
    lastim = None
    for s in segs:
        pr = seg_reader(s)
        for k in range(s['n_out']):
            im = read_frame(pr) or lastim
            if im is None:
                raise SystemExit(f"no frames decoded for segment {s['id']} (raw {s['src_in']:.2f}s). Is `win` inside the video?")
            lastim = im
            enc.stdin.write(compose(im, s, k, f_index).tobytes())
            f_index += 1
        pr.stdout.close()
        pr.wait()
        print(f"seg {s['id']} done ({f_index}/{TOTAL})", flush=True)
    s = segs[-1]
    while f_index < TOTAL:
        enc.stdin.write(compose(lastim, s, s['n_out'] - 1, f_index).tobytes())
        f_index += 1
    enc.stdin.close()
    if enc.wait() != 0:
        raise SystemExit('ffmpeg encode failed')


# ------------------------------------------------------------------ audio
SR = synth.SR


def write_wav(path, x):
    w = wave.open(path, 'wb')
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())
    w.close()


def read_wav(path):
    w = wave.open(path)
    a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
    return a.reshape(-1, w.getnchannels())


def _decode(src, dst):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', src, '-vn', '-ac', '2', '-ar', str(SR), '-c:a', 'pcm_s16le', dst], check=True)
    return read_wav(dst)


def _music_bed(n):
    if not MUSIC:
        return synth.build_bgm(DUR + 0.5, bpm=BGM_BPM, sections=BGM_SECTIONS)[:n].astype(np.float32)
    a = _decode(_path(MUSIC), os.path.join(WORK, 'music48k.wav'))
    if len(a) < n:
        a = np.tile(a, (n // len(a) + 1, 1))
    a = a[:n]
    return a * (0.17 / (np.sqrt((a ** 2).mean()) + 1e-9))   # bring any track to the level of the built-in loop


def build_audio(out_wav):
    rawp = os.path.join(WORK, 'raw48k.wav')
    raw = read_wav(rawp) if os.path.exists(rawp) else _decode(RAW, rawp)
    parts = []
    fade = int(0.012 * SR)
    r = np.linspace(0, 1, fade)[:, None]
    for s in segs:
        a = raw[int(s['src_in'] * SR): int(s['src_out'] * SR)].copy()
        a[:fade] *= r
        a[-fade:] *= r[::-1]
        parts.append(a)
    tmp_in, tmp_out = os.path.join(WORK, 'speech_cut.wav'), os.path.join(WORK, 'speech_proc.wav')
    write_wav(tmp_in, np.concatenate(parts))
    af = (f"atempo={SPEED},highpass=f=85,afftdn=nr=10:nf=-45,equalizer=f=220:t=q:w=1.2:g=-2,equalizer=f=3500:t=q:w=1.2:g=2.5,"
          "acompressor=threshold=-20dB:ratio=3:attack=8:release=120:makeup=4,loudnorm=I=-15:TP=-2:LRA=7,aresample=48000")
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp_in, '-af', af, '-ar', str(SR), '-ac', '2', '-c:a', 'pcm_s16le', tmp_out], check=True)
    speech = read_wav(tmp_out)
    n = int(DUR * SR)
    sp = np.zeros((n, 2), np.float32)
    m = min(n, len(speech))
    sp[:m] = speech[:m]

    bgm = _music_bed(n)
    g = np.ones(n, np.float32)
    for t0, t1 in BGM_MUTE:
        g[int(max(0, t0) * SR): int(min(DUR, t1) * SR)] = 0.0
    k = int(0.06 * SR)
    g = np.convolve(g, np.ones(k) / k, mode='same')          # 60 ms ramps on the mutes
    fi, fo = int(0.35 * SR), int(1.1 * SR)
    g[:fi] *= np.linspace(0.3, 1, fi)
    g[-fo:] *= np.linspace(1, 0, fo) ** 1.5
    hop = 480                                                   # duck the music under speech
    e = np.abs(sp).max(axis=1)[: n // hop * hop].reshape(-1, hop).max(axis=1)
    e = np.convolve(e, np.ones(12) / 12, mode='same')
    duck = np.repeat(1.0 - 0.45 * np.clip(e / 0.12, 0, 1), hop)
    duck = np.pad(duck, (0, n - len(duck)), constant_values=1.0)
    bgm = bgm * (g * duck)[:, None] * BGM_GAIN

    sfx_bus = np.zeros((n, 2), np.float32)
    for name, t, gain in SFX_EVENTS:
        x = synth.get(name)
        s0 = int(t * SR)
        if s0 < n:
            mlen = min(len(x), n - s0)
            sfx_bus[s0:s0 + mlen] += x[:mlen] * gain * 0.42
    tail = int(0.25 * SR)
    fade_tail = np.ones(n, np.float32)
    fade_tail[-tail:] = np.linspace(1, 0, tail)
    write_wav(os.path.join(WORK, 'stem_speech.wav'), sp)
    write_wav(os.path.join(WORK, 'stem_music.wav'), bgm)
    write_wav(os.path.join(WORK, 'stem_sfx.wav'), sfx_bus)
    for tag, mix in (('', sp + bgm + sfx_bus), ('_nomusic', sp + sfx_bus)):
        tmp_mix = os.path.join(WORK, f'mix_pre{tag}.wav')
        write_wav(tmp_mix, np.tanh(mix * fade_tail[:, None] * 0.98))
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', tmp_mix, '-af', 'loudnorm=I=-14:TP=-1.2:LRA=9,aresample=48000', '-ar', str(SR),
                        '-c:a', 'pcm_s16le', out_wav.replace('.wav', f'{tag}.wav')], check=True)


# ------------------------------------------------------------------ CLI
def _info():
    print(f'source {SRC_W}x{SRC_H} -> decode {SW}x{SH} -> output {W}x{H}@{FPS}   speed x{SPEED}   duration {DUR:.2f}s')
    if SRC_TRC in ('arib-std-b67', 'smpte2084'):
        print(f'WARNING: source is HDR ({SRC_TRC}); colours will look washed out. Convert it to SDR first (see references/pipeline.md).')
    if abs(SRC_W / SRC_H - 9 / 16) > 0.01:
        print('note: source is not 9:16, so it is centre-cropped to fill the frame')
    print(f"{'id':6s} {'raw in':>8s} {'raw out':>8s} {'out t0':>7s} {'out t1':>7s}  words  face  caption")
    for s in segs:
        txt = ' '.join(c['text'] for c in s['words'])
        print(f"{s['id']:6s} {s['src_in']:8.2f} {s['src_out']:8.2f} {s['t0']:7.2f} {s['t1']:7.2f}  {s.get('match', '-'):>5s}  "
              f"{'yes' if FACES.get(s['id']) else ' no'}   {txt[:70]}")
    print(f'overlays {len(ELS)}   sounds {len(SFX_EVENTS)}   transitions {[round(t, 2) for t in TRANS]}   music mutes '
          f'{[(round(a, 2), round(b, 2)) for a, b in BGM_MUTE]}')
    print('tones', {k: v for k, v in _tones.items() if k != 'key'})


if __name__ == '__main__':
    mode = sys.argv[2]
    stills_dir = os.path.join(WORK, 'stills')
    if mode == 'info':
        _info()
    elif mode == 'stills':
        os.makedirs(stills_dir, exist_ok=True)
        ims = [frame_at(int(round(float(x) * FPS))).resize((360, 640), Image.LANCZOS) for x in sys.argv[3].split(',')]
        cols = min(6, len(ims))
        sheet = Image.new('RGB', (cols * 360, ((len(ims) + cols - 1) // cols) * 640), 'black')
        for i, im in enumerate(ims):
            sheet.paste(im, ((i % cols) * 360, (i // cols) * 640))
        out = os.path.join(stills_dir, (sys.argv[4] if len(sys.argv) > 4 else 'sheet') + '.jpg')
        sheet.save(out, quality=88)
        print('saved', out)
    elif mode == 'frame':
        os.makedirs(stills_dir, exist_ok=True)
        out = os.path.join(stills_dir, (sys.argv[4] if len(sys.argv) > 4 else 'frame') + '.png')
        frame_at(int(round(float(sys.argv[3]) * FPS))).save(out)
        print('saved', out)
    elif mode == 'audio':
        build_audio(os.path.join(WORK, 'mix.wav'))
        print('audio ok')
    elif mode == 'video':
        render_video(os.path.join(WORK, 'video_only.mp4'))
        print('video ok')
    else:
        raise SystemExit(__doc__)
