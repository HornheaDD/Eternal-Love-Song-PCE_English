#!/usr/bin/env python3
"""canary.py state.bs ... : check the briefing capitals font in work RAM ($2487-$26FF) is intact."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from font import build
f = build()
exp = b''.join(f[i * 12 + 1:i * 12 + 11] for i in range(63))
W = 0x25B   # work RAM ($2000) offset in an ares v148 PC Engine CD state
for p in sys.argv[1:]:
    s = open(p, 'rb').read()
    got = s[W + 0x487:W + 0x487 + len(exp)]
    bad = [i for i in range(len(exp)) if got[i] != exp[i]]
    print('%-28s %s' % (os.path.basename(p), 'INTACT' if not bad else '%d bytes differ, first at $%04X' % (len(bad), 0x2487 + bad[0])))
