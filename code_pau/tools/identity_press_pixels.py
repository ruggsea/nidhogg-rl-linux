"""One press, frames before and after: which record's x moves with the DRAWN YELLOW sprite?

The role question is not settled by the record's name or type word. Today `d` moved the record the
code calls 244 (`+0xB8 == 244`, id 102639) by +18 px twice, while L76's annotated frames credited
the drawn yellow's motion to 155. So: one launch, one `d` press, a frame before and a frame after,
and in the SAME output the drawn yellow centroid, the drawn orange centroid, and the x of every
155/244 record. Whichever record's x moves with the yellow centroid, in the same direction and by
a comparable delta, is the fighter our keys drive.

Frames are medianed over 3 grabs per checkpoint (the walk animation alone shifts a centroid by a
few px), and the no-key baseline between two checkpoints gives the noise floor for both the
centroids and the records, so a 1-2 px drift cannot be read as a match.

  ~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/identity_press_pixels.py
"""
import statistics
import sys
import time

sys.path.insert(0, "/home/ruggsea/nf-p/code_pau")
import nidlinux as n                              # noqa: E402
from tools import death_detector as dd            # noqa: E402
from tools import room_sequence_proof as rsp      # noqa: E402
from tools.p1_impact_probe import fields, P1, P2  # noqa: E402
from tools.pair_frame_table import grab, fighter  # noqa: E402

SETTLE = 1.6


def records(pid):
    """Every 155/244 record in the object table, plausible or not, keyed by `type@addr`."""
    c = dd.find_player_candidates(pid)
    out = {}
    for typ in (P1, P2):
        for addr, rid, spr in c.get(typ, []):
            f = fields(pid, addr)
            if f:
                out[f"{typ}@{addr:#x}"] = {"id": f["id"], "spr": f["spr"],
                                           "x": round(f["x"], 1), "y": round(f["y"], 1)}
    return out


def drawn(shots=3):
    """Median centroid + bbox of the drawn yellow and orange sprites over `shots` grabs."""
    def one(kind):
        vals = []
        for _ in range(shots):
            px = grab(":88")
            if px:
                c = fighter(px, kind)
                if c:
                    vals.append((c["xc"], c["x0"], c["x1"], c["n"]))
            time.sleep(0.12)
        if not vals:
            return None
        return {"xc": round(statistics.median(v[0] for v in vals), 1),
                "x0": round(statistics.median(v[1] for v in vals), 1),
                "x1": round(statistics.median(v[2] for v in vals), 1),
                "n": int(statistics.median(v[3] for v in vals))}
    return {"yellow": one("yellow"), "orange": one("orange")}


def checkpoint(pid, label, shot=None):
    d = drawn()
    r = records(pid)
    if shot:
        n.grab(0, shot)
    print(f"{label:16s} room={rsp.room_index(0)} yellow={d['yellow']} orange={d['orange']}")
    print(f"{'':16s} recs={r}")
    return {"drawn": d, "recs": r}


def deltas(a, b):
    out = {}
    ya, yb = a["drawn"]["yellow"], b["drawn"]["yellow"]
    if ya and yb:
        out["drawn yellow xc"] = round(yb["xc"] - ya["xc"], 1)
        out["drawn yellow x0"] = round(yb["x0"] - ya["x0"], 1)
    # THE ORANGE CENTROID WAS ALWAYS READ AND NEVER DIFFERENCED (2026-12-06, orchestrator 00:56Z). Without
    # it a row cannot say what the other fighter's sprite did, so the camera-free check (separation instead
    # of one sprite's screen x) was not computable from stored rows. Same units, same keys convention.
    oa, ob = a["drawn"].get("orange"), b["drawn"].get("orange")
    if oa and ob:
        out["drawn orange xc"] = round(ob["xc"] - oa["xc"], 1)
    for k in a["recs"]:
        if k in b["recs"] and a["recs"][k]["x"] < 1e5 and b["recs"][k]["x"] < 1e5:
            out[k] = round(b["recs"][k]["x"] - a["recs"][k]["x"], 1)
    return out


def main():
    pid, how, trace = rsp.enter_bound(iid=0, relaunch=True, verbose=True)
    if not pid:
        print(f"IDENTITY FAIL no bound pair how={how} trace={trace}")
        return 1
    print(f"IDENTITY pid={pid} how={how}")
    cps = {"t0": checkpoint(pid, "baseline t0", "/tmp/id_t0.png")}
    time.sleep(1.5)
    cps["t1"] = checkpoint(pid, "baseline t1 (no key)", "/tmp/id_t1.png")
    n.key(0, "d", hold=0.30)
    time.sleep(SETTLE)
    cps["after"] = checkpoint(pid, "after d", "/tmp/id_after.png")

    idle = deltas(cps["t0"], cps["t1"])
    pressed = deltas(cps["t1"], cps["after"])
    print(f"IDLE   (1.5 s, no key)  {idle}")
    print(f"PRESS  (d, 0.30 s, {SETTLE} s settle)  {pressed}")
    y = pressed.get("drawn yellow xc")
    moved = {k: v for k, v in pressed.items() if not k.startswith("drawn") and abs(v) >= 2.0}
    print(f"IDENTITY drawn yellow xc delta={y} records moved(>=2px)={moved} "
          f"idle_noise={ {k: v for k, v in idle.items() if not k.startswith('drawn')} } "
          f"idle_drawn_yellow={idle.get('drawn yellow xc')}")
    print(f"IDENTITY frames /tmp/id_t1.png (before) /tmp/id_after.png (after)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
