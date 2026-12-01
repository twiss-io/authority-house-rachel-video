"""Template project. Copy it next to your work folder, rename it, and replace everything below.

    cp example_project.py ~/edits/<clip>/edit.py
    python3 engine.py ~/edits/<clip>/edit.py info

The words, times and ids here are placeholders for an imaginary product review; they will not
match your transcript. Every caption word must be something the speaker says inside `win`.
"""
from PIL import Image

RAW = '~/Downloads/raw_clip.mp4'      # the untouched source (relative paths are relative to this file)
WORK = 'work'                         # the folder prep.sh filled
SPEED = 1.06                          # 1.04-1.08: tighter delivery without sounding sped up
END_HOLD = 0.9                        # seconds of freeze at the end so the call to action can be read
# MUSIC = 'licensed_track.mp3'        # optional: replaces the built-in loop
# transcript spelling -> your spelling, when Whisper heard a word differently from how you caption it
ALIASES = {'paediatric': 'pediatric'}

# One dict per kept line, in the order they play. See timeline.py for every key.
# lines = [(second-language line or None, [caption chunks])]; *word = emphasised.
SEGS = [
    # --- cold open: the strongest line of the video, lifted from later on
    dict(id='hook', win=(61.5, 66.0), zoom=(1.30, 1.36), fy=0.56, lines=[
        (None, ['Then *why are we', 'still *buying this?'])]),
    # --- main video
    dict(id='A', win=(0.0, 3.5), zoom=(1.0, 1.08), lines=[
        (None, ['So this is the snack', '*everyone keeps asking about.'])]),
    dict(id='B', win=(9.5, 15.0), zoom=(1.18, 1.24), lines=[
        (None, ['The front says', '*high *protein,', '*no added sugar,', '*all natural.'])]),
    dict(id='C', win=(24.0, 29.0), zoom=(1.0, 1.06), noface=True, lines=[
        (None, ['But flip it over.', 'First ingredient is fine.'])]),
    dict(id='C2', win=(33.0, 36.5), zoom=(1.15, 1.15), fy=0.60, lines=[
        (None, ['The second one', 'is...']),
        (None, ['*SYRUP.'])]),                 # the reveal gets its own line, so the caption can't spoil it early
    dict(id='D', win=(61.5, 66.0), zoom=(1.30, 1.36), fy=0.56, lines=[
        (None, ['Then *why are we', 'still *buying this?'])]),
    dict(id='E', win=(80.0, 86.0), zoom=(1.12, 1.18), lines=[
        (None, ['*Two things', 'you can do instead.'])]),
    dict(id='F', win=(88.0, 93.0), zoom=(1.3, 1.36), fy=0.46, lines=[
        (None, ['Pick the one', 'with *five ingredients', 'or fewer.'])]),
    dict(id='G', win=(110.0, 114.0), zoom=(1.1, 1.15), fy=0.55, lines=[
        (None, ['*Send this to someone', 'who buys these every week.'])]),
]


def build(e):
    """Overlays, sounds and music, all anchored to spoken words. `e` is the engine module."""
    at, seg_t, sfx, tone, span = e.at, e.seg_t, e.sfx, e.tone, e.span

    # ---- cold open -> main video: leave the music out of the beat before the cut, then zoom through
    cut = seg_t('A')
    e.mute_music(cut - 0.6, cut - 0.04)
    sfx('whoosh_fast', cut - 0.16, 0.8)
    sfx('boom', cut - 0.02, 0.28)
    e.transition(cut)

    # ---- chapter 1: what the front of the pack claims (items tick in as each one is spoken)
    b0, b1 = seg_t('B'), seg_t('B', 1)
    e.chapter(1, 'The front', b0, b1)
    times = [at('B', 'protein', off=-0.05), at('B', 'sugar', off=-0.05), at('B', 'natural', off=-0.05)]
    tn = tone('front', span(times[0], b1, 4), (40, 310, 860, 680))     # dark or white type? sample the footage behind it
    e.add_states(e.checklist_states(['High protein', 'No added sugar', 'All natural'], tn), times, b1 + 0.2)
    for t in times:
        sfx('tick', t, 0.8)

    # ---- chapter 2: the real label as a photo insert, then the reveal
    c0, c2_end = seg_t('C'), seg_t('C2', 1)
    e.chapter(2, 'The back', c0, c2_end)
    sfx('whoosh', c0 - 0.08, 0.28)
    label = Image.open(e.WORK + '/assets/label_crop.png').convert('RGBA')      # cropped from a real frame, never retyped
    label = label.resize((860, int(label.height * 860 / label.width)), Image.LANCZOS)
    t_reveal = at('C2', 'SYRUP', off=-0.04)
    marked = label.copy()
    marked.alpha_composite(e.marker_ellipse(marked.size, (300, 90, 560, 160)))  # loop around the word on the label
    y = e.TOP - 60 + (label.height + 136) / 2
    e.add(e.photo_insert(label, 18, 8), c0 + 0.08, t_reveal + 0.1, (e.W / 2, y), dout=0.06, z=1)
    e.add(e.photo_insert(marked, 18, 8), t_reveal, c2_end + 0.08, (e.W / 2, y), anim_in='fade', din=0.12, z=2)
    sfx('shutter', c0 + 0.1, 0.4)
    sfx('riser', t_reveal - 0.92, 0.38)          # music drops out, riser, then one low hit on the word
    sfx('boom', t_reveal, 0.8)
    e.mute_music(t_reveal - 0.95, t_reveal + 0.9)
    e.punch(t_reveal, 0.06, 0.4)

    # ---- chapter 3: what to do instead
    e0 = seg_t('E')
    e.chapter(3, 'Try this instead', e0, seg_t('F', 1))
    sfx('whoosh', e0 - 0.08, 0.25)
    t2 = at('E', 'Two', off=-0.06)
    tn = tone('two', span(t2, seg_t('E', 1)), (40, 310, 760, 440))
    e.add_tl(e.headline([('hl', '2'), ' easy swaps.'], 88, tn), t2, seg_t('E', 1) + 0.05)
    sfx('swipe', t2, 0.22)
    f0, f1 = seg_t('F'), seg_t('F', 1)
    tn = tone('opt1', span(f0 + 0.1, f1), (40, 310, 900, 470))
    e.add_tl(e.option_text(1, 'Count them', 'five ingredients or fewer', tn), f0 + 0.1, f1 + 0.05)
    sfx('tick', f0 + 0.12, 0.8)

    # ---- call to action: stays up through the end hold, with a pointer toward the share button
    t_send = at('G', 'send', off=-0.05)
    tn = tone('cta', span(t_send, e.DUR - 0.2, 4), (40, 310, 900, 520))
    cta = e.halo(e.lines([e.line([('hl', 'Send this')], 80, tn), e.line(['to someone who buys these'], 38, tn, 'bold')], gap=-6), tn)
    e.add_tl(cta, t_send, e.DUR + 1)
    sp = e.share_pointer()
    e.nudge(sp, t_send + 0.35, e.DUR + 1, (1080 - 118 - sp.width / 2 + e.HALO_PAD, 1610))
    sfx('msg', t_send + 0.05, 0.4)
    sfx('chime', seg_t('G', 1) - 0.05, 0.3)

    # ---- music: quiet under the hook and emotional beats, fuller where the pace picks up
    e.music([(0.0, 'keys'), (seg_t('B'), 'full'), (seg_t('C'), 'light'), (seg_t('D'), 'full'), (seg_t('G'), 'full')])
