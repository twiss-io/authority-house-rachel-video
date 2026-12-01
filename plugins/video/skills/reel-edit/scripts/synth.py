"""Synthesised SFX + BGM (numpy only). All sounds are generated here, so there is no licensing issue."""
import numpy as np

SR = 48000
rng = np.random.default_rng(7)


def t_(n):
    return np.arange(n) / SR


def fft_filter(x, lo=None, hi=None, slope=0.25):
    """Zero-phase band filter via FFT with soft edges (fraction of cutoff)."""
    n = len(x)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= np.clip((f - lo * (1 - slope)) / (lo * slope + 1e-9), 0, 1)
    if hi:
        g *= np.clip((hi * (1 + slope) - f) / (hi * slope + 1e-9), 0, 1)
    return np.fft.irfft(X * g, n)


def adsr(n, a=0.005, d=0.1, s=0.0, r=0.05):
    t = t_(n)
    dur = n / SR
    e = np.where(t < a, t / a, s + (1 - s) * np.exp(-(t - a) / d))
    rel = np.clip((dur - t) / r, 0, 1)
    return e * rel


def stereo(x, pan=0.0):
    l = np.cos((pan + 1) * np.pi / 4)
    r = np.sin((pan + 1) * np.pi / 4)
    return np.stack([x * l, x * r], axis=1) * np.sqrt(2) / 1.0


def norm(x, peak=0.9):
    m = np.abs(x).max() + 1e-9
    return x * (peak / m)


def reverb(x, decay=0.35, mix=0.25, length=0.9):
    """Cheap noise-convolution reverb (stereo in/out)."""
    n = int(length * SR)
    t = t_(n)
    out = np.zeros((len(x) + n, 2))
    for ch in range(2):
        ir = rng.standard_normal(n) * np.exp(-t / decay)
        ir = fft_filter(ir, 300, 7000)
        ir /= np.sqrt((ir ** 2).sum())
        N = 1 << int(np.ceil(np.log2(len(x) + n)))
        wet = np.fft.irfft(np.fft.rfft(x[:, ch], N) * np.fft.rfft(ir, N), N)[: len(x) + n]
        out[:, ch] = wet
    dry = np.zeros_like(out)
    dry[: len(x)] = x
    return dry * (1 - mix) + out * mix


# ---------------------------------------------------------------- SFX
def whoosh(dur=0.45, f0=400, f1=4500, pan_from=-0.6, pan_to=0.6):
    n = int(dur * SR)
    x = rng.standard_normal(n)
    # sweep by filtering in short blocks
    out = np.zeros(n)
    blk = 2048
    hop = 512
    win = np.hanning(blk)
    for s in range(0, n - blk, hop):
        p = s / max(1, n - blk)
        fc = f0 * (f1 / f0) ** p
        seg = fft_filter(x[s:s + blk] * win, fc * 0.6, fc * 1.6)
        out[s:s + blk] += seg
    e = np.sin(np.pi * np.linspace(0, 1, n)) ** 2.2
    out = norm(out * e, 0.8)
    pan = np.linspace(pan_from, pan_to, n)
    l = np.cos((pan + 1) * np.pi / 4)
    r = np.sin((pan + 1) * np.pi / 4)
    return np.stack([out * l, out * r], 1)


def pop(f=520, dur=0.09, up=True):
    n = int(dur * SR)
    t = t_(n)
    fr = f * (1 + (1.2 if up else -0.5) * (t / dur) ** 0.6)
    ph = 2 * np.pi * np.cumsum(fr) / SR
    x = np.sin(ph) * adsr(n, 0.002, 0.03, 0, 0.02)
    return stereo(norm(x, 0.8))


def tick(dur=0.03):
    n = int(dur * SR)
    x = fft_filter(rng.standard_normal(n), 2500, 9000) * adsr(n, 0.001, 0.006, 0, 0.01)
    return stereo(norm(x, 0.6))


def ding(f=1320, dur=1.1, bright=1.0):
    n = int(dur * SR)
    t = t_(n)
    x = np.zeros(n)
    for mult, amp, dec in [(1, 1, 0.35), (2.76, 0.45 * bright, 0.18), (5.4, 0.25 * bright, 0.09), (8.9, 0.1 * bright, 0.05)]:
        x += amp * np.sin(2 * np.pi * f * mult * t) * np.exp(-t / dec)
    x *= np.minimum(t / 0.002, 1)
    return reverb(stereo(norm(x, 0.7)), 0.4, 0.3)


def chime_up(notes=(1046.5, 1318.5, 1568, 2093), gap=0.07):
    n = int((gap * len(notes) + 1.2) * SR)
    out = np.zeros((n, 2))
    for i, f in enumerate(notes):
        d = ding(f, 0.9, 0.6)
        s = int(i * gap * SR)
        m = min(len(d), n - s)
        out[s:s + m] += d[:m] * 0.6
    return norm(out, 0.7)


def boom(dur=1.2, f0=95, f1=38):
    n = int(dur * SR)
    t = t_(n)
    fr = f1 + (f0 - f1) * np.exp(-t / 0.07)
    x = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t / 0.35)
    click = fft_filter(rng.standard_normal(n), 800, 5000) * np.exp(-t / 0.012) * 0.5
    thump = np.tanh((x + click) * 2.2)
    return reverb(stereo(norm(thump, 0.95)), 0.5, 0.18)


def riser(dur=0.9):
    n = int(dur * SR)
    t = t_(n)
    p = t / dur
    fr = 220 * 2 ** (p * 2.2)
    tone = np.sin(2 * np.pi * np.cumsum(fr) / SR) * 0.25
    nz = whoosh(dur, 500, 7000, 0, 0)[:, 0]
    x = (tone + nz[:n] * 0.9) * p ** 2.5
    return stereo(norm(x, 0.75))


def buzz_wrong(dur=0.38):
    """Soft 'uh-oh' two-note descending synth (not a harsh buzzer)."""
    n = int(dur * SR)
    half = n // 2
    out = np.zeros(n)
    for i, f in enumerate((311.1, 233.1)):
        m = half
        t = t_(m)
        sq = np.sign(np.sin(2 * np.pi * f * t)) * 0.5 + np.sin(2 * np.pi * f * t)
        out[i * half:i * half + m] = sq * adsr(m, 0.004, 0.12, 0.3, 0.03)
    out = fft_filter(out, 120, 2600)
    return stereo(norm(out, 0.7))


def msg_pop():
    """Message-arrived style double blip."""
    a = pop(880, 0.07)[:, 0]
    b = pop(1175, 0.09)[:, 0]
    gap = np.zeros(int(0.05 * SR))
    x = np.concatenate([a, gap, b])
    return reverb(stereo(norm(x, 0.7)), 0.2, 0.15, 0.4)


def shutter():
    n = int(0.12 * SR)
    t = t_(n)
    c1 = fft_filter(rng.standard_normal(n), 1500, 8000) * np.exp(-t / 0.006)
    c2 = np.roll(fft_filter(rng.standard_normal(n), 900, 6000) * np.exp(-t / 0.01), int(0.055 * SR)) * 0.8
    c2[: int(0.055 * SR)] = 0
    return stereo(norm(c1 + c2, 0.7))


def sparkle(dur=0.9):
    n = int(dur * SR)
    out = np.zeros((n + SR, 2))
    for i in range(9):
        f = rng.choice([2093, 2637, 3136, 3951, 4186])
        d = ding(f, 0.5, 0.3) * 0.35
        s = int(rng.uniform(0, dur * 0.8) * SR)
        m = min(len(d), len(out) - s)
        pan = rng.uniform(-0.7, 0.7)
        out[s:s + m, 0] += d[:m, 0] * (1 - pan) / 2 * 2
        out[s:s + m, 1] += d[:m, 1] * (1 + pan) / 2 * 2
    return norm(out, 0.55)


def swipe_down(dur=0.25):
    return whoosh(dur, 3500, 500, 0.3, -0.3)


# ---------------------------------------------------------------- BGM
def note_freq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def ep_note(m, dur, vel=1.0):
    """Soft electric-piano-ish tone."""
    n = int(dur * SR)
    t = t_(n)
    f = note_freq(m)
    x = np.sin(2 * np.pi * f * t + 0.9 * np.exp(-t / 0.25) * np.sin(2 * np.pi * f * 2 * t))
    x += 0.25 * np.sin(2 * np.pi * f * 2 * t) * np.exp(-t / 0.4)
    x += 0.08 * np.sin(2 * np.pi * f * 3 * t) * np.exp(-t / 0.2)
    e = np.minimum(t / 0.006, 1) * np.exp(-t / (0.9 + 0.3 * vel)) * np.clip((dur - t) / 0.08, 0, 1)
    return x * e * vel


def kick():
    n = int(0.32 * SR)
    t = t_(n)
    fr = 45 + 110 * np.exp(-t / 0.035)
    x = np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-t / 0.13)
    return np.tanh(x * 1.6)


def snare_soft():
    n = int(0.22 * SR)
    t = t_(n)
    nz = fft_filter(rng.standard_normal(n), 900, 6500) * np.exp(-t / 0.055)
    body = np.sin(2 * np.pi * 190 * t) * np.exp(-t / 0.04) * 0.5
    return (nz + body) * 0.8


def hat(open_=False):
    n = int((0.16 if open_ else 0.05) * SR)
    t = t_(n)
    return fft_filter(rng.standard_normal(n), 6500, 14000) * np.exp(-t / (0.05 if open_ else 0.012))


def bass_note(m, dur):
    n = int(dur * SR)
    t = t_(n)
    f = note_freq(m)
    x = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t / 0.2)
    e = np.minimum(t / 0.01, 1) * np.exp(-t / 0.6) * np.clip((dur - t) / 0.05, 0, 1)
    return np.tanh(x * e * 1.2)


def build_bgm(total, bpm=92, sections=None):
    """sections: list of (start_sec, mode) with mode in {'full','light','keys','none'}.
    Returns stereo float array of length total seconds."""
    beat = 60 / bpm
    bar = beat * 4
    n = int(total * SR) + SR * 3
    keys = np.zeros((n, 2))
    drums = np.zeros((n, 2))
    bass = np.zeros((n, 2))
    perc = np.zeros((n, 2))

    def mode_at(t):
        m = 'full'
        for s, md in (sections or []):
            if t >= s:
                m = md
        return m

    # Fmaj9 - Em7 - Dm9 - Cmaj7(add G)  (warm, hopeful)
    prog = [
        ([53, 57, 60, 64, 67], 41),
        ([52, 55, 59, 62, 67], 40),
        ([50, 53, 57, 60, 64], 38),
        ([48, 52, 55, 59, 64], 36),
    ]
    K, S, H, HO = kick(), snare_soft(), hat(), hat(True)

    def add(buf, x, t0, gain=1.0, pan=0.0):
        s = int(t0 * SR)
        if s >= n or s < 0:
            return
        m = min(len(x), n - s)
        l = np.cos((pan + 1) * np.pi / 4) * 1.414
        r = np.sin((pan + 1) * np.pi / 4) * 1.414
        buf[s:s + m, 0] += x[:m] * gain * l
        buf[s:s + m, 1] += x[:m] * gain * r

    nbars = int(total / bar) + 2
    swing = beat * 0.06
    for b in range(nbars):
        t0 = b * bar
        chord, root = prog[b % 4]
        md = mode_at(t0)
        if md == 'none':
            continue
        # keys: chord stab on 1, soft re-voice on the "and" of 2, little top-note melody
        for i, m in enumerate(chord):
            add(keys, ep_note(m, bar * 0.95, 0.55), t0 + i * 0.012, 0.16, pan=(i - 2) * 0.18)
        for i, m in enumerate(chord[1:4]):
            add(keys, ep_note(m + 12, beat * 1.4, 0.4), t0 + beat * 2.5 + i * 0.01, 0.09, pan=0.25 - i * 0.2)
        mel = [chord[-1] + 12, chord[-2] + 12, chord[-1] + 12, chord[2] + 12]
        if md in ('full', 'light') and b % 2 == 1:
            for i, m in enumerate(mel):
                add(keys, ep_note(m, beat * 0.9, 0.5), t0 + beat * (2 + i * 0.5) + (swing if i % 2 else 0), 0.07, pan=-0.3)
        if md in ('full', 'light'):
            add(bass, bass_note(root, beat * 1.4), t0, 0.5)
            add(bass, bass_note(root, beat * 0.5), t0 + beat * 2.5, 0.38)
            if b % 4 == 3:
                add(bass, bass_note(root + 7, beat * 0.5), t0 + beat * 3.5, 0.3)
        if md == 'full':
            add(drums, K, t0, 0.75)
            add(drums, K, t0 + beat * 2.5, 0.6)
            add(drums, S, t0 + beat, 0.32)
            add(drums, S, t0 + beat * 3, 0.36)
            for e in range(8):
                tt = t0 + e * beat / 2 + (swing if e % 2 else 0)
                add(perc, H, tt, 0.10 if e % 2 else 0.16, pan=0.35)
            if b % 2 == 1:
                add(perc, HO, t0 + beat * 3.5 + swing, 0.09, pan=0.35)
        elif md == 'light':
            add(drums, K, t0, 0.5)
            for e in range(4):
                add(perc, H, t0 + e * beat + beat / 2 + swing, 0.08, pan=0.35)
    keys = reverb(keys, 0.6, 0.3, 1.4)[:n]
    # gentle low-pass on keys for lo-fi warmth
    for ch in range(2):
        keys[:, ch] = fft_filter(keys[:, ch], 90, 4200, 0.5)
        bass[:, ch] = fft_filter(bass[:, ch], 30, 500, 0.5)
    mix = keys + drums + bass + perc
    mix = np.tanh(mix * 1.3) / 1.3
    return mix[: int(total * SR)]


SFX = {}
NAMES = ('whoosh', 'whoosh_fast', 'whoosh_rev', 'pop', 'pop_hi', 'pop_lo', 'tick', 'ding', 'ding_lo', 'chime', 'boom', 'riser',
         'wrong', 'msg', 'shutter', 'sparkle', 'swipe')


def get(name):
    if not SFX:
        SFX.update(
            whoosh=whoosh(), whoosh_fast=whoosh(0.28, 600, 6000), whoosh_rev=whoosh(0.4, 4500, 500, 0.6, -0.6),
            pop=pop(), pop_hi=pop(700), pop_lo=pop(380), tick=tick(), ding=ding(), ding_lo=ding(880),
            chime=chime_up(), boom=boom(), riser=riser(), wrong=buzz_wrong(), msg=msg_pop(), shutter=shutter(),
            sparkle=sparkle(), swipe=swipe_down(),
        )
    return SFX[name]


if __name__ == '__main__':
    import wave, sys
    out = sys.argv[1]
    names = ['msg', 'whoosh', 'pop', 'pop_hi', 'ding', 'chime', 'riser', 'boom', 'wrong', 'shutter', 'sparkle', 'tick', 'swipe']
    parts = []
    for nm in names:
        parts += [get(nm), np.zeros((int(0.35 * SR), 2))]
    demo = np.concatenate(parts + [build_bgm(12, sections=[(0, 'keys'), (2.6, 'full')]) * 0.8])
    w = wave.open(out, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes((np.clip(demo, -1, 1) * 32767).astype(np.int16).tobytes()); w.close()
    print('ok', len(demo) / SR)
