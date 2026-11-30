#!/usr/bin/env python3
"""Tiny two-pass HuC6280 assembler (subset) built on dis6280's opcode table.
Syntax per line:  [label:] MNEMONIC operand   ; comment
  .org $XXXX        set address
  .equ NAME value   constant
  .db b1,b2,...     bytes
Operands: #imm  #<expr #>expr  $zp  $abs  ($zp)  ($zp),Y  ($zp,X)  $zp,X  $abs,X  $abs,Y  label  A
Values: $hex, decimal, or NAME; '+'/'-' simple expressions allowed.
Usage: asm(text) -> (org, bytes, symbols)"""
import re, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dis6280 import M, SIZE

OPC = {(mn, mode): c for c, (mn, mode) in M.items()}


def val(expr, sym):
    expr = expr.strip()
    lo = hi = False
    if expr.startswith('<'): lo = True; expr = expr[1:]
    elif expr.startswith('>'): hi = True; expr = expr[1:]
    total = 0
    for sign, term in re.findall(r'([+-]?)\s*([^+-]+)', expr):
        term = term.strip()
        if term.startswith('$'): v = int(term[1:], 16)
        elif re.fullmatch(r'\d+', term): v = int(term)
        elif term in sym: v = sym[term]
        else: raise KeyError(term)
        total += -v if sign == '-' else v
    if lo: total &= 0xFF
    if hi: total = (total >> 8) & 0xFF
    return total


def parse_operand(op, sym, mn):
    op = op.strip()
    if not op: return 'imp', None
    if op.upper() == 'A': return 'acc', None
    if op.startswith('#'): return 'imm', op[1:]
    m = re.fullmatch(r'\((.+)\),\s*[Yy]', op)
    if m: return 'izy', m.group(1)
    m = re.fullmatch(r'\((.+),\s*[Xx]\)', op)
    if m: return ('iax' if mn == 'JMP' else 'izx'), m.group(1)
    m = re.fullmatch(r'\((.+)\)', op)
    if m: return ('ind' if mn == 'JMP' else 'izp'), m.group(1)
    m = re.fullmatch(r'(.+),\s*([XxYy])', op)
    if m: return ('x' if m.group(2) in 'Xx' else 'y'), m.group(1)
    return 'addr', op


def asm(text, org=0):
    lines = []
    for raw in text.splitlines():
        line = raw.split(';')[0].rstrip()
        if not line.strip(): continue
        lines.append(line)
    sym = {}
    for pas in (1, 2):
        pc = org; out = bytearray(); start = None
        for line in lines:
            m = re.match(r'\s*([A-Za-z_]\w*):(.*)', line)
            if m:
                if pas == 1: sym[m.group(1)] = pc
                line = m.group(2)
            parts = line.strip().split(None, 1)
            if not parts: continue
            mn = parts[0].upper(); op = parts[1] if len(parts) > 1 else ''
            if mn == '.ORG':
                pc = val(op, sym); start = pc if start is None else start; continue
            if mn == '.EQU':
                n, v = op.split(None, 1); sym[n] = val(v, sym); continue
            if start is None: start = pc
            if mn == '.DB':
                bs = [val(x, sym) & 0xFF for x in op.split(',')]
                out += bytes(bs); pc += len(bs); continue
            if mn in ('TII', 'TDD', 'TIN', 'TIA', 'TAI'):       # block transfer: src,dst,len
                try:
                    vs = [val(x, sym) for x in op.split(',')]
                except KeyError:
                    if pas == 2: raise
                    vs = [0, 0, 0]
                out.append(OPC[(mn, 'blk')])
                for x in vs: out += bytes([x & 0xFF, (x >> 8) & 0xFF])
                pc += 7; continue
            mode, expr = parse_operand(op, sym, mn)
            try:
                v = val(expr, sym) if expr is not None else None
            except KeyError:
                if pas == 2: raise
                v = 0xFFFF
            if mode in ('x', 'y', 'addr'):
                if mn in ('BPL', 'BMI', 'BVC', 'BVS', 'BCC', 'BCS', 'BNE', 'BEQ', 'BRA', 'BSR'):
                    mode = 'rel'
                else:
                    zp = v is not None and v < 0x100 and (mn, {'x': 'zpx', 'y': 'zpy', 'addr': 'zp'}[mode]) in OPC \
                        and not re.fullmatch(r'\$[0-9A-Fa-f]{4}', expr.strip())   # $00xx written with 4 digits = absolute
                    mode = {'x': 'zpx' if zp else 'abx', 'y': 'zpy' if zp else 'aby', 'addr': 'zp' if zp else 'abs'}[mode]
            key = (mn, mode)
            if key not in OPC: raise ValueError('bad instruction: %s %s (%s)' % (mn, op, mode))
            c = OPC[key]; n = SIZE[mode]
            if mode == 'rel':
                off = v - (pc + 2)
                if pas == 2 and not -128 <= off <= 127: raise ValueError('branch out of range: ' + line)
                out += bytes([c, off & 0xFF])
            elif n == 1: out.append(c)
            elif n == 2: out += bytes([c, v & 0xFF])
            elif n == 3: out += bytes([c, v & 0xFF, (v >> 8) & 0xFF])
            pc += n
    return start, bytes(out), sym


if __name__ == '__main__':
    o, b, s = asm(open(sys.argv[1]).read())
    print('org $%04X, %d bytes' % (o, len(b))); print(b.hex(' '))
    for k, v in sorted(s.items(), key=lambda x: x[1]): print('  %-10s $%04X' % (k, v))
