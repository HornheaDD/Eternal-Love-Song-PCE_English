#!/usr/bin/env python3
"""Build the 8x12 font binary (glyphs 0x20-0x7F, 12 bytes each, MSB = leftmost pixel)."""
import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(path=os.path.join(ROOT, 'font', 'font8x12.txt')):
    glyphs = {}; cur = None; rows = []
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        if line.startswith('#') and cur is None and not rows: continue
        if line.startswith('== '):
            k = line[3:]
            cur = int(k, 16) if k.startswith('0x') else ord(k); rows = []; continue
        if cur is not None and len(line) == 8 and set(line) <= set('#.'):
            rows.append(sum(1 << (7 - i) for i, ch in enumerate(line) if ch == '#'))
            if len(rows) == 12: glyphs[cur] = bytes(rows); cur = None
    return glyphs


def build():
    g = load()
    missing = [hex(c) for c in range(0x20, 0x80) if c not in g]
    if missing: raise SystemExit('missing glyphs: %s' % missing)
    return b''.join(g[c] for c in range(0x20, 0x80))


if __name__ == '__main__':
    b = build(); print(len(b), 'bytes')
    if len(sys.argv) > 1:   # preview text
        g = load()
        for r in range(12):
            print(''.join(''.join('#' if g[ord(c)][r] & (1 << (7 - i)) else '.' for i in range(8)) for c in sys.argv[1]))
