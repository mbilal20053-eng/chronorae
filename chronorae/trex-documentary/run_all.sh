#!/bin/bash
cd "$(dirname "$0")"
P="$TEMP/trexvenv/Scripts/python"
$P -u src/tts.py > build_tts_all.log 2>&1 || { echo "TTS FAILED" >> build_status.log; exit 1; }
echo "tts done $(date)" >> build_status.log
for ch in 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do
  if [ -f build/video$(printf %02d $ch).mp4 ] && [ -f build/c$(printf %02d $ch)/mix.wav ]; then continue; fi
  $P -u src/render.py --workers 3 $ch >> build_render.log 2>&1 && echo "chapter $ch ok $(date)" >> build_status.log || echo "chapter $ch FAILED $(date)" >> build_status.log
done
echo "all done $(date)" >> build_status.log
