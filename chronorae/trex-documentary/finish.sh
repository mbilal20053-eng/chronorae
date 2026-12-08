#!/bin/bash
cd "$(dirname "$0")"
P="$TEMP/trexvenv/Scripts/python"
until grep -q "all done" build_status.log 2>/dev/null; do sleep 20; done
# recover any failed chapter (once)
for ch in $(grep "FAILED" build_status.log | sed -E 's/chapter ([0-9]+) FAILED.*/\1/' | sort -u); do
  n=$(printf %02d $ch)
  if [ ! -f build/video$n.mp4 ] || [ ! -f build/c$n/mix.wav ]; then
    rm -rf build/c$n build/video$n.mp4
    $P -u src/render.py --workers 3 $ch >> build_render.log 2>&1 && echo "chapter $ch RECOVERED $(date)" >> build_status.log || echo "chapter $ch FAILED AGAIN $(date)" >> build_status.log
  fi
done
missing=0
for ch in 0 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16; do n=$(printf %02d $ch); [ -f build/video$n.mp4 ] && [ -f build/c$n/mix.wav ] || { echo "MISSING chapter $ch" >> build_status.log; missing=1; }; done
[ $missing = 0 ] || { echo "ABORT assemble" >> build_status.log; exit 1; }
$P -u src/assemble.py > build_assemble.log 2>&1 && echo "assembled $(date)" >> build_status.log || { echo "ASSEMBLE FAILED" >> build_status.log; exit 1; }
$P -u src/verify.py > build_verify.log 2>&1 && echo "verified $(date)" >> build_status.log || echo "VERIFY FAILED" >> build_status.log
echo "finish done $(date)" >> build_status.log
