#!/usr/bin/env python3
"""Merge translations into a block's translation file and lint them.

  fill.py NN < lines      each input line:  NNN|English text (with \\n / \\p escapes)
Lint: 22 chars/line (20 for <000>), 3 lines/page, <= 29 cells per page (barks may not need splitting).
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from prep import block, TDIR

b = block(sys.argv[1]); path = os.path.join(TDIR, b['file'])
new = {}
for line in sys.stdin:
    line = line.rstrip('\n')
    if not line.strip() or line.startswith('#'): continue
    k, en = line.split('|', 1); new[int(k)] = en.strip()


def cells(l): return (len(l) + 1) // 2


problems = []
for k, en in new.items():
    maxw = 20 if k == 0 else 22
    for page in en.split('\\p'):
        ls = page.split('\\n')
        for l in ls:
            if len(l) + (len(l) % 2) > maxw: problems.append('%03d too wide: %r' % (k, l))
        if k == 0:
            if sum(map(cells, ls)) > 57: problems.append('000 conditions exceed 57 cells')
        elif (len(ls) > 3 or sum(map(cells, ls)) > 29) and b['msgs'][k]['hdr']:
            problems.append('%03d needs extra page (%d lines, %d cells)%s' % (
                k, len(ls), sum(map(cells, ls)), '' if '\\p' in en else ' [auto-split]'))

out = []; cur = None
for line in open(path, encoding='utf-8'):
    m = re.match(r'<(\d+)>', line)
    if m: cur = int(m.group(1))
    if (line.startswith('= ') or line.rstrip('\n') == '=') and cur in new:
        line = '= %s\n' % new[cur]
    out.append(line)
open(path, 'w', encoding='utf-8').write(''.join(out))
print('%s: merged %d' % (b['file'], len(new)))
for p in problems: print('  ', p)
