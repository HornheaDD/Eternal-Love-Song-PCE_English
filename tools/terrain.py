#!/usr/bin/env python3
"""Terrain labels in the status bar: 16 graphics of 4x2 tiles (256 bytes each) at track offset 0x1E000.
Pixel colour 14 = label background, 15 = text, 1 = frame. The Japanese text is erased (rows 6-13 of the
inner area) and replaced with English in a 3x5 pixel capital font, one or two lines ('/' splits lines).

  terrain.py preview out.png    renders original and translated labels side by side (for checking)
"""
import os, sys

BASE = 0x1E000
LABELS = ['ROAD', 'BLDG A', 'BLDG B', 'BLDG C', 'BASE', 'RUINS', 'MOON', 'CRATER',
          'SPACE', 'ASTER/OID', 'MINOR/PLANET', 'DEBRIS', 'ATMOS', 'SHIP', 'HALL', 'WALL']
#  道路 建物A 建物B 建物C 基地 廃虚 月面 クレーター 宇宙 アステロイド 小惑星 残骸 大気圏 艦艇 通路 壁

BASE2 = 0x1D800         # 8 more labels drawn over pictures (kanji in colour 15 with a colour-14 drop shadow)
LABELS2 = ['PLAINS', 'WOODS', 'FOREST', 'WASTES', 'PEAKS', 'ROCK', 'CLIFF', 'WATER']
#  平地 林 森林 荒地 山地 岩 崖 水上

F = {  # 3x5 glyphs, rows top->bottom, bits 2..0 = left..right
    'A': '010 101 111 101 101', 'B': '110 101 110 101 110', 'C': '011 100 100 100 011',
    'D': '110 101 101 101 110', 'E': '111 100 110 100 111', 'F': '111 100 110 100 100',
    'G': '011 100 101 101 011', 'H': '101 101 111 101 101', 'I': '111 010 010 010 111',
    'J': '001 001 001 101 010', 'K': '101 101 110 101 101', 'L': '100 100 100 100 111',
    'M': '101 111 111 101 101', 'N': '110 101 101 101 101', 'O': '010 101 101 101 010',
    'P': '110 101 110 100 100', 'Q': '010 101 101 110 011', 'R': '110 101 110 101 101',
    'S': '011 100 010 001 110', 'T': '111 010 010 010 010', 'U': '101 101 101 101 111',
    'V': '101 101 101 101 010', 'W': '101 101 111 111 101', 'X': '101 101 010 101 101',
    'Y': '101 101 010 010 010', 'Z': '111 001 010 100 111', ' ': '000 000 000 000 000',
    '-': '000 000 111 000 000', '.': '000 000 000 000 010',
}
X0, X1 = 3, 29          # inner area columns [X0, X1)
Y0, Y1 = 6, 14          # rows holding the Japanese text


def getpx(b, x, y):
    t = ((y // 8) * 4 + x // 8) * 32; r = y % 8; s = 7 - x % 8
    return sum(((b[t + o] >> s) & 1) << i for i, o in enumerate((2 * r, 2 * r + 1, 16 + 2 * r, 17 + 2 * r)))


def setpx(b, x, y, v):
    t = ((y // 8) * 4 + x // 8) * 32; r = y % 8; s = 7 - x % 8
    for i, o in enumerate((2 * r, 2 * r + 1, 16 + 2 * r, 17 + 2 * r)):
        b[t + o] = (b[t + o] & ~(1 << s)) | (((v >> i) & 1) << s)


def render(b, text):
    lines = text.split('/')
    for ln in lines:
        if len(ln) * 4 - 1 > X1 - X0: raise SystemExit('terrain label line too wide: %r' % ln)
        if any(c not in F for c in ln): raise SystemExit('terrain label: bad char in %r' % ln)
    for y in range(Y0, Y1):
        for x in range(X0, X1): setpx(b, x, y, 14)
    if len(lines) == 1:
        tops = [7]                       # rows 7-11
    else:                                # two lines: rows 3-7 and 9-13; clear rows 2-14 first
        tops = [3, 9]
        for y in range(2, 15):
            for x in range(X0, X1): setpx(b, x, y, 14)
    for ln, top in zip(lines, tops):
        w = len(ln) * 4 - 1; x = X0 + (X1 - X0 - w + 1) // 2
        for c in ln:
            for ry, row in enumerate(F[c].split()):
                for rx in range(3):
                    if row[rx] == '1': setpx(b, x + rx, top + ry, 15)
            x += 4


def render_pic(b, text):
    """Picture labels: erase the kanji (15) and shadow (14) in rows 6-13 using each row's main colour,
    then draw the English in 15 with a 14 shadow one pixel right, like the original."""
    from collections import Counter
    if len(text) * 4 - 1 > X1 - X0 - 1 or any(c not in F for c in text):
        raise SystemExit('terrain label too wide / bad char: %r' % text)
    for y in range(Y0, Y1):
        row = [getpx(b, x, y) for x in range(X0 + 1, X1 - 1)]
        cnt = Counter(v for v in row if v not in (14, 15))
        fill = cnt.most_common(1)[0][0] if cnt else 14
        for x in range(X0 + 1, X1 - 1):
            if getpx(b, x, y) in (14, 15): setpx(b, x, y, fill)
    w = len(text) * 4 - 1; x = X0 + 1 + (X1 - X0 - 2 - w) // 2; top = 8
    pts = []
    for c in text:
        for ry, row in enumerate(F[c].split()):
            for rx in range(3):
                if row[rx] == '1': pts.append((x + rx, top + ry))
        x += 4
    x0 = X0 + 1 + (X1 - X0 - 2 - w) // 2
    for yy in range(top - 1, top + 6):          # plate in the shadow colour behind the text
        for xx in range(max(X0 + 1, x0 - 1), min(X1 - 1, x0 + w + 1)): setpx(b, xx, yy, 14)
    for (px, py) in pts: setpx(b, px, py, 15)


def apply(d, orig):
    """Patch all labels in bytearray d (track user data); returns count."""
    for k, text in enumerate(LABELS):
        o = BASE + k * 256
        b = bytearray(orig[o:o + 256]); render(b, text); d[o:o + 256] = b
    for k, text in enumerate(LABELS2):
        o = BASE2 + k * 256
        b = bytearray(orig[o:o + 256]); render_pic(b, text); d[o:o + 256] = b
    return len(LABELS) + len(LABELS2)


if __name__ == '__main__' and sys.argv[1:2] == ['preview']:
    import zlib, struct
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    orig = open(os.path.join(ROOT, 'orig', 'track02_user.bin'), 'rb').read()
    d = bytearray(orig); apply(d, orig)
    PAL = {14: (90, 200, 90), 15: (20, 20, 20), 1: (255, 255, 255), 7: (255, 0, 255), 2: (230, 90, 70), 3: (120, 220, 120), 5: (240, 240, 0), 9: (120, 40, 200), 11: (200, 120, 0), 12: (60, 60, 60), 13: (200, 200, 200), 4: (0, 120, 200), 8: (140, 140, 140), 6: (0, 255, 255)}
    offs = [BASE + k * 256 for k in range(16)] + [BASE2 + k * 256 for k in range(8)]
    sc = 6; W = 2 * 36 * sc; H = len(offs) * 20 * sc; img = bytearray([40] * (W * H * 3))
    for k, lo in enumerate(offs):
        for side, src in enumerate((orig, d)):
            b = src[lo:lo + 256]
            for y in range(16):
                for x in range(32):
                    col = PAL.get(getpx(b, x, y), (150, 150, 110))
                    for dy in range(sc):
                        i = ((k * 20 + y) * sc + dy) * W * 3 + (side * 36 + x) * sc * 3
                        img[i:i + sc * 3] = bytes(col) * sc
    raw = b''.join(b'\0' + bytes(img[r * W * 3:(r + 1) * W * 3]) for r in range(H))
    ch = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    open(sys.argv[2], 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
                                  + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b''))
