#!/usr/bin/env python3
"""Free-VRAM analysis for the subtitle sprites, from capture runs (caps/eNN_dK/*.ram + *.mwr).

For every snapshot we know VRAM, work RAM and the real BAT size (VDC MWR, saved as width/height in tiles).
  fixed list : 4-cell blocks that are zero in every snapshot of the scene and never referenced by the
               visible part of the BAT or by a sprite                       -> used if >= 8 blocks
  timeline   : per snapshot, blocks never visible from t-3 s to the end and unchanged around it
Writes tools/subs_vram.json.   usage: vram2.py [SCENE ...]"""
import glob, json, re, sys, os

INTRO_MSF = b'\x23\x42\x09'
END_MSF = b'\x22\x36\x08'
# scenes where blocks the game rewrites but never shows may be used (the engine re-uploads its text columns)
REWRITE_OK = {30}
# scenes that load new pictures over old ones all the time (ending): a block is free while it is not shown within
# 3 s, and if the game shows it again later, it has reloaded it first (contents differ by then)
RELOAD_OK = {62}


def load_runs(e):
    snaps = []
    for d in sorted(glob.glob('caps/e%02d_d*' % e)):
        k = int(re.search(r'_d(\d+)$', d).group(1))
        log = 'cap_%d_d%d.log' % (e, k)
        if not os.path.exists(log): continue
        if e == 30:
            times = {int(l.split()[0]): float(l.split()[1]) + k for l in open(log) if l.split() and l.split()[0].isdigit()}
        else:
            times = {int(l.split()[1]): float(l.split()[2]) for l in open(log) if l.startswith('%d ' % e)}
        rs = []
        for f in sorted(glob.glob(d + '/*.ram')):
            n = int(f[-7:-4])
            if n not in times or not os.path.exists(f[:-4] + '.mwr'): continue
            r = open(f, 'rb').read(); w, h = open(f[:-4] + '.mwr', 'rb').read()
            rs.append([times[n], r, w or 128, h or 32])
        if e == 30:
            on = [x[0] for x in rs if x[1][0x730:0x733] == INTRO_MSF]
            if not on: continue
            prev = max([x[0] for x in rs if x[0] < on[0]] or [on[0] - 3]); t0 = (prev + on[0]) / 2
            rs = [[x[0] - t0] + x[1:] for x in rs if x[1][0x730:0x733] == INTRO_MSF]
        else:
            out = []
            for x in rs:
                if x[1][0x730:0x733] == END_MSF: break
                out.append([x[0] - 1.0] + x[1:])
            rs = out
        snaps += rs
    snaps.sort(key=lambda x: x[0])
    return snaps


def visible(r, W, H):
    wr = r[:0x2000]; vr = r[0x2000:]; used = bytearray(512)
    bx = wr[0x20C] | wr[0x20D] << 8; by = wr[0x210] | wr[0x211] << 8
    for line in range(40, 232, 2):
        row = ((by + line) // 8) % H
        for px in range(0, 264, 8):
            i = row * W + ((bx + px) // 8) % W
            used[((vr[2 * i] | vr[2 * i + 1] << 8) & 0x7FF) // 4] = 1
    for c in range(W * H // 64): used[c] = 1                       # the BAT itself
    for s in range(64):
        y, x, p, a = [vr[2 * (0x7F00 + 4 * s + k)] | vr[2 * (0x7F00 + 4 * s + k) + 1] << 8 for k in range(4)]
        if y | x | p | a:
            pc = (p >> 1) & 0x3FF; w = 2 if a & 0x100 else 1; h = [1, 2, 4, 4][a >> 12 & 3]
            for k in range(w * h): used[min(pc + k, 511)] = 1
    for c in range(508, 512): used[c] = 1                          # sprite table
    return used


def analyse(e):
    snaps = load_runs(e)
    if not snaps: return None, 0
    V = [visible(r, w, h) for t, r, w, h in snaps]
    blk = lambda r, c: r[0x2000 + c * 128:0x2000 + (c + 4) * 128]
    zero = bytes(512)
    fixed = [c for c in range(64, 508, 4)
             if not any(v[c + q] for v in V for q in range(4)) and all(blk(r, c) == zero for t, r, w, h in snaps)]
    if len(fixed) >= 8: return fixed[:8], len(snaps)
    tl = []
    for i, (t, r, w, h) in enumerate(snaps):
        nb = [snaps[j][1] for j in (i - 1, i + 1) if 0 <= j < len(snaps)]
        if e in RELOAD_OK:
            near = [V[j] for j in range(len(snaps)) if abs(snaps[j][0] - t) <= 3]
            def reloaded(c):
                nxt = [j for j in range(len(snaps)) if snaps[j][0] > t + 3 and any(V[j][c + q] for q in range(4))]
                return not nxt or blk(snaps[nxt[0]][1], c) != blk(r, c)
            free = [c for c in range(64, 508, 4) if not any(v[c + q] for v in near for q in range(4))
                    and all(blk(n, c) == blk(r, c) for n in nb) and reloaded(c)]
            tl.append([round(t, 2), free]); continue
        later = [V[j] for j in range(len(snaps)) if snaps[j][0] >= t - 3]
        free = [c for c in range(64, 508, 4) if not any(v[c + q] for v in later for q in range(4))
                and (e in REWRITE_OK or all(blk(n, c) == blk(r, c) for n in nb))]
        tl.append([round(t, 2), free])
    # how often the game changes each block's contents during the scene: cards use the steadiest blocks first
    # rank = 100 if the game ever displays the block during the scene, + number of content changes over time
    rank = {}
    for c in sorted(set().union(*[set(f) for t, f in tl])):
        shown = any(v[c + q] for v in V for q in range(4))
        changes = sum(blk(snaps[i][1], c) != blk(snaps[i + 1][1], c) for i in range(len(snaps) - 1))
        rank[str(c)] = 100 * shown + changes
    res = {'timeline': tl, 'rank': rank}
    if e in REWRITE_OK: res['safe_only'] = True     # use only blocks never displayed in the scene
    return res, len(snaps)


if __name__ == '__main__':
    path = '../tools/subs_vram.json'
    v = json.load(open(path))
    scenes = [int(x) for x in sys.argv[1:]] or [30] + [e for e in range(32, 62) if e != 60] + [62]
    for e in scenes:
        res, n = analyse(e)
        if res is None: print('scene %d: no data' % e); continue
        v[str(e)] = res
        if isinstance(res, list): print('scene %d: %d snapshots, fixed %s' % (e, n, res))
        else:
            counts = [len(f) for t, f in res['timeline']]
            print('scene %d: %d snapshots, timeline, free blocks min %d max %d' % (e, n, min(counts), max(counts)))
    json.dump(v, open(path, 'w'), indent=0)
