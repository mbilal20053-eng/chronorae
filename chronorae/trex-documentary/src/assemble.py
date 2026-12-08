"""Join all chapter videos (stream copy) with one continuous AAC track and verify the duration."""
import subprocess

from common import CHAPTERS, OUT, ROOT

vl = OUT / "videos.txt"
al = OUT / "audios.txt"
vl.write_text("\n".join(f"file 'video{c[0]:02d}.mp4'" for c in CHAPTERS))
al.write_text("\n".join(f"file 'c{c[0]:02d}/mix.wav'" for c in CHAPTERS))
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(vl), "-f", "concat", "-safe", "0",
                "-i", str(al), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-t", "10800",
                "-movflags", "+faststart", str(ROOT / "T-rex-Documentary.mp4")], check=True)
out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,nb_frames,duration",
                      "-of", "default=nw=1", str(ROOT / "T-rex-Documentary.mp4")], capture_output=True, text=True).stdout
print(out)
