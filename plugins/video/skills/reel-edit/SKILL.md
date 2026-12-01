---
name: reel-edit
description: Edit a raw talking-head video into a short vertical reel (Instagram Reels, TikTok, Shorts) in the Twiss house style - tight cuts, word-timed captions, bold type-on-footage overlays, real screenshots as photo inserts, soft sound effects and music. Use this whenever someone hands over a raw clip of a person talking to camera and wants it edited, shortened, captioned, subtitled, made "viral ready", given overlays, sound effects or background music, or wants an existing reel edit revised - even if they only say "edit this video" or "add captions". Also use it for questions about our reel look (colours, fonts, animation, caption style).
---

# Reel edit

Turn a raw talking-head clip into a 60-90 second vertical reel, on a Mac, with no editing app. You write
an edit list (which lines to keep, the caption words, what appears on screen and when) and the bundled
scripts cut, frame, caption, animate, mix and encode it.

Where this comes from: the look and the rules below were settled over seven review rounds on one client
reel in November 2026. They record what the client rejected and what they approved. There is no
performance data behind them yet, so describe the result as "in the house style", not as proven to perform.

## What you deliver

- `<name>_edit_vN.mp4` - 1080x1920, 30 fps, H.264, about -14 LUFS
- `<name>_edit_vN_no-music.mp4` - same picture, speech and effects only, for adding a trending sound in the app
- `<name>_edit_vN_preview.mp4` - 720p copy small enough to send to a phone

Keep every version (`v1`, `v2` ...). People compare, and "go back to how v3 opened" is a normal request.

## Requirements

macOS with `ffmpeg`, `whisper-cli` (`brew install ffmpeg whisper-cpp`), Python 3 with `numpy` and
`pillow`, and Xcode command line tools (`swiftc`) for face framing. The Whisper model is a 574 MB
download: `prep.sh` prints the command, and you ask the user before fetching it. Fonts are macOS system
fonts (Avenir Next, New York, PingFang SC).

## Workflow

Work in a scratch folder per clip. `S` below is this skill's `scripts/` folder.

1. **Prep.** `S/prep.sh <video> <work> [language] ["names and slang the speaker uses"]`.
   Read `work/transcript.txt` (sentences, then every word with its raw time) and look at `work/sheet.jpg`.
2. **Decide the cut before touching code.** Pick the lines that carry the story and fit 60-90 s. Choose
   the cold-open hook. List what should appear on screen. `references/cutting.md` has the structure and
   the judgment calls. If the user gave a target length, a hook or a must-keep line, that wins.
3. **Write the project file.** Copy `S/example_project.py` to `<clip folder>/edit.py`, set `RAW`, fill
   `SEGS` (one dict per kept line), run `python3 S/engine.py edit.py info`. Every segment should show
   most of its words matched (`7/7`, `11/12`). A low match means the caption words are not what was said,
   or `win` is wrong.
4. **Check the cuts by ear-proxy.** `python3 S/engine.py edit.py audio`, then transcribe
   `work/speech_proc.wav` with `whisper-cli` and read it. Clipped words, leftover half-words and doubled
   words show up here. Fix with `in` / `out` on the segment.
5. **Add overlays, sounds and music in `build(e)`**, anchored to spoken words with `e.at('seg', 'word')`.
   Read `references/style.md` first: it is the look, and most review rounds were spent getting it right.
6. **Show stills before rendering.** `python3 S/engine.py edit.py stills 0.5,4.2,9.0,... look` writes a
   contact sheet. Look at it yourself, fix what is wrong, then send the user a handful of frames and get
   a yes on the look. A full render takes about 3 seconds per second of output from a 4K source; a
   rejected look costs a whole one.
7. **Render and finish.** `engine.py edit.py audio && engine.py edit.py video`, then
   `S/finish.sh work <output prefix>`. Run renders in the background, and only one per work folder at a
   time (they write the same files).
8. **Check, then deliver.** Read what `finish.sh` printed (duration, loudness, transcript of the result)
   and look at `work/final_sheet.jpg`. Send the preview. Say what you could not verify (next section).

Revisions repeat steps 3-8 on a copy of the numbers that changed. The caches in `work/` (faces, tones,
decoded audio) make a second pass much faster than the first.

## The house style in one page

Full detail, with every size, colour and timing, is in `references/style.md`. The non-negotiables:

- **Type sits straight on the footage.** No cards, boxes, pills or plates behind text, captions included.
  A soft halo makes it readable. Dark type where the background is bright and plain, white elsewhere
  (`e.tone()` decides by sampling the footage).
- **One highlight colour**, yellow `#FFDD4A`, as a chip behind the one or two words that matter. Nothing
  else is coloured.
- **Avenir Next Heavy** for on-screen text, **Avenir Next Bold** for captions, with emphasised caption
  words in New York italic, soft yellow.
- **Real things, shown as photos.** The actual message, label or page, cropped from a frame or supplied by
  the user, with a white border. Never retype a screenshot into a mock-up.
- **Calm motion.** Things fade up 28 px over 0.4 s and fade out. No bounce, pop, stamp, shake or flash.
- **Sparse, soft sound.** One quiet sound per visual event, music ducked under speech, silence before the
  reveal.
- **No emoji. No all-caps stroked captions. No karaoke colour-flipping.** The client's words for that
  first version were "looks very AI". A second version on cream cards with a serif and a terracotta
  accent was rejected as "looks like a Claude overlay". Do not drift back toward either.
- **On-screen text must match what is being said at that moment.** A clever hook title that did not
  relate to the spoken line was removed for that reason.

## The project file in brief

`SEGS` is the cut: one dict per kept line with `id`, `win` (rough raw time window), `lines` (caption
chunks, `*word` for emphasis, optional second-language line) and `zoom`. The engine finds the exact cut
points and times every word. Keys and the fine controls are documented at the top of `scripts/timeline.py`.

`build(e)` places everything else. The toolbox (all on `e`):

| Call | Use |
| --- | --- |
| `e.at(seg, word, off=)` / `e.seg_t(seg, 0 or 1)` | Output time a word is spoken / a segment starts or ends |
| `e.tone(name, e.span(t0, t1), box)` | `'ink'` or `'white'` for text placed in `box` during that time |
| `e.headline(runs, size, tn)` | One or more lines of big type |
| `e.checklist_states`, `e.chain_states`, `e.build_up`, `e.progress_states`, `e.option_text` | Build-up graphics |
| `e.photo_insert(img)`, `e.marker_ellipse(size, box)` | A real screenshot, and a hand-drawn loop around part of it |
| `e.add_tl(img, t0, t1)`, `e.add_states(states, times, t_end)`, `e.add(img, t0, t1, centre)` | Put them on screen |
| `e.chapter(n, 'Title', t0, t1)` | Numbered chapter label, top left |
| `e.share_pointer()` + `e.nudge(...)` | Arrow toward the app's share button |
| `e.sfx(name, t, gain)`, `e.music([...])`, `e.mute_music(t0, t1)` | Sound (`references/audio.md`) |
| `e.punch(t, 0.03-0.06)`, `e.transition(t)`, `e.vignette(t0, t1)` | Emphasis zoom, hook-to-main transition, emotional beat |

`scripts/example_project.py` shows each of these in context. `scripts/overlay.py` has the components'
docstrings. When a video needs a graphic that is not there, compose it from `e.line`, `e.lines`,
`e.halo` and `e.hl_chip` so it inherits the look.

## Be straight about what was and was not checked

- **You cannot hear the result.** Loudness numbers and a transcript of the output show that speech is
  intact and levels are sane. They do not show that it sounds good. Say so, and ask the user to listen.
- **The built-in music is a generated loop**, not a licensed or trending track. Say so. Offer the
  no-music file for use with a sound picked in the app, or take a track from the user (`MUSIC = ...`).
- **Second-language caption lines you wrote are your translations.** Flag them for a native check.
- **Facts on screen need a source you looked up** in this session, not one recalled from memory. If you
  could not verify it, leave it off or tell the user it is unverified.
- **App button positions are estimates.** The share pointer aims at roughly where the button sits; ask
  the user to check on their phone.
- **Screenshots may hold private details.** Crop out names, numbers and faces of people who are not the
  subject before putting a screenshot on screen.

## Reference files

- `references/style.md` - the look: palette, type, layout and safe areas, every animation timing, each
  component and when to use it, and what was rejected. Read before writing `build()`.
- `references/cutting.md` - choosing lines, the hook, cut precision, punch-ins, the reveal, the ending,
  captions. Read before writing `SEGS`.
- `references/audio.md` - the sound palette with typical gains, music sections, the mix chain, leaving
  room for a sound the client adds later.
- `references/pipeline.md` - how the scripts fit together, timings, caches and troubleshooting.
