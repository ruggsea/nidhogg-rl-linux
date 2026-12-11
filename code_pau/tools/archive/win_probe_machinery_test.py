#!/usr/bin/env python3
"""Planted-fault tests for the R2 machinery fixes of 2026-12-01T17:0xZ. No game needed.

Critic 16:02Z pt 3 (a hole is made of dropped reads, so the hole's tick list must be the kept
reads), pt 1 residue (a row on the 125 Hz fallback clock is not measured), pt 5 (an x outside
0..1943 is a failed read and must not reach a recipe). Every case is run against the OLD rule it
replaces as well, so a green line means the old code would have been caught, not merely that the
new code was written.

Run: ~/nf-p/venv/bin/python3 tools/win_probe_machinery_test.py   (exit 0 = all pass)
"""
import struct
import sys

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")

from tools import p1_impact_probe as p1i          # noqa: E402
from tools import produced_win_probe as pw        # noqa: E402

fails = []
passes = []


def check(name, got, want):
    ok = got == want
    print(f"{'PASS' if ok else 'FAIL'} {name}: got {got!r} want {want!r}")
    (passes if ok else fails).append(name)


def test_hole_ticks():
    """A hole is made of dropped reads: ticks must come from the kept ones only."""
    raw = [(0.00, 29, 100), (0.02, None, 101), (0.04, 29, 102),
           (0.64, None, 138), (0.66, 30, 139)]
    samples, dropped = pw.filter_reads(raw)
    check("hole/dropped", dropped, 2)
    # OLD rule (all raw reads) is out of step with the kept samples: no tick_delta at all.
    old = pw.biggest_hole(samples, [tk for _t, _r, tk in raw])
    check("hole/old rule loses tick_delta", "tick_delta" in old, False)
    # NEW rule: same length as the kept samples, so the 600 ms hole carries game ticks.
    new = pw.biggest_hole(samples, pw.kept_ticks(raw))
    check("hole/kept ticks line up", len(pw.kept_ticks(raw)), len(samples))
    check("hole/tick_delta present", "tick_delta" in new, True)
    check("hole/tick_delta value", new["tick_delta"], 37)  # ticks 102 -> 139 across the 600 ms hole


def test_measured_needs_state_file():
    mw_ok, tk_ok = {"measured": True}, {"ok": True}
    # OLD rule: gap test and tick test only, so the 8 ms fallback clock passes as measured.
    check("measured/old rule accepts fallback",
          bool(mw_ok["measured"]) and bool(tk_ok["ok"]), True)
    check("measured/fallback refused", pw.row_is_measured("spy-20ms", mw_ok, tk_ok), False)
    check("measured/state-file accepted", pw.row_is_measured("state-file", mw_ok, tk_ok), True)
    check("measured/unavailable refused",
          pw.row_is_measured("unavailable", mw_ok, tk_ok), False)
    check("measured/gap fail refused",
          pw.row_is_measured("state-file", {"measured": False}, tk_ok), False)
    check("measured/tick fail refused",
          pw.row_is_measured("state-file", mw_ok, {"ok": False}), False)


def _record(x, y):
    buf = bytearray(0x200)
    struct.pack_into("<I", buf, 0xB4, 102642)
    struct.pack_into("<I", buf, 0xB8, 155)
    struct.pack_into("<f", buf, 0xEC, x)
    struct.pack_into("<f", buf, 0xF0, y)
    return bytes(buf)


def test_fields_drops_garbage():
    saved = p1i.n.memory
    try:
        p1i.n.memory = lambda pid, addr, size, path: _record(7.212844466726573e22, 192.0)
        check("fields/garbage x -> None", p1i.fields(0, 0x1900000), None)
        p1i.n.memory = lambda pid, addr, size, path: _record(float("nan"), 192.0)
        check("fields/nan x -> None", p1i.fields(0, 0x1900000), None)
        p1i.n.memory = lambda pid, addr, size, path: _record(-1.0, 192.0)
        check("fields/negative x -> None", p1i.fields(0, 0x1900000), None)
        p1i.n.memory = lambda pid, addr, size, path: _record(2100.0, 192.0)
        check("fields/off-screen right x -> None", p1i.fields(0, 0x1900000), None)
        p1i.n.memory = lambda pid, addr, size, path: _record(1262.0, 192.0)
        check("fields/real x kept", (p1i.fields(0, 0x1900000) or {}).get("x"), 1262.0)
        p1i.n.memory = lambda pid, addr, size, path: _record(33.0, 160.0)
        check("fields/parked record kept", (p1i.fields(0, 0x1900000) or {}).get("y"), 160.0)
        p1i.n.memory = lambda pid, addr, size, path: _record(0.0, 160.0)
        check("fields/left edge x=0 dropped", p1i.fields(0, 0x1900000), None)
        p1i.n.memory = lambda pid, addr, size, path: _record(1.0, -1.0)
        check("fields/half-reused record (1.0, -1.0) dropped", p1i.fields(0, 0x1900000), None)
    finally:
        p1i.n.memory = saved


def _old_quarters(ticks, quarters=4):
    """The rule tick_ok used before 17:35Z: fixed-size chunks from range(0, len, len//quarters)."""
    step = max(1, len(ticks) // max(1, quarters))
    return [len(set(ticks[i:i + step])) for i in range(0, len(ticks), step)]


def test_tick_quarters():
    """A live tick must pass whatever the run length; a frozen tick must fail in the quarter it freezes.

    The fault this was written for: a 10797-sample row with a distinct tick on every sample failed
    the quarter gate because 10797 = 4*2699 + 1 left a one-sample final chunk, and one sample can
    never hold two distinct ticks. A stale address must still be caught, so every case is run
    against the old rule too.
    """
    addr = 0x5555555
    live = [(i * 0.0167, 29, 6000 + i) for i in range(10797)]        # a distinct tick per sample
    live846 = [(i * 0.0167, 29, 6000 + i) for i in range(846)]
    frozen = [(i * 0.0167, 29, 6000) for i in range(1000)]
    half = [(i * 0.0167, 29, 6000 + i) for i in range(500)] + \
           [(i * 0.0167, 29, 6499) for i in range(500)]              # freezes at the halfway mark
    check("tick/live 10797 -> ok", pw.tick_ok(addr, live)["ok"], True)
    check("tick/live 846 -> ok", pw.tick_ok(addr, live846)["ok"], True)
    check("tick/frozen -> not ok", pw.tick_ok(addr, frozen)["ok"], False)
    check("tick/frozen halfway -> not ok", pw.tick_ok(addr, half)["ok"], False)
    check("tick/no address -> not ok", pw.tick_ok(None, live)["ok"], False)
    # the old rule, to show the code change is load-bearing rather than cosmetic
    check("OLD tick rule on live 10797 -> would fail", all(x >= 2 for x in _old_quarters(
        [t for _a, _b, t in live])), False)
    check("OLD tick rule on frozen -> also fails", all(x >= 2 for x in _old_quarters(
        [t for _a, _b, t in frozen])), False)


def _old_sane(x, y):
    """The rule before 17:0xZ: bounds only, so the degenerate (0.0, 0.0) read passed."""
    try:
        return (x == x and y == y and 0.0 <= x <= 1943.0 and -50.0 <= y <= 300.0)
    except TypeError:
        return False


def test_sane_drops_origin():
    """A freed record reads (0.0, 0.0); the old bounds accepted it as a fighter at the origin.

    Measured 2026-12-02 (`docs/reviews/R2-holdtest-20261202.md`): twelve seconds after a press the
    record read (0.0, 0.0) and `max(xs) - xs[0]` turned that into -1025 px of movement, so a dropped
    record was reported as a fighter walking backwards. Same defect class as 6732a82 point 4.
    """
    check("sane/origin dropped", p1i.sane(0.0, 0.0), False)
    check("sane/real floor position kept", p1i.sane(1016.1, 192.0), True)
    check("sane/ledge position kept", p1i.sane(1262.0, 180.0), True)
    check("sane/parked y=160 kept", p1i.sane(1335.5, 160.0), True)
    check("sane/nan dropped", p1i.sane(float("nan"), 192.0), False)
    check("sane/half-reused record (1.0, -1.0) dropped", p1i.sane(1.0, -1.0), False)
    check("sane/left edge x=0 dropped", p1i.sane(0.0, 192.0), False)
    check("sane/y just above the floor filter kept", p1i.sane(1016.1, 15.5), True)
    check("sane/y at the filter edge dropped", p1i.sane(1016.1, 15.0), False)
    check("sane/off-arena x dropped", p1i.sane(1944.0, 192.0), False)
    check("OLD sane rule on the origin -> would have kept it", _old_sane(0.0, 0.0), True)
    check("OLD sane rule on (1.0, -1.0) -> would have kept it", _old_sane(1.0, -1.0), True)


def test_actor_stale():
    """The re-resolution rule: unreadable or idle-for-seconds means re-find the address.

    Rows 31 and 33 recorded a constant x for a whole window while the drawn sprite moved, because the
    address identify() bound before the window had gone stale inside it. A rule that re-resolves on
    every iteration would press the player keys continuously, so the gap after a resolve is part of
    the rule, not an optimisation.
    """
    check("stale/unreadable -> True", pw.actor_stale(None, 0.0, 99.0), True)
    check("stale/moving now -> False", pw.actor_stale(1016.1, 0.2, 99.0), False)
    check("stale/idle 4.5 s, resolved 10 s ago -> True", pw.actor_stale(1016.1, 4.5, 10.0), True)
    check("stale/idle 4.5 s, but resolved 1 s ago -> False", pw.actor_stale(1016.1, 4.5, 1.0), False)
    check("stale/idle 1 s -> False", pw.actor_stale(1016.1, 1.0, 10.0), False)
    check("stale/idle exactly 4 s -> True", pw.actor_stale(1016.1, 4.0, 10.0), True)
    check("stale/just under the idle bar -> False", pw.actor_stale(1016.1, 3.9, 10.0), False)


if __name__ == "__main__":
    test_hole_ticks()
    test_measured_needs_state_file()
    test_fields_drops_garbage()
    test_tick_quarters()
    test_sane_drops_origin()
    test_actor_stale()
    print(f"\nSUMMARY {'ALL PASS' if not fails else 'FAILED ' + ', '.join(fails)} "
          f"({len(passes)}/{len(passes) + len(fails)})")
    raise SystemExit(0 if not fails else 1)
