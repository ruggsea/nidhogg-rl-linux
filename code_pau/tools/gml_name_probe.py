"""Do the game's GML variable names exist in this Linux build's memory? (critic 04:16Z)

The by-name route needs a name table in the process. GameMaker keeps instance/global variable
names in its own structures for reflection; if the strings are absent from every heap, the
by-name route cannot be built on this build at all, and that is the measurement.

Scans every heap >= 1 MB for the UTF-8 names this build is documented to have
(`winner`, `matchOver`, `winningPlayerIndex`, `leadingPlayerIndex`, `kills`, `deaths`,
`suicides`, `alive`) and for the three macOS-only names (`dead`, `myroundswon`,
`hisroundswon`), printing each hit's address and the 16 bytes before / 24 after it.
"""
import sys

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import nidstate as st                         # noqa: E402

PRESENT = [b"winner", b"matchOver", b"winningPlayerIndex", b"leadingPlayerIndex",
           b"kills", b"deaths", b"suicides", b"alive", b"yellowInstance", b"orangeInstance"]
ABSENT = [b"myroundswon", b"hisroundswon", b"dead"]


def main():
    pid = n._game_pid(0)
    if not pid:
        print("FAIL no game pid")
        return 1
    heaps = [r for r in st.regions(pid) if r[1] - r[0] >= (1 << 20)]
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


if __name__ == "__main__":
    sys.exit(main())
