import sys
from pathlib import Path
ROOT = Path('chapters')

def insert(ch, anchor, text):
    p = ROOT / f'c{ch:02d}.txt'
    lines = p.read_text(encoding='utf-8').split('\n')
    for i, l in enumerate(lines):
        if l.startswith('@title') and anchor in l:
            lines[i:i] = text.strip('\n').split('\n')
            p.write_text('\n'.join(lines), encoding='utf-8')
            print('inserted c%02d before %s' % (ch, anchor))
            return
    raise SystemExit(f'anchor not found c{ch}: {anchor}')

def done(ch, tag):
    p = ROOT / f'c{ch:02d}.txt'
    if tag in p.read_text(encoding='utf-8'):
        print('skip', ch, tag); return True
    return False
