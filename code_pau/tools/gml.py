#!/usr/bin/env python3
"""GML by-name route probes: one entry, three behaviours.

Old script -> subcommand (same measurement, same defaults, same printed lines):

  tools/gml_name_probe.py  -> python -m tools.gml name [PID]
  tools/gml_hash_probe.py  -> python -m tools.gml hash [PID]
  tools/gml_slot_probe.py  -> python -m tools.gml slot [PID]

    name   Do the game's GML variable names exist in this Linux build's memory? Scans every heap
           >= 1 MB for the names this build is documented to have (`winner`, `matchOver`,
           `winningPlayerIndex`, `leadingPlayerIndex`, `kills`, `deaths`, `suicides`, `alive`,
           `yellowInstance`, `orangeInstance`) and for three macOS-only names, printing each hit
           with the 16 bytes before and 24 after it.
    hash   Which variable-name hash does this build use? Counts, for each candidate hash function,
           how many of the present names occur as a little-endian u32 in memory. A function with
           hits on several different names is the build's hash.
    slot   Find the variable entries that REFER to the known name slots: search every heap for the
           8-byte pointer to each name address and print the 32 bytes before and after it. If an
           entry is (value, name_ptr) or (name_ptr, value), the neighbour words are the value.

The route these probes opened was measured as dead on this build (names are not indexed by a
32-bit hash); they are kept because the exit condition of the by-name route rests on them.
"""
import argparse
import struct
import sys
import zlib

CODE = "/home/ruggsea/nf-p/code_pau"
sys.path.insert(0, CODE)
import nidlinux as n                          # noqa: E402
import nidstate as st                         # noqa: E402

PRESENT = [b"winner", b"matchOver", b"winningPlayerIndex", b"leadingPlayerIndex",
           b"kills", b"deaths", b"suicides", b"alive", b"yellowInstance", b"orangeInstance"]
ABSENT = [b"myroundswon", b"hisroundswon", b"dead"]
NAMES = ["winner", "matchOver", "winningPlayerIndex", "leadingPlayerIndex", "kills",
         "deaths", "suicides", "alive", "yellowInstance", "orangeInstance"]

# name -> address found by `gml name` in this process (0x7xxxxx = one table,
# 0x14axxxx/0x156xxxx/0x8153ea0 = other tables)
ADDRS = {
    "winner": 0x7e2be8, "kills": 0x7f1350, "deaths": 0x7f1d10, "alive": 0x7f24f0,
    "matchOver": 0x156c0f0, "suicides": 0x1565ab0, "leadingPlayerIndex": 0x14aa5a0,
    "yellowInstance": 0x15642d0, "orangeInstance": 0x1568870,
    "winningPlayerIndex": 0x8153ea0,
}


def _heaps(pid):
    return [r for r in st.regions(pid) if r[1] - r[0] >= (1 << 20)]


def cmd_name(pid):
    """gml_name_probe: do the variable names exist in memory?"""
    if not pid:
        print("FAIL no game pid")
        return 1
    heaps = _heaps(pid)
    print(f"pid={pid} scanning {len(heaps)} regions >= 1 MB "
          f"({sum(b - a for a, b in heaps) / 1e6:.0f} MB of virtual range)")
    want = PRESENT + ABSENT
    found = {w: [] for w in want}
    reqs = [(a, b - a, f"/tmp/gnp_{i}.bin") for i, (a, b) in enumerate(heaps)]
    for (a, b), raw in zip(heaps, n.memory_many(pid, reqs)):
        if not raw:
            continue
        for w in want:
            start, n_hits = 0, len(found[w])
            while len(found[w]) < n_hits + 8:
                j = raw.find(w, start)
                if j < 0:
                    break
                lo = max(0, j - 16)
                hi = min(len(raw), j + len(w) + 24)
                found[w].append({"addr": a + j,
                                 "before": raw[lo:j].hex(),
                                 "name": raw[j:j + len(w)].decode("ascii", "replace"),
                                 "after": raw[j + len(w):hi].hex()})
                start = j + 1
    for w in want:
        h = found[w]
        tag = "PRESENT-NAME" if w in PRESENT else "ABSENT-NAME"
        print(f"{tag} {w.decode():20s} {len(h)} hit(s)"
              + ("" if not h else f"  first @{h[0]['addr']:#x}"))
        for e in h[:3]:
            print(f"    @{e['addr']:#x} before={e['before']} after={e['after']}")
    return 0


def djb2(b, seed=5381, lower=False):
    h = seed
    for c in b.lower() if lower else b:
        h = (h * 33 + c) & 0xFFFFFFFF
    return h


def djb2x(b, seed=5381, lower=False):
    h = seed
    for c in b.lower() if lower else b:
        h = ((h * 33) ^ c) & 0xFFFFFFFF
    return h


def fnv1a(b):
    h = 2166136261
    for c in b:
        h = ((h ^ c) * 16777619) & 0xFFFFFFFF
    return h


def fnv1(b):
    h = 2166136261
    for c in b:
        h = ((h * 16777619) & 0xFFFFFFFF) ^ c
    return h


def sdbm(b):
    h = 0
    for c in b:
        h = (c + (h << 6) + (h << 16) - h) & 0xFFFFFFFF
    return h


FUNCS = {
    "djb2": lambda s: djb2(s.encode()),
    "djb2_lower": lambda s: djb2(s.encode(), lower=True),
    "djb2_seed0": lambda s: djb2(s.encode(), seed=0),
    "djb2x": lambda s: djb2x(s.encode()),
    "djb2x_seed0": lambda s: djb2x(s.encode(), seed=0),
    "fnv1a": lambda s: fnv1a(s.encode()),
    "fnv1a_lower": lambda s: fnv1a(s.encode().lower()),
    "fnv1": lambda s: fnv1(s.encode()),
    "sdbm": lambda s: sdbm(s.encode()),
    "crc32": lambda s: zlib.crc32(s.encode()) & 0xFFFFFFFF,
}


def cmd_hash(pid):
    """gml_hash_probe: which name hash does this build use?"""
    if not pid:
        print("FAIL no game pid")
        return 1
    heaps = _heaps(pid)
    print(f"pid={pid} regions>={1 << 20}: {len(heaps)}")
    blobs = []
    reqs = [(a, b - a, f"/tmp/ghp_{i}.bin") for i, (a, b) in enumerate(heaps)]
    for (a, b), raw in zip(heaps, n.memory_many(pid, reqs)):
        if raw and len(raw) >= 4:
            blobs.append(raw[: len(raw) // 4 * 4])
    print(f"read {sum(len(x) for x in blobs) / 1e6:.0f} MB")
    for fname, fn in FUNCS.items():
        hits, names_hit = 0, []
        for nm in NAMES:
            pat = fn(nm).to_bytes(4, "little")
            c = sum(blob.count(pat) for blob in blobs)
            if c:
                hits += c
                names_hit.append(f"{nm}:{c}")
        print(f"{fname:12s} total_hits={hits:4d}  names_with_hits={len(names_hit):2d}/10"
              + ("  " + " ".join(names_hit) if names_hit else ""))
    return 0


def cmd_slot(pid):
    """gml_slot_probe: find the variable entries that refer to the name slots."""
    heaps = _heaps(pid)
    reqs = [(a, b - a, f"/tmp/gsp_{i}.bin") for i, (a, b) in enumerate(heaps)]
    hits = {k: [] for k in ADDRS}
    for (a, b), raw in zip(heaps, n.memory_many(pid, reqs)):
        if not raw:
            continue
        for k, addr in ADDRS.items():
            pat = struct.pack("<Q", addr)
            pos = 0
            while len(hits[k]) < 6:
                j = raw.find(pat, pos)
                if j < 0:
                    break
                lo, hi = max(0, j - 32), min(len(raw), j + 8 + 32)
                seg = raw[lo:hi]
                hits[k].append((a + j, seg, j - lo))
                pos = j + 1
    for k, addr in ADDRS.items():
        print(f"\n{k:20s} name@{addr:#x}  refs={len(hits[k])}")
        for at, seg, off in hits[k]:
            before = seg[:off]
            after = seg[off + 8:]

            def nums(b):
                out = []
                for i in range(0, len(b) - 3, 4):
                    u = struct.unpack("<I", b[i:i + 4])[0]
                    out.append(f"u{u}" if u < 100000 else f"f{struct.unpack('<f', b[i:i + 4])[0]:.3g}")
                return " ".join(out)

            print(f"  ref@{at:#x} before[{nums(before)}] after[{nums(after)}]")
    return 0


HELP = {
    "name": "do the GML variable names exist in memory? (was gml_name_probe.py)",
    "hash": "which variable-name hash does this build use? (was gml_hash_probe.py)",
    "slot": "variable entries that refer to the name slots (was gml_slot_probe.py)",
}


def main(argv=None):
    ap = argparse.ArgumentParser(
        prog="tools/gml.py",
        description="GML by-name route probes (three old scripts, one entry).",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__.split("Old script -> subcommand", 1)[1])
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("name", "hash", "slot"):
        p = sub.add_parser(name, help=HELP[name])
        p.add_argument("pid", nargs="?", type=int, default=None,
                       help="game pid (default: the instance-0 game pid)")
    a = ap.parse_args(argv)
    pid = a.pid if a.pid else n._game_pid(0)
    return {"name": cmd_name, "hash": cmd_hash, "slot": cmd_slot}[a.cmd](pid)


if __name__ == "__main__":
    sys.exit(main())
