"""whisper.cpp JSON (with DTW token times) -> words_dtw.json, rms_db.npy, transcript.txt

    python3 words.py <workdir>
"""
import json
import os
import sys
import wave
import numpy as np

work = sys.argv[1]
d = json.load(open(os.path.join(work, 'whisper.json')))
words = []
for seg in d['transcription']:
    for tk in seg['tokens']:
        tx = tk['text']
        if tx.startswith('[_'):
            continue
        t = tk.get('t_dtw', -1) / 100
        if tx.startswith(' ') or not words:
            words.append(dict(w=tx.strip(), t=t, te=t, o0=tk['offsets']['from'] / 1000, o1=tk['offsets']['to'] / 1000))
        else:   # continuation token of the same word
            words[-1]['w'] += tx
            words[-1]['o1'] = tk['offsets']['to'] / 1000
            words[-1]['te'] = t
words = [w for w in words if w['w']]
bad = sum(1 for w in words if w['t'] < 0)
if not words:
    raise SystemExit('no words in whisper.json: is there speech in the audio?')
if bad > len(words) * 0.2:
    raise SystemExit(f'{bad}/{len(words)} words have no DTW time. whisper-cli needs -nfa and a --dtw preset that matches the model '
                     '(large.v3.turbo for ggml-large-v3-turbo*). The plain segment offsets are not accurate enough to cut on.')
json.dump(words, open(os.path.join(work, 'words_dtw.json'), 'w'), indent=0, ensure_ascii=False)

# 10 ms RMS in dB, used to slide cut points into pauses
w = wave.open(os.path.join(work, 'audio16k.wav'))
a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768
hop = 160
n = len(a) // hop
db = 20 * np.log10(np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-10))
np.save(os.path.join(work, 'rms_db.npy'), db)

# readable transcript: one sentence per line with raw start-end, then every word with its time
out, cur = [], []
ok = [x for x in words if x['t'] >= 0]


def flush():
    if cur:
        out.append(f"[{cur[0]['t']:7.2f} - {cur[-1]['t']:7.2f}]  " + ' '.join(c['w'] for c in cur))
        cur.clear()


for i, x in enumerate(ok):
    cur.append(x)
    pause = ok[i + 1]['t'] - x['t'] > 0.9 if i + 1 < len(ok) else True
    if x['w'][-1:] in '.?!。？！' or pause or len(cur) >= 16:   # Whisper often leaves long stretches unpunctuated
        flush()
flush()
out.append('')
out.append('--- every word with the raw time it starts (use these to set win / in / out)')
row = []
for x in words:
    if x['t'] < 0:
        continue
    row.append(f"{x['w']}[{x['t']:.2f}]")
    if len(row) == 10:
        out.append(' '.join(row))
        row = []
if row:
    out.append(' '.join(row))
open(os.path.join(work, 'transcript.txt'), 'w').write('\n'.join(out) + '\n')
print(f'{len(words)} words, {len(a) / 16000:.1f}s of audio, noise floor {np.percentile(db, 10):.0f} dB, speech {np.percentile(db, 90):.0f} dB')
print('\n'.join(out[:out.index('')]))
