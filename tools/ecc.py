import sys
EF = [0]*256; EB = [0]*256
for i in range(256):
    j = (i << 1) ^ (0x11D if i & 0x80 else 0)
    EF[i] = j; EB[i ^ j] = i

def ecc_compute(sec, major_count, minor_count, major_mult, minor_inc, base):
    size = major_count * minor_count
    out = bytearray(major_count * 2)
    for major in range(major_count):
        index = (major >> 1) * major_mult + (major & 1)
        a = b = 0
        for minor in range(minor_count):
            t = sec[12 + index]
            index += minor_inc
            if index >= size: index -= size
            a ^= t; b ^= t; a = EF[a]
        a = EB[EF[a] ^ b]
        out[major] = a; out[major + major_count] = a ^ b
    return out

def mode1_ecc(sec):
    sec = bytearray(sec)
    p = ecc_compute(sec, 86, 24, 2, 86, 0)
    sec[2076:2076+172] = p
    q = ecc_compute(sec, 52, 43, 86, 88, 0)
    sec[2248:2248+104] = q
    return bytes(sec[2076:2352])

if __name__ == '__main__':
    f = open(sys.argv[1], 'rb')
    for s in map(int, sys.argv[2:]):
        f.seek(s*2352); d = f.read(2352)
        e = mode1_ecc(d)
        bad = [i for i in range(276) if e[i] != d[2076+i]]
        print(s, 'ecc bad bytes:', len(bad), bad[:10])
