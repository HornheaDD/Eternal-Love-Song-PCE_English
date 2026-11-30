#!/usr/bin/env python3
"""Attract-mode character cards (the demo loop after the title): name + voice-actor labels.

Each card is an object block in the attract program (load-table entry 31, track 0xA1000): count, handler, then
9 fields x count values (flags, x lo, x hi, y lo, y hi, sprite id, ?, attr, ?). Each object is one 16x16
sprite; object k of a card shows the k-th sprite of its pattern stream segment (compressed, resident $494C
format, decompressed straight to VRAM $6000). We keep every card's object count, redistribute the sprites
between the card's lines, move them (x/y fields), and redraw + recompress the pattern streams.

  attract.py preview out.png
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tilecomp import decompress_direct, compress_direct

STREAMS = [0xBD219, 0xBD726, 0xBDDFE, 0xBE0A4]
# (object block, stream, first sprite in stream, english lines in the order of the original label runs)
CARDS = [
    (0xA1414, 0xBD219, 0, ['KIRYU', 'HIKARU MIDORIKAWA']),
    (0xA1469, 0xBD219, 7, ['RETLARDE', 'CHIEKO HONDA']),
    (0xA14D9, 0xBD726, 0, ['LYLE', 'SHO HAYAMI']),
    (0xA1525, 0xBD726, 6, ['BRITAI', 'TESSHO GENDA', 'EXSEDOL', 'KAZUMI TANAKA']),
    (0xA15D4, 0xBDDFE, 0, ['MISTY', 'REI SAKUMA']),
    (0xA1644, 0xBE0A4, 0, ['KAMJIN', 'YUICHI MEGURO', 'JINNA', 'MASAKO KATSUKI', 'CRIMZO', 'SHINPACHI TSUJI']),
    (0xA1729, 0xBE0A4, 23, ['BODOL BURADO', 'KOZO SHIOYA']),
]
BG, INK = 1, 7          # label box colour / text colour (as in the original labels)
TOP = 3                 # first text row inside the 16-pixel box (glyphs are 9 rows tall)

# condensed capitals, 9 rows; width = length of the row strings
G = {
 'A': '.##. #..# #..# #..# #### #..# #..# #..# #..#', 'B': '###. #..# #..# #..# ###. #..# #..# #..# ###.',
 'C': '.##. #..# #... #... #... #... #... #..# .##.', 'D': '###. #..# #..# #..# #..# #..# #..# #..# ###.',
 'E': '#### #... #... #... ###. #... #... #... ####', 'G': '.##. #..# #... #... #.## #..# #..# #..# .###',
 'H': '#..# #..# #..# #..# #### #..# #..# #..# #..#', 'I': '# # # # # # # # #',
 'J': '...# ...# ...# ...# ...# ...# #..# #..# .##.', 'K': '#..# #..# #.#. #.#. ##.. #.#. #.#. #..# #..#',
 'L': '#... #... #... #... #... #... #... #... ####', 'M': '#...# ##.## #.#.# #.#.# #...# #...# #...# #...# #...#',
 'N': '#..# ##.# ##.# #.## #.## #..# #..# #..# #..#', 'O': '.##. #..# #..# #..# #..# #..# #..# #..# .##.',
 'P': '###. #..# #..# #..# ###. #... #... #... #...', 'R': '###. #..# #..# #..# ###. #.#. #..# #..# #..#',
 'S': '.##. #..# #... #... .##. ...# ...# #..# .##.', 'T': '##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#.. ..#.. ..#..',
 'U': '#..# #..# #..# #..# #..# #..# #..# #..# .##.', 'W': '#...# #...# #...# #...# #.#.# #.#.# #.#.# ##.## #...#',
 'X': '#..# #..# #..# .##. .##. .##. #..# #..# #..#', 'Y': '#...# #...# .#.#. .#.#. ..#.. ..#.. ..#.. ..#.. ..#..',
 'Z': '#### ...# ...# ..#. .##. .#.. #... #... ####', '.': '. . . . . . . . #',
}


def text_width(s):
    w = 0
    for i, c in enumerate(s):
        if c == ' ': w += 3; continue
        w += len(G[c].split()[0]) + (1 if i + 1 < len(s) and s[i + 1] != ' ' else 0)
    return w


def render_line(s, nspr):
    """-> list of nspr 16x16 pixel grids (rows of colour indices)."""
    W = nspr * 16; canvas = [[BG] * W for _ in range(16)]
    x = (W - text_width(s)) // 2
    for i, c in enumerate(s):
        if c == ' ': x += 3; continue
        rows = G[c].split(); w = len(rows[0])
        for ry, row in enumerate(rows):
            for rx, ch in enumerate(row):
                if ch == '#': canvas[TOP + ry][x + rx] = INK
        x += w + 1
    return [[row[k * 16:(k + 1) * 16] for row in canvas] for k in range(nspr)]


def encode_sprite(grid):
    out = bytearray(128)
    for p in range(4):
        for y in range(16):
            w = 0
            for x in range(16):
                if grid[y][x] >> p & 1: w |= 1 << (15 - x)
            out[p * 32 + 2 * y] = w & 0xFF; out[p * 32 + 2 * y + 1] = w >> 8
    return bytes(out)


def read_block(d, off):
    n = d[off]; p = off + 4; fields = {}
    for _ in range(9):
        a = d[p] | d[p + 1] << 8; fields[a] = (p + 2, list(d[p + 2:p + 2 + n])); p += 2 + n
    return n, fields


def runs(n, f):
    """original label lines: consecutive objects with the same y and increasing x."""
    xs = [f[0x3940][1][k] | f[0x3980][1][k] << 8 for k in range(n)]
    ys = [f[0x3A00][1][k] | f[0x3A40][1][k] << 8 for k in range(n)]
    out = []
    for k in range(n):
        if out and ys[k] == ys[out[-1][-1]] and xs[k] > xs[out[-1][-1]]: out[-1].append(k)
        else: out.append([k])
    return [(min(xs[k] for k in r), ys[r[0]], len(r)) for r in out]


def apply(d, orig):
    sprites = {s: bytearray(decompress_direct(orig, s)[0]) for s in STREAMS}
    sizes = {s: decompress_direct(orig, s)[1]['size'] for s in STREAMS}
    report = []
    for blk, stream, first, lines in CARDS:
        n, f = read_block(orig, blk)
        rr = runs(n, f)
        if len(rr) != len(lines): raise SystemExit('attract: block %X has %d label lines, %d given' % (blk, len(rr), len(lines)))
        need = [-(-(text_width(s) + 2) // 16) for s in lines]
        if sum(need) > n: raise SystemExit('attract: card %s needs %d sprites, has %d' % (lines, sum(need), n))
        k = 0; xs = [0] * n; ys = [0] * n
        for (x0, y0, _), s, c in zip(rr, lines, need):
            x0 = min(x0, 0x20 + 232 - 16 * c)          # keep the line inside the picture (originals end by x=232)
            for j, g in enumerate(render_line(s, c)):
                xs[k] = x0 + 16 * j; ys[k] = y0
                sprites[stream][(first + k) * 128:(first + k + 1) * 128] = encode_sprite(g); k += 1
        while k < n:                                    # spare sprites: transparent, parked off screen
            xs[k] = 0; ys[k] = 0
            sprites[stream][(first + k) * 128:(first + k + 1) * 128] = bytes(128); k += 1
        for a, vals in ((0x3940, [x & 0xFF for x in xs]), (0x3980, [x >> 8 for x in xs]),
                        (0x3A00, [y & 0xFF for y in ys]), (0x3A40, [y >> 8 for y in ys])):
            p = f[a][0]; d[p:p + n] = bytes(vals)
        report.append('%s: %d/%d sprites' % (' / '.join(lines), sum(need), n))
    for s in STREAMS:
        new = compress_direct(bytes(sprites[s]), 1, True)
        if len(new) > sizes[s]: raise SystemExit('attract: stream %X recompressed %d > %d' % (s, len(new), sizes[s]))
        d[s:s + len(new)] = new
        report.append('stream %X: %d/%d bytes' % (s, len(new), sizes[s]))
    return report


if __name__ == '__main__' and sys.argv[1:2] == ['preview']:
    import zlib, struct
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    orig = open(os.path.join(ROOT, 'orig', 'track02_user.bin'), 'rb').read()
    d = bytearray(orig)
    for r in apply(d, orig): print(r)
    # draw each card's labels as placed on screen (black page, 256x224 per card, scale 2)
    sc = 2; CW, CH = 256, 256; W = CW * sc; H = CH * sc * len(CARDS)
    img = bytearray([30] * (W * H * 3))
    for ci, (blk, stream, first, lines) in enumerate(CARDS):
        n, f = read_block(d, blk); spr = decompress_direct(d, stream)[0]
        for k in range(n):
            x = (f[0x3940][1][k] | f[0x3980][1][k] << 8) - 32; y = (f[0x3A00][1][k] | f[0x3A40][1][k] << 8) - 64
            sp = spr[(first + k) * 128:(first + k + 1) * 128]
            for yy in range(16):
                for xx in range(16):
                    v = sum(((sp[p * 32 + 2 * yy] | sp[p * 32 + 2 * yy + 1] << 8) >> (15 - xx) & 1) << p for p in range(4))
                    if not v: continue
                    col = (255, 255, 255) if v == INK else (0, 0, 0)
                    px, py = x + xx, y + yy
                    if 0 <= px < CW and 0 <= py < CH:
                        for dy in range(sc):
                            i = ((ci * CH + py) * sc + dy) * W * 3 + px * sc * 3; img[i:i + sc * 3] = bytes(col) * sc
    raw = b''.join(b'\0' + bytes(img[r * W * 3:(r + 1) * W * 3]) for r in range(H))
    ch = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    open(sys.argv[2], 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
                                  + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b''))
