# Cutting and structure

The reference edit took a 3:11 raw take down to 1:30: 30 segments averaging 3 seconds, speech sped up
6%, a 7.6 s cold open. Use those as proportions, not rules. If the user names a length, that wins.

## Choosing what stays

Read `transcript.txt` twice: once for the story, once for the waste. A talking-head take is usually
about half usable.

Keep:
- the line that states the problem, the evidence, the "so what", what to do instead, and the ask
- the moments with feeling in them (a personal reason, a laugh, a pause before a point lands)
- anything the user says must stay, including a line in another language

Drop:
- restarts, self-corrections and filler joins ("and", "so yeah", "no salt, or rather...")
- the second and third time the same point is made
- asides that need context the reel does not have

You can cut inside a sentence. "Many paediatric [and] doctors would say [no salt, or rather] no sugar
before the age of 2" became three segments with the bracketed words removed, and plays as one sentence.
Mark the later pieces `cont=True` so their captions are not capitalised.

## Structure that worked

1. **Cold open (5-8 s).** The strongest line in the video, lifted from wherever it occurs. It is fine for
   that line to play again in its natural place later. A question or a claim that contradicts what the
   viewer assumes works best. Use the tightest framing here.
2. **A beat, then a transition** into the real start (`e.transition`). A hard cut from hook to opening
   line was called "too abrupt".
3. **Setup.** Who, what, why it matters to them. Show the artefact if there is one (the message, the
   product).
4. **Numbered chapters** (`e.chapter`), five to seven for 90 s: the claim, the evidence, the authority,
   the bigger picture, what to do instead, why it matters personally, the thing to remember.
5. **The reveal** (see below) about a third of the way in.
6. **Call to action** on the last line: one share ask, one comment ask.
7. **End hold** of 0.9 s on a good expression, with the call to action still on screen.

The hook is the user's call when they have a view. In the reference edit the client chose which line
opened the video and asked to keep a Mandarin exclamation at the start of the main section.

## Cut precision

`engine.py info` shows where each segment will cut. The engine starts from the word times, then slides
each cut into the nearest pause using the audio energy. It usually lands well; check anyway:

1. `engine.py edit.py audio`, then transcribe `work/speech_proc.wav` and read it against your captions.
2. Where a word is clipped, doubled or left over, set `in` or `out` on that segment in raw seconds.
   `transcript.txt` lists every word with its start time.
3. The window is small. Removing one unwanted "and" needed the out point within 60 ms: 62.84 s removed
   it, 62.90 s left it audible. Starting 100 ms late turned "doctors" into "girl" in the transcript.
   When it is that tight, cut the audio at a few candidate points, transcribe each, and pick the one
   that reads right.
4. Each segment gets a 12 ms fade at both ends, so cuts do not click.

Use `manual=(t0, t1)` for a line Whisper could not transcribe (another language, a shout): you give the
exact range and the words are spread evenly.

Word times come from Whisper's DTW alignment. The plain segment timestamps drift by up to half a
second and are not usable for cutting, which is why `prep.sh` insists on the DTW flags.

## Framing between cuts

Every cut changes the zoom so it reads as a new shot instead of a jump: wide (1.0-1.1), tight
(1.25-1.4), medium (1.12-1.2). Give each segment a small drift as well (`zoom=(1.18, 1.24)`).
Tight framing suits a question, an emotional line or the reveal; wide suits a line where the speaker
holds something up. `noface=True` stops the frame following the face when the product is the subject.

## The reveal

When the video has a "and the second ingredient is..." moment, give it room:

- put the reveal word in its own caption line (`['*SUGAR.']`) so the caption does not show it early
- drop the music out from about 0.95 s before the word to 0.9 s after (`e.mute_music`)
- a quiet riser into it and one low hit on the word (`riser` at -0.92 s, `boom` on the word)
- `e.punch(t, 0.06)` on the word
- if there is a photo insert on screen, swap to the version with the item circled at the same instant

One reveal per video. A second one halves the first.

## Captions

Captions are what the speaker says, tidied but not rewritten: keep their phrasing and their slang, fix
only what would read as a typo. Break into chunks at natural phrase boundaries, two to five words each.
Emphasise the one or two words per chunk that carry the meaning (a noun, a number, a negation), not
adjectives.

For a second-language line, write a natural full-sentence translation per caption line. Tell the user
these are your translations and worth a native speaker's read.

## The ending

Look past the last word. People often hold a neutral or awkward face as they finish, then smile half a
second later. Extend `out` on the final segment to land the freeze on the smile (the reference edit
moved it by 0.4 s after the client asked "is there a smile look?"). Check the frame with `engine.py
frame`.

## Leaving room for the client

Clients add their own touches in a phone editor: a trending sound, a meme sound effect. When they say so,
leave a clean gap instead of guessing the sound: no music and no effects for the beat
(`e.mute_music`), and tell them the exact time range and its length. In the reference edit that was a
0.55 s beat between the hook's last word and the transition, and the hook's music was reduced to keys
only so nothing percussive sat under it.

## Revision rounds

Expect several. What helps:

- change only what was asked for, and say what else moved as a consequence (a re-timed cut shifts
  everything after it)
- send stills of the changed moments before re-rendering
- when feedback is about a sound you cannot identify ("that typing sound"), say what you think it is,
  change that, and ask them to confirm, since you cannot hear the mix
- keep version numbers going up and never overwrite a delivered file
