# How the scripts fit together

```
raw.mp4 ──prep.sh──> work/  transcript.txt  words_dtw.json  rms_db.npy  sheet.jpg  face  ocr
                               │
edit.py (RAW, SEGS, build) ────┤
                               ▼
engine.py info | stills | frame | audio | video ──> work/mix.wav  work/mix_nomusic.wav  work/video_only.mp4
                               ▼
finish.sh ──> <prefix>.mp4  <prefix>_no-music.mp4  <prefix>_preview.mp4  + checks
```

| File | Role |
| --- | --- |
| `prep.sh` | Probe, extract audio, Whisper with DTW word times, contact sheet, build the Vision helpers |
| `words.py` | Whisper JSON to `words_dtw.json`, `rms_db.npy`, `transcript.txt` (called by `prep.sh`) |
| `timeline.py` | Matches caption words to the transcript, places cuts in pauses, times every word |
| `gfx.py` | Fonts, text runs, stacking, easing, the animated element class |
| `overlay.py` | The house-style components (halo type, chips, build-ups, photo insert, chapter label) |
| `engine.py` | Loads the project, frames each shot on the face, draws captions and overlays, mixes audio, encodes |
| `synth.py` | Generated sound effects and the music loop |
| `face.swift`, `ocr.swift` | Apple Vision helpers: face boxes for framing; text recognition for reading labels or burnt-in captions (`work/ocr <folder of jpgs>`) |
| `example_project.py` | Template project showing every pattern |
| `finish.sh` | Mux, preview, loudness, contact sheet, transcript of the result |

## Why it is built this way

- Graphics are drawn with Pillow and piped to ffmpeg as raw frames because stock Homebrew ffmpeg often
  lacks the `drawtext` and `subtitles` filters, and because per-word caption styling and build-up
  graphics are easier to control in code than in filter strings.
- Each segment is decoded separately with a fast seek (`-ss` before `-i`), sped up with `setpts`,
  scaled to 1.5 x the output size, and cropped per frame in Python for the punch-ins.
- Whisper runs on CPU (`-ng`) because Metal crashes inside sandboxes. Set `WHISPER_GPU=1` to allow GPU
  outside one.

## Timings (M-series Mac, 4K HEVC source)

- `prep.sh` on a 3 minute clip: about 2-3 minutes, almost all transcription.
- `info`, first run: 30 s for a 9-segment cut, a couple of minutes for 30 segments (it extracts three
  frames per segment for face detection and samples frames for tone). Cached afterwards.
- `stills`: a few seconds per frame, since each one is a fresh seek into the source.
- `audio`: under a minute.
- `video`: about 3 s per second of output (4.5 minutes for a 90 s reel). Run it in the background.

## Caches in `work/`

`faces.json` (per-segment face position), `tones.json` (ink or white per overlay), `raw48k.wav`. They
invalidate themselves when the cut list changes. Delete `tones.json` if you move an overlay's box
without renaming its tone key.

## Troubleshooting

| Symptom | Cause and fix |
| --- | --- |
| `segment X: none of its caption words were found` | `win` does not cover the words, or the caption text differs from the speech. The error prints what the transcript has there. |
| Match shows `3/9` | Captions are paraphrased. Use the speaker's words; add `ALIASES` for spelling differences (`'paediatric': 'pediatric'`). |
| A word is clipped or a stray syllable is audible | Set `in` / `out` on the segment; see "Cut precision" in `cutting.md`. |
| `words have no DTW time` | `--dtw` preset does not match the model, or flash attention is on. `prep.sh` sets both; check `WHISPER_DTW` if you changed the model. |
| Repeated phrases in the transcript | Whisper hallucination on silence or music. The loader drops runs of three or more words stamped at the same instant; give `prep.sh` a prompt with the speaker's vocabulary to reduce it. |
| A text glyph renders as an empty box | The font lacks it (arrows, some symbols). Draw it (`gfx.arrow`) or pick another character. |
| Colours look washed out | HDR source (HLG or PQ; `info` warns). Convert to SDR first, for example by exporting from Photos as "Most Compatible", then run `prep.sh` on that file. |
| Caption touches the chin, or an overlay covers the face | Adjust `fy` / `fx` on that segment. |
| Face `no` in `info` for a segment where a face is visible | Detection failed on the sampled frames (hand or product in front). Framing is centred; set `zoom` lower or accept it. |
| Two renders gave a corrupt file | They shared a work folder. One render per folder; stop the old one before starting a new one. |
| File too large to send to a phone | Send the `_preview` file (about 22 MB for 90 s). Full quality goes via Drive or AirDrop. |

## Things this kit does not do

Multi-camera or B-roll assembly, horizontal output, automatic selection of what to keep, licensed music
search, or listening to its own output. It is for one person talking to camera in a vertical frame.
