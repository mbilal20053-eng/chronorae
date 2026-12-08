"""Render chapters: shot clips (parallel zoompan), stream-copy concat, audio mix wav.
Usage: python render.py [--workers 3] CH [CH ...]"""
import argparse
import json
import random
import subprocess
import wave
from multiprocessing import Pool

import numpy as np

import cards
from common import FPS, OUT, parse_chapter  # noqa: F401
import plan as planner

SR = 48000
USAGE = OUT / "usage.json"
TAGLINE = "Follow the evidence through time"


def motion(seed, n, still=False):
    r = random.Random(seed)
    dz = 0.02 if still else r.uniform(0.07, 0.12)
    zin = r.random() < 0.6
    z = f"1+{dz:.3f}*on/{n}" if zin else f"1+{dz:.3f}-{dz:.3f}*on/{n}"
    ax, bx = (r.choice([(0.15, 0.85), (0.85, 0.15), (0.35, 0.65), (0.65, 0.35)]))
    ay, by = (r.choice([(0.4, 0.6), (0.6, 0.4), (0.5, 0.5)]))
    x = f"(iw-iw/zoom)*({ax}+({bx}-{ax})*on/{n})"
    y = f"(ih-ih/zoom)*({ay}+({by}-{ay})*on/{n})"
    return z, x, y


def make_clip(job):
    ch, idx, shot, fade_in, fade_out = job
    d = OUT / f"c{ch:02d}"
    clip = d / f"s{idx:04d}.mp4"
    if clip.exists():
        return str(clip)
    t = shot["type"]
    if t == "photo":
        img = cards.compose(shot["path"], shot["variant"], shot["seed"], shot["overlay"])
    elif t == "chart":
        img = cards.named(shot["chart"])
    else:
        main, sub, kind = shot["card"]
        if kind == "chapter":
            img = cards.title_card(main, sub)
        elif main == "CHRONORAE":
            img = cards.title_card("A CHRONORAE FILM", "CHRONORAE", TAGLINE)
        else:
            img = cards.title_card("A CHRONORAE FILM", main.title() if False else main, sub)
    jpg = d / f"s{idx:04d}.jpg"
    img.save(jpg, quality=95)
    n = shot["frames"]
    z, x, y = motion(shot["seed"] if "seed" in shot else idx, n, still=(t != "photo"))
    vf = f"zoompan=z='{z}':x='{x}':y='{y}':d={n}:s=1920x1080:fps={FPS}"
    if fade_in:
        vf += f",fade=t=in:st=0:d=1.5"
    if fade_out:
        vf += f",fade=t=out:st={(n - 60) / FPS:.3f}:d=2.4"
    vf += ",format=yuv420p"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(jpg), "-vf", vf, "-frames:v", str(n),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-g", "48", "-keyint_min", "24",
                    "-sc_threshold", "0", "-an", str(clip)], check=True)
    jpg.unlink()
    return str(clip)


def audio_mix(ch, pl):
    total_s = pl["total"] / FPS
    n = pl["total"] * (SR // FPS)
    narr = np.zeros(n, np.int16)
    for f0, wav in pl["narration"]:
        with wave.open(wav) as w:
            x = np.frombuffer(w.readframes(w.getnframes()), np.int16)
        a = f0 * (SR // FPS)
        narr[a:a + len(x)] = x[:max(0, n - a)]
    npath = OUT / f"c{ch:02d}" / "narr.wav"
    with wave.open(str(npath), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(narr.tobytes())
    out = OUT / f"c{ch:02d}" / "mix.wav"
    bed = OUT / "music" / f"bed{ch:02d}.wav"
    fc = ("[0:a]asplit=2[n1][n2];[1:a]volume=0.9[m];[m][n1]sidechaincompress=threshold=0.02:ratio=9:attack=20:release=800[md];"
          "[n2]pan=stereo|c0=c0|c1=c0[ns];[ns][md]amix=inputs=2:weights=1 0.55:normalize=0,"
          f"afade=t=in:d=2,afade=t=out:st={total_s - 3:.3f}:d=3,alimiter=limit=0.95")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(npath), "-stream_loop", "-1", "-i", str(bed),
                    "-filter_complex", fc, "-t", f"{total_s:.3f}", "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out)],
                   check=True)
    npath.unlink()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("chapters", nargs="+", type=int)
    a = ap.parse_args()
    usage = {}
    if USAGE.exists():
        usage = {(k.split("||")[0], __import__("pathlib").Path(k.split("||")[1])): v for k, v in json.loads(USAGE.read_text()).items()}
    for ch in sorted(a.chapters):
        # usage must be replayed in chapter order for reproducible plans
        usage_ch = {}
        for c in range(ch):
            pass
        d = OUT / f"c{ch:02d}"
        d.mkdir(parents=True, exist_ok=True)
        pl = planner.plan(ch, usage)
        (d / "plan.json").write_text(json.dumps(pl))
        shots = pl["shots"]
        jobs = [(ch, i, s, i == 0, i == len(shots) - 1) for i, s in enumerate(shots)]
        print(f"chapter {ch}: {len(jobs)} shots, {pl['total'] / FPS / 60:.1f} min", flush=True)
        with Pool(a.workers) as pool:
            clips = []
            for i, c in enumerate(pool.imap(make_clip, jobs)):
                clips.append(c)
                if i % 20 == 0:
                    print(f"  shot {i}/{len(jobs)}", flush=True)
        (d / "list.txt").write_text("\n".join(f"file '{c.replace(chr(92), '/')}'" for c in clips))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(d / "list.txt"),
                        "-c", "copy", str(OUT / f"video{ch:02d}.mp4")], check=True)
        audio_mix(ch, pl)
        for c in clips:
            pathlib_unlink = __import__("pathlib").Path(c)
            pathlib_unlink.unlink(missing_ok=True)
        USAGE.write_text(json.dumps({"||".join(map(str, k)): v for k, v in usage.items()}))
        print(f"chapter {ch} done", flush=True)


if __name__ == "__main__":
    main()
