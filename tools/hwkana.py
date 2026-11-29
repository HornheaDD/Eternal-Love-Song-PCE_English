#!/usr/bin/env python3
"""Decoder for the game's 8-char status-name fields: ASCII + half-width katakana (A1-DF) + voiced kana 80-98."""
V = 'ガギグゲゴザジズゼゾダヂヅデドバビブベボパピプペポ'
def ch(c):
    if 0x80 <= c <= 0x98: return V[c - 0x80]
    if 0xA1 <= c <= 0xDF: return bytes([c]).decode('cp932')
    if 0x20 <= c < 0x7F: return chr(c)
    return '{%02X}' % c
def dec(b): return ''.join(ch(c) for c in b)
