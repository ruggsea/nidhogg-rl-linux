"""Find the variable entries that REFER to the known name slots (L70/L71).

`gml_name_probe.py` gave the address of each name string in the process; `gml_hash_probe.py`
showed the names are not indexed by a 32-bit hash. GameMaker's variable arrays hold, per
variable, a value and a pointer to the name. So: search every heap >= 1 MB for the little-endian
8-byte pointer to each name slot and print the 32 bytes before and after each reference. If an
entry is (value, name_ptr) or (name_ptr, value), the neighbour words are the value.

  python3 tools/gml_slot_probe.py [pid]
"""
import struct
import sys

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import nidstate as st                         # noqa: E402

# name -> address found by gml_name_probe.py in this process (0x7xxxxx = one table,
# 0x14axxxx/0x156xxxx/0x8153ea0 = other tables)
ADDRS = {
    "winner": 0x7e2be8, "kills": 0x7f1350, "deaths": 0x7f1d10, "alive": 0x7f24f0,
    "matchOver": 0x156c0f0, "suicides": 0x1565ab0, "leadingPlayerIndex": 0x14aa5a0,
    "yellowInstance": 0x15642d0, "orangeInstance": 0x1568870,
    "winningPlayerIndex": 0x8153ea0,
}


def main():
    pid = int(sys.argv[1]) if len(sys.argv) > 1 else n._game_pid(0)
    heaps = [r for r in st.regions(pid) if r[1] - r[0] >= (1 << 20)]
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


if __name__ == "__main__":
    sys.exit(main())
