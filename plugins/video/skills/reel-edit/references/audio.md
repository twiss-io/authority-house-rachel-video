# Sound

You cannot listen to the mix. Everything here is designed to be safe without ears: conservative gains,
one sound per event, and checks you can read (loudness, a transcript of the output). Always tell the
user the mix was checked by measurement, not by listening.

## Principles

- One soft sound per visual event. No sound for captions. If two things happen within 0.3 s, one sound.
- Sounds land on the word that triggers the visual, not before it (risers excepted).
- Music supports pace; it is never noticed. It ducks under speech and drops out before the reveal.
- Silence is an effect. The quietest moment in the reference edit was the best one.

## The palette (`e.sfx(name, t, gain)`)

All sounds are generated in `synth.py`, so there is nothing to license. The whole effects bus is then
scaled by 0.42 in the mix; the gains below are the per-event values used in the approved edit.

| Name | Sound | Use | Gain |
| --- | --- | --- | --- |
| `tick` | 30 ms soft click | A list item or option appearing | 0.6-0.8 |
| `swipe` | 0.25 s downward airy sweep | A headline arriving, a line that "turns" | 0.22-0.3 |
| `whoosh` | 0.45 s filtered noise sweep, left to right | Start of a chapter, 0.08 s before the cut | 0.25-0.28 |
| `whoosh_fast` | 0.28 s, brighter | The hook-to-main transition, 0.16 s before the cut | 0.8 |
| `ding_lo` | Soft 880 Hz bell | A takeaway landing, a bar finishing filling | 0.25-0.3 |
| `chime` | Four rising notes | Once, at the very end | 0.3 |
| `boom` | Low sine drop, 1.2 s | The reveal (0.8); under a verdict or transition (0.22-0.28) | see left |
| `riser` | 0.9 s swell | Into the reveal, starting 0.92 s before the word | 0.38 |
| `msg` | Message-received pop | A chat screenshot appearing, the "send this" ask | 0.4-0.55 |
| `shutter` | Camera shutter | A photo insert of a real object appearing | 0.4 |

`pop`, `pop_hi`, `pop_lo`, `ding`, `sparkle`, `wrong` and `whoosh_rev` also exist. They were part of the
first, rejected version and are not in the approved edit; reach for them only if asked.

Keep ticks out of the cold open. A client heard "a typing sound" there. The likely cause was ticks or
the loop's hi-hats (unconfirmed, since the mix cannot be auditioned), and the fix that shipped was a
hook with no ticks and keys-only music.

## Music

The built-in loop is a warm electric-piano progression at 92 bpm with four intensities, set per section
with `e.music([(time, mode), ...])`:

| Mode | What plays | Where |
| --- | --- | --- |
| `keys` | Chords only | Cold open, emotional beats |
| `light` | Chords, bass, kick, off-beat hats | Setup, explanation |
| `full` | Adds snare, eighth-note hats, a top-line | Chapters with momentum, the call to action |
| `none` | Silence | Rarely; prefer `e.mute_music(t0, t1)` for a short drop-out |

Change intensity at chapter boundaries so the track seems to follow the edit.

It is a generated loop, not a known or trending track. Tell the user, and offer:
- the `_no-music` file, to post with a sound chosen in the app (which is what helps reach, if anything does)
- or `MUSIC = 'path/to/track.mp3'` in the project file for a track they have the rights to. It is
  levelled to match the built-in loop, looped if short, and ducked and muted the same way.

## The mix (what `engine.py audio` does)

1. Speech: the kept segments joined with 12 ms fades, sped up with `atempo` (pitch preserved), then
   high-pass at 85 Hz, light denoise, -2 dB at 220 Hz, +2.5 dB at 3.5 kHz, 3:1 compression, and
   normalised to -15 LUFS.
2. Music at 0.27 gain, ducked by up to 45% under speech, muted in the `mute_music` windows with 60 ms
   ramps, faded in over 0.35 s and out over the last 1.1 s.
3. Effects bus at 0.42.
4. Sum, soft clip, normalise to -14 LUFS with a -1.2 dB true-peak ceiling.

It writes `mix.wav`, `mix_nomusic.wav` and stems (`stem_speech.wav`, `stem_music.wav`, `stem_sfx.wav`).
Offer the stems when the user wants to finish the sound in another editor.

## Checks you can read

- `finish.sh` prints integrated loudness (expect about -14 LUFS) and true peak (below -1 dBFS).
- It transcribes the no-music output. Read it against the captions: this is how clipped words and stray
  syllables get caught. (Transcribing the version with music can send Whisper into a repeating
  hallucination, which says nothing about the audio.)
- For a gap left for the client, measure it: the reference gap sat 15-25 dB below the speech level.
