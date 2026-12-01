"""Turn an edit list (segments + caption text) into frame-accurate cuts and word-level caption timing.

A segment is a dict:
    id      short unique name, used to anchor overlays ('A', 'B2', 'hook1' ...)
    win     (t0, t1) rough window in the RAW video that contains the words you want (seconds)
    lines   [(second_language_line_or_None, [caption chunks])]
            each chunk is the words shown together on screen; prefix a word with * to emphasise it.
            The words must be what the speaker actually says, in order: they are matched against
            the transcript to find the cut points and to time each word.
    zoom    (start, end) punch-in for the segment, e.g. (1.0, 1.08). Alternate tight and wide between cuts.
optional:
    fx, fy  where the face should sit in the output frame (0..1). Default 0.5, 0.43.
    in, out force the raw in/out time when the automatic cut clips or leaves a stray word
    manual  (t0, t1) use exactly this raw range and spread the words evenly (speech the transcript missed)
    cont    True = this segment continues the previous sentence (don't capitalise its first word)
    noface  True = don't follow the face (e.g. the speaker is holding a product up)
    swap    True = the second-language line is what is being spoken; show it big with the first language small
"""
import difflib
import json
import os
import re
import numpy as np


def norm(w):
    return re.sub(r"[^a-z0-9]", '', w.lower())


def load_words(work):
    p = os.path.join(work, 'words_dtw.json')
    if not os.path.exists(p):
        raise SystemExit(f'{p} not found. Run prep.sh first.')
    ws = [dict(w=x['w'], t=x['t']) for x in json.load(open(p)) if x['t'] >= 0]
    # drop hallucinated repeats: runs of >=3 words stamped at the same instant
    keep, i = [], 0
    while i < len(ws):
        j = i
        while j + 1 < len(ws) and abs(ws[j + 1]['t'] - ws[i]['t']) < 0.011:
            j += 1
        if j - i + 1 < 3:
            keep.extend(ws[i:j + 1])
        i = j + 1
    return keep


class Energy:
    """Speech energy (10 ms RMS in dB), used to slide cut points into the nearest pause."""

    def __init__(self, work):
        self.db = np.load(os.path.join(work, 'rms_db.npy'))
        self.thr = np.percentile(self.db, 12) + 7

    def onset(self, t, back=0.35):
        """Walk backwards from t to where speech energy starts."""
        db, thr = self.db, self.thr
        i = min(len(db) - 1, int(t * 100))
        lo = max(0, i - int(back * 100))
        j, quiet = i, 0
        while j > lo:
            if db[j] < thr:
                quiet += 1
                if quiet >= 4:
                    return (j + 4) / 100
            else:
                quiet = 0
            j -= 1
        return max(0, t - back) if quiet == 0 else (j + quiet) / 100

    def offset(self, t, fwd=0.9):
        """Walk forward from t (inside the last word) to where the energy dies."""
        db, thr = self.db, self.thr
        i = int(t * 100) + 8
        hi = min(len(db) - 1, i + int(fwd * 100))
        j, quiet = i, 0
        while j < hi:
            if db[j] < thr:
                quiet += 1
                if quiet >= 6:
                    return (j - 5) / 100
            else:
                quiet = 0
            j += 1
        return t + fwd


def resolve(segs, work, speed=1.06, fps=30, end_hold=0.9, aliases=None):
    """Fill each segment with src_in/src_out, its place on the output timeline (f0, t0, t1, n_out)
    and `words`: [{text, emph, line, chunk, t (raw), to (output time)}]. Returns (segs, total_frames)."""
    aliases = aliases or {}
    words = load_words(work)
    en = Energy(work)

    def key(w):
        k = norm(w)
        return norm(aliases.get(k, k))

    nw = [key(w['w']) for w in words]
    ids = [s['id'] for s in segs]
    dup = {i for i in ids if ids.count(i) > 1}
    if dup:
        raise SystemExit(f'duplicate segment ids: {sorted(dup)}')
    out_frames = 0
    for seg in segs:
        canon = []
        for li, (_, chunks) in enumerate(seg['lines']):
            for ci, ch in enumerate(chunks):
                for tok in ch.split():
                    canon.append(dict(text=tok.lstrip('*'), emph=tok.startswith('*'), line=li, chunk=ci))
        a0, a1 = seg['win']
        idx = [i for i, w in enumerate(words) if a0 - 0.3 <= w['t'] <= a1 + 0.3]
        if 'manual' in seg:
            s, e = seg['manual']
            for k, c in enumerate(canon):
                c['t'] = s + (e - s) * (0.12 + 0.8 * k / max(1, len(canon)))
            src_in, src_out = s, e
            seg['match'] = 'manual'
        else:
            cn = [key(c['text']) for c in canon]
            an = [nw[i] for i in idx]
            sm = difflib.SequenceMatcher(None, cn, an, autojunk=False)
            for blk in sm.get_matching_blocks():
                for k in range(blk.size):
                    canon[blk.a + k]['t'] = words[idx[blk.b + k]]['t']
                    canon[blk.a + k]['wi'] = idx[blk.b + k]
            matched = [k for k, c in enumerate(canon) if 't' in c]
            if not matched:
                heard = ' '.join(words[i]['w'] for i in idx) or '(nothing)'
                raise SystemExit(f"segment {seg['id']}: none of its caption words were found in the transcript between "
                                 f"{a0}s and {a1}s.\n  transcript there: {heard}\n  Fix `win`, fix the words, add ALIASES, or use `manual`.")
            seg['match'] = f"{len(matched)}/{len(canon)}"
            for k, c in enumerate(canon):   # interpolate the words the transcript spelt differently
                if 't' in c:
                    continue
                prev = max([m for m in matched if m < k], default=None)
                nxt = min([m for m in matched if m > k], default=None)
                if prev is None:
                    c['t'] = canon[nxt]['t'] - 0.22 * (nxt - k)
                elif nxt is None:
                    c['t'] = canon[prev]['t'] + 0.25 * (k - prev)
                else:
                    c['t'] = canon[prev]['t'] + (canon[nxt]['t'] - canon[prev]['t']) * (k - prev) / (nxt - prev)
            for k in range(1, len(canon)):
                canon[k]['t'] = max(canon[k]['t'], canon[k - 1]['t'] + 0.06)
            first_t, last_t = canon[0]['t'], canon[-1]['t']
            first_wi = min(c['wi'] for c in canon if 'wi' in c)
            last_wi = max(c['wi'] for c in canon if 'wi' in c)
            # in point: inside the pause before the first word (or right at its onset)
            onset = en.onset(first_t + 0.03, 0.45)
            src_in = onset - 0.08
            if first_wi > 0 and onset - words[first_wi - 1]['t'] < 0.2:
                src_in = max(src_in, words[first_wi - 1]['t'] + 0.12)
            # out point: just before the next (dropped) word starts, or where the energy dies
            off = en.offset(last_t, 1.1)
            src_out = off + 0.12
            if last_wi + 1 < len(words):
                nt = words[last_wi + 1]['t']
                n_on = en.onset(nt + 0.03, 0.35)
                if n_on > last_t + 0.2:
                    src_out = min(max(src_out, min(n_on - 0.04, off + 0.3)), n_on - 0.04)
                elif nt - last_t < 0.6:
                    src_out = nt - 0.05
            src_in = max(0.0, seg.get('in', src_in))
            src_out = seg.get('out', src_out)
        n_out = int(round((src_out - src_in) / speed * fps))
        seg['src_in'] = src_in
        seg['n_out'] = n_out
        seg['src_out'] = src_in + n_out * speed / fps
        seg['f0'] = out_frames
        seg['t0'] = out_frames / fps
        out_frames += n_out
        seg['t1'] = out_frames / fps
        for c in canon:
            c['to'] = seg['t0'] + (c['t'] - src_in) / speed
        seg['words'] = canon
    return segs, out_frames + int(end_hold * fps)
