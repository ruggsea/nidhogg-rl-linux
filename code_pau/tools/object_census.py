"""Object-table census: how many player-type records does a live instance expose, and is each
one an object or a look-alike? Read-only; no keys, no relaunch, no writes to the game.

Why it exists: `rig_gate.py` reports, in its FAIL line, every record whose type word (+0xB8) is
155 -- the type of the fighter our keys move. Launch 1 of `rig_gate_clean_20261130T122252Z.log`
printed two: `155@0x190da00 id=102642 x=1112.0 y=192.0` (the fighter, plausible id, on the arena
floor) and `155@0x10861600 id=153 x=nan y=nan` (id 153 is not a plausible instance id and the
coordinates are NaN). This script says what those two are: for every 155 and 244 candidate, its
region, its fields, and -- when the id is implausible (< 1000) -- the eight words before and
after the type word, which show whether it is an object or a run of small integers.

Prints one block per candidate and one summary line:
  CENSUS pid=.. region=.. records=<0x200-aligned> type155=<n> type244=<n> objlike=<n>
where objlike counts records whose type is 1..4096 and whose id is nonzero (a rough size of the
object table, not a claim).

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/object_census.py [instance]
"""
import struct
import sys
from pathlib import Path

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n            # noqa: E402
import nidstate as s            # noqa: E402
from tools.p1_impact_probe import fields  # noqa: E402

REC, TYPES = 0x200, (155, 244)


def game_pid(inst="0"):
    """The Nidhogg.exe whose WINEPREFIX is instance `inst` (procs.json keeps only the wrapper,
    and the game is reparented to pid 1 once steam.exe staging exits, so a tree walk misses it)."""
    want = f"inst/{inst}/pfx".encode()
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            comm = (d / "comm").read_text().strip()
            env = (d / "environ").read_bytes()
        except OSError:
            continue
        if comm.startswith("Nidhogg") and want in env:
            return int(d.name)
    return 0


def maps(pid, addr):
    for line in open(f"/proc/{pid}/maps"):
        a, b = (int(x, 16) for x in line.split()[0].split("-"))
        if a <= addr < b:
            return line.strip()
    return "?"


def main():
    inst = sys.argv[1] if len(sys.argv) > 1 else "0"
    pid = game_pid(inst)
    if not pid:
        print(f"CENSUS FAIL no Nidhogg.exe under instance {inst}")
        return 1
    nrec = t155 = t244 = objlike = 0
    rows = []
    for a, b in s.regions(pid):
        raw = n.memory(pid, a, b - a, "/tmp/census_%x.bin" % a)
        if not raw:
            print(f"  region {a:#x}-{b:#x} unreadable (spy miss)")
            continue
        u = struct.unpack("<%dI" % (len(raw) // 4), raw[: len(raw) // 4 * 4])
        step = REC // 4
        for off in range(0, len(u) - step, step):
            if off * 4 + REC > len(raw):
                break
            nrec += 1
            typ, rid = u[off + 0xB8 // 4], u[off + 0xB4 // 4]
            if typ in TYPES:
                t155 += typ == 155
                t244 += typ == 244
                rows.append((a + off * 4, typ, rid, u[off + 0xBC // 4]))
            if 1 <= typ <= 4096 and rid != 0:
                objlike += 1
    print(f"CENSUS pid={pid} inst={inst} records={nrec} type155={t155} type244={t244} "
          f"objlike={objlike}")
    for addr, typ, rid, spr in rows:
        f = fields(pid, addr)
        line = (f"  type{typ}@{addr:#x} id={rid} spr={spr} "
                + (f"x={f['x']:.1f} y={f['y']:.1f}" if f else "unreadable"))
        print(line + f"  region={maps(pid, addr)}")
        if rid < 1000 or not f:                          # implausible id: is this even an object?
            lo, hi = addr + 0xB8 - 8 * 4, addr + 0xB8 + 8 * 4
            raw = n.memory(pid, lo, hi - lo, "/tmp/census_ctx_%x.bin" % addr)
            if raw:
                w = struct.unpack("<%di" % ((hi - lo) // 4), raw)
                print(f"    ctx -8..+8 words around type: {list(w)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
