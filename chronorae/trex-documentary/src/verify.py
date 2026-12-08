"""Verify the assembled film: duration, frame/packet counts, audio-video length, black frames, silence, decode errors."""
import re
import subprocess
from datetime import datetime

from common import CHAPTERS, FPS, OUT, ROOT

F = ROOT / "T-rex-Documentary.mp4"
rep = [f"# Verification report ({datetime.now():%Y-%m-%d %H:%M})", ""]


def run(args):
    return subprocess.run(args, capture_output=True, text=True)


def probe(entry, stream=None):
    a = ["ffprobe", "-v", "error"] + (["-select_streams", stream] if stream else []) + ["-show_entries", entry, "-of", "csv=p=0", str(F)]
    return run(a).stdout.strip()


fmt = float(probe("format=duration"))
v_dur = float(probe("stream=duration", "v:0"))
a_dur = float(probe("stream=duration", "a:0"))
packets = int(probe("stream=nb_read_packets", "v:0").split("\n")[0]) if False else None
cp = run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries", "stream=nb_read_packets,width,height,r_frame_rate,codec_name", "-of", "csv=p=0", str(F)]).stdout.strip()
expected = 180 * 60 * FPS
rep += ["## Duration", f"- container duration: {fmt:.3f} s (target 10800.000)", f"- video stream: {v_dur:.3f} s, audio stream: {a_dur:.3f} s, A/V difference {abs(v_dur - a_dur) * 1000:.0f} ms",
        f"- video packets/format: {cp} (expected {expected} frames)", ""]
ok_dur = abs(v_dur - 10800) < 0.05 and abs(fmt - 10800) < 0.1
rep.append(f"RESULT duration: {'PASS' if ok_dur else 'FAIL'}")
rep.append("")

# per-chapter durations
rep += ["## Chapter videos"]
tot = 0
for n, t, m in CHAPTERS:
    d = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(OUT / f"video{n:02d}.mp4")]).stdout)
    w = float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(OUT / f"c{n:02d}" / "mix.wav")]).stdout)
    tot += d
    rep.append(f"- c{n:02d} {t}: video {d:.3f} s, audio {w:.3f} s, target {m * 60}")
rep += [f"- sum of chapter videos: {tot:.3f} s", ""]

# black frames
r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(F), "-vf", "blackdetect=d=1.0:pix_th=0.06", "-an", "-f", "null", "-"])
blacks = re.findall(r"black_start:([\d.]+) black_end:([\d.]+) black_duration:([\d.]+)", r.stderr)
rep += ["## Black frames (>= 1.0 s)", f"- segments: {len(blacks)}"]
for b in blacks:
    rep.append(f"  - {float(b[0]):.1f}s to {float(b[1]):.1f}s ({float(b[2]):.1f}s)")
rep.append("")

# silence / dropouts
r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(F), "-vn", "-af", "silencedetect=n=-55dB:d=2.5", "-f", "null", "-"])
sil = re.findall(r"silence_start: ([\d.]+)", r.stderr)
rep += ["## Audio silence >= 2.5 s below -55 dB", f"- count: {len(sil)}", ""]
r = run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(F), "-vn", "-af", "volumedetect", "-f", "null", "-"])
vol = re.findall(r"(mean_volume|max_volume): (-?[\d.]+) dB", r.stderr)
rep += ["## Levels"] + [f"- {k}: {v} dB" for k, v in vol] + [""]

# full decode integrity
r = run(["ffmpeg", "-v", "error", "-i", str(F), "-f", "null", "-"])
errs = [l for l in r.stderr.splitlines() if l.strip()]
rep += ["## Playback integrity (full decode)", f"- decode errors: {len(errs)}"] + [f"  - {e}" for e in errs[:10]]
(ROOT / "verification_report.md").write_text("\n".join(rep), encoding="utf-8")
print("\n".join(rep))
