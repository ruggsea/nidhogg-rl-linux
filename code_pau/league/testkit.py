"""Shared offline helpers for league/*_test.py (line-cap check and record blob builder)."""
import struct

from league import fsm


def assert_line_cap(tc, module, limit=300):
    with open(module.__file__) as fh:
        tc.assertLessEqual(len(fh.read().splitlines()), limit)


def make_rec(rid, typ, spr=100, face=1.0, x=937.0, y=192.0):
    b = bytearray(fsm.REC)
    struct.pack_into("<I", b, 0x04, fsm.LIVE_DW1)
    struct.pack_into("<III", b, 0xB4, rid, typ, spr)
    struct.pack_into("<fff", b, 0xD8, face, 0.0, 0.0)
    struct.pack_into("<ff", b, 0xEC, x, y)
    return bytes(b)
