"""Automated checks on final.mp4. Writes qa_report.json and prints a summary."""
import json
import re
import subprocess

import numpy as np
from PIL import Image

import render
from audio import SR, read_wav
from common import ROOT

FINAL = ROOT / "final.mp4"
results = []


def check(name, ok, detail):
    results.append({"check": name, "pass": bool(ok), "detail": detail})
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")


def ffmpeg(*args):
    return subprocess.run(["ffmpeg", "-hide_banner", *args], capture_output=True, check=True)


def main():
    probe = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-count_frames", "-show_streams", "-show_format", "-of", "json", str(FINAL)],
        capture_output=True, text=True, check=True).stdout)
    v = next(s for s in probe["streams"] if s["codec_type"] == "video")
    a = next(s for s in probe["streams"] if s["codec_type"] == "audio")
    duration = float(probe["format"]["duration"])
    check("duration about 50 s (48-52)", 48 <= duration <= 52, f"{duration:.2f} s")
    check("resolution 1080x1920", (v["width"], v["height"]) == (1080, 1920), f"{v['width']}x{v['height']}")
    check("30 fps", v["r_frame_rate"] == "30/1", f"{v['r_frame_rate']}, {v['nb_read_frames']} frames")
    check("H.264 video", v["codec_name"] == "h264", f"{v['codec_name']} {v['profile']} {v['pix_fmt']}")
    check("AAC audio", a["codec_name"] == "aac", f"{a['codec_name']} {a['sample_rate']} Hz {a['channels']} ch")
    check("audio and video same length", abs(float(a["duration"]) - float(v["duration"])) < 0.1,
          f"video {float(v['duration']):.2f} s, audio {float(a['duration']):.2f} s")

    log = ffmpeg("-i", str(FINAL), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-").stderr.decode()
    summary = log[log.rindex("Summary:"):]
    loud = float(re.search(r"I:\s+(-?[\d.]+) LUFS", summary).group(1))
    peak = float(re.search(r"Peak:\s+(-?[\d.]+) dBFS", summary).group(1))
    raw = ffmpeg("-i", str(FINAL), "-vn", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-").stdout
    samples = np.frombuffer(raw, np.float32).reshape(-1, 2)
    clipped = int(np.sum(np.abs(samples) >= 0.999))
    check("no clipping", clipped == 0 and peak < -0.5,
          f"true peak {peak} dBTP, sample peak {20 * np.log10(np.abs(samples).max()):.2f} dBFS, "
          f"clipped samples {clipped}")
    check("loudness suitable for Shorts", -17 <= loud <= -13, f"{loud} LUFS integrated")

    voice = read_wav(ROOT / "assets" / "audio" / "narration.wav")[:, 0]
    mono = samples.mean(axis=1)[:len(voice)]
    size = 1 << int(np.ceil(np.log2(2 * len(voice))))
    corr = np.fft.irfft(np.fft.rfft(mono, size) * np.conj(np.fft.rfft(voice, size)), size)
    lag = int(np.argmax(corr))
    lag = lag - size if lag > size // 2 else lag
    check("voice position in final matches timings", abs(lag) / SR < 0.034, f"offset {1000 * lag / SR:.1f} ms")

    sil = ffmpeg("-i", str(ROOT / "assets" / "audio" / "narration.wav"), "-af",
                 "silencedetect=noise=-42dB:d=0.12", "-f", "null", "-").stderr.decode()
    onsets = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", sil)]
    starts = np.array([w["start"] for w in render.WORDS])
    errors = [float(np.min(np.abs(starts - o))) for o in onsets if o < render.TIMINGS["duration"] - 0.3]
    check("word timings match speech onsets after pauses", max(errors) <= 0.15,
          f"{len(errors)} onsets, mean {1000 * np.mean(errors):.0f} ms, worst {1000 * max(errors):.0f} ms")

    script = " ".join(line.split("|", 1)[1].strip()
                      for line in (ROOT / "script.txt").read_text(encoding="utf-8").splitlines() if line.strip())
    captions = " ".join(w["text"] for c in render.CHUNKS for w in c["words"])
    check("captions equal the script word for word", captions == script,
          f"{len(captions.split())} caption words, {len(script.split())} script words")
    gaps = [c for c, d in zip(render.CHUNKS, render.CHUNKS[1:]) if c["end"] > d["start"] + 1e-6]
    check("captions never overlap", not gaps, f"{len(render.CHUNKS)} caption cards")
    wpm = render.TIMINGS["words_per_minute"]
    check("speaking rate calm documentary pace (105-150 wpm)", 105 <= wpm <= 150,
          f"{wpm} wpm, {render.TIMINGS['script_words']} words, voice {render.TIMINGS['voice']}")

    shots = [e - s for s, e, *_ in render.timeline()]
    check("visual changes every few seconds", max(shots) <= 3.4,
          f"{len(shots)} shots, {min(shots):.2f}-{max(shots):.2f} s, mean {np.mean(shots):.2f} s")

    black = ffmpeg("-i", str(FINAL), "-an", "-vf", "blackdetect=d=0.2:pix_th=0.05", "-f", "null", "-")
    found = re.findall(r"black_start:([\d.]+)", black.stderr.decode())
    check("no unintended black frames", all(float(x) > duration - 0.6 for x in found),
          f"black sections: {found or 'none'}")

    for name, size_wanted in (("thumbnail.png", (1080, 1920)), ("thumbnail_1280x720.png", (1280, 720))):
        with Image.open(ROOT / name) as im:
            mb = (ROOT / name).stat().st_size / 1e6
            check(name, im.size == size_wanted, f"{im.size[0]}x{im.size[1]}, {mb:.2f} MB")

    publish = ROOT / "publish.md"
    if publish.exists():
        text = publish.read_text(encoding="utf-8")
        title = re.search(r"## Title\s+(.+)", text).group(1).strip()
        check("title under 60 characters", len(title) < 60, f"{len(title)} characters")
        description = text.split("## Description")[1].split("\n## ")[0]
        tags = re.findall(r"(?<![\w/])#[A-Za-z]\w+", description)
        check("description has 3 hashtags", len(tags) == 3, " ".join(tags))

    (ROOT / "qa_report.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    failed = [r["check"] for r in results if not r["pass"]]
    print("ALL PASSED" if not failed else f"FAILED: {failed}")


if __name__ == "__main__":
    main()
