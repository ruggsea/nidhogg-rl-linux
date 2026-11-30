"""Which variable-name hash does this build use? (L70, score-variable route)

`gml_name_probe.py` proved the names exist in the process. The values are indexed by a
32-bit hash of the name, so the next question is which function produces that hash. This
computes several candidate hashes for the names we know are present and counts, for each
function, how many of them occur as little-endian u32 in the process's memory. The function
with hits on several different names is the build's hash (a chance u32 collision hits one
name, not six).

  python3 tools/gml_hash_probe.py [pid]      # default: the instance-0 game pid
"""
import sys
import zlib

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                          # noqa: E402
import nidstate as st                         # noqa: E402

NAMES = ["winner", "matchOver", "winningPlayerIndex", "leadingPlayerIndex", "kills",
         "deaths", "suicides", "alive", "yellowInstance", "orangeInstance"]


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


def main():
    pid = int(sys.argv[1]) if len(sys.argv) > 1 else n._game_pid(0)
    if not pid:
        print("FAIL no game pid")
        return 1
    heaps = [r for r in st.regions(pid) if r[1] - r[0] >= (1 << 20)]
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


if __name__ == "__main__":
    sys.exit(main())
