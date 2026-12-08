"""Build T-rex-Documentary.srt / .vtt from the frame-exact narration timeline.
Sentence timing inside a paragraph is estimated from word counts and punctuation
(the audio is synthesised per paragraph), so cues may drift by a fraction of a second."""
import re
import plan as P
from common import CHAPTERS, FPS, ROOT, parse_chapter
from tts import duration, path_for

def ts(t, sep=","):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"

def weight(s):
    w = len(s.split())
    return w + 0.6 * len(re.findall(r"[,;:]", s)) + 1.5 * len(re.findall(r"[.?!]$", s.strip()))

def split_cue(s, dur):
    """Split a long sentence into <=84-char lines pairs / chunks."""
    words = s.split()
    chunks, cur = [], []
    n = -(-len(s) // 84); target = len(s) / n
    for w in words:
        if cur and len(" ".join(cur + [w])) > target and len(chunks) < n - 1:
            chunks.append(" ".join(cur)); cur = []
        cur.append(w)
    if cur: chunks.append(" ".join(cur))
    tot = sum(len(c) for c in chunks)
    out, t = [], 0.0
    for c in chunks:
        d = dur * len(c) / tot
        out.append((t, t + d, c)); t += d
    return out

cues, base = [], 0
for ch, title, minutes in CHAPTERS:
    pl = P.plan(ch, {})
    paras = [b for b in parse_chapter(ch) if b[0] == "para"]
    assert len(paras) == len(pl["narration"]), ch
    for (t0, wav), b in zip(pl["narration"], paras):
        sents = b[2]
        total = duration(wav)
        ws = [weight(s) for s in sents]
        t = base + t0 / FPS
        for s, w in zip(sents, ws):
            d = total * w / sum(ws)
            for a, z, c in split_cue(s, d):
                cues.append((t + a, t + z - 0.05, c))
            t += d
    base += minutes * 60

for ext, sep, head in (("srt", ",", ""), ("vtt", ".", "WEBVTT\n\n")):
    with open(ROOT / f"T-rex-Documentary.{ext}", "w", encoding="utf-8") as f:
        f.write(head)
        for i, (a, z, c) in enumerate(cues, 1):
            f.write((f"{i}\n" if ext == "srt" else "") + f"{ts(a, sep)} --> {ts(z, sep)}\n{c}\n\n")
print(len(cues), "cues; last ends", ts(cues[-1][1]))
