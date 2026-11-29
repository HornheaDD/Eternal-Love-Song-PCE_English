#!/usr/bin/env python3
"""Script extractor for Choujikuu Yousai Macross - Eien no Love Song (PC Engine CD).

Input : orig/track02_user.bin  (2048-byte user data of data track 02, LBA 3365..5710)
Output: script/dump.json        machine-readable, lossless (offsets + raw bytes)
        script/stages/NN_xxxxxx.txt   message blocks (story dialogue + battle barks)
        script/misc.txt         other terminated strings (UI, briefings, credits...), deduplicated
        script/review.txt       low-confidence strings (kanji-only, may be graphics noise)

Text encoding: Shift-JIS, 2 bytes per character.
Tokens in the readable files:
  \\n       = FF 00 (line break)
  {XX}     = a raw non-text byte (e.g. message header / speaker bytes)
  {FFxx}   = any other FF-prefixed control code
Message terminator FF FF and block/briefing terminators are implied by the record boundaries
and stored in dump.json.
"""
import json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'orig', 'track02_user.bin')
OUT = os.path.join(ROOT, 'script')
d = open(SRC, 'rb').read()
N = len(d)


def is_sjis(i):
    if i + 1 >= N: return False
    b = d[i]
    if not (0x81 <= b <= 0x9f or 0xe0 <= b <= 0xef): return False
    t = d[i + 1]
    if not (0x40 <= t <= 0xfc and t != 0x7f): return False
    try:
        d[i:i + 2].decode('cp932'); return True
    except UnicodeDecodeError:
        return False


def ch(i): return d[i:i + 2].decode('cp932')


def is_kana(c): return '぀' <= c <= 'ヿ' or c in 'ー～'
def is_punct(c): return c in '、。！？・「」『』（）…ー～　：，．＊％＋－／＝' or '０' <= c <= 'ｚ'


# ---------------------------------------------------------------- message blocks
# A message block = chain of messages: [hdr hdr] text FFFF [hdr hdr] text FFFF ... end marker.
# Stage blocks start on a 2 KB boundary with "＊勝利条件" and the first message has no header.
def is_hdr(i):
    """A 2-byte header: anything that is neither a SJIS char nor an FF control, followed by text."""
    return i + 3 < N and d[i] != 0xFF and not is_sjis(i) and is_sjis(i + 2)


def parse_text(i, allow_inline_hdr=True):
    """Parse text tokens from i until FF FF. Returns (end_index_of_FFFF, tokens) or (None, tokens)."""
    toks = []
    while i < N - 1:
        b = d[i]
        if b == 0xFF:
            c = d[i + 1]
            if c == 0xFF: return i, toks
            if c == 0x00:
                toks.append('\n'); i += 2
                # speaker switch inside a message: FF 00 followed by a 2-byte header
                if allow_inline_hdr and is_hdr(i):
                    toks.append('{%02X}{%02X}' % (d[i], d[i + 1])); i += 2
                continue
            return None, toks
        if is_sjis(i):
            toks.append(ch(i)); i += 2; continue
        return None, toks
    return None, toks


def parse_block(start, first_has_header):
    """Messages ("pages") separated by FF FF. A page starts with a 2-byte header (new speaker/event)
    unless it begins directly with text (same speaker continues). The block ends at the first FF FF
    after which no further page can be parsed (typically FF 00 or zero padding)."""
    msgs = []; i = start; hdr = None
    if first_has_header:
        if not is_hdr(i): return None
        hdr = d[i:i + 2].hex(); i += 2
    while True:
        e, toks = parse_text(i)
        if e is None or not toks: return None
        msgs.append({'off': i, 'hdr': hdr, 'end': e, 'text': ''.join(toks)})
        i = e + 2
        if is_sjis(i):
            ne, nt = parse_text(i)
            if ne is not None and nt:
                hdr = None; continue
        if is_hdr(i):
            ne, nt = parse_text(i + 2)
            if ne is not None and nt:
                hdr = d[i:i + 2].hex(); i += 2; continue
        return {'start': start, 'end': i, 'term': d[i:i + 2].hex(), 'msgs': msgs}


blocks = []
covered = bytearray(N)
for p in range(0x800, N, 0x800):
    if d[p:p + 4] == '＊勝'.encode('cp932'):
        b = parse_block(p, False)
        if b and len(b['msgs']) >= 3:
            b['kind'] = 'stage'; blocks.append(b)
            covered[b['start']:b['end']] = b'\1' * (b['end'] - b['start'])

# other header-chained message blocks (story scenes outside stage blocks):
# look for FFFF hdr hdr text FFFF hdr hdr text FFFF ... chains of >= 3 messages not yet covered
i = 0
while i < N - 6:
    if not covered[i] and is_hdr(i) and (i < 2 or d[i - 2:i] in (b'\xff\xff', b'\x00\x00')):
        b = parse_block(i, True)
        if b and len(b['msgs']) >= 3 and not any(covered[b['start']:b['end']]):
            b['kind'] = 'scene'; blocks.append(b)
            covered[b['start']:b['end']] = b'\1' * (b['end'] - b['start'])
            i = b['end']; continue
    i += 1
blocks.sort(key=lambda b: b['start'])

# ---------------------------------------------------------------- loose strings
# Any run of SJIS chars / FF00 that is directly terminated by FF FF or FF FE.
strings = []
i = 0
while i < N - 1:
    if covered[i] or not is_sjis(i):
        i += 1; continue
    s = i; e, toks = parse_text(i, allow_inline_hdr=False)
    if e is None:
        # also accept FF FE terminator
        j = s; toks = []
        while j < N - 1 and (is_sjis(j) or d[j:j + 2] == b'\xff\x00'):
            toks.append('\n' if d[j] == 0xFF else ch(j)); j += 2
        if d[j:j + 2] == b'\xff\xfe' and toks: e = j
        else:
            i = max(j, i + 1); continue
    text = ''.join(toks)
    chars = [c for c in text if c != '\n']
    if chars:
        kana = sum(is_kana(c) or is_punct(c) for c in chars)
        conf = 'high' if kana >= 1 or len(set(chars)) >= 4 else 'low'
        strings.append({'off': s, 'end': e, 'term': d[e:e + 2].hex(), 'text': text, 'conf': conf,
                        'pre': d[max(0, s - 2):s].hex()})
    i = e + 2

# ---------------------------------------------------------------- write outputs
os.makedirs(os.path.join(OUT, 'stages'), exist_ok=True)


def esc(t): return t.replace('\n', '\\n')


si = 0
for b in blocks:
    si += 1
    name = '%02d_%06X_%s.txt' % (si, b['start'], b['kind'])
    b['file'] = name
    with open(os.path.join(OUT, 'stages', name), 'w', encoding='utf-8') as f:
        f.write('# block %s @0x%06X-0x%06X  kind=%s  messages=%d  bytes=%d  end-marker=%s\n'
                % (name[:-4], b['start'], b['end'], b['kind'], len(b['msgs']), b['end'] - b['start'], b['term']))
        f.write('# Format: <index> [header] Japanese text   ->  translation goes on the "=" line below it.\n')
        f.write('# \\n = line break (FF 00). {XX}{YY} = speaker/header bytes; keep them.\n\n')
        for k, m in enumerate(b['msgs']):
            h = m['hdr'].upper() if m['hdr'] else '----'
            f.write('<%03d> [%s] %s\n= \n\n' % (k, h, esc(m['text'])))
    # the per-message byte count matters less here: whole blocks are rebuilt on reinsertion

# group physically contiguous FFFF-terminated lines (briefings, credits) into one entry.
# Empty lines (bare FF FF) between them are kept as '' lines.
strings.sort(key=lambda s: s['off'])
entries = []          # each: {'off','end','lines':[...], 'term', 'conf'}
for s in strings:
    if entries and entries[-1]['term'] == 'ffff':
        prev = entries[-1]; gap = d[prev['end'] + 2:s['off']]
        if len(gap) % 2 == 0 and gap == b'\xff\xff' * (len(gap) // 2) and len(gap) <= 8:
            prev['lines'] += [''] * (len(gap) // 2) + [s['text']]
            prev['end'] = s['end']; prev['term'] = s['term']
            prev['conf'] = 'high' if 'high' in (prev['conf'], s['conf']) else 'low'
            prev['parts'].append(s['off'])
            continue
    entries.append({'off': s['off'], 'end': s['end'], 'lines': [s['text']], 'term': s['term'],
                    'conf': s['conf'], 'parts': [s['off']]})

# single short lines (<= 3 chars) are almost always code/graphics bytes that happen to decode
for e in entries:
    if len(e['lines']) == 1 and len(e['lines'][0].replace('\n', '')) <= 3:
        e['conf'] = 'low'

# dedupe by content
groups = {}
for e in entries:
    key = ('\x00'.join(e['lines']), e['term'], e['conf'])
    groups.setdefault(key, []).append(e)
with open(os.path.join(OUT, 'misc.txt'), 'w', encoding='utf-8') as f, \
        open(os.path.join(OUT, 'review.txt'), 'w', encoding='utf-8') as r:
    for fh, conf, tag in ((f, 'high', 'M'), (r, 'low', 'R')):
        items = sorted(((min(e['off'] for e in v), k, v) for k, v in groups.items() if k[2] == conf))
        fh.write('# %s-confidence loose text (deduplicated: one entry covers all identical copies).\n' % conf)
        fh.write('# Header: <id> @first-offset (xN copies) lines=L end=FFFF|FFFE bytes=B\n'
                 '# Each Japanese line below is one FF FF-terminated line in the game ("·" = empty line).\n'
                 '# Translation: write lines starting with "= " under the entry.\n'
                 '# bytes = space the Japanese occupies (2 per character / \\n), excluding terminators.\n\n')
        for n, (o, k, v) in enumerate(items):
            lines = k[0].split('\x00')
            nbytes = sum(2 * len(l) for l in lines)
            fh.write('<%s%04d> @0x%06X (x%d) lines=%d end=%s bytes=%d\n'
                     % (tag, n, o, len(v), len(lines), k[1].upper(), nbytes))
            for l in lines: fh.write('  %s\n' % (esc(l) if l else '·'))
            fh.write('= \n\n')
            for e in v: e['id'] = '%s%04d' % (tag, n)

json.dump({'source': 'track02_user.bin', 'size': N,
           'blocks': [{**b, 'msgs': b['msgs']} for b in blocks],
           'strings': strings, 'entries': entries}, open(os.path.join(OUT, 'dump.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)

# ---------------------------------------------------------------- summary
nm = sum(len(b['msgs']) for b in blocks)
mc = sum(len(m['text'].replace('\n', '')) for b in blocks for m in b['msgs'])
hi = [k for k in groups if k[2] == 'high']; lo = [k for k in groups if k[2] == 'low']
print('message blocks: %d (stage %d, scene %d), messages %d, chars %d' %
      (len(blocks), sum(b['kind'] == 'stage' for b in blocks), sum(b['kind'] == 'scene' for b in blocks), nm, mc))
print('loose text: %d lines -> %d entries -> %d unique high-conf (%d chars), %d unique low-conf' %
      (len(strings), len(entries), len(hi), sum(len(k[0].replace(chr(0), '')) for k in hi), len(lo)))
