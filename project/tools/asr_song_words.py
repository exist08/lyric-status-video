"""Word timings for a SUNG song with a multilingual Whisper model, steered by the known lyrics.

Usage: asr_song_words.py AUDIO OUT.json --lang hi [--lyrics lyrics.txt] [--model large-v3-turbo]
Needs: pip install -r tools/requirements-asr.txt (faster-whisper). The first run downloads the model
(large-v3-turbo: ~1.6 GB, from Hugging Face). ~3 min for 35 s of audio on a laptop CPU.
Writes [[word, start, end, prob, phrase], ...] (phrase = Whisper segment index) and prints the transcript.
The lyrics (any script) go in as the initial prompt, which makes Whisper spell the words the way
the lyrics do; timing still comes from the audio. Check the result: sung audio is hard.
"""
import argparse, json, subprocess
import numpy as np
from faster_whisper import WhisperModel

ap = argparse.ArgumentParser()
ap.add_argument("audio"); ap.add_argument("out")
ap.add_argument("--lang", default="hi")
ap.add_argument("--lyrics", default=None)
ap.add_argument("--model", default="large-v3-turbo")
a = ap.parse_args()

pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", a.audio, "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
                     capture_output=True, check=True).stdout
audio = np.frombuffer(pcm, np.int16).astype(np.float32) / 32768
prompt = open(a.lyrics, encoding="utf-8").read().strip() if a.lyrics else None

m = WhisperModel(a.model, device="cpu", compute_type="int8")
segs, info = m.transcribe(audio, language=a.lang, word_timestamps=True, beam_size=5,
                          initial_prompt=prompt, vad_filter=False, condition_on_previous_text=False)
words = []
for k, s in enumerate(segs):
    print(f"[{s.start:6.2f}-{s.end:6.2f}] {s.text.strip()}")
    for w in s.words:
        words.append([w.word.strip(), round(w.start, 3), round(w.end, 3), round(w.probability, 2), k])
json.dump(words, open(a.out, "w"), ensure_ascii=False, indent=0)
for w in words:
    print(f"  {w[1]:6.2f} {w[2]:6.2f} {w[3]:.2f} {w[0]}")
