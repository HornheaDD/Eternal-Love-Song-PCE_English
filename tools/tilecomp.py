#!/usr/bin/env python3
"""Tile (de)compressor for the game's VRAM tile packer (resident $4810 / $494C).

Stream: 3-byte header
  b0: bit7 = mode (1: 3-way 00/FF/literal codes, 0: 2-way 00/literal), bits0-6 = chunk size N
  b1, b2: offset of the literal data from the end of the header (b2 bit7 = control stream ends 1 byte early)
then the control bits (MSB first), then the literal data.
Per tile, 32/N chunks are produced into a 32-byte buffer that holds 16 low bytes then 16 high bytes;
the buffer is written to VRAM as 16 words (low[i], high[i]).
Codes: '1' = literal chunk from the data stream; 2-way: '0' = zero chunk;
       3-way: '00' = zero chunk, '01' = $FF chunk.
Decoding stops at the end of a tile when the control pointer reaches the end of the control stream.
"""


def decompress(d, o):
    b0, b1, b2 = d[o], d[o + 1], d[o + 2]
    mode3 = bool(b0 & 0x80); N = b0 & 0x7F
    ctl = o + 3; data = ctl + (b1 | (b2 & 0x7F) << 8); end = data - (1 if b2 & 0x80 else 0)
    tiles = []; p = ctl; v = d[p]; nb = 8; dp = data

    def bit():                      # eager fetch, like the game: the next byte is loaded after the 8th bit
        nonlocal p, v, nb
        b = (v >> 7) & 1; v = (v << 1) & 0xFF; nb -= 1
        if nb == 0:
            p += 1; v = d[p]; nb = 8
        return b
    while True:
        buf = bytearray()
        while len(buf) < 32:
            if bit():
                buf += d[dp:dp + N]; dp += N
            else:
                buf += bytes([0xFF if (mode3 and bit()) else 0]) * N
        tiles.append(bytes(w for i in range(16) for w in (buf[i], buf[16 + i])))
        if p == end: break
        if p > end or len(tiles) > 4096: raise ValueError('overran control stream')
    return tiles, dict(N=N, mode3=mode3, size=dp - o, data=data)


def compress(tiles, N=2, mode3=True):
    """Inverse of decompress: returns the stream bytes."""
    bits = []; data = bytearray()
    for t in tiles:
        buf = bytes(t[2 * i] for i in range(16)) + bytes(t[2 * i + 1] for i in range(16))
        for k in range(0, 32, N):
            ch = buf[k:k + N]
            if ch == bytes(N): bits += [0, 0] if mode3 else [0]
            elif mode3 and ch == b'\xff' * N: bits += [0, 1]
            else: bits += [1]; data += ch
    ctl = bytearray()
    for i in range(0, len(bits), 8):
        chunk = bits[i:i + 8] + [0] * (8 - len(bits[i:i + 8]))
        ctl.append(sum(b << (7 - j) for j, b in enumerate(chunk)))
    off = len(ctl)
    hdr = bytes([(0x80 if mode3 else 0) | N, off & 0xFF, ((off >> 8) & 0x7F) | (0x80 if len(bits) % 8 else 0)])
    return hdr + bytes(ctl) + bytes(data)


def decompress_direct(d, o):
    """Variant $494C: bytes go to VRAM in natural order. 3-way: end checked every 128 output bytes;
    2-way: end checked after each control byte."""
    b0, b1, b2 = d[o], d[o + 1], d[o + 2]
    mode3 = bool(b0 & 0x80); N = b0 & 0x7F
    ctl = o + 3; data = ctl + (b1 | (b2 & 0x7F) << 8); end = data - (1 if b2 & 0x80 else 0)
    out = bytearray(); dp = data; p = ctl
    if not mode3:
        while True:
            v = d[p]
            for i in range(8):
                if (v >> (7 - i)) & 1: out += d[dp:dp + N]; dp += N
                else: out += bytes(N)
            p += 1
            if p == end: break
            if p > end or len(out) > 0x10000: raise ValueError('overran')
        return bytes(out), dict(N=N, mode3=False, size=dp - o)
    v = d[p]; nb = 8

    def bit():
        nonlocal p, v, nb
        b = (v >> 7) & 1; v = (v << 1) & 0xFF; nb -= 1
        if nb == 0:
            p += 1; v = d[p]; nb = 8
        return b
    while True:
        if bit(): out += d[dp:dp + N]; dp += N
        else: out += bytes([0xFF if bit() else 0]) * N
        if len(out) % 128 == 0 and p == end: break
        if p > end + 1 or len(out) > 0x10000: raise ValueError('overran')
    return bytes(out), dict(N=N, mode3=True, size=dp - o)


def compress_direct(raw, N=2, mode3=True):
    """Inverse of decompress_direct (3-way: raw must be a multiple of 128 bytes)."""
    bits = []; data = bytearray()
    for k in range(0, len(raw), N):
        ch = raw[k:k + N]
        if ch == bytes(N): bits += [0, 0] if mode3 else [0]
        elif mode3 and ch == b'\xff' * N: bits += [0, 1]
        else: bits += [1]; data += ch
    ctl = bytearray()
    for i in range(0, len(bits), 8):
        chunk = bits[i:i + 8] + [0] * (8 - len(bits[i:i + 8]))
        ctl.append(sum(b << (7 - j) for j, b in enumerate(chunk)))
    off = len(ctl)
    return bytes([(0x80 if mode3 else 0) | N, off & 0xFF, ((off >> 8) & 0x7F) | (0x80 if len(bits) % 8 else 0)]) + bytes(ctl) + bytes(data)
