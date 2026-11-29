#!/usr/bin/env python3
"""Minimal HuC6280 disassembler.
usage: dis6280.py FILE FILE_OFFSET CPU_ADDR [COUNT_BYTES]
   or import: disasm(buf, off, addr, n) -> list of (addr, bytes, text)"""
import sys

M = {}  # opcode -> (mnemonic, mode)
def op(code, mn, mode): M[code] = (mn, mode)

# modes: imp acc imm zp zpx zpy abs abx aby ind izx izy izp iax rel zrel(bbr) blk(tii..) tst_*
_std = {  # 6502/65C02 ALU group
    'ORA': 0x00, 'AND': 0x20, 'EOR': 0x40, 'ADC': 0x60, 'STA': 0x80, 'LDA': 0xA0, 'CMP': 0xC0, 'SBC': 0xE0}
for mn, b in _std.items():
    op(b | 0x01, mn, 'izx'); op(b | 0x05, mn, 'zp'); op(b | 0x0D, mn, 'abs'); op(b | 0x11, mn, 'izy')
    op(b | 0x12, mn, 'izp'); op(b | 0x15, mn, 'zpx'); op(b | 0x19, mn, 'aby'); op(b | 0x1D, mn, 'abx')
    if mn != 'STA': op(b | 0x09, mn, 'imm')
for mn, b in {'ASL': 0x00, 'ROL': 0x20, 'LSR': 0x40, 'ROR': 0x60}.items():
    op(b | 0x06, mn, 'zp'); op(b | 0x0A, mn, 'acc'); op(b | 0x0E, mn, 'abs'); op(b | 0x16, mn, 'zpx'); op(b | 0x1E, mn, 'abx')
for c, mn in {0x10: 'BPL', 0x30: 'BMI', 0x50: 'BVC', 0x70: 'BVS', 0x90: 'BCC', 0xB0: 'BCS', 0xD0: 'BNE', 0xF0: 'BEQ',
              0x80: 'BRA', 0x44: 'BSR'}.items(): op(c, mn, 'rel')
imp = {0x00: 'BRK', 0x08: 'PHP', 0x18: 'CLC', 0x28: 'PLP', 0x38: 'SEC', 0x40: 'RTI', 0x48: 'PHA', 0x58: 'CLI', 0x60: 'RTS',
       0x68: 'PLA', 0x78: 'SEI', 0x88: 'DEY', 0x8A: 'TXA', 0x98: 'TYA', 0x9A: 'TXS', 0xA8: 'TAY', 0xAA: 'TAX', 0xB8: 'CLV',
       0xBA: 'TSX', 0xC8: 'INY', 0xCA: 'DEX', 0xD8: 'CLD', 0xE8: 'INX', 0xEA: 'NOP', 0xF8: 'SED', 0x5A: 'PHY', 0x7A: 'PLY',
       0xDA: 'PHX', 0xFA: 'PLX', 0x02: 'SXY', 0x22: 'SAX', 0x42: 'SAY', 0x62: 'CLA', 0x82: 'CLX', 0xC2: 'CLY', 0x54: 'CSL',
       0xD4: 'CSH', 0xF4: 'SET'}
for c, mn in imp.items(): op(c, mn, 'imp')
op(0x1A, 'INC', 'acc'); op(0x3A, 'DEC', 'acc')
op(0x20, 'JSR', 'abs'); op(0x4C, 'JMP', 'abs'); op(0x6C, 'JMP', 'ind'); op(0x7C, 'JMP', 'iax')
for c, mn, mode in [(0xA2, 'LDX', 'imm'), (0xA6, 'LDX', 'zp'), (0xAE, 'LDX', 'abs'), (0xB6, 'LDX', 'zpy'), (0xBE, 'LDX', 'aby'),
                    (0xA0, 'LDY', 'imm'), (0xA4, 'LDY', 'zp'), (0xAC, 'LDY', 'abs'), (0xB4, 'LDY', 'zpx'), (0xBC, 'LDY', 'abx'),
                    (0x86, 'STX', 'zp'), (0x8E, 'STX', 'abs'), (0x96, 'STX', 'zpy'), (0x84, 'STY', 'zp'), (0x8C, 'STY', 'abs'),
                    (0x94, 'STY', 'zpx'), (0x64, 'STZ', 'zp'), (0x74, 'STZ', 'zpx'), (0x9C, 'STZ', 'abs'), (0x9E, 'STZ', 'abx'),
                    (0xE0, 'CPX', 'imm'), (0xE4, 'CPX', 'zp'), (0xEC, 'CPX', 'abs'), (0xC0, 'CPY', 'imm'), (0xC4, 'CPY', 'zp'),
                    (0xCC, 'CPY', 'abs'), (0x24, 'BIT', 'zp'), (0x2C, 'BIT', 'abs'), (0x34, 'BIT', 'zpx'), (0x3C, 'BIT', 'abx'),
                    (0x89, 'BIT', 'imm'), (0xE6, 'INC', 'zp'), (0xEE, 'INC', 'abs'), (0xF6, 'INC', 'zpx'), (0xFE, 'INC', 'abx'),
                    (0xC6, 'DEC', 'zp'), (0xCE, 'DEC', 'abs'), (0xD6, 'DEC', 'zpx'), (0xDE, 'DEC', 'abx'),
                    (0x04, 'TSB', 'zp'), (0x0C, 'TSB', 'abs'), (0x14, 'TRB', 'zp'), (0x1C, 'TRB', 'abs'),
                    (0x03, 'ST0', 'imm'), (0x13, 'ST1', 'imm'), (0x23, 'ST2', 'imm'), (0x53, 'TAM', 'imm'), (0x43, 'TMA', 'imm'),
                    (0x83, 'TST', 'tzp'), (0xA3, 'TST', 'tzx'), (0x93, 'TST', 'tab'), (0xB3, 'TST', 'tax'),
                    (0x73, 'TII', 'blk'), (0xC3, 'TDD', 'blk'), (0xD3, 'TIN', 'blk'), (0xE3, 'TIA', 'blk'), (0xF3, 'TAI', 'blk')]:
    op(c, mn, mode)
for i in range(8):
    op(0x07 | i << 4, 'RMB%d' % i, 'zp'); op(0x87 | i << 4, 'SMB%d' % i, 'zp')
    op(0x0F | i << 4, 'BBR%d' % i, 'zrel'); op(0x8F | i << 4, 'BBS%d' % i, 'zrel')

SIZE = {'imp': 1, 'acc': 1, 'imm': 2, 'zp': 2, 'zpx': 2, 'zpy': 2, 'izx': 2, 'izy': 2, 'izp': 2, 'rel': 2,
        'abs': 3, 'abx': 3, 'aby': 3, 'ind': 3, 'iax': 3, 'zrel': 3, 'tzp': 3, 'tzx': 3, 'tab': 4, 'tax': 4, 'blk': 7}


def fmt(mn, mode, b, pc):
    w = lambda i: b[i] | b[i + 1] << 8
    if mode in ('imp',): return mn
    if mode == 'acc': return mn + ' A'
    if mode == 'imm': return '%s #$%02X' % (mn, b[1])
    if mode == 'zp': return '%s $%02X' % (mn, b[1])
    if mode == 'zpx': return '%s $%02X,X' % (mn, b[1])
    if mode == 'zpy': return '%s $%02X,Y' % (mn, b[1])
    if mode == 'izx': return '%s ($%02X,X)' % (mn, b[1])
    if mode == 'izy': return '%s ($%02X),Y' % (mn, b[1])
    if mode == 'izp': return '%s ($%02X)' % (mn, b[1])
    if mode == 'abs': return '%s $%04X' % (mn, w(1))
    if mode == 'abx': return '%s $%04X,X' % (mn, w(1))
    if mode == 'aby': return '%s $%04X,Y' % (mn, w(1))
    if mode == 'ind': return '%s ($%04X)' % (mn, w(1))
    if mode == 'iax': return '%s ($%04X,X)' % (mn, w(1))
    if mode == 'rel': return '%s $%04X' % (mn, (pc + 2 + (b[1] - 256 if b[1] > 127 else b[1])) & 0xFFFF)
    if mode == 'zrel': return '%s $%02X,$%04X' % (mn, b[1], (pc + 3 + (b[2] - 256 if b[2] > 127 else b[2])) & 0xFFFF)
    if mode == 'tzp': return '%s #$%02X,$%02X' % (mn, b[1], b[2])
    if mode == 'tzx': return '%s #$%02X,$%02X,X' % (mn, b[1], b[2])
    if mode == 'tab': return '%s #$%02X,$%04X' % (mn, b[1], w(2))
    if mode == 'tax': return '%s #$%02X,$%04X,X' % (mn, b[1], w(2))
    if mode == 'blk': return '%s $%04X,$%04X,$%04X' % (mn, w(1), w(3), w(5))


def disasm(buf, off, addr, n):
    out = []; i = off; pc = addr
    while i < off + n and i < len(buf):
        c = buf[i]
        if c not in M:
            out.append((pc, buf[i:i + 1], '.db $%02X' % c)); i += 1; pc += 1; continue
        mn, mode = M[c]; s = SIZE[mode]
        b = buf[i:i + s]
        if len(b) < s: break
        out.append((pc, b, fmt(mn, mode, b, pc))); i += s; pc += s
    return out


if __name__ == '__main__':
    buf = open(sys.argv[1], 'rb').read()
    off = int(sys.argv[2], 0); addr = int(sys.argv[3], 0); n = int(sys.argv[4], 0) if len(sys.argv) > 4 else 0x100
    for pc, b, t in disasm(buf, off, addr, n):
        print('%06X  %04X  %-22s %s' % (off + (pc - addr), pc, b.hex(' '), t))
