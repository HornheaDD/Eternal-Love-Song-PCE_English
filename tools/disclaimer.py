#!/usr/bin/env python3
"""Boot disclaimer screen (shown once at power-on, before the intro): asm/disclaimer.asm in the free tail of
common-data sector $7A, entered from the end of bootfont through asm/disclaimer_stub.asm; the screen itself
(BAT + tiles) is pre-rendered here and read straight into VRAM from the last sectors of the data track.

  disclaimer.py preview out.png      render the screen as it will look (256x224)
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asm6280 import asm
from font import build as build_font

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = 0x1000 - 0x4000
SEC7A = 0x7A * 0x800                # loaded by bootfont into bank $87 at $C000
CODE = 0x690                        # first byte after the font (+$210, 96 glyphs x 12)
SECONDS = 10                        # shown this long unless I / II / RUN is pressed (after 1.5 s)

# (BAT row, colour 1-3, text): each text line is two BAT rows (16 px); the screen is 28 rows (224 px)
LINES = [
    (9,  1, 'This is an AI-assisted fan'),
    (11, 1, 'translation, released for free.'),
    (14, 2, 'Do not pay for it.'),
    (18, 1, 'For more info visit:'),
    (20, 3, 'github.com/HornheaDD/PCE_Eng_ELS'),
]
COLOURS = [0x000, 0x1FF, 0x1F8, 0x1EF]   # PCE colour = G<<6 | R<<3 | B: black, white, yellow, light cyan


END_SECTOR = 2346                   # data track length; the screen goes in its last free sectors
FIRST_TILE = 0x80                   # tiles after the 64x32 BAT (VRAM $0000-$07FF)


def render():
    """VRAM image from address 0 (BAT + tiles), as bytes. Each text line covers two BAT rows: the 12-row glyph
    sits in rows 2-13 of the 16-row cell. Tile 0 (= BAT row 0, left empty) is the blank tile."""
    f = build_font()
    bat = [0] * (64 * 32); tiles = []; index = {}
    for row, col, txt in LINES:
        assert 1 <= col <= 3 and 2 <= row <= 26 and 0 < len(txt) <= 32, txt
        assert all(0x20 <= ord(c) < 0x7F for c in txt), txt
        c0 = (32 - len(txt)) // 2
        for i, ch in enumerate(txt):
            g = f[(ord(ch) - 32) * 12:(ord(ch) - 32) * 12 + 12]
            cell = [0, 0] + list(g) + [0, 0]
            for half in (0, 1):
                rows = cell[half * 8:half * 8 + 8]
                if not any(rows): continue
                t = b''.join(bytes((r if col & 1 else 0, r if col & 2 else 0)) for r in rows) + bytes(16)
                if t not in index: index[t] = FIRST_TILE + len(tiles); tiles.append(t)
                bat[(row + half) * 64 + c0 + i] = index[t]           # palette 0
    assert not any(bat[:16]), 'BAT row 0 must stay empty (it is tile 0)'
    img = b''.join(e.to_bytes(2, 'little') for e in bat) + b''.join(tiles)
    return img + bytes(-len(img) % 0x800), len(tiles)


def assemble(nsec, dsec):
    src = open(os.path.join(ROOT, 'asm', 'disclaimer.asm')).read()
    src = ''.join('        .equ %s %d\n' % kv for kv in (('MAXF', round(SECONDS * 59.94)), ('DSECS', nsec),
                  ('DSEC_MID', dsec >> 8), ('DSEC_LO', dsec & 0xFF))) + src
    o, code, sym = asm(src)
    code = bytearray(code)
    p = sym['pal'] - o
    code[p:p + 8] = b''.join(c.to_bytes(2, 'little') for c in COLOURS)
    assert o == 0xC000 + CODE and CODE + len(code) <= 0x800, 'disclaimer: %d bytes, %d free' % (len(code), 0x800 - CODE)
    return o, bytes(code), sym


def apply(d, orig, bsym):
    font = build_font()
    assert CODE == 0x210 + len(font)
    assert d[SEC7A + 0x210:SEC7A + CODE] == font, 'font not in sector $7A'
    img, ntiles = render()
    nsec = len(img) // 0x800; dsec = END_SECTOR - nsec
    assert not any(orig[dsec * 0x800:END_SECTOR * 0x800]) and not any(d[dsec * 0x800:END_SECTOR * 0x800]), \
        'disclaimer sectors 0x%X-0x%X not free (subtitles reached them?)' % (dsec, END_SECTOR - 1)
    d[dsec * 0x800:END_SECTOR * 0x800] = img
    o, code, sym = assemble(nsec, dsec)
    a = SEC7A + CODE
    assert not any(orig[a:a + len(code)]), 'disclaimer area in sector $7A not free'
    d[a:a + len(code)] = code
    so, stub, ssym = asm(open(os.path.join(ROOT, 'asm', 'disclaimer_stub.asm')).read())
    assert so == 0x5E50 and so + len(stub) <= 0x5E60, 'disclaimer stub placement'
    assert not any(orig[RES + so:RES + so + len(stub)]) and not any(d[RES + so:RES + so + len(stub)]), 'stub area not free'
    d[RES + so:RES + so + len(stub)] = stub
    t = RES + bsym['bhook'] - 4                      # bootfont's last bytes: PLA / TAM #$40 / RTS
    assert d[t:t + 4] == b'\x68\x53\x40\x60', 'bootfont tail'
    d[t:t + 3] = bytes([0x4C, so & 0xFF, so >> 8])  # JMP boot2 (the RTS after it is never reached)
    return ('disclaimer: code %d bytes at sector $7A+$%X ($%04X), screen %d tiles in sectors 0x%X-0x%X, '
            '%d s, stub at $%04X' % (len(code), CODE, o, ntiles, dsec, END_SECTOR - 1, SECONDS, so))


if __name__ == '__main__' and sys.argv[1:2] == ['preview']:
    import zlib, struct
    vram, ntiles = render()
    o, code, sym = assemble(len(vram) // 0x800, END_SECTOR - len(vram) // 0x800)
    f = build_font()
    rgb = lambda c: bytes(((c >> 3 & 7) * 255 // 7, (c >> 6 & 7) * 255 // 7, (c & 7) * 255 // 7))
    img = [[0] * 256 for _ in range(224)]
    for row, col, txt in LINES:
        x0 = (32 - len(txt)) // 2 * 8
        for i, ch in enumerate(txt):
            g = f[(ord(ch) - 32) * 12:(ord(ch) - 32) * 12 + 12]
            for r in range(12):
                for x in range(8):
                    if g[r] >> (7 - x) & 1: img[row * 8 + 2 + r][x0 + i * 8 + x] = col
    sc = 3; W, H = 256 * sc, 224 * sc
    raw = b''.join(b'\0' + b''.join(rgb(COLOURS[v]) * sc for v in r) for r in img for _ in range(sc))
    ch = lambda t, b: struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    open(sys.argv[2], 'wb').write(b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0))
                                  + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b''))
    print('code %d bytes of %d, screen %d tiles, %d sectors' % (len(code), 0x800 - CODE, ntiles, len(vram) // 0x800))
