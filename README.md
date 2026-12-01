# Twiss Video Tools

A Claude Code plugin that turns a raw talking-head clip into a 60-90 second captioned vertical reel (Instagram Reels, TikTok, Shorts) on a Mac, with no editing app: tight cuts, word-timed captions, type-on-footage overlays, sound effects and music.

## Install (Claude Code)

```
/plugin marketplace add twiss-io/authority-house-rachel-video
/plugin install video@twiss-video
```

Then run **`/video:reel-edit <path to raw video>`**, or just say "edit this talking-head into a reel".

## Requirements

macOS with `ffmpeg` and `whisper-cli` (`brew install ffmpeg whisper-cpp`), Python 3 with `numpy` and `pillow`, and Xcode command line tools (`swiftc`) for face framing. The Whisper model is a 574 MB download; the skill asks before fetching it.

## What's inside

- `plugins/video/skills/reel-edit/SKILL.md` - the workflow and house style
- `plugins/video/skills/reel-edit/references/` - cutting, audio, style and pipeline notes
- `plugins/video/skills/reel-edit/scripts/` - the edit engine (prep, timeline, captions, overlays, mix, finish)
