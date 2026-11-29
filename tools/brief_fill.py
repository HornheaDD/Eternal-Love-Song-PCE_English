#!/usr/bin/env python3
"""Merge one briefing's English into translation/briefings.txt and check it.

  brief_fill.py NN < lines      (each input line = one screen line; "." = empty line)
Checks: <= 28 chars per line (odd lengths round up), no more lines than the Japanese, total bytes
(2 per full-width char, 1 per ASCII char padded to even per line, +2 per line terminator) <= original.
"""
import os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, 'translation', 'briefings.txt')
n = int(sys.argv[1])
en = [l.rstrip('\n') for l in sys.stdin if l.strip()]


def width(l):
    if l.strip() == '.': return 0
    w = 0; run = 0
    for c in l:
        if ord(c) < 0x80: run += 1
        else: w += run + run % 2 + 2; run = 0
    return w + run + run % 2


t = open(P, encoding='utf-8').read()
m = re.search(r'## M%02d @0x[0-9A-F]+ lines=(\d+) bytes=(\d+)\n((?:  [^\n]*\n)+)((?:= [^\n]*\n)*)' % n, t)
lines, nbytes = int(m.group(1)), int(m.group(2))
probs = ['line %d too wide (%d): %r' % (i + 1, width(l), l) for i, l in enumerate(en) if width(l) > 28]
total = sum(width(l) + 2 for l in en)
if len(en) > lines: probs.append('%d lines > %d' % (len(en), lines))
if total > nbytes: probs.append('%d bytes > %d (over by %d)' % (total, nbytes, total - nbytes))
new = ''.join('= %s\n' % l for l in en)
t = t[:m.start(4)] + new + t[m.end(4):]
open(P, 'w', encoding='utf-8').write(t)
print('M%02d: %d/%d lines, %d/%d bytes %s' % (n, len(en), lines, total, nbytes, 'OK' if not probs else ''))
for p in probs: print('   ', p)
