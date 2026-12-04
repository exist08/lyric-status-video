"""Lyrics (+ optional timestamps) + audio -> LyricStatus props JSON.

Usage (needs numpy and ffmpeg: python3 -m venv .venv && .venv/bin/pip install -r tools/requirements.txt):
  lyric_cards.py LYRICS.txt AUDIO OUT.json [--from S] [--to S] [--snap 0.12] [--public-audio lyric/<name>/audio.m4a]

LYRICS.txt, one lyric line per row. Each row may start with an LRC time tag:
  [00:12.40] Raaton mein teri yaadein
  [00:15.10] Dil | Ki baat / Bin | Kahe          <- explicit cards: "/" splits cards, "|" splits top|script
  [00:17.00] Har | Pal {exit=cut}
Untimed rows are spread between the timed rows around them by syllable count;
if no row has a time, cards are spread over --from..--to and snapped to vocal onsets (rough draft:
fix it with tools/lyric-tap.html).
A row without "/" or "|" is auto-split into 2-word cards: word 1 -> top, word 2 -> script.
Times are absolute song times; --from/--to cut a clip out of the song (audioOffset is set for you).

--words WORDS.json (from tools/asr_song_words.py, [[word, start, end, prob], ...]) times every card from
speech-to-text instead: card words are matched to the heard words in order (Devanagari is transliterated,
so romanized cards match Hindi transcripts), each card starts at its first heard word snapped to the
strongest vocal onset near it, cards nobody sings are dropped (reported), the screen fades to black
where the singing stops for --gap seconds between two Whisper phrases (a gap inside a phrase is a held
note, so the card stays), and the last card holds to the end of the clip.
LRC times in the lyrics are ignored in this mode.
"""
import argparse, json, re, subprocess, sys
import numpy as np

SR, HOP, N = 16000, 160, 1024


def load(path):
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(pcm, np.int16).astype(np.float32) / 32768


def onsets(x):
    fr = np.lib.stride_tricks.sliding_window_view(np.pad(x, (N // 2, N // 2)), N)[::HOP] * np.hanning(N)
    S = np.abs(np.fft.rfft(fr, axis=1))
    f = np.fft.rfftfreq(N, 1 / SR)
    L = np.log1p(10 * S[:, (f > 250) & (f < 3500)])  # vocal band
    flux = np.r_[0, np.maximum(L[1:] - L[:-1], 0).sum(1)]
    flux = np.convolve(flux, np.ones(5) / 5, "same")
    nov = flux - 1.1 * np.convolve(flux, np.ones(51) / 51, "same")
    pk = [i for i in range(3, len(nov) - 3) if nov[i] > 0 and nov[i] == nov[i - 3:i + 4].max()]
    if not pk:
        return np.array([]), np.array([])
    st = np.array([nov[i] for i in pk])
    keep = st >= np.percentile(st, 50)
    return np.array(pk)[keep] * HOP / SR, st[keep]


def syl(s):
    return max(1, len(re.findall(r"[aeiouy]+", s.lower())))


def parse(path):
    rows = []
    for raw in open(path, encoding="utf-8"):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        t = None
        m = re.match(r"^\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)$", line)
        if m:
            t, line = int(m[1]) * 60 + float(m[2]), m[3]
        opts = {}
        om = re.search(r"\{([^}]*)\}\s*$", line)
        if om:
            line = line[:om.start()].strip()
            for kv in om[1].split(","):
                if "=" in kv:
                    k, v = kv.split("=", 1)
                    opts[k.strip()] = v.strip()
        cards = []
        for part in line.split("/"):
            if "|" in part:
                top, _, scr = part.partition("|")
                cards.append({"top": top.strip(), "script": scr.strip()})
            else:
                w = part.split()
                for i in range(0, len(w), 2):
                    cards.append({"top": w[i], "script": w[i + 1] if i + 1 < len(w) else ""})
        for c in cards:
            c.update(opts)
        rows.append({"t": t, "cards": cards})
    return rows


# ---- speech-to-text alignment -------------------------------------------------------------------
_V = {"अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo", "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऋ": "ri"}
_M = {"ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "े": "e", "ै": "ai", "ो": "o", "ौ": "au", "ृ": "ri",
      "ं": "n", "ँ": "n", "ः": "h"}
_C = dict(zip("कखगघङचछजझञटठडढणतथदधनपफबभमयरलवशषसह",
              "k kh g gh n ch chh j jh n t th d dh n t th d dh n p ph b bh m y r l v sh sh s h".split()))
_C.update({"ड़": "r", "ढ़": "rh", "क़": "q", "ख़": "kh", "ग़": "g", "ज़": "z", "फ़": "f"})


def translit(w):
    """Rough Devanagari -> Latin; anything else passes through."""
    out, i = [], 0
    w = w.replace("\u093c", "")  # nukta: base consonant is close enough
    while i < len(w):
        ch = w[i]
        if ch in _C:
            out.append(_C[ch])
            nxt = w[i + 1] if i + 1 < len(w) else ""
            if nxt == "्":
                i += 1
            elif nxt not in _M and nxt and "\u0900" <= nxt <= "\u097f":
                out.append("a")  # inherent vowel (dropped at word end)
        elif ch in _M:
            out.append(_M[ch])
        elif ch in _V:
            out.append(_V[ch])
        elif ch.isalpha() and not ("\u0900" <= ch <= "\u097f"):
            out.append(ch)
        i += 1
    return "".join(out)


def norm(w):
    s = re.sub(r"[^a-z]", "", translit(w).lower())
    for a_, b_ in (("w", "v"), ("ee", "i"), ("oo", "u"), ("aa", "a"), ("ph", "f"), ("z", "j"), ("q", "k")):
        s = s.replace(a_, b_)
    return re.sub(r"(.)\1+", r"\1", s)


def sim(a, b):
    import difflib
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio() if a and b else 0.0


def align(lyr, heard):
    """Global alignment of lyric tokens to heard tokens. Returns {lyric_index: heard_index}."""
    n, m = len(lyr), len(heard)
    GAP_L, GAP_H = -0.5, -0.35
    D = np.zeros((n + 1, m + 1)); B = np.zeros((n + 1, m + 1), int)
    D[1:, 0] = GAP_L * np.arange(1, n + 1); D[0, 1:] = GAP_H * np.arange(1, m + 1)
    B[1:, 0] = 1; B[0, 1:] = 2
    for i in range(1, n + 1):
        for j in range(1, m + 1):
            opts = (D[i - 1, j - 1] + 2 * sim(lyr[i - 1], heard[j - 1]) - 1.0, D[i - 1, j] + GAP_L, D[i, j - 1] + GAP_H)
            B[i, j] = int(np.argmax(opts)); D[i, j] = opts[B[i, j]]
    pairs, i, j = {}, n, m
    while i > 0 or j > 0:
        b = B[i, j]
        if b == 0:
            if sim(lyr[i - 1], heard[j - 1]) >= 0.6:
                pairs[i - 1] = j - 1
            i, j = i - 1, j - 1
        elif b == 1:
            i -= 1
        else:
            j -= 1
    return pairs


def phrase(words, i):
    """Whisper phrase (segment) id of word i; older word files without one: a new phrase after a 0.6 s gap."""
    if len(words[i]) > 4:
        return words[i][4]
    return sum(1 for k in range(1, i + 1) if words[k][1] - words[k - 1][2] > 0.6)


def cards_from_words(flat, words, on, st, a, t1):
    heard = [w[0] for w in words]
    toks, owner = [], []
    for k, (_, c, _) in enumerate(flat):
        for w in (c["top"] + " " + c.get("script", "")).replace("-", " ").split():
            toks.append(w); owner.append(k)
    pairs = align(toks, heard)
    out = []
    for k, (_, c, _) in enumerate(flat):
        idx = [pairs[i] for i, o in enumerate(owner) if o == k and i in pairs]
        first_tok = next(i for i, o in enumerate(owner) if o == k)
        if not idx:
            print(f"  not sung in this audio, dropped: {c['top']} | {c.get('script', '')}", file=sys.stderr)
            continue
        h0, h1 = min(idx), max(idx)
        s0, e0 = words[h0][1], words[h1][2]
        phrase_first = h0 == 0 or phrase(words, h0) != phrase(words, h0 - 1)
        if first_tok not in pairs:   # card's first word unheard: it was sung just before the next one
            s0 -= 0.3
        t = s0
        if len(on):
            if phrase_first and words[h0][2] - s0 > 0.9:
                # Whisper pads the first word of a phrase back to the phrase start: the real start is
                # the strongest onset inside the word. At the top of the audio, skip the music's entry hit
                # (the loudest onset in the first 2 s), which Whisper's 0.00 start would otherwise catch.
                lo = s0
                if s0 < 0.3 and (on < 2.0).any():
                    lo = on[np.argmax(np.where(on < 2.0, st, -1))] + 0.15
                win = np.where((on >= lo) & (on <= words[h0][2] - 0.2))[0]
                if len(win):
                    t = on[win[np.argmax(st[win])]]
            else:   # strongest nearby onset, weighted towards the Whisper time
                near = np.where(np.abs(on - s0) <= 0.3)[0]
                if len(near):
                    w_ = st[near] * np.exp(-((on[near] - s0) / 0.15) ** 2)
                    t = on[near[np.argmax(w_)]]
        out.append([t - a.lead, e0, c, phrase(words, h0), phrase(words, h1)])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lyrics"); ap.add_argument("audio"); ap.add_argument("out")
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float, default=None)
    ap.add_argument("--snap", type=float, default=0.12, help="snap to vocal onset within +-S seconds (0 = off)")
    ap.add_argument("--lead", type=float, default=0.03, help="start cards this much before the onset")
    ap.add_argument("--tail", type=float, default=1.2, help="hold after last card if no --to")
    ap.add_argument("--public-audio", default=None, help="audio path under public/ for the props")
    ap.add_argument("--words", default=None, help="word times from asr_song_words.py: time cards from speech-to-text")
    ap.add_argument("--gap", type=float, default=1.5, help="--words: fade to black when singing stops this long")
    a = ap.parse_args()

    x = load(a.audio)
    dur = len(x) / SR
    t1 = a.t1 if a.t1 is not None else dur
    on, st = onsets(x)

    rows = parse(a.lyrics)
    timed = [i for i, r in enumerate(rows) if r["t"] is not None]
    flat = []  # (time or None, card, weight)
    for r in rows:
        for j, c in enumerate(r["cards"]):
            w = syl(c["top"] + " " + c["script"])
            if j == len(r["cards"]) - 1:
                w *= 2.2  # singers hold the line's last word
            flat.append([r["t"] if j == 0 else None, c, w])

    if a.words:
        words = [w for w in json.load(open(a.words, encoding="utf-8")) if a.t0 - 0.5 <= w[1] < t1]
        timed_cards = cards_from_words(flat, words, on, st, a, t1)
        cards = []
        for i, (t, e, c, p0, p1) in enumerate(timed_cards):
            card = {"t": round(max(t, a.t0) - a.t0, 3), "top": c["top"]}
            if c.get("script"):
                card["script"] = c["script"]
            nxt = timed_cards[i + 1][0] if i + 1 < len(timed_cards) else None
            if nxt is None:
                card["end"] = round(t1 - a.t0 - 0.6, 3)  # last card holds over the outro
            elif timed_cards[i + 1][3] != p1 and nxt - e > a.gap:
                # the singing stops (a new Whisper phrase starts after a gap): fade to black.
                # Inside one phrase a gap is a held note, so the card stays.
                card["end"] = round(e + 0.4 - a.t0, 3)
            for k in ("exit", "layout"):
                if k in c:
                    card[k] = c[k]
            cards.append(card)
        durationSec = round(t1 - a.t0, 3)
        props = {"audio": a.public_audio or "lyric/<name>/audio.m4a", "audioOffset": a.t0,
                 "durationSec": durationSec, "cards": cards}
        json.dump(props, open(a.out, "w"), indent=1, ensure_ascii=False)
        for c in cards:
            print(f'{c["t"]:7.2f}  {c["top"].upper():<14} {c.get("script", ""):<12} {"end " + str(c["end"]) if "end" in c else ""}')
        print(f"{len(cards)} cards, {durationSec}s -> {a.out}", file=sys.stderr)
        return

    if not timed:  # draft: spread by syllables over the clip, then snap harder
        tot = sum(w for _, _, w in flat)
        acc = 0
        for f in flat:
            f[0] = a.t0 + 0.3 + (t1 - a.t0 - 1.0) * acc / tot
            acc += f[2]
        a.snap = max(a.snap, 0.35)
    # fill untimed cards between anchors, weighted by syllables
    anchors = [i for i, f in enumerate(flat) if f[0] is not None]
    if anchors[0] != 0:
        flat[0][0] = a.t0
        anchors.insert(0, 0)
    for k, i in enumerate(anchors):
        j = anchors[k + 1] if k + 1 < len(anchors) else len(flat)
        tj = flat[j][0] if j < len(flat) else min(t1, flat[i][0] + 0.8 * sum(f[2] for f in flat[i:j]) / 1.0)
        seg = flat[i:j]
        tot = sum(f[2] for f in seg)
        acc = 0
        for f in seg:
            if f[0] is None or f is seg[0]:
                f[0] = flat[i][0] + (tj - flat[i][0]) * acc / tot
            acc += f[2]

    cards, prev = [], -1
    for t, c, _ in flat:
        if t < a.t0 - 0.01 or t >= t1:
            continue
        if a.snap > 0 and len(on):
            near = np.where(np.abs(on - t) <= a.snap)[0]
            if len(near):
                t = on[near[np.argmax(st[near])]] - a.lead
        t = max(t, prev + 0.2)
        prev = t
        card = {"t": round(t - a.t0, 3), "top": c["top"]}
        if c.get("script"):
            card["script"] = c["script"]
        for k in ("exit", "layout", "end"):
            if k in c:
                card[k] = float(c[k]) - a.t0 if k == "end" else c[k]
        cards.append(card)

    durationSec = round((a.t1 - a.t0) if a.t1 is not None else min(dur - a.t0, cards[-1]["t"] + a.tail + 1.5), 3)
    props = {"audio": a.public_audio or "lyric/<name>/audio.m4a", "audioOffset": a.t0,
             "durationSec": durationSec, "cards": cards}
    json.dump(props, open(a.out, "w"), indent=1, ensure_ascii=False)
    for c in cards:
        print(f'{c["t"]:7.2f}  {c["top"].upper():<14} {c.get("script", "")}')
    print(f"{len(cards)} cards, {durationSec}s -> {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
