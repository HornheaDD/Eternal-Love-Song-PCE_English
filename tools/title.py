#!/usr/bin/env python3
"""Title logo: replace 超時空要塞 and 永遠のラヴソング with English, keeping the original look.

The logo tiles ($200-$32F, 304 tiles) are a compressed stream at track offset 0x9CB94 (bank $7B:$BB94 of
the intro's graphics pack, unpacked by resident $4810). The tile map is separate and is not changed, so
only tiles that are used solely inside the edited areas may be redrawn (checked).

  title.py preview out.png     before/after picture of the logo (index colours approximated)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tilecomp import decompress, compress

STREAM = 0x9CB94
FIRST_TILE = 0x200
# tile map of the title (BAT rows 4-19, columns 0-31), as shown on screen; generated from a title-screen
# save state (map entries & 0x7FF). Only the rows we edit and their neighbours matter.
MAP = {}

# --- colours (palette 0 of the title) ---
WHITE, DARK, RED, RED_EDGE = 1, 5, 4, 12

# 3x5 capitals for the band (same glyph set as the terrain labels)
SMALL = {
    'A': '010 101 111 101 101', 'D': '110 101 101 101 110', 'E': '111 100 110 100 111',
    'F': '111 100 110 100 100', 'I': '111 010 010 010 111', 'M': '101 111 111 101 101',
    'N': '110 101 101 101 101', 'O': '010 101 101 101 010', 'P': '110 101 110 100 100',
    'R': '110 101 110 101 101', 'S': '011 100 010 001 110', 'T': '111 010 010 010 010',
    'U': '101 101 101 101 111', ' ': '000 000 000 000 000',
}

# Subtitle lettering: tall swash initials (9x14) + engraved small capitals (6x9), '#' = red, '+' = dark red
INIT = {
'E': ['#########', '.##....+#', '.##.....#', '.##......', '.##...#..', '.##..+#..', '.######..',
      '.##..+#..', '.##...#..', '.##......', '.##.....#', '.##....+#', '.##...+##', '#########'],
'L': ['####+....', '.##......', '.##......', '.##......', '.##......', '.##......', '.##......',
      '.##......', '.##......', '.##......', '.##.....#', '.##....+#', '.##...+##', '#########'],
'S': ['..#####+#', '.##...+##', '##.....+#', '##.......', '+##......', '.####....', '..+####..',
      '....+###.', '......+##', '.......##', '#......##', '#+....+##', '##+..+##.', '#.#####..'],
}
SMALLCAPS = {
'T': ['######', '#.##.#', '..##..', '..##..', '..##..', '..##..', '..##..', '..##..', '.####.'],
'E': ['######', '.##..#', '.##...', '.##.#.', '.####.', '.##.#.', '.##...', '.##..#', '######'],
'R': ['#####.', '.##.##', '.##.##', '.##.##', '.####.', '.##.#.', '.##.##', '.##.##', '###.##'],
'N': ['##..##', '.##..#', '.###.#', '.#.#.#', '.#.###', '.#..##', '.#..##', '.#...#', '###..#'],
'A': ['..##..', '..##..', '.#.##.', '.#.##.', '.#.##.', '.####.', '#...##', '#...##', '##.###'],
'L': ['###...', '.##...', '.##...', '.##...', '.##...', '.##...', '.##..#', '.##..#', '######'],
'O': ['.####.', '##..##', '##..##', '##..##', '##..##', '##..##', '##..##', '##..##', '.####.'],
'V': ['###.##', '.##..#', '.##..#', '.##.#.', '..#.#.', '..##..', '..##..', '..##..', '...#..'],
'G': ['.####.', '##..##', '##...#', '##....', '##.###', '##..##', '##..##', '##..##', '.#####'],
}


class Canvas:
    """Edits pixels through the tile map; records which tiles were touched."""
    def __init__(self, tiles, bat):
        self.t = [bytearray(x) for x in tiles]; self.bat = bat; self.touched = set()

    def tile_at(self, x, y):
        return self.bat[(y // 8, x // 8)] - FIRST_TILE

    def get(self, x, y):
        t = self.t[self.tile_at(x, y)]; r = y % 8; s = 7 - x % 8
        return sum(((t[o] >> s) & 1) << i for i, o in enumerate((2 * r, 2 * r + 1, 16 + 2 * r, 17 + 2 * r)))

    def set(self, x, y, v):
        k = self.tile_at(x, y); t = self.t[k]; r = y % 8; s = 7 - x % 8; self.touched.add(k)
        for i, o in enumerate((2 * r, 2 * r + 1, 16 + 2 * r, 17 + 2 * r)):
            t[o] = (t[o] & ~(1 << s)) | (((v >> i) & 1) << s)


def edit(cv):
    # ---- 超時空要塞: five white boxes (x 91-164, y 49-61) -> one white band, two lines of dark text
    BX0, BX1, BY0, BY1 = 91, 165, 49, 62
    for y in range(BY0, BY1):
        for x in range(BX0, BX1): cv.set(x, y, WHITE)
    for line, top in (('SUPER DIMENSION', 50), ('FORTRESS', 56)):
        w = len(line) * 4 - 1; x = BX0 + (BX1 - BX0 - w + 1) // 2
        for c in line:
            for ry, row in enumerate(SMALL[c].split()):
                for rx in range(3):
                    if row[rx] == '1': cv.set(x + rx, top + ry, DARK)
            x += 4
    # ---- 永遠のラヴソング: clear the brush text between the dashes, draw the serif English
    TX0, TX1, TY0, TY1 = 62, 188, 136, 158
    for y in range(TY0, TY1):
        for x in range(TX0 - 1, TX1 + 2):         # left dash ends at x=60, right dash starts at x=190
            if cv.get(x, y) in (RED, RED_EDGE): cv.set(x, y, 0)
    words = ['ETERNAL', 'LOVE', 'SONG']
    base = 151                                   # baseline row (bottom of the letters)
    def wwidth(w): return 9 + 2 + len(w[1:]) * 7 - 1
    total = sum(wwidth(w) for w in words) + 4 * (len(words) - 1)
    x = 64 + (188 - 64 - total) // 2              # tiles left of x=64 / right of 187 are shared blanks
    def put(glyph, x, top):
        for ry, row in enumerate(glyph):
            for rx, ch in enumerate(row):
                if ch == '#': cv.set(x + rx, top + ry, RED)
                elif ch == '+': cv.set(x + rx, top + ry, RED_EDGE)
    for w in words:
        put(INIT[w[0]], x, base - 13); x += 11
        for c in w[1:]:
            put(SMALLCAPS[c], x, base - 8); x += 7
        x += 4
    # drop shadow (dark red) one pixel right/down, for depth like the original brush strokes
    red = [(px, py) for py in range(base - 13, base + 1) for px in range(64, 188) if cv.get(px, py) == RED]
    for (px, py) in red:
        for (sx, sy) in ((px + 1, py + 1),):
            if sx < 188 and sy <= base and cv.get(sx, sy) == 0: cv.set(sx, sy, RED_EDGE)
    return (BX0, BX1, BY0, BY1), (TX0 - 1, TX1 + 2, TY0, TY1)


def stored_map():
    import json
    rows = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'title_map.json')))['rows']
    return {(ty, tx): rows[ty][tx] for ty in range(len(rows)) for tx in range(32)}


def load_map(state_path):
    s = open(state_path, 'rb').read(); vr = s[0x2689:0x2689 + 0x10000]
    return {(ty, tx): (vr[2 * (ty * 64 + tx)] | vr[2 * (ty * 64 + tx) + 1] << 8) & 0x7FF
            for ty in range(0, 28) for tx in range(0, 32)}


def apply(d, orig, bat):
    tiles, info = decompress(orig, STREAM)
    cv = Canvas(tiles, bat)
    areas = edit(cv)
    # every touched tile must appear only inside the edited areas
    inside = set()
    for (x0, x1, y0, y1) in areas:
        for ty in range(y0 // 8, (y1 - 1) // 8 + 1):
            for tx in range(x0 // 8, (x1 - 1) // 8 + 1): inside.add((ty, tx))
    for k in cv.touched:
        uses = [pos for pos, t in bat.items() if t == k + FIRST_TILE]
        bad = [u for u in uses if u not in inside]
        if bad: raise SystemExit('title: tile $%03X is also used at %s' % (k + FIRST_TILE, bad[:4]))
    new = compress([bytes(t) for t in cv.t], info['N'], info['mode3'])
    if len(new) > info['size']:
        raise SystemExit('title: recompressed logo %d bytes > %d available' % (len(new), info['size']))
    d[STREAM:STREAM + len(new)] = new
    return len(new), info['size'], len(cv.touched), cv


if __name__ == '__main__' and sys.argv[1:2] == ['preview']:
    import zlib, struct
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    orig = open(os.path.join(ROOT, 'orig', 'track02_user.bin'), 'rb').read()
    bat = load_map(sys.argv[3]) if len(sys.argv) > 3 else stored_map()
    d = bytearray(orig); n, avail, nt, cv = apply(d, orig, bat)
    print('recompressed %d / %d bytes, %d tiles changed' % (n, avail, nt))
    before = Canvas(decompress(orig, STREAM)[0], bat)
    PAL = {0: (0, 0, 0), 1: (240, 240, 240), 2: (90, 90, 110), 3: (150, 150, 160), 4: (170, 20, 40),
           5: (20, 20, 30), 6: (120, 120, 130), 7: (200, 200, 210), 8: (60, 60, 70), 9: (180, 180, 190),
           10: (210, 210, 220), 11: (100, 100, 120), 12: (110, 10, 25), 13: (130, 20, 30), 14: (80, 80, 90), 15: (255, 255, 255)}
    X0, X1, Y0, Y1 = 0, 256, 40, 168; sc = 3
    W = (X1 - X0) * sc; H = 2 * (Y1 - Y0) * sc + 8
    img = bytearray(W * H * 3)
    for half, c in enumerate((before, cv)):
        for y in range(Y0, Y1):
            for x in range(X0, X1):
                if (y // 8, x // 8) not in bat or not (0 <= bat[(y // 8, x // 8)] - FIRST_TILE < 304): continue
                col = bytes(PAL[c.get(x, y)])
                for dy in range(sc):
                    row = (half * ((Y1 - Y0) * sc + 8) + (y - Y0) * sc + dy) * W * 3
                    img[row + (x - X0) * sc * 3: row + (x - X0 + 1) * sc * 3] = col * sc
    raw = b''.join(b'\0' + bytes(img[r * W * 3:(r + 1) * W * 3]) for r in range(H))
    ch = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    open(sys.argv[2], 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
                                  + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b''))
