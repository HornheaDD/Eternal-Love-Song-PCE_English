#!/usr/bin/env python3
"""Cutscene subtitles: builds the engine block (asm/subtitles.asm + directory + font), one subtitle block per
scene, patches the scene programs and the resident stubs.

translation/subtitles.txt   timed English lines per scene (see its header)
tools/subs_vram.json        per scene: free VRAM 4-cell blocks usable for the text sprites (measured from
                            snapshots of every scene, see work/vram_blocks.py); first one = the black block

  subs.py preview SCENE out.png      render the subtitles of one scene as they will look (text band only)
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asm6280 import asm
from font import build as build_font

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = 0x1000 - 0x4000
LOADTAB = RES + 0x5481
# extra lines printed with the game's own print routine on the intro program's text screen (8x8 caps font,
# BAT row, text; [brackets] = BG palette 13, palette 14 recoloured with the reds of palette 0)
VERSION = '1.0'
TITLE_TEXT = [(26, 'AI-ASSISTED TRANSLATION'), (27, 'V%s  [HORNHEADD]  2026' % VERSION)]
TITLE_PAL = 0x9F000                 # data bank $7D of the intro program: palette 0 (last fade step) at +$1855,
                                    # palettes 14/15 at +$1C75
ENG_SECTOR = 0x894                 # first free sector at the end of the data track (0x44A000)
END_SECTOR = 2346
FPS = 59.94
MAXW = 28                          # characters per line (224 px, inside the picture width)
SCENE_MAX = 0x9A00 - 0x9000        # scene block must not reach the sprite-table buffer / text bitmap
FIRST_READ = {30: 0x5B}            # offset of the JSR $E009 that loads the engine (scene programs: 0x27)


def entry(d, n):
    e = d[LOADTAB + 8 * (n - 1):LOADTAB + 8 * n]
    return (e[4] | e[5] << 8) * 0x800, e[2]


def wrap(text, MAXW=MAXW):
    words = text.split()
    if len(text) <= MAXW: return [text]
    best = None                     # two lines: the most balanced split that fits
    for k in range(1, len(words)):
        a, b = ' '.join(words[:k]), ' '.join(words[k:])
        if len(a) <= MAXW and len(b) <= MAXW and (best is None or max(len(a), len(b)) < max(map(len, best))):
            best = [a, b]
    if best: return best
    lines = []; cur = ''
    for w in words:
        if not cur: cur = w
        elif len(cur) + 1 + len(w) <= MAXW: cur += ' ' + w
        else: lines.append(cur); cur = w
    if cur: lines.append(cur)
    return lines


def chunk(text, w):
    """split text into cards of <= 2 lines of <= w characters: the split with the most even card lengths,
    ending cards at punctuation where possible and never leaving a tiny card"""
    if len(wrap(text, w)) <= 2: return [wrap(text, w)]
    words = text.split(); n = len(words)
    ok = lambda i, j: len(wrap(' '.join(words[i:j]), w)) <= 2
    total = len(text); ncards = None
    best = {n: (0, [])}
    for i in range(n - 1, -1, -1):
        cands = []
        for j in range(i + 1, n + 1):
            if not ok(i, j): break
            if j not in best: continue
            ln = len(' '.join(words[i:j]))
            cost = (2 * w - ln) ** 2 // 4                       # prefer full cards
            if j < n and not re.search(r'[.!?,;:]$', words[j - 1]): cost += 60   # mid-clause break
            if ln < w * 0.6: cost += 200                         # tiny card
            cands.append((cost + 150 + best[j][0], [j] + best[j][1]))   # + per card (fewer cards)
        if cands: best[i] = min(cands)
    if 0 not in best: raise SystemExit('subtitle: cannot split %r' % text)
    cuts = [0] + best[0][1]
    return [wrap(' '.join(words[cuts[k]:cuts[k + 1]]), w) for k in range(len(cuts) - 1)]


def maxw_for(nblocks):
    k = min(8, nblocks - 1)         # text columns available; layout() aligns lines to columns when needed
    if k <= 0: return 28
    return min(MAXW, 4 * k)


def load(path=os.path.join(ROOT, 'translation', 'subtitles.txt'), widths={}):
    """-> {scene: {'track': t, 'lines': [(start_s, end_s, [line, line?]), ...]}}"""
    scenes = {}; cur = None
    for raw in open(path, encoding='utf-8'):
        raw = raw.rstrip('\n')
        if not raw.strip() or raw.startswith('#'): continue
        m = re.match(r'\[scene (\d+) track (\d+)\]', raw)
        if m: cur = scenes.setdefault(int(m[1]), {'track': int(m[2]), 'raw': []}); continue
        t, jp, en = [x.strip() for x in raw.split('|', 2)]
        a, b = map(float, t.split())
        if en: cur['raw'].append((a, b, en))
    for n_, sc in scenes.items():
        subs = []
        for a, b, en in sc['raw']:
            parts = [p.strip() for p in en.split(' / ')]
            chunks = []
            for p in parts:
                wd = widths.get(n_, MAXW)
                for c in chunk(p, wd(a) if callable(wd) else wd): chunks.append(c)
            total = sum(sum(len(x) for x in c) for c in chunks); t0 = a
            for c in chunks:
                n = sum(len(x) for x in c); t1 = t0 + (b - a) * n / total
                subs.append([t0, t1, c]); t0 = t1
        # display times: at least 1.2 s + reading time, linger 0.6 s, never into the next line
        for i, s in enumerate(subs):
            want = max(s[1] + 0.6, s[0] + 1.2 + 0.035 * sum(len(x) for x in s[2]))
            nxt = subs[i + 1][0] - 0.05 if i + 1 < len(subs) else 1e9
            s[1] = min(want, nxt)
            if s[1] <= s[0]: raise SystemExit('subtitle overlaps: %r' % s)
        sc['lines'] = subs
    return scenes


def layout(lines, k=8):
    """-> draw commands [(row, col, text)], set of sprite columns that hold text.
    Lines are centred, or shifted the least needed so that they use at most k sprite columns."""
    tops = [10] if len(lines) == 1 else [3, 17]
    span = lambda c0, n: {b // 4 for b in range(c0, c0 + n)}
    best = None
    import itertools
    for c0s in itertools.product(*[range(0, 33 - len(ln)) for ln in lines]):
        cols = set().union(*[span(c, len(ln)) for c, ln in zip(c0s, lines)])
        off = sum(abs(c - (32 - len(ln)) // 2) for c, ln in zip(c0s, lines))
        key = (len(cols) > k, len(cols) if len(cols) > k else 0, off)
        if best is None or key < best[0]: best = (key, c0s, cols)
    cmds = [(top, c0, ln) for ln, top, c0 in zip(lines, tops, best[1])]
    return cmds, best[2]


MARGIN = 4.0
DROPPED = []


def free_at(v, a, b):
    """blocks usable for a card shown a..b seconds: fixed list, or the intersection of a timeline's free
    lists within the margin (timeline = [[t, [blocks]], ...] measured from snapshots)"""
    if isinstance(v, list): return list(v)
    sets = [set(fb) for t, fb in v['timeline'] if a - MARGIN <= t <= b + MARGIN]
    if not sets: return []
    rank = v.get('rank', {})                 # blocks the game never / rarely changes first
    fb = sorted(set.intersection(*sets), key=lambda c: (rank.get(str(c), 0), c))
    safe = [c for c in fb if rank.get(str(c), 0) < 100]   # never displayed anywhere in the scene
    return safe if v.get('safe_only') and len(safe) >= 4 else fb    # the engine re-uploads text every frame: a block the game also
                                             # displays would show the text as a solid square


def width_for(v):
    if isinstance(v, list): return maxw_for(len(v) + 1)
    return lambda a: maxw_for(len(free_at(v, a, a + 3)) + 1)


def scene_block(sc, msf, v):
    """v: list of free VRAM cell numbers (4-aligned blocks), or {'timeline': [[t, [blocks]], ...]}."""
    kept = []
    for a, b, lines in sc['lines']:
        fb = free_at(v, a, b)
        cl, cols = layout(lines, min(8, len(fb)))
        if len(cols) > len(fb):
            if isinstance(v, list):
                raise SystemExit('subtitle %r needs %d text columns, only %d VRAM blocks free' % (lines, len(cols), len(fb)))
            DROPPED.append('%.1fs %r' % (a, ' / '.join(lines))); continue
        kept.append((a, b, lines, cl, cols, fb))
    blocks = []                             # union of the blocks the cards use
    for a, b, lines, cl, cols, fb in kept:
        for c in fb[:8]:
            if c not in blocks: blocks.append(c)
    if len(blocks) > 60: raise SystemExit('too many subtitle blocks')
    hdr = bytearray(msf) + bytes([len(kept)]) + b'\0\0'
    for c in [0] + list(blocks):           # entry 0 unused (columns without text keep the game's sprite)
        a = c * 64; hdr += bytes([a & 0xFF, a >> 8, (a >> 5) & 0xFF, a >> 13])
    ev_addr = 0x9000 + len(hdr)
    events = bytearray(); cmds = bytearray()
    cmd_base = ev_addr + 14 * len(kept)
    for a, b, lines, cl, cols, fb in kept:
        m = [0] * 8
        for c, blkc in zip(sorted(cols), fb): m[c] = 1 + blocks.index(blkc)
        ptr = cmd_base + len(cmds)
        for row, c0, txt in cl:
            if any(not 32 <= ord(ch) < 128 for ch in txt): raise SystemExit('subtitle: bad character in %r' % txt)
            cmds += bytes([row, c0, len(txt)]) + txt.replace('~', ' ').encode('ascii')   # ~ = non-breaking space
        cmds.append(0xFF)
        fs, fe = round(a * FPS), round(b * FPS)
        events += bytes([fs & 0xFF, fs >> 8, fe & 0xFF, fe >> 8, ptr & 0xFF, ptr >> 8] + m)
    hdr[4] = ev_addr & 0xFF; hdr[5] = ev_addr >> 8
    blk = bytes(hdr + events + cmds)
    if len(blk) > SCENE_MAX: raise SystemExit('scene subtitle block too big: %d bytes' % len(blk))
    return blk


def play_msf(prog):
    """voice-track MSF of a scene program = parameters of the CD_PLAY that is not track 13."""
    out = []
    for m in re.finditer(rb'\xa9(.)\x85\xf8\xa9(.)\x85\xf9\xa9(.)\x85\xfa', prog, re.S):
        msf = bytes(x[0] for x in m.groups())
        if msf != b'\x22\x36\x08': out.append(msf)
    return out[0]


def progkey(prog):
    q = 0
    for b in prog[:0x40]:
        q = ((q << 1) | (q >> 15)) & 0xFFFF
        q = (q + b) & 0xFFFF
    return q


def apply(d, orig):
    vram = json.load(open(os.path.join(ROOT, 'tools', 'subs_vram.json')))
    scenes = load(widths={int(k): width_for(v) for k, v in vram.items()})
    sec = ENG_SECTOR + 2; directory = []; report = []
    blocks_out = []
    for n in sorted(scenes):
        if str(n) not in vram:
            report.append('scene %d: no VRAM data - skipped' % n); continue
        try:
            scene_block(scenes[n], b'\0\0\0', vram[str(n)])
        except SystemExit as ex:
            report.append('scene %d: SKIPPED (%s)' % (n, ex)); continue
        finally:
            DROPPED.clear()
        o, cnt = entry(orig, n)
        prog = bytearray(d[o:o + cnt * 0x800])
        fr = FIRST_READ.get(n, 0x27)
        assert prog[fr:fr + 3] == b'\x20\x09\xe0', 'scene %d: no JSR $E009 at +%X' % (n, fr)
        prog[fr:fr + 3] = b'\x20\xe4\x5e'                       # JSR stubLoad
        nw = 0
        for m in list(re.finditer(rb'\x20\xc9\x44', bytes(prog))):
            prog[m.start():m.start() + 3] = b'\x20\xef\x5f'; nw += 1   # JSR wrap
        nv = 0
        # vsync waits: only in the main code page $6000-$7FFF. Routines in the upper banks can run before
        # stubLoad has loaded the engine (the intro's first instruction is JSR $9FEE, which waits).
        for m in list(re.finditer(rb'\x20\x7b\xe0', bytes(prog[:0x2000]))):
            prog[m.start():m.start() + 3] = b'\x20\xf2\x5f'; nv += 1   # JSR wrap2 (engine does the vsync wait)
        if n == 30:                                             # print at $7B07 -> wrap2
            assert prog[0x1B07:0x1B0A] == b'\x20\x90\x53' and prog[0x1B42:0x1B44] == b'@B', 'intro print call'
            prog[0x1B07:0x1B0A] = b'\x20\xf2\x5f'
            for a in (0x454, 0xDB4):                            # palettes 14/15 set -> also palette 13
                assert prog[a:a + 17] == bytes.fromhex('a9e08d0204a9008d0304e375bc04044000'), 'intro palette $%X' % a
                prog[a:a + 5] = b'\x20\xf2\x5f\xea\xea'
        d[o:o + cnt * 0x800] = prog
        blk = scene_block(scenes[n], play_msf(bytes(orig[o:o + cnt * 0x800])), vram[str(n)])
        ns = -(-len(blk) // 0x800)
        ck = progkey(prog)
        if any(e[0] == ck for e in directory): raise SystemExit('subtitle directory: checksum clash for scene %d' % n)
        directory.append((ck, sec, ns))
        blocks_out.append((sec, blk)); sec += ns
        report.append('scene %d (track %d): %d subtitles, %d JSR $44C9 + %d JSR $E07B hooked, %d bytes' %
                      (n, scenes[n]['track'], blk[3], nw, nv, len(blk)))
        for x in DROPPED: report.append('  scene %d: card dropped (no free VRAM): %s' % (n, x))
        DROPPED.clear()
    if sec > END_SECTOR: raise SystemExit('subtitles: out of free sectors')
    # engine block
    src = open(os.path.join(ROOT, 'asm', 'subtitles.asm')).read()
    src += '\n        .db %d\n' % len(directory)
    for ck, s, ns in directory:
        src += '        .db %d,%d,%d,%d,%d\n' % (ck & 0xFF, ck >> 8, (s >> 8) & 0xFF, s & 0xFF, ns)
    font = build_font()
    src += 'font:\n' + ''.join('        .db %s\n' % ','.join(str(x) for x in font[i:i + 16]) for i in range(0, len(font), 16))
    pieces = []                                               # (row, column, text, palette)
    for row, line in TITLE_TEXT:
        plain = line.replace('[', '').replace(']', '')
        assert len(plain) <= 32 and all(c == ' ' or 0x21 <= ord(c) <= 0x5D and c not in '[]' for c in plain), line
        col = 16 - len(plain) // 2
        for k, part in enumerate(re.split(r'[\[\]]', line)):
            if part: pieces.append((row, col, part, 0xD0 if k % 2 else 0xE0))
            col += len(part)
    for i, (row, col, txt, pl) in enumerate(pieces):          # strings first: .db can't forward-reference
        src += 'ts%d:    .db %s\n' % (i, ','.join(str(ord(c)) for c in txt))
    src += 'ttab:\n'
    for i, (row, col, txt, pl) in enumerate(pieces):
        bat = row * 64 + col
        src += '        .db %d,<ts%d,>ts%d,%d,%d,%d\n' % (len(txt), i, i, bat & 0xFF, bat >> 8, pl)
    src += '        .db 0\n'
    w = lambda o: orig[TITLE_PAL + o] | orig[TITLE_PAL + o + 1] << 8
    p14 = [w(0x1C75 + 2 * i) for i in range(16)]
    assert (w(0x1855 + 8), w(0x1855 + 24), p14[15], p14[12]) == (0x028, 0x018, 0x1B7, 0x125), 'intro palettes moved'
    p13 = p14[:]; p13[15] = w(0x1855 + 8); p13[12] = w(0x1855 + 24)   # font light/shade colours from palette 0
    src += 'tpal:   .db %s\n' % ','.join(str(b) for c in p13 for b in (c & 0xFF, c >> 8))
    o, eng, sym = asm(src)
    assert o == 0x8000 and len(eng) <= 0x1000, 'engine block too big: %d' % len(eng)
    E = ENG_SECTOR * 0x800
    assert not any(orig[E:sec * 0x800]), 'subtitle sectors not free'
    d[E:E + len(eng)] = eng
    for s, blk in blocks_out: d[s * 0x800:s * 0x800 + len(blk)] = blk
    # resident stubs
    o1, s1, _ = asm('.equ ESEC_MID %d\n.equ ESEC_LO %d\n' % (ENG_SECTOR >> 8, ENG_SECTOR & 0xFF)
                    + open(os.path.join(ROOT, 'asm', 'sub_stubs.asm')).read())
    o2, s2, sy2 = asm(open(os.path.join(ROOT, 'asm', 'sub_wrap.asm')).read())
    assert (o1, o2, sy2['wrap2']) == (0x5EE4, 0x5FEF, 0x5FF2) and o1 + len(s1) <= 0x5F00 and o2 + len(s2) <= 0x6000
    for oo, code in ((o1, s1), (o2, s2)):
        assert not any(d[RES + oo:RES + oo + len(code)]), 'subtitle stub area $%04X not free' % oo
        d[RES + oo:RES + oo + len(code)] = code
    report.append('engine %d bytes at sector 0x%X, %d scenes, sectors used up to 0x%X of 0x%X'
                  % (len(eng), ENG_SECTOR, len(directory), sec, END_SECTOR))
    return report


if __name__ == '__main__' and sys.argv[1:2] == ['preview']:
    import zlib, struct
    vram = json.load(open(os.path.join(ROOT, 'tools', 'subs_vram.json')))
    scenes = load(widths={int(k): width_for(v) for k, v in vram.items()}); sc = scenes[int(sys.argv[2])]; g = {}
    f = build_font()
    rows = []
    for a, b, lines in sc['lines']:
        cmds, cols = layout(lines)
        bm = [[0] * 256 for _ in range(32)]
        for row, c0, txt in cmds:
            for i, ch in enumerate(txt.replace('~', ' ')):
                gl = f[(ord(ch) - 32) * 12:(ord(ch) - 32) * 12 + 12]
                for r in range(12):
                    for x in range(8):
                        if gl[r] >> (7 - x) & 1: bm[row + r][(c0 + i) * 8 + x] = 1
        rows += bm + [[2] * 256 for _ in range(2)]
    sc_ = 2; W = 256 * sc_; H = len(rows) * sc_
    pal = {0: b'\0\0\0', 1: b'\xff\xff\xff', 2: b'\x80\x00\x00'}
    raw = b''.join(b'\0' + b''.join(pal[v] * sc_ for v in r) for r in rows for _ in range(sc_))
    ch = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    open(sys.argv[3], 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
                                  + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b''))
    for a, b, lines in sc['lines']: print('%6.2f-%6.2f %s' % (a, b, ' / '.join(lines)))
