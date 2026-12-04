# lyric-status-video

A [Claude Code](https://claude.com/claude-code) skill that turns a song and its lyrics into a vertical **black-screen lyrics status video** (9:16, for WhatsApp/Instagram/YouTube Shorts). Each lyric beat gets a card: a bold white word with a moving shimmer, an overlapping neon script word, a blur-zoom entrance and a fade out, cut to the song.

Preview: [`references/example_preview.mp4`](references/example_preview.mp4)

![Four example cards](references/cards.png)

## Install

Copy this folder into your skills directory:

```bash
# for all your projects
cp -R lyric-status-video ~/.claude/skills/
# or for one project
cp -R lyric-status-video .claude/skills/
```

Then ask Claude something like *"make a lyric status video from song.mp3, 0:42 to 1:03, lyrics below"*. Claude sets up the bundled Remotion project the first time.

Requirements: Node 18+, ffmpeg, Python 3.

## Use it without Claude

```bash
cp -R lyric-status-video/project my-lyric-video && cd my-lyric-video
npm install
npx remotion render src/index.ts LyricStatus out/example.mp4          # renders the example
npm run studio                                                         # live preview
```

A song is a JSON file of cards (`src/songs/<name>.json`). Times come from:
- **speech-to-text:** `tools/asr_song_words.py` runs Whisper on the song, then `tools/lyric_cards.py --words` lines the cards up with the heard words, Hindi in Devanagari included;
- an LRC file or line times (`tools/lyric_cards.py` spreads cards by syllables and snaps them to vocal onsets);
- `tools/lyric-tap.html`: play the song and tap Space on every card. See [SKILL.md](SKILL.md) for the format and options: colours, fonts, layout, exit style.

The default look is neon blue on white. For a softer, cute look (rounded Fredoka top word, bubbly pink Pacifico script) copy the `theme` from `src/songs/example-cute.json`:

![Cute script fonts](references/cute_scripts.png)

```bash
python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
# automatic timing from the song itself (optional, downloads the Whisper model on first run):
.venv/bin/pip install -r tools/requirements-asr.txt
.venv/bin/python tools/asr_song_words.py song.m4a words.json --lang hi --lyrics lyrics_hindi.txt
.venv/bin/python tools/lyric_cards.py cards.txt song.m4a src/songs/mine.json --words words.json
# or from line times / no times:
.venv/bin/python tools/lyric_cards.py examples/example_lyrics.txt public/lyric/example/audio.m4a src/songs/mine.json --to 12
npx remotion render src/index.ts LyricStatus out/mine.mp4 --props=src/songs/mine.json
```

## What's inside

| Path | What |
|---|---|
| `SKILL.md` | Instructions Claude follows: style, JSON format, pipeline, QA |
| `project/src/LyricStatus.tsx` | The Remotion composition (all animation is a pure function of the frame) |
| `project/tools/lyric_cards.py` | Lyrics + audio (+ LRC times or Whisper word times) → card JSON |
| `project/tools/asr_song_words.py` | Word times for sung lyrics with Whisper large-v3-turbo, steered by the lyrics (optional; ~1.6 GB model) |
| `project/tools/lyric-tap.html` | Tap-to-sync page for frame-accurate timing (open it locally) |
| `project/public/lyric/fonts/` | Montserrat, Herr Von Muellerhoff, Mrs Saint Delafield, Monsieur La Doulaise, plus a cute set: Fredoka, Pacifico, Dancing Script, Cookie, Sofia, Grand Hotel, Great Vibes, Sacramento (all OFL) |
| `project/public/lyric/example/` | Original synthetic demo beat |
| `references/` | Renders of the example |

## Music rights

This tool doesn't include any songs. You need the rights (or a platform licence) for any music you put in a video you publish.

## Licence

Code: MIT (see `LICENSE`). Fonts: SIL Open Font License 1.1, by their authors (see `NOTICE.md` and the licence file next to each font).
