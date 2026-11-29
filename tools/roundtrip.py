#!/usr/bin/env python3
"""Verify script/dump.json is lossless: re-encode every block and loose entry and compare to the original."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = open(os.path.join(ROOT, 'orig', 'track02_user.bin'), 'rb').read()
j = json.load(open(os.path.join(ROOT, 'script', 'dump.json'), encoding='utf-8'))
TOK = re.compile(r'\{([0-9A-F]{2})\}|(\n)|(.)', re.S)


def enc(text):
    out = bytearray()
    for raw, nl, c in TOK.findall(text):
        if raw: out.append(int(raw, 16))
        elif nl: out += b'\xff\x00'
        else: out += c.encode('cp932')
    return bytes(out)


bad = 0; nbytes = 0
for b in j['blocks']:
    out = bytearray()
    for m in b['msgs']:
        if m['hdr']: out += bytes.fromhex(m['hdr'])
        out += enc(m['text']) + b'\xff\xff'
    ok = bytes(out) == d[b['start']:b['end']]
    nbytes += len(out)
    if not ok: bad += 1; print('BLOCK MISMATCH', b['file'])
for e in j['entries']:
    out = bytearray()
    for k, line in enumerate(e['lines']):
        out += enc(line)
        out += b'\xff\xff' if k < len(e['lines']) - 1 else bytes.fromhex(e['term'])
    ok = bytes(out) == d[e['off']:e['end'] + 2]
    nbytes += len(out)
    if not ok: bad += 1; print('ENTRY MISMATCH @0x%X' % e['off'])
print('%d blocks + %d entries re-encoded (%d bytes): %s'
      % (len(j['blocks']), len(j['entries']), nbytes, 'ALL IDENTICAL' if not bad else '%d mismatches' % bad))
sys.exit(1 if bad else 0)
