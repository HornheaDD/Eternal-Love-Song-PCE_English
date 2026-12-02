#!/usr/bin/env python3
"""Build the English test image for Macross - Eien no Love Song.

  build.py [--out DIR]

Reads  orig/track02_user.bin, script/dump.json, translation/*.txt, asm/hook_dialogue.asm, font/font8x12.txt
Writes DIR/ELS_EN.iso + .cue (full patched 2352-byte image) and DIR/track02_user_en.bin.
"""
import json, os, re, sys, glob, hashlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asm6280 import asm
from font import build as build_font
from ecc import mode1_ecc

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# original image: set ELS_SRC_ISO, or put (or symlink) it in orig/ under its No-Intro name
SRC_ISO = os.environ.get('ELS_SRC_ISO') or os.path.join(
    ROOT, 'orig', 'Choujikuu_Yousai_Macross_-_Eien_no_Love_Song_(NTSC-J)_[NSCD2014].iso')
SRC_CUE = SRC_ISO[:-4] + '.cue'
TRACK2_LBA = 3365            # file sector where data track 02 starts
TEXT_BANK_BASE = 0xA000      # text block is mapped at $A000
FONT_TRACK_OFF = 0x3B800 + 0x1A10   # common data (sector $77) loaded into the text bank -> $BA10
MAX_LINE, MAX_LINES = 22, 3

out_dir = sys.argv[sys.argv.index('--out') + 1] if '--out' in sys.argv else os.path.join(ROOT, 'build')
os.makedirs(out_dir, exist_ok=True)
TRACK2_SECTORS = 2346
_t2 = os.path.join(ROOT, 'orig', 'track02_user.bin')
if not os.path.exists(_t2):          # first run: pull the 2048-byte user data of data track 02 out of the image
    with open(SRC_ISO, 'rb') as f:
        f.seek(TRACK2_LBA * 2352)
        raw = f.read(TRACK2_SECTORS * 2352)
    open(_t2, 'wb').write(b''.join(raw[i * 2352 + 16:i * 2352 + 2064] for i in range(TRACK2_SECTORS)))
orig = open(_t2, 'rb').read()
d = bytearray(orig)
dump = json.load(open(os.path.join(ROOT, 'script', 'dump.json'), encoding='utf-8'))
log = []
def note(s): print(s); log.append(s)


# ------------------------------------------------------------------ translation files
def load_translation(path):
    tr = {}; cur = None
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        m = re.match(r'<(\d+)>', line)
        if m: cur = int(m.group(1)); continue
        if line.startswith('= ') or line == '=':
            t = line[2:].strip() if line.startswith('= ') else ''
            if cur is not None and t: tr[cur] = t
            cur = None
    return tr


# ------------------------------------------------------------------ text encoding
def enc_line(s, where, max_line=None):
    """Encode one display line: ASCII in pairs (one 16px cell each), anything else as Shift-JIS."""
    s = s.replace('…', '\x7f').replace('—', '--').replace('’', "'").replace('“', '"').replace('”', '"')
    width = 0; out = bytearray(); run = ''
    def flush():
        nonlocal run
        if len(run) % 2: run += ' '
        out.extend(run.encode('latin-1')); r = len(run); run = ''; return r
    i = 0
    toks = re.findall(r'\{[0-9A-Fa-f]{2}\}|.', s)
    for t in toks:
        if t.startswith('{'):
            width += flush(); out.append(int(t[1:3], 16)); continue
        if ord(t) < 0x80:
            run += t
        else:
            width += flush(); out += t.encode('cp932'); width += 2
    width += flush()
    if width > (max_line or MAX_LINE):   # width in half-cells (8px): padded ASCII runs + 2 per Shift-JIS char
        raise SystemExit('%s: line too wide (%d > %d): %r' % (where, width, max_line or MAX_LINE, s))
    return bytes(out)


COND_CELLS = int(os.environ.get('ELS_COND_CELLS', '57'))   # victory-conditions window: cells 60+ collide with other VRAM (tested); original max is 57
MAX_CELLS = 29   # glyph tiles for cell 30+ collide with the blinking cursor's VRAM ($6840) - original game bug


def cells_of(line_bytes):
    return len(line_bytes) // 2


def enc_pages(text, where, allow_split):
    """-> list of pages, each a list of encoded lines (<= 3 lines and <= 29 cells per page)."""
    pages = []
    for chunk in text.split('\\p'):
        lines = [enc_line(l, where) for l in chunk.split('\\n')]
        cur = []
        for l in lines:
            if cur and (len(cur) == MAX_LINES or sum(map(cells_of, cur)) + cells_of(l) > MAX_CELLS):
                pages.append(cur); cur = []
            cur.append(l)
        pages.append(cur)
    if len(pages) > len(text.split('\\p')) and not allow_split:
        raise SystemExit('%s: needs %d pages (max 3 lines / %d cells per page) but cannot be split'
                         % (where, len(pages), MAX_CELLS))
    return pages


def enc_jp(text):
    out = bytearray()
    for raw, nl, c in re.findall(r'\{([0-9A-F]{2})\}|(\n)|(.)', text, re.S):
        if raw: out.append(int(raw, 16))
        elif nl: out += b'\xff\x00'
        else: out += c.encode('cp932')
    return bytes(out)


# ------------------------------------------------------------------ block rebuild + repoint
def load_count(block):
    """Sectors the mission loads for this block (CD_READ: lda #hi sta $FD lda #lo sta $FE ... lda #n sta $F8)."""
    sec = block['start'] // 0x800
    pat = bytes([0xA9, sec >> 8, 0x85, 0xFD, 0xA9, sec & 0xFF, 0x85, 0xFE])
    counts = []; sites = []
    for m in re.finditer(re.escape(pat), orig):
        seg = orig[m.start():m.start() + 30]; i = seg.find(b'\x85\xf8')
        if i >= 2 and seg[i - 2] == 0xA9: counts.append(seg[i - 1]); sites.append(m.start())
    return (min(counts) if counts else None), sites


blocks = dump['blocks']


def page_starts(b):
    """Old addresses ($A000-based) of every page start, plus inline-header entry points."""
    st = {TEXT_BANK_BASE + (m['off'] - 2 if m['hdr'] else m['off']) - b['start'] for m in b['msgs']}
    for m in b['msgs']:
        for ih in re.findall(r'\{([0-9A-F]{2})\}\{([0-9A-F]{2})\}', m['text']):
            o = orig.find(b'\xff\x00' + bytes.fromhex(''.join(ih)), m['off'], m['end'])
            if o >= 0: st.add(TEXT_BANK_BASE + o + 2 - b['start'])
    return st - {TEXT_BANK_BASE}


STAGES = [b for b in blocks if b['kind'] == 'stage']
STARTS = {b['file']: page_starts(b) for b in STAGES}
ALL_IMM = [(m.start(), orig[m.start() + 1] | orig[m.start() + 5] << 8)
           for m in re.finditer(rb'\xa9.\x85\x9a\xa9.\x85\x9b', orig, re.S)]


def code_region(b, W=0xB000):
    """The mission's event-script code: the densest cluster of 'STA $9A' immediates pointing into its text."""
    import bisect
    pos = sorted(p for p, v in ALL_IMM if v in STARTS[b['file']])
    best = (0, 0)
    for i, p in enumerate(pos):
        k = bisect.bisect_right(pos, p + W) - i
        if k > best[0]: best = (k, p)
    inwin = [p for p in pos if best[1] <= p < best[1] + W]
    return (min(inwin), max(inwin) + 8) if inwin else (0, 0)


def table_ptrs(p, S):
    """Unit table at p ([count][0x10] + 16-byte records): list of pointer field offsets if every nonzero
    attack/eject field (+0x0C/+0x0E) is in S, else None."""
    if p < 0 or orig[p + 1] != 0x10 or orig[p] == 0: return None
    ptrs = []
    for i in range(orig[p]):
        r = p + 2 + i * 16
        for f in (0x0C, 0x0E):
            v = orig[r + f] | orig[r + f + 1] << 8
            if v == 0: continue
            if v not in S: return None
            ptrs.append(r + f)
    return ptrs if len(ptrs) >= 2 else None


def unit_table(b):
    """Own table = one sector before the text block; otherwise a table that fits only this mission."""
    S = STARTS[b['file']]
    p = b['start'] - 0x800
    t = table_ptrs(p, S)
    if t: return p, t
    own = {x['start'] - 0x800 for x in STAGES}
    for q in range(0, len(orig) - 2):
        if orig[q + 1] != 0x10 or q in own: continue
        t = table_ptrs(q, S)
        if t and not any(table_ptrs(q, STARTS[x['file']]) for x in STAGES if x is not b):
            return q, t
    return None, None

trans_files = {os.path.basename(p): p for p in glob.glob(os.path.join(ROOT, 'translation', '*.txt'))}
total_msgs = 0
oversize = []
for bi, b in enumerate(blocks):
    if b['file'] not in trans_files: continue
    tr = load_translation(trans_files[b['file']])
    msgs = b['msgs']; base = b['start']
    # bark region = pages before the first story event; heuristic: barks are single-page events whose
    # event ids run 00.. sequentially; story pages are reached by pointer. We only allow splitting
    # pages whose event-first page is pointer-referenced (computed below).
    cnt, sites = load_count(b)
    if cnt is None: raise SystemExit('%s: no CD_READ loads this block - not writing it' % b['file'])
    region = code_region(b)
    old_starts = [(m['off'] - 2 if m['hdr'] else m['off']) - base for m in msgs]
    refs = {}
    for m in re.finditer(rb'\xa9(.)\x85\x9a\xa9(.)\x85\x9b', orig[region[0]:region[1]], re.S):
        a = m.group(1)[0] | m.group(2)[0] << 8
        refs.setdefault(a, []).append(region[0] + m.start())
    referenced = {k for k, o in enumerate(old_starts) if TEXT_BANK_BASE + o in refs}
    # a page may be split if it belongs to an event whose first page is pointer-referenced
    splittable = set(); ev_first = None
    for k, m in enumerate(msgs):
        ev = m['hdr'][:2] if m['hdr'] else None
        if k == 0 or ev is None or ev != (msgs[k - 1]['hdr'] or '')[:2]: ev_first = k
        if ev_first in referenced and m['hdr']: splittable.add(k)

    out = bytearray(); new_starts = []; inline_map = {}
    for k, m in enumerate(msgs):
        new_starts.append(len(out))
        hdr = bytes.fromhex(m['hdr']) if m['hdr'] else b''
        where = '%s <%03d>' % (b['file'], k)
        if k in tr:
            if k == 0:   # victory-conditions window: 10 cells wide, one page, <= 57 cells
                lines = [enc_line(l, where, max_line=20) for l in tr[k].split('\\n')]
                if sum(map(cells_of, lines)) > COND_CELLS:
                    raise SystemExit(where + ': conditions exceed %d cells' % COND_CELLS)
                pages = [lines]
            else:
                pages = enc_pages(tr[k], where, allow_split=(k in splittable))
            for pi, lines in enumerate(pages):
                if pi > 0 and not hdr: raise SystemExit(where + ': cannot add a page to a headerless message')
                out += hdr + b'\xff\x00'.join(lines) + b'\xff\xff'
        else:
            out += hdr + enc_jp(m['text']) + b'\xff\xff'
        # inline headers (FF 00 + 2-byte header inside a page) are separate message entry points
        for ih in re.findall(r'\{([0-9A-F]{2})\}\{([0-9A-F]{2})\}', m['text']):
            key = b'\xff\x00' + bytes.fromhex(''.join(ih))
            o_old = orig.find(key, m['off'], m['end'])
            o_new = out.find(key, new_starts[-1])
            if o_old < 0: continue
            if o_new < 0:
                raise SystemExit('%s <%03d>: translation dropped inline header {%s}{%s}' % (b['file'], k, ih[0], ih[1]))
            inline_map[TEXT_BANK_BASE + o_old + 2 - base] = TEXT_BANK_BASE + o_new + 2
    if b['term'] == 'ff00': out += b'\xff\x00'
    limit = cnt * 0x800
    note('%s: %d/%d messages translated, %d -> %d bytes (limit %d = %s sectors)'
         % (b['file'], len(tr), len(msgs), b['end'] - b['start'], len(out), limit, cnt))
    if len(out) > limit:
        oversize.append('%s: %d bytes over' % (b['file'], len(out) - limit)); continue
    # write block, zero-fill the rest of its loaded sectors
    d[base:base + limit] = bytes(out) + bytes(limit - len(out))
    # repoint
    moved = 0
    for k, o in enumerate(old_starts):
        a_old = TEXT_BANK_BASE + o; a_new = TEXT_BANK_BASE + new_starts[k]
        for site in refs.get(a_old, []):
            d[site + 1] = a_new & 0xFF; d[site + 5] = a_new >> 8; moved += 1
    for a_old, a_new in inline_map.items():
        for site in refs.get(a_old, []):
            d[site + 1] = a_new & 0xFF; d[site + 5] = a_new >> 8; moved += 1
    note('  code region 0x%X-0x%X: repointed %d immediate references (%d distinct messages)' % (region[0], region[1], moved, len(referenced)))
    # unit record tables: [count][0x10] then count x 16-byte records; +0x0C attack bark ptr, +0x0E eject bark ptr
    remap = {TEXT_BANK_BASE + o: TEXT_BANK_BASE + new_starts[k] for k, o in enumerate(old_starts)}
    remap.update(inline_map)
    utabs = []
    tp, tptrs = unit_table(b)
    if tp is not None: utabs.append((tp, orig[tp], tptrs))
    for p, n, ptrs in utabs:
        for site in ptrs:
            v = remap[orig[site] | orig[site + 1] << 8]
            d[site] = v & 0xFF; d[site + 1] = v >> 8
        note('  unit table @0x%X: %d records, %d bark pointers remapped' % (p, n, len(ptrs)))
    if not utabs: raise SystemExit('%s: no unit record table found' % b['file'])
    total_msgs += len(tr)

if oversize:
    for o in oversize: note('OVERSIZE ' + o)
    raise SystemExit('blocks too large for their load size')

# ------------------------------------------------------------------ in-mission menus & messages
def apply_menus(path):
    nmenu = nmsg = 0
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        if not line or line.startswith('#'): continue
        kind, jp, *en = line.split('|')
        key = b'\xff\x00'.join(p.encode('cp932') for p in jp.split('\\n')) + b'\xff\xff'
        sites = [m.start() for m in re.finditer(re.escape(key), orig)]
        if not sites: raise SystemExit('menus: %r not found' % jp)
        if kind == 'msg':
            jl = jp.split('\\n'); el = en[0].split('\\n')
            if len(el) > len(jl): raise SystemExit('msg %r: more lines than the Japanese' % en[0])
            parts = []
            for i, (j, e) in enumerate(zip(jl + [''] * 9, el)):
                b = enc_line(e, 'msg ' + en[0], max_line=len(j) * 2 if len(jl) == 1 else None)
                if len(jl) == 1: b += b' ' * (len(j) * 2 - len(b))   # one-liners: pad to the original length
                parts.append(b)
            new = b'\xff\x00'.join(parts)
            if len(new) > len(key) - 2: raise SystemExit('msg %r: %d bytes > %d' % (en[0], len(new), len(key) - 2))
            new += b' ' * (len(key) - 2 - len(new))
            for o in sites: d[o:o + len(new)] = new
            nmsg += len(sites); continue
        ncells = len(jp); nitems = len(en)
        cells = []; items = []
        for o in sites:
            t = o + len(key); p = t + 2 * nitems; widths = []; spans = []
            for i in range(nitems):
                q = orig.index(b'\xff', p); tl = orig[p:q]
                assert len(tl) % 4 == 0 and all(tl[k] == tl[k - k % 4] + k % 4 for k in range(len(tl))), 'menu layout'
                widths.append(len(tl) // 4); spans.append((p, q)); p = q + 1
            if not items:   # build cells once from the first copy's widths
                for i, txt in enumerate(en):
                    w = widths[i]
                    if len(txt) > 2 * w: raise SystemExit('menu item %r wider than %d cells' % (txt, w))
                    txt = txt.ljust(2 * w); ids = []
                    for c in range(w):
                        pair = txt[2 * c:2 * c + 2]
                        if pair not in cells: cells.append(pair)
                        ids.append(cells.index(pair))
                    items.append(ids)
                if len(cells) > ncells:
                    raise SystemExit('menu %r needs %d cells, only %d' % (jp, len(cells), ncells))
                cells += ['  '] * (ncells - len(cells))
                enc = ''.join(cells).encode('latin-1')
            d[o:o + len(enc)] = enc
            for (pa, pb), ids, w in zip(spans, items, widths):
                assert len(ids) == w
                d[pa:pb] = bytes(4 * c + k for c in ids for k in range(4))
            nmenu += 1
    note('menus: %d menu copies and %d message copies patched' % (nmenu, nmsg))


apply_menus(os.path.join(ROOT, 'translation', 'menus.txt'))

# ------------------------------------------------------------------ status-window names (8x8 tile font)
def apply_names(path):
    sig = bytes.fromhex('b7d8adb320202020dac4d7b08d202020')     # キリュウ / レトラーデ
    sites = [m.start() for m in re.finditer(re.escape(sig), orig)]
    if len(sites) != 29: raise SystemExit('names: %d table copies (expected 29)' % len(sites))
    n = 0
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        if not line or line.startswith('#'): continue
        kind, idx, en = line.split('|'); idx = int(idx); en = en.upper()
        if len(en) > 8: raise SystemExit('names: %r longer than 8' % en)
        if any(not (0x20 <= ord(c) < 0x5F) for c in en): raise SystemExit('names: bad char in %r' % en)
        if kind == 'name' and 0 <= idx <= 75: off = 8 * idx
        elif kind == 'weapon' and 0 <= idx <= 23: off = 0x260 + 9 * idx
        else: raise SystemExit('names: bad entry %r' % line)
        b = en.ljust(8).encode('ascii')
        for s in sites: d[s + off:s + off + 8] = b
        n += 1
    note('names: %d entries x %d copies patched' % (n, len(sites)))


apply_names(os.path.join(ROOT, 'translation', 'names.txt'))

sys.path.insert(0, os.path.join(ROOT, 'tools'))
import terrain
note('terrain labels: %d graphics redrawn at track 0x%X' % (terrain.apply(d, orig), terrain.BASE))
import title
_n, _avail, _nt, _ = title.apply(d, orig, title.stored_map())
note('title logo: %d tiles redrawn, recompressed %d/%d bytes at track 0x%X' % (_nt, _n, _avail, title.STREAM))
import attract
for _r in attract.apply(d, orig): note('attract: ' + _r)

# ------------------------------------------------------------------ mission briefings
def load_briefings(path):
    out = []; cur = None
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        m = re.match(r'## M(\d+) @0x([0-9A-F]+) lines=(\d+) bytes=(\d+)', line)
        if m:
            cur = {'m': int(m.group(1)), 'off': int(m.group(2), 16), 'lines': int(m.group(3)),
                   'bytes': int(m.group(4)), 'en': []}
            out.append(cur); continue
        if cur is not None and line.startswith('= '):
            cur['en'].append(line[2:])
    return out


BRIEF_PROG_OFF = 0x831          # text sits at program+$831; program runs at $7000
BRIEF_JSR = 0x588               # JSR $E060 at program+$588 ($7588)
nbrief = 0
for br in load_briefings(os.path.join(ROOT, 'translation', 'briefings.txt')):
    prog = br['off'] - BRIEF_PROG_OFF
    assert orig[prog + BRIEF_JSR:prog + BRIEF_JSR + 3] == b'\x20\x60\xe0', 'M%02d: briefing program not found' % br['m']
    assert re.fullmatch(rb'\xa9.\x8d\xaa\x27\xa9.\x8d\xab\x27', orig[prog + 0x772:prog + 0x77C], re.S), \
        'M%02d: text pointer setup not found' % br['m']
    if not br['en']: continue
    where = 'briefing M%02d' % br['m']
    if len(br['en']) > br['lines']:
        raise SystemExit('%s: %d lines > %d' % (where, len(br['en']), br['lines']))
    enc = [b'' if l.strip() == '.' else enc_line(l.upper(), where, max_line=28) for l in br['en']]
    data = b'\xff\xff'.join(enc) + b'\xff\xfe'
    if len(data) > br['bytes']:
        raise SystemExit('%s: %d bytes > %d available' % (where, len(data), br['bytes']))
    d[br['off']:br['off'] + br['bytes']] = data + bytes(br['bytes'] - len(data))
    nbrief += 1
note('briefings: %d translated' % nbrief)

# ------------------------------------------------------------------ code + font
o, code, sym = asm(open(os.path.join(ROOT, 'asm', 'hook_dialogue.asm')).read())
RES = 0x1000 - 0x4000            # resident program: track 0x1000 = $4000
assert orig[RES + o:RES + o + len(code)] == bytes(len(code)), 'hook area not free'
for _o, _c in ((o, code),):
    assert 0x5E50 <= _o and _o + len(_c) <= 0x6000, 'hook overlaps game variables at $5E3D-$5E4F'
d[RES + o:RES + o + len(code)] = code
assert orig[RES + 0x51BC:RES + 0x51BF] == b'\x20\x60\xe0'
d[RES + 0x51BC:RES + 0x51BF] = bytes([0x20, sym['hook'] & 0xFF, sym['hook'] >> 8])
font = build_font()
assert orig[FONT_TRACK_OFF:FONT_TRACK_OFF + len(font)] == bytes(len(font)), 'font area not free'
d[FONT_TRACK_OFF:FONT_TRACK_OFF + len(font)] = font
ob, bcode, bsym = asm(open(os.path.join(ROOT, 'asm', 'hook_briefing.asm')).read())
assert ob >= o + len(code) and ob + len(bcode) <= 0x6000
assert orig[RES + ob:RES + ob + len(bcode)] == bytes(len(bcode)), 'briefing hook area not free'
assert 0x5E50 <= ob and ob + len(bcode) <= 0x6000 and (ob >= o + len(code) or ob + len(bcode) <= o), 'briefing hook placement'
d[RES + ob:RES + ob + len(bcode)] = bcode
assert orig[RES + 0x4039:RES + 0x403C] == b'\x20\xe5\x42'
d[RES + 0x4039:RES + 0x403C] = bytes([0x20, bsym['bootfont'] & 0xFF, bsym['bootfont'] >> 8])
nb = 0
for br in load_briefings(os.path.join(ROOT, 'translation', 'briefings.txt')):
    j_ = br['off'] - BRIEF_PROG_OFF + BRIEF_JSR
    d[j_:j_ + 3] = bytes([0x20, bsym['bhook'] & 0xFF, bsym['bhook'] >> 8]); nb += 1
note('briefing hook: %d bytes at $%04X, boot font loader at $4039, %d briefing programs patched'
     % (len(bcode), ob, nb))


# ------------------------------------------------------------------ staff credits (ending program, entry 62)
def apply_credits(path):
    CS, CE, CJSR = 0x443DFC, 0x444468, 0x444FF5     # text start, end (after FFFE), JSR $E060 in the glyph loop
    assert orig[CE - 2:CE] == b'\xff\xfe' and orig[CJSR:CJSR + 3] == b'\x20\x60\xe0', 'credits layout'
    lines = []
    for ln in open(path, encoding='utf-8'):
        ln = ln.rstrip('\n')
        if not ln or ln.startswith('#'): continue
        txt = ln.split('|', 1)[1]
        if txt.strip() == '.': txt = ''
        txt = txt.rstrip().upper()
        if len(txt) > 30: raise SystemExit('credits: line longer than 30: %r' % txt)
        if any(not (0x20 <= ord(c) <= 0x5E) for c in txt): raise SystemExit('credits: bad char in %r' % txt)
        lines.append(txt)
    if len(lines) != 87: raise SystemExit('credits: %d lines, need exactly 87' % len(lines))
    blob = b''.join((l + ' ' * (len(l) % 2)).encode('ascii') + b'\xff\xff' for l in lines) + b'\xff\xfe'
    if len(blob) > CE - CS: raise SystemExit('credits: %d bytes > %d' % (len(blob), CE - CS))
    d[CS:CE] = blob + bytes(CE - CS - len(blob))
    d[CJSR:CJSR + 3] = bytes([0x20, bsym['bhook'] & 0xFF, bsym['bhook'] >> 8])
    note('credits: %d lines, %d/%d bytes, glyph call -> bhook' % (len(lines), len(blob), CE - CS))


apply_credits(os.path.join(ROOT, 'translation', 'credits.txt'))
import subs
for _r in subs.apply(d, orig): note('subtitles: ' + _r)
import disclaimer                            # boot disclaimer screen before the intro
note(disclaimer.apply(d, orig, bsym))
if os.environ.get('ELS_TEST_CREDITS'):     # TEST ONLY: program-table entry 1 (Mission 1) loads the ending instead
    T = RES + 0x5481
    d[T:T + 8] = d[T + 61 * 8:T + 62 * 8]
    note('*** TEST BUILD: new game jumps to the staff credits ***')
note('hook: %d bytes at $%04X, JSR patched at $51BC; font: %d bytes at track 0x%X ($BA10)'
     % (len(code), o, len(font), FONT_TRACK_OFF))

open(os.path.join(out_dir, 'track02_user_en.bin'), 'wb').write(d)

# ------------------------------------------------------------------ write image
T = []
for i in range(256):
    e = i
    for _ in range(8): e = (e >> 1) ^ (0xD8018001 if e & 1 else 0)
    T.append(e)
def edc(b):
    e = 0
    for v in b: e = (e >> 8) ^ T[(e ^ v) & 255]
    return e

changed = [s for s in range(len(d) // 2048) if d[s * 2048:(s + 1) * 2048] != orig[s * 2048:(s + 1) * 2048]]
NAME = 'ELS_EN'
iso_out = os.path.join(out_dir, NAME + '.iso')
if not os.path.exists(iso_out) or os.path.getsize(iso_out) != os.path.getsize(SRC_ISO):
    import shutil; shutil.copyfile(SRC_ISO, iso_out)
else:   # refresh from original for sectors in the data track (cheap: rewrite whole track 02 region)
    pass
with open(SRC_ISO, 'rb') as src, open(iso_out, 'r+b') as f:
    # restore every data-track sector from the original first (so rebuilds are idempotent)
    src.seek(TRACK2_LBA * 2352); f.seek(TRACK2_LBA * 2352)
    f.write(src.read(len(d) // 2048 * 2352))
    for s in changed:
        f.seek((TRACK2_LBA + s) * 2352); sec = bytearray(f.read(2352))
        assert sec[0:12] == b'\x00' + b'\xff' * 10 + b'\x00' and sec[15] == 1
        sec[16:2064] = d[s * 2048:(s + 1) * 2048]
        sec[2064:2068] = edc(sec[:2064]).to_bytes(4, 'little')
        sec[2068:2076] = bytes(8)
        sec[2076:] = mode1_ecc(sec)
        f.seek((TRACK2_LBA + s) * 2352); f.write(sec)
cue = open(SRC_CUE, encoding='latin-1').read().splitlines()
cue[0] = 'FILE "%s.iso" BINARY' % NAME
open(os.path.join(out_dir, NAME + '.cue'), 'w').write('\n'.join(cue) + '\n')
note('image: %d sectors rewritten -> %s' % (len(changed), iso_out))
open(os.path.join(out_dir, 'build.log'), 'w').write('\n'.join(log) + '\n')
