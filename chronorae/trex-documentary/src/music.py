"""Original synthesised score: one 120 s seamless-ish bed per chapter (pads, soft plucks, optional low drum)."""
import sys
import wave

import numpy as np

from common import CHAPTERS, OUT

SR = 48000
BED = 120
# progressions as (bass midi, pad midis); minor-leaning, slow
MOODS = {
    "calm": [((38, (57, 62, 65)), (34, (58, 62, 65)), (31, (55, 58, 62)), (33, (57, 61, 64)))],
    "wonder": [((43, (59, 62, 66)), (40, (55, 59, 62)), (38, (57, 62, 66)), (45, (57, 61, 64)))],
    "tense": [((38, (57, 60, 65)), (36, (55, 60, 63)), (34, (53, 58, 62)), (33, (52, 57, 61)))],
}
CH_MOOD = {0: "calm", 1: "calm", 2: "wonder", 3: "wonder", 4: "calm", 5: "tense", 6: "wonder", 7: "calm", 8: "tense", 9: "tense",
           10: "calm", 11: "wonder", 12: "calm", 13: "tense", 14: "calm", 15: "wonder", 16: "calm"}


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def pad(m, dur, rng):
    t = np.arange(int(dur * SR)) / SR
    f = hz(m)
    x = sum(a * np.sin(2 * np.pi * f * k * d * t + p) for k, a, p in ((1, 1, 0), (2, .3, 1.1), (3, .1, 2.2)) for d in (.9975, 1.0025))
    env = np.clip(np.minimum(t / 4, (dur - t) / 4), 0, 1)
    return x * env * (1 + .06 * np.sin(2 * np.pi * (.15 + rng.random() * .2) * t))


def pluck(m, dur, rng):
    p = int(SR / hz(m))
    line = np.convolve(rng.uniform(-1, 1, p + 6), np.ones(7) / 7, mode="valid").astype(np.float64)
    out = np.empty(int(dur * SR))
    prev = 0.0
    for i in range(len(out)):
        k = i % p
        v = line[k]
        line[k] = .996 * .5 * (v + prev)
        prev = v
        out[i] = v
    return out * np.clip((len(out) - np.arange(len(out))) / (.3 * SR), 0, 1)


def drum(rng):
    t = np.arange(int(.9 * SR)) / SR
    return (np.sin(2 * np.pi * (52 * t + 1.3 * (1 - np.exp(-t / .06)))) * np.exp(-t / .26)
            + np.convolve(rng.uniform(-1, 1, len(t)), np.ones(80) / 80, "same") * np.exp(-t / .05)) * np.minimum(1, t / .004)


def bed(ch):
    rng = np.random.default_rng(900 + ch)
    mood = CH_MOOD[ch]
    prog = MOODS[mood][0]
    tr = np.zeros((BED * SR, 2))
    seg = BED / len(prog)
    for i, (bass, pads) in enumerate(prog):
        start = i * seg - 2
        for j, m in enumerate((bass, bass + 12) + pads):
            s = pad(m, seg + 4, rng) * (.12 if j < 2 else .055)
            a = int(max(0, start) * SR)
            b = min(len(tr), a + len(s))
            tr[a:b, 0] += s[:b - a] * (.6 + .08 * j % .4)
            tr[a:b, 1] += s[:b - a] * (1 - .08 * j % .4)
        for n in range(int(seg // 7)):
            m = pads[rng.integers(len(pads))] + 12 * rng.integers(1, 2)
            s = pluck(m, 2.5, rng) * .1
            a = int((i * seg + 3 + n * 7 + rng.random() * 2) * SR)
            b = min(len(tr), a + len(s))
            pan = rng.random()
            tr[a:b, 0] += s[:b - a] * pan
            tr[a:b, 1] += s[:b - a] * (1 - pan)
        if mood == "tense":
            for n in range(int(seg // 3.5)):
                a = int((i * seg + n * 3.5) * SR)
                d = drum(rng) * (.25 if n % 2 == 0 else .12)
                b = min(len(tr), a + len(d))
                tr[a:b] += d[:b - a, None]
    # small reverb
    imp = rng.normal(0, 1, int(2.2 * SR)) * np.exp(-np.arange(int(2.2 * SR)) / SR / .4)
    imp /= np.sqrt((imp ** 2).sum())
    n = 1 << int(np.ceil(np.log2(len(tr) + len(imp))))
    for c in range(2):
        tail = np.fft.irfft(np.fft.rfft(tr[:, c], n) * np.fft.rfft(imp, n), n)[:len(tr)]
        tr[:, c] = .7 * tr[:, c] + .3 * tail
    tr /= np.abs(tr).max() * 1.1
    return (tr * 32767 * .8).astype(np.int16)


def main():
    (OUT / "music").mkdir(parents=True, exist_ok=True)
    for ch in [int(a) for a in sys.argv[1:]] or [c[0] for c in CHAPTERS]:
        p = OUT / "music" / f"bed{ch:02d}.wav"
        if p.exists():
            continue
        x = bed(ch)
        with wave.open(str(p), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(x.tobytes())
        print("bed", ch, flush=True)


if __name__ == "__main__":
    main()
