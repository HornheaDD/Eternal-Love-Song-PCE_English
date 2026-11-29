#!/usr/bin/env python3
"""Create / refresh translation files for message blocks, pre-filling from the translation memory
(every translation already present in translation/*.txt, keyed by identical Japanese text).

  prep.py NN [NN ...]   -> writes translation/<block file> for those block numbers (01..30)
  prep.py --todo NN     -> prints the untranslated messages of block NN with context
"""
import json, os, re, sys, glob
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
dump = json.load(open(os.path.join(ROOT, 'script', 'dump.json'), encoding='utf-8'))
TDIR = os.path.join(ROOT, 'translation')

SPEAKERS = {}   # speaker ids are per-mission unit slots (looked up via unit tables) - identify from context

HEADER = """# {name} — English translation
# Format: <index> [header] Japanese  /  "= " English on the next line.  (spk = speaker hint)
# Limits: 22 characters per line, 3 lines per page (\\n = new line), and at most 29 cells per page
# (a cell = 2 characters; odd-length lines round up). Story pages may continue with \\p; barks must fit one page.
# Message <000> is the victory-conditions window: max 20 characters per line, 29 cells total.
# An empty "= " keeps the Japanese.

"""


def esc(t): return t.replace('\n', '\\n')


def parse(path):
    """-> {index: (jp_escaped, english)}"""
    out = {}; cur = None; jp = None
    for line in open(path, encoding='utf-8'):
        line = line.rstrip('\n')
        m = re.match(r'<(\d+)> \[[^\]]*\](?: \{[^}]*\})? (.*)$', line)
        if m: cur = int(m.group(1)); jp = m.group(2); continue
        if cur is not None and (line.startswith('= ') or line == '='):
            out[cur] = (jp, line[2:].strip() if line.startswith('= ') else ''); cur = None
    return out


def memory(exclude=None):
    tm = {}
    for p in sorted(glob.glob(os.path.join(TDIR, '*.txt'))):
        if exclude and os.path.basename(p) == exclude: continue
        for k, (jp, en) in parse(p).items():
            if en: tm.setdefault(jp, en)
    return tm


def write_block(b):
    path = os.path.join(TDIR, b['file'])
    existing = parse(path) if os.path.exists(path) else {}
    tm = memory(exclude=b['file'])
    lines = [HEADER.format(name=b['file'][:-4])]
    filled = 0
    for k, m in enumerate(b['msgs']):
        jp = esc(m['text']); h = m['hdr'].upper() if m['hdr'] else '----'
        en = existing.get(k, (None, ''))[1] or tm.get(jp, '')
        filled += bool(en)
        spk = SPEAKERS.get(h[2:], '') if m['hdr'] else ''
        lines.append('<%03d> [%s]%s %s\n= %s\n\n' % (k, h, ' {%s}' % spk if spk else '', jp, en))
    open(path, 'w', encoding='utf-8').write(''.join(lines))
    print('%s: %d/%d filled' % (b['file'], filled, len(b['msgs'])))


def block(n): return dump['blocks'][int(n) - 1]


if __name__ == '__main__':
    if sys.argv[1] == '--todo':
        b = block(sys.argv[2]); tr = parse(os.path.join(TDIR, b['file']))
        for k, m in enumerate(b['msgs']):
            en = tr.get(k, ('', ''))[1]
            h = m['hdr'].upper() if m['hdr'] else '----'
            mark = '   ' if en else 'TODO'
            print('%s <%03d> [%s] %s%s' % (mark, k, h, esc(m['text']), ('  =  ' + en) if en else ''))
    else:
        for n in sys.argv[1:]:
            if int(n) == 13: continue   # unused fragment (never loaded), see README
            write_block(block(n))
