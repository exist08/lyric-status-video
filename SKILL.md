---
name: lyric-status-video
description: Make a vertical "black screen lyrics" status video (WhatsApp/Instagram/YouTube Shorts, 9:16, 15-60 s) from a song and its lyrics. Pure black background, one lyric beat per card, each card a bold white word with a moving shimmer plus an overlapping neon script word, blur-zoom entrance and fade exit, cut exactly to the song. Rendered with Remotion (React) from a JSON file, so a new song needs no code. Use when the user asks for a lyric status, lyrics video, black-screen lyrics, kinetic-typography song clip, or sends a song plus lyrics to turn into a short.
---

# Black-screen lyric status video

The skill folder has:
- `project/`: a ready Remotion project with:
  - `tools/asr_song_words.py` (Whisper word times for sung lyrics, optional),
  - the `LyricStatus` composition (`src/LyricStatus.tsx`),
  - bundled OFL fonts (`public/lyric/fonts/`),
  - an example song (`src/songs/example.json` + `public/lyric/example/audio.m4a`, an original synthetic beat),
  - `tools/lyric_cards.py` (lyrics + times → song JSON),
  - `tools/lyric-tap.html` (tap-to-sync page).
- `references/`: renders of the example. `card_full.png` is one held card, `cards.png` shows four cards, `motion_strip_30fps.png` shows hold → fade → blur-in at 30 fps, and `example_preview.mp4` is the whole example.

Rules:
- Songs and lyrics belong to their owners. Render for the user locally. Never upload or publish the user's song or video yourself, and remind them they need the rights to post it.
- Never put someone else's name or watermark on a card. A credit card uses the user's own name or channel, and only if they ask.

## Setup (once per machine)

1. Needs Node 18+, ffmpeg and Python 3.
2. Copy `<skill>/project` to a working folder (e.g. `./lyric-video`). Reuse it if it already exists.
3. Install:
   ```bash
   cd lyric-video && npm install
   python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt
   ```
   For automatic timing from speech-to-text, also run `.venv/bin/pip install -r tools/requirements-asr.txt` (faster-whisper). Its model downloads on first use, so ask the user first.
4. Smoke test: `npx remotion render src/index.ts LyricStatus out/example.mp4`. That gives 12 s of example cards with audio. `npm run studio` opens a live preview.

## Style (what the composition does)

| Element | Value |
|---|---|
| Canvas | 1080x1920, 30 fps, `#000`, nothing else on screen |
| Top word | Montserrat 800, ALL CAPS, 84 px, tracking +3, white. A grey band sweeps left→right through it about once a second (shimmer). Soft white bloom |
| Script word | Herr Von Muellerhoff, 195 px, neon blue `#2fb0ff` with a 4-layer glow. Starts at ~46% of the top word's width, hangs below its baseline, and crosses it. Drawn over the top word with a black knockout stroke and thickened by a 2.5 px same-colour stroke |
| Layout | Card measured with canvas `measureText` and centred on its real width, at y = 47%. The top word shrinks past 820 px. The script shrinks first (to 65% at most), then the whole card, to stay inside 960 px |
| Entrance | 7 frames. Starts 1.3x larger, stretched 1.3x wide, horizontal blur 26 px, already 40% visible on frame 0 (so cards never lag a frame or leave a black frame) → sharp |
| Hold | Slow push-in of +3.5%. Shimmer runs throughout |
| Exit | Last 5 frames fade to black with a little blur. `"exit": "cut"` skips it |
| Rhythm | A card starts on the first syllable of its words. 0.6-2 s per card. Held words get the long cards |

## Song JSON (`src/songs/<name>.json`)

```json
{
  "audio": "lyric/<name>/audio.m4a",
  "audioOffset": 42.5,
  "durationSec": 20,
  "cards": [
    {"t": 0.10, "top": "Raaton", "script": "Mein"},
    {"t": 0.77, "top": "Teri", "script": "Yaadein", "exit": "cut"},
    {"t": 11.5, "top": "Your Name"},
    {"t": 17.6, "top": "Har", "script": "Pal", "end": 19.3}
  ],
  "theme": {"scriptColor": "#ff4fa3", "glow": "rgba(255,40,140,"}
}
```
- `t` is seconds from the start of the clip. `audioOffset` is where the clip starts in the song file.
- A card lasts until the next card's `t` (or its own `end`). The fade happens inside that time.
- A card with no `script` shows only the white word, centred. Use this for a credit card or a short held word.
- `"top": ""` with a `script` makes a script-only card, centred: good for the last held word over an instrumental outro.
- Give a card an `end` where the singing stops for 1.5 s or more, so the screen fades to black in the pause instead of holding a word nobody is singing.
- `layout`: `under` (default), `over`, `center`.
- `theme` overrides any key of `DEFAULT_THEME` in `LyricStatus.tsx`: `topFont`, `topWeight`, `topSize`, `topColor`, `topShade`, `scriptFont`, `scriptSize`, `scriptColor`, `glow`, `scriptRotate`, `scriptDx`, `scriptDy`, `scriptWeight`, `inFrames`, `outFrames`, `zoomFrom`, `blurFrom`, `push`, `shimmerSec`, `y`, `bg`.
  - `glow` is `rgba(r,g,b,` without the alpha or the closing bracket.
  - Colour presets: pink `#ff4fa3` / `rgba(255,40,140,`, gold `#ffc94a` / `rgba(255,170,30,`, red `#ff3b3b` / `rgba(255,30,30,`, green `#39ff9a` / `rgba(20,255,140,`.

## Fonts

Bundled in `public/lyric/fonts/` (SIL Open Font License, licence files alongside) and loaded with `FontFace` before any card renders, so renders don't depend on installed fonts.

| Family | Use | Notes |
|---|---|---|
| `LS Montserrat` (variable 100-900) | top word, 800 | Default |
| `LS Herr` (Herr Von Muellerhoff) | script | Default. Signature-brush look |
| `LS MrsSaint` (Mrs Saint Delafield) | script | More formal, bigger loops. Try `scriptWeight: 2` |
| `LS Monsieur` (Monsieur La Doulaise) | script | Very ornate. Short words only, `scriptSize: 170` |

**Cute set.** For "cute", "bubbly" or love-song requests. Compare them in `references/cute_scripts.png` (row 1: Pacifico, Dancing Script, Cookie, Sofia; row 2: Grand Hotel, Great Vibes, Sacramento, Herr).

| Family | Use | Tested values |
|---|---|---|
| `LS Fredoka` (variable 300-700) | rounded top word | `topWeight: 700, topSize: 92, topTracking: 2` |
| `LS Pacifico` | bubbly script, the cute default | `scriptSize: 140, scriptWeight: 0, scriptDy: 0.85`. Its tall x-height hides a two-word top word at a lower `scriptDy` |
| `LS Dancing` (Dancing Script, variable 400-700) | light handwriting | `scriptSize: 165, scriptWeight: 1.5, scriptDy: 0.6` |
| `LS Cookie` / `LS Sofia` / `LS GrandHotel` | other cute scripts | `scriptSize` 190 / 150 / 165, `scriptWeight` 1 / 1 / 0.5, `scriptDy` 0.55-0.6 |
| `LS GreatVibes` / `LS Sacramento` | elegant, thin | `scriptSize` 175 / 195, `scriptWeight` 1.5 / 2.5, `scriptDy` 0.6-0.65 |

Pink cute theme, ready to use in `src/songs/example-cute.json`: Fredoka + Pacifico, `"scriptColor": "#ff6fb5", "glow": "rgba(255,60,150,", "topShade": "#ffc2dc"`.

To add a font: put the file in `public/lyric/fonts/` and add `{ family: "LS Name", file: "..." }` to `LYRIC_FONTS`. Then set `theme.scriptFont` / `theme.topFont` and re-check `scriptSize`, `scriptDy` and `scriptWeight` on a still (each script font has a different x-height). For Devanagari/Gurmukhi top words, add a font that covers that script. This style usually uses romanized (Hinglish) lyrics.

## Pipeline

1. **Inputs.** The song file and the lyrics. If the song is longer than ~60 s, ask which part (start/end seconds). Ask if the user wants a credit card (their name/channel) and where.
2. **Audio.**
   ```bash
   mkdir -p public/lyric/<name>
   ffmpeg -i SONG -vn -c:a aac -b:a 192k public/lyric/<name>/audio.m4a
   ```
3. **Cards.** Split the lyrics into cards of 1-2 words. The more emotional or held word goes in the script slot. Write `lyrics.txt` with one sung line per row (see `examples/example_lyrics.txt`):
   ```
   [00:42.50] Raaton mein teri yaadein
   [00:45.17] Dil | Ki baat / Bin | Kahe
   # Credit card: top word only (nothing after "|").
   [00:51.00] Your Name |
   ```
   - `/` splits cards and `|` splits top | script.
   - A row without either is split into word pairs.
   - `{exit=cut}` at the end of a row applies to its cards.
4. **Timing.** Use the best source available:
   - **Exact times from the user** (LRC file, or "card at 0:43.2") → write them as `t` directly.
   - **Speech-to-text (best automatic option, works for sung Hindi):** first ask the user before the one-time model download (~1.6 GB). Then:
     ```bash
     .venv/bin/pip install -r tools/requirements-asr.txt
     .venv/bin/python tools/asr_song_words.py public/lyric/<name>/audio.m4a words.json --lang hi --lyrics lyrics_original.txt
     .venv/bin/python tools/lyric_cards.py lyrics.txt public/lyric/<name>/audio.m4a src/songs/<name>.json --words words.json --public-audio lyric/<name>/audio.m4a
     ```
     - `asr_song_words.py` runs Whisper `large-v3-turbo`, steered by the lyrics as the user wrote them (any script). It takes ~3 min for 35 s on a laptop CPU.
     - `lyrics.txt` holds the romanized cards, with no times.
     - `--words` does all the timing:
       - matches every card word to a heard word (Devanagari is transliterated, so `Jaagi` matches जागी),
       - starts each card on the strongest vocal onset near its first word, and corrects Whisper's habit of stretching a phrase's first word back to the phrase start,
       - fades to black in pauses between phrases, but keeps a card up through a held note inside a phrase,
       - drops cards nobody sings, and prints them,
       - holds the last card to the end of the clip.
     - Tested on a 35 s Hindi song: all 12 cards within 0.01 s of hand timing. Two lyric lines the user had listed weren't sung in the clip, and were dropped.
     - Check the result anyway:
       - Whisper steered by lyrics can "hear" lines that aren't there. In that song it wrote "jhaal jhaal" and "kar do" over an instrumental outro; they matched no card, so they did no harm.
       - For a line it misses or only half-finds, run it again with no `--lyrics` on a crop (`ffmpeg -ss A -t B`). Look at a zoomed spectrogram: `ffmpeg -i a.m4a -lavfi "showspectrumpic=s=1800x400:legend=1:stop=3000" s.png`. Sung vowels show as wavy (vibrato) harmonics; synths and pads show as straight lines.
     - Whisper can drop a **repeated** line completely, then stretch the next word over the gap. If one word lasts more than ~1.5 s, or the lyrics have a line the transcript lacks, cut that stretch out (`ffmpeg -ss A -to B`), transcribe it alone without a prompt, add A to its times and merge it into the words file with its own phrase id. A line sung twice keeps the same spacing, so every word of the copy should sit the same number of seconds after the original. Check the onsets for that.
     - No lyrics from the user? Transcribe without a prompt, write the cards from the transcript, and have the user check the spelling.
     - Use `--lang pa` for Punjabi, `en` for English, and so on. English Whisper models (`*.en`) cannot hear sung Hindi or Punjabi at all.
   - **Line times** (an LRC file, or line starts the user taps) → `lyric_cards.py`:
     - spreads cards inside each line by syllables (a line's last card holds longer),
     - snaps each card to the nearest vocal onset within ±0.12 s.
   - **No times** → the same script spreads cards over the clip and snaps within ±0.35 s. Draft only: on a real sung song it averaged 0.2 s off and was up to 0.6 s off.
   ```bash
   .venv/bin/python tools/lyric_cards.py lyrics.txt public/lyric/<name>/audio.m4a src/songs/<name>.json --from 42.5 --to 63 --public-audio lyric/<name>/audio.m4a
   ```
   - **Frame-accurate fix-up:** the user opens `tools/lyric-tap.html` in a browser, loads the song, pastes the JSON (or `TOP | script` lines) and presses Start. They tap Space on each card's first syllable (Backspace undoes, ←/→ nudge one frame, click a card to replay it). Export → save over `src/songs/<name>.json`. A 20 s clip takes about a minute.
5. **Look check.** Render stills of a held frame for 2-3 cards and look at them:
   ```bash
   npx remotion still src/index.ts LyricStatus out/<name>_f40.png --frame=40 --props=src/songs/<name>.json
   ```
   Check:
   - the script is legible (split very long script words into two cards),
   - the overlap reads well,
   - the script does not hide the whole top word.
6. **Render** (a 20 s clip takes ~15-20 s):
   ```bash
   npx remotion render src/index.ts LyricStatus out/<name>.mp4 --codec h264 --crf 16 --props=src/songs/<name>.json
   ```
   - The song is mixed in by the composition's `<Audio>`.
   - For 1440x2560 add `--scale 1.3333`.
7. **QA.** Make a 30 fps strip around two card changes and check the motion: hold, fade, blur-in, sharp, with no black frame between cards.
   ```bash
   ffmpeg -ss <t-0.2> -t 1 -i out/<name>.mp4 -vf "crop=900:500:90:700,scale=300:-1,tile=6x5" -frames:v 1 out/strip.png
   ```
   Watch it once with sound: a card 2+ frames late feels wrong. Fix `t` values and re-render.
8. **Deliver** the mp4 and say what is approximate (auto-timed cards, font substitutions).

## Extending

Cards are plain DOM/CSS in `CardView`, so other looks are small edits:
- per-letter stagger (split `top` into spans, offset each letter's entrance by one frame),
- a write-on script (animate `clip-path: inset(0 X% 0 0)`),
- a beat flash (a white overlay for 1-2 frames),
- a three.js background (`@remotion/three`).

Keep every animation a pure function of the frame number: no CSS transitions, timers or unseeded randomness, or the render won't match the preview.
