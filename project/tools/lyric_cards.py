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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("lyrics"); ap.add_argument("audio"); ap.add_argument("out")
    ap.add_argument("--from", dest="t0", type=float, default=0.0)
    ap.add_argument("--to", dest="t1", type=float, default=None)
    ap.add_argument("--snap", type=float, default=0.12, help="snap to vocal onset within +-S seconds (0 = off)")
    ap.add_argument("--lead", type=float, default=0.03, help="start cards this much before the onset")
    ap.add_argument("--tail", type=float, default=1.2, help="hold after last card if no --to")
    ap.add_argument("--public-audio", default=None, help="audio path under public/ for the props")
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
