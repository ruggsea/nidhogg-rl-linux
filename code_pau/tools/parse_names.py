#!/usr/bin/env python3
"""Parse object / sprite / room name tables from a GameMaker data file, and check them.

Read-only on the data file. Step 0 of the Critic's 2026-11-29T00:57Z plan: the names a
detector or reward rests on must exist in the binary before any run (ML Experiment
Protocol section 7). The tables are the ones the game itself ships.

  python3 parse_names.py <data.win> [out_dir] --check [--plant <kind>:<idx>=<name>]

`--check` asserts the expected (kind, index) -> name mapping below. `--plant` replaces
one expectation with a wrong name, so `--check --plant object:74=YellowPlayer` must
exit 1; that is the planted-fault control for the claim.
"""
import struct
import sys

EXPECT = {
    ("object", 74): "FleshCollisionMask",
    ("object", 106): "Match",
    ("object", 155): "OrangePlayer",
    ("object", 244): "YellowPlayer",
    ("sprite", 243): "sManCollapse",
    ("sprite", 445): "sManSwordAttackMed",
    ("room", 29): "rCastleCenter",
}
CHUNKS = {("object", "OBJT"): "object_names.tsv", ("sprite", "SPRT"): "sprite_names.tsv",
          ("room", "ROOM"): "room_names.tsv"}


def tables(data):
    def cstr(o):
        return data[o:data.find(b"\0", o)].decode("latin1")

    def names(tag):
        tag = tag.encode()
        i = data.find(tag)
        n = struct.unpack_from("<I", data, i + 8)[0]
        offs = struct.unpack_from("<%dI" % n, data, i + 12)
        return [cstr(struct.unpack_from("<I", data, o)[0]) for o in offs]

    return {kind: names(tag) for (kind, tag) in CHUNKS}


def main():
    argv = sys.argv[1:]
    data_path = argv.pop(0)
    out_dir = None
    if argv and not argv[0].startswith("--"):
        out_dir = argv.pop(0)
    args = {"check": False, "plant": None}
    while argv:
        a = argv.pop(0)
        if a == "--check":
            args["check"] = True
        elif a == "--plant":
            args["plant"] = argv.pop(0)
        else:
            print("unknown arg", a, file=sys.stderr)
            return 2

    data = open(data_path, "rb").read()
    tabs = tables(data)
    if out_dir:
        for (kind, _tag), fn in CHUNKS.items():
            with open(f"{out_dir}/{fn}", "w") as f:
                f.write("".join(f"{k}\t{v}\n" for k, v in enumerate(tabs[kind])))
        print("wrote tables to", out_dir)

    if not args["check"]:
        for kind in tabs:
            print(kind, len(tabs[kind]))
        return 0

    expect = dict(EXPECT)
    if args["plant"]:
        kind_idx, name = args["plant"].split("=", 1)
        kind, idx = kind_idx.split(":", 1)
        expect[(kind, int(idx))] = name
        print("PLANTED", kind, idx, "->", name)

    bad = 0
    for (kind, idx), name in sorted(expect.items(), key=lambda kv: (kv[0][0], kv[0][1])):
        got = tabs[kind][idx] if idx < len(tabs[kind]) else None
        ok = got == name
        bad += not ok
        print(("PASS" if ok else "FAIL"), kind, idx, "expected", name, "got", got)
    print("RESULT", "OK" if not bad else f"FAILED {bad}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())