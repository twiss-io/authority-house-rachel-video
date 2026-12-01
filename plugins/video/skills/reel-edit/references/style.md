# The look

Premium, minimal, editorial. The footage is the design; text is set on it the way a magazine sets type
on a photograph. Everything below is what the client approved after rejecting two other directions, so
treat the numbers as the house style, not as suggestions to improve on.

Contents: [What was rejected](#what-was-rejected) · [Palette](#palette) · [Type](#type) ·
[Layout and safe areas](#layout-and-safe-areas-1080--1920) · [Tone](#tone-dark-or-white-type) ·
[Captions](#captions) · [Animation](#animation) · [Components](#components) · [Framing](#framing-and-colour)

## What was rejected

| Version | What it had | The client's reaction | Lesson |
| --- | --- | --- | --- |
| 1 | Emoji, coloured pills, red rotated stamps, bouncy pop-ins, shake and flash, all-caps captions with a heavy stroke that flipped colour word by word | "the overlay look very ai" | Decoration and bounce read as template work |
| 2 | Warm off-white cards, serif headlines, small letter-spaced caps, terracotta accent, captions on a dark translucent plate | "less like a claude overlay", and "i prefer no overlay behind the caption" | Cards and plates cover the footage; that palette is recognisable as AI-made |
| 3+ | Bold sans type directly on the footage, one yellow highlight, real screenshots as photos | Approved | This file |

Also removed on request: a hook title at the top that did not relate to the line being spoken ("feel
doesnt link with the video"). On-screen text supports the sentence the viewer is hearing.

## Palette

| Role | Colour | Where |
| --- | --- | --- |
| Highlight | `#FFDD4A` (255, 221, 74) | Chip behind key words, progress fill, chapter number, share pointer |
| Ink | `#141312` (20, 19, 18) | Dark type on bright backgrounds, text on the highlight chip |
| White | `#FFFFFF` | Type everywhere else, photo borders, the marker loop |
| Soft yellow | `#FFE5A3` (255, 229, 163) | Emphasised words in captions only |
| Shadow | `#0A0908` (10, 9, 8) | Halo behind white type (a white halo sits behind ink type) |
| Dim | the type colour at 59% (alpha 150) | Words not yet spoken, secondary items, source lines |

That is the whole palette. No second accent, no gradients, no coloured backgrounds.

## Type

| Use | Font | Size (px at 1080 wide) |
| --- | --- | --- |
| Overlay headline | Avenir Next Heavy | 76-88 (112 for a single reveal word) |
| Overlay list item | Avenir Next Heavy | 54-60 |
| Overlay sub-line | Avenir Next Bold | 38-40 |
| Small print (source, fine detail) | Avenir Next Bold, dim | 23-30 |
| Chapter label | Avenir Next Heavy 28, caps, +5 px tracking; number on a chip at 27 | |
| Option number | Avenir Next Heavy 96 on a chip | |
| Captions | Avenir Next Bold | 64 |
| Caption emphasis | New York italic, weight 640, 1.1 x the caption size | 70 |
| One-word reveal caption | New York italic | 136 x 1.1 |
| Second-language line (CJK) | PingFang SC Semibold | 39 (62 under a reveal) |
| Second-language line (Latin) | Avenir Next Demi Bold | 39 |

Line gap is tight: about -10 px between headline lines. Sentence case, not all caps (the chapter label is
the only caps). Use real typographic quotes and apostrophes. Avenir has no arrow glyph: use `gfx.arrow()`.

The highlight chip has 0.17 em side padding and a 0.13 em corner radius, with ink text inside. Use it on
one or two words per screen: the number, the verdict, the thing to do.

## Layout and safe areas (1080 x 1920)

```
y    0 ┌──────────────────────────────┐
       │  app header - keep clear     │
   236 │ 01 CHAPTER LABEL             │  x from 64
   330 │ Overlay text block           │  x from 64, keep inside 40-940 wide, down to about 700
       │                              │
       │        face around          │  face centre near 43% of the height by default
       │        y 700-1100           │
  1345 │       caption centre        │  max 900 wide, centred
       │                              │  right rail (like / comment / share)
  1500 │  app caption and buttons -   │  sits at about x > 950, y 1100-1750
  1920 └──────────────────────────────┘  keep clear below about 1500
```

- Overlay text is left-aligned at x = 64 with its top at y = 330. Photo inserts are centred.
- Captions are centred on y = 1345: under the chin, above the app's own caption area.
- The app chrome positions are estimates from screenshots, not measurements. The share pointer on the
  approved edit sat at y = 1610 with its tip about 118 px from the right edge; ask the user to confirm
  it lines up on their phone.
- If an overlay would cover the face, move the face (`fx`, `fy` on the segment), not the overlay.

## Tone: dark or white type

Call `e.tone(name, sample_times, box)` for each overlay. It samples the cut footage inside the box where
the text will sit, at several moments. If the region is bright and plain at every sample (mean luminance
above 172 and standard deviation below 38) the answer is `'ink'`: dark type with a faint white halo.
Otherwise `'white'`: white type with a dark halo. Text over hair, hands or a product is always white.

The halo is two blurred copies of the text shape (18 px and 3 px), offset down 5 and 2 px. It is a glow
that follows the letterforms, never a rectangle.

## Captions

- No plate. White Avenir Next Bold 64 with a thin dark edge that melts into a soft dark halo.
- Shown in chunks of two to five words, wrapped at 900 px, never one orphan word on the second row.
- The chunk appears just before its first word; words light up as they are spoken and the ones still to
  come sit at 59% opacity. This is a brightness change, not a colour flip.
- Emphasised words (`*word`, one or two per chunk: the noun or number that carries the meaning) switch to
  New York italic in soft yellow. The font change is the emphasis.
- A second-language line sits beneath in a smaller size. It is a full-sentence translation shown for the
  whole sentence, not word-timed.
- A reveal word gets its own chunk at 136 px so the caption cannot give it away early.
- When the speaker switches language for a line, set `swap=True` on the segment: the spoken language
  goes big (66 px) and the other one small (40 px).

## Animation

| Thing | Motion | Timing |
| --- | --- | --- |
| Overlay in | Fade up while rising 28 px, ease-out cubic | 0.40 s |
| Overlay out | Fade | 0.22 s |
| Next state of a build-up | Cross-fade in place, nothing moves | 0.14 s in, old state out 0.06 s after a 0.14 s overlap |
| Chapter label | Fade | 0.35 s |
| Caption chunk | From 35% to full while rising 8 px | 0.12 s |
| Caption word | Brightens 0.05 s before it is spoken | instant |
| Drift inside a shot | Slow zoom of 0.02-0.10 across the segment, ease in-out | whole segment |
| Punch on a key word | Extra zoom that decays exponentially: 0.03 for a nod, 0.06 for the reveal | about 0.4 s |
| Hook to main video | Zoom-through: push in 0.32 with blur to 22 px and a dip to 92% white, then settle from 0.22 | 0.24 s out, 0.30 s in |
| Progress bar | Fills with ease in-out between the two words that define it | as spoken |
| Share pointer | Slides in from the left, then drifts 16 px right and back | 1.5 times a second |
| Emotional beat | Soft warm vignette | 0.6 s in, 0.4 s out |
| End | Freeze on the last frame with a slow 5% push-in | 0.9 s |

Everything is anchored to a spoken word: an item appears as its word is said (`e.at(...)` with an offset
of about -0.05 s so it lands with the consonant, not after it).

Not used: bounce or overshoot, scale-pop, stamp, rotation wiggle, shake, flash frames, glitch,
typewriter text. Photo inserts may be tilted up to 2.5 degrees; nothing else rotates.

## Components

All return images you place with `e.add_tl` (top-left of the text) or `e.add_states` (build-ups).

| Component | What it is | When |
| --- | --- | --- |
| `headline(runs, size, tn)` | One to two lines of Heavy type, with a highlight chip on the key words | A takeaway said in five words or fewer: "`Real food` first." |
| `checklist_states(items, tn, punch=)` | Ticked claims appearing one by one; the optional last state dims them and adds a verdict | The speaker lists claims, then undercuts them |
| `chain_states(names, tn, punch=)` | A -> B -> C built link by link | A cause-and-effect loop |
| `build_up(blocks, tn)` | Lines that accumulate | Two-part statements ("The front sells." / "The back `tells.`"), calls to action |
| `progress_states(rows, labels, tn, source=)` + `e.filling(...)` | Headline over a bar that fills | A threshold or timeline ("before age 2") |
| `option_text(n, title, sub, tn)` | Big number chip, title, one line of detail | Each of a numbered set of tips, one at a time |
| `photo_insert(img)` | The real screenshot, label or page with an 8 px white border, 18-20 px corners and a soft shadow | Any time the speaker refers to something that exists |
| `marker_ellipse(size, box)` | A slightly imperfect hand-drawn white loop | Circling one item on a photo insert at the moment it is named |
| `chapter_label` via `e.chapter(n, title, t0, t1)` | `01 THE FRONT` at the top left for a whole section | Five to seven chapters give a 90 s video a visible spine |
| `share_pointer()` via `e.nudge(...)` | Highlight chip and arrow nudging toward the share button | With the spoken "send this to..." |

Guidelines that held up in review:

- One idea on screen at a time. When the next overlay arrives the previous one is gone (chapter labels
  excepted).
- Overlay copy is shorter than the sentence it supports: a paraphrase in a few words, not a second
  set of captions.
- Show evidence rather than describing it. A crop of the real ingredient list with the offending word
  circled did more than any graphic.
- Crop screenshots to the part that matters and remove private details (a child's name was cropped out of
  a family chat screenshot).
- A source line under a factual claim uses the small dim style. Look the source up first.

## Framing and colour

- Output is 1080 x 1920. A 4K vertical source is decoded at 1620 x 2880 so punch-ins up to 1.5 x stay
  sharp. Non-9:16 sources are centre-cropped to fill.
- Zoom alternates between cuts (for example 1.0, 1.2, 1.05, 1.3) so each jump cut reads as a change of
  shot. Keep at least 0.08 between neighbours. Stay at or below about 1.4.
- The face is found automatically per segment and placed at `fx` 0.5, `fy` 0.43. Raise `fy` toward 0.6
  when the caption would touch the chin; lower it toward 0.46 when a top overlay is tall.
- Grade is a light touch: contrast 1.04, saturation 1.10, brightness +0.005. Skin should look like skin.
