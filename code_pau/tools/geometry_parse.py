#!/usr/bin/env python3
"""Parse the ROOM chunk of a GameMaker data file and print a one-screen summary.

Read-only on the data file. Mirrors tools/parse_names.py: same tag/name pattern
(offsets from the tag block), same --check / --plant planted-fault pattern.

  python3 tools/geometry_parse.py <data.win> [--check] [--plant <idx>=<name>]

Prints one line per room: id, name, size, world/layout class, instance count.
`--check` asserts the expected (index) -> room-name mapping below (small and real);
`--check --plant 47=rMinesCenterB` must exit 1.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from league import geometry

EXPECT = {
    29: "rCastleCenter",
    47: "rMinesCenter",
    56: "rSkyCenter",
    64: "rWildsCenter",
    73: "rCemeteryCenter",
}


def main():
    argv = sys.argv[1:]
    if not argv:
        print(__doc__, file=sys.stderr)
        return 2
    data_path = argv.pop(0)
    plant = None
    check = False
    while argv:
        a = argv.pop(0)
        if a == "--check":
            check = True
        elif a == "--plant":
            plant = argv.pop(0)
        else:
            print("unknown arg", a, file=sys.stderr)
            return 2
    if not os.path.exists(data_path):
        print("MISSING DATA FILE:", data_path, file=sys.stderr)
        return 2

    rooms = geometry.parse_rooms(data_path)
    print(f"rooms parsed: {len(rooms)}")
    print("(ROOM chunk gives: id, name, width, height, f4/f5, 8-pointer instance blob;")
    print(" no collision tiles, pits, platforms, doors or ceilings - see docs/GEOMETRY.md)")
    for rid in sorted(rooms):
        r = rooms[rid]
        inst = r["instances"]["instance_count"] if r["instances"] else None
        print(f"{rid:3} {r['name']:26} {r['width']:4}x{r['height']:<4} {r['world']:9}"
              f" {r['layout']:13} arena={'Y' if r['is_arena'] else 'n'}"
              f" instances={inst}")

    if not check:
        return 0

    expect = dict(EXPECT)
    if plant:
        idx, name = plant.split("=", 1)
        expect[int(idx)] = name
        print("PLANTED", idx, "->", name)

    bad = 0
    for idx in sorted(expect):
        name = expect[idx]
        got = rooms.get(idx, {}).get("name")
        ok = got == name
        bad += not ok
        print(("PASS" if ok else "FAIL"), "room", idx, "expected", name, "got", got)
    print("RESULT", "OK" if not bad else f"FAILED {bad}")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
