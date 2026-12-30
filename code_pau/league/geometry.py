"""league/geometry.py - parse the ROOM chunk of data.win and build local geometry sensors.

Honest boundary (see docs/GEOMETRY.md): the GameMaker ROOM chunk ships, per room: an
index, a name, a width and a height, two small uninterpreted counters (f4, f5), two
trailing u32s that point at an 8-pointer instance blob (the first instance differs per
arena room: x/y-like fields, a 320x200 record, a 1024x640 field, and a small numeric
trio), and nothing else. It does NOT ship collision tiles, pits, platforms, doors or
ceilings. The grid below is therefore an extent grid with every cell marked
"unknown"; sensors computed from extents are labelled heuristic. Synthetic fixtures
(tests) may inject a fully known grid; sensors then read it and report "real".

Pure functions. Only I/O is an opt-in module-level cache populated by `parse_rooms`;
`room_sensor` reads that cache (or an injected `rooms` dict) and never opens the file.

Sensor semantics (px, fighter-centered, window ±2.5 BODY_SIZE around the fighter):
  * floor_dist_down / ground_elevation: distance from the fighter to the nearest known
    non-pit cell below (solid/platform/wall/ceiling/door), else to the room's bottom
    edge when no known cell exists below (documented fallback). None when the nearest
    known cell below is a pit (no floor).
  * ceiling_dist: distance to the nearest known cell above, else to the room's top edge.
  * wall_dist_left/right: distance to the nearest known barrier cell on the left/right
    within the window, else to the room's left/right edge.
  * wall_dist_ahead/behind: the same, with facing/opposite taken relative to dir_val.
  * pit_ahead / pit_dist_down: distance to the nearest known pit cell in the facing /
    downward direction; None when no known pit cell is found.
  * door_ahead / platform_ahead: True when such a cell is in the facing window; False
    when the window is fully known and no match; None when unknown cells are present.
  * room_type / layout: name-derived (NOT measured).
  * sensor_confidence: "real" (fully known grid) / "heuristic" (extent-derived) /
    "unknown" (room unparsed or fighter outside the extent).
"""
from __future__ import annotations

import math
import os
import struct

ROOM_TAG = b"ROOM"
BODY_SIZE = 50.0          # px; not present in the chunk - fixed constant
WINDOW_BODIES = 2.5       # ±2.5 body sizes around the fighter
COARSE_CELL = 10          # px; grid cell edge (extent grid only)

_PARSED = None            # module-level cache: {"path": data_path, "rooms": {...}}

_MENU_LAYOUT = ("menu", "menu")
_EXACT = {
    "rCaslteWithYardSketch": ("sketch", "unknown"),
    "rDodgeSwords": ("custom", "unknown"),
    "rCustomA": ("custom", "unknown"),
    "rCustomB": ("custom", "unknown"),
}
_PREFIX = (
    ("rCastleStairs", ("Castle", "solid_ground")),
    ("rCastle", ("Castle", "solid_ground")),
    ("rCaslte", ("Castle", "solid_ground")),   # rCaslteBRightA + rCaslteWithYardSketch
    ("rMines", ("Mines", "pit_hole")),
    ("rSky", ("Sky", "open_sky")),
    ("rWilds", ("Wilds", "mixed")),
    ("rCemetery", ("Cemetery", "solid_ground")),
)
ARENA_WORLDS = frozenset({"Castle", "Mines", "Sky", "Wilds", "Cemetery"})

# Grid content vocabulary (synthetic fixtures only; the real extent grid uses "unknown"):
# void (known open air) | solid (floor) | platform (ledge) | ceiling | door | wall | pit | unknown
PIT_CELLS = frozenset({"pit"})
FLOOR_CELLS = frozenset({"solid", "platform"})
CEILING_CELLS = frozenset({"ceiling", "solid", "platform"})
BARRIER_CELLS = frozenset({"wall"})


def _cstr(data, off):
    end = data.find(b"\0", off)
    if end < 0:
        end = len(data)
    return data[off:end].decode("latin1")


def _classify(name):
    if name in _EXACT:
        return _EXACT[name]
    for pfx, (world, layout) in _PREFIX:
        if name.startswith(pfx):
            return world, layout
    return _MENU_LAYOUT


def _extent_grid(width, height, cell_px=COARSE_CELL):
    cols = max(1, math.ceil(width / cell_px))
    rows = max(1, math.ceil(height / cell_px))
    return {"cell_w": cell_px, "cell_h": cell_px, "cols": cols, "rows": rows,
            "cells": [["unknown"] * cols for _ in range(rows)],
            "boundary_note": "extent grid; interior content not present in the chunk"}


def parse_rooms(data_path):
    """Parse the ROOM chunk of a GameMaker data file.

    Returns {room_id: room-dict}. Sets the module-level cache `_PARSED`.
    Raises FileNotFoundError / ValueError on a missing/unparsable file.
    """
    global _PARSED
    with open(data_path, "rb") as fh:
        data = fh.read()
    idx = data.find(ROOM_TAG)
    if idx < 0:
        raise ValueError(f"ROOM tag not found in {data_path}")
    count = struct.unpack_from("<I", data, idx + 8)[0]
    offsets = struct.unpack_from("<%dI" % count, data, idx + 12)
    rooms = {}
    for rid, off in enumerate(offsets):
        vals = struct.unpack_from("<%dI" % 12, data, off)
        name = _cstr(data, vals[0])
        width, height = vals[2], vals[3]
        world, layout = _classify(name)
        instance = None
        try:
            blob = struct.unpack_from("<%dI" % 10, data, vals[10])
            if blob[0] == 0 and 0 < blob[1] <= 32 and blob[2] < len(data):
                instance = {"instance_count": blob[1],
                            "main_instance": list(struct.unpack_from("<%dI" % 12, data, blob[2]))}
        except (struct.error, ValueError):
            instance = None
        rooms[rid] = {
            "room_id": rid,
            "name": name,
            "width": width,
            "height": height,
            "world": world,
            "layout": layout,
            "layout_confidence": "name_heuristic",
            "is_arena": world in ARENA_WORLDS,
            "f4": vals[8],
            "f5": vals[9],
            "grid": _extent_grid(width, height),
            "instances": instance,
            "source": "data.win",
        }
    _PARSED = {"path": data_path, "rooms": rooms}
    return rooms


def cached_rooms():
    """Return the most recently parsed rooms ({} if never parsed)."""
    return _PARSED["rooms"] if _PARSED else {}


def _unknown_sensor():
    return {
        "room_id": None, "room_name": None, "room_type": None, "room_is_arena": False,
        "layout": None, "width": None, "height": None,
        "fighter_x_norm": None, "fighter_y_norm": None, "fighter_x_px": None, "fighter_y_px": None,
        "floor_dist_down": None, "ground_elevation": None, "ceiling_dist": None,
        "wall_dist_left": None, "wall_dist_right": None,
        "wall_dist_ahead": None, "wall_dist_behind": None,
        "pit_ahead": None, "pit_dist_down": None,
        "door_ahead": None, "platform_ahead": None,
        "sensor_confidence": "unknown",
    }


def _vertical_cells(room, px, py, window_px, direction):
    """Known cells strictly below/above the fighter's row, in his column, within the window.

    Returns (list of (r, content, dist_px), any_unknown).
    """
    grid = room["grid"]
    cw, ch = grid["cell_w"], grid["cell_h"]
    cols, rows, cells = grid["cols"], grid["rows"], grid["cells"]
    col = int(px // cw)
    if col < 0 or col >= cols:
        return [], True
    row0 = int(py // ch)
    out = []
    any_unknown = False
    if direction == "down":
        for r in range(row0 + 1, rows):
            dist = r * ch - py
            if dist > window_px:
                break
            content = cells[r][col]
            if content == "unknown":
                any_unknown = True
                continue
            out.append((r, content, max(0.0, dist)))
    else:
        for r in range(row0 - 1, -1, -1):
            dist = py - (r + 1) * ch
            if dist > window_px:
                break
            content = cells[r][col]
            if content == "unknown":
                any_unknown = True
                continue
            out.append((r, content, max(0.0, dist)))
    return out, any_unknown


def _horizontal_cells(room, px, py, window_px, facing):
    """Known cells in the facing half of the window (facing=+1: right, -1: left).

    Returns (list of (c, r, content, dist_px), any_unknown).
    """
    grid = room["grid"]
    cw, ch = grid["cell_w"], grid["cell_h"]
    cols, rows, cells = grid["cols"], grid["rows"], grid["cells"]
    out = []
    any_unknown = False
    for r in range(rows):
        cy0, cy1 = r * ch, (r + 1) * ch
        if cy1 < py - window_px or cy0 > py + window_px:
            continue
        for c in range(cols):
            cx0, cx1 = c * cw, (c + 1) * cw
            if facing > 0:
                if cx1 <= px or cx0 > px + window_px:
                    continue
                dist = max(0.0, cx0 - px)
            else:
                if cx0 >= px or cx1 < px - window_px:
                    continue
                dist = max(0.0, px - cx1)
            content = cells[r][c]
            if content == "unknown":
                any_unknown = True
                continue
            out.append((c, r, content, dist))
    return out, any_unknown


def _known_count(room):
    grid = room.get("grid") or {}
    if grid.get("cells") is None:
        return 0, 1
    known = 0
    total = 0
    for row in grid["cells"]:
        for cell in row:
            total += 1
            if cell != "unknown":
                known += 1
    return known, total


def room_sensor(room_id, fighter_x_norm, fighter_y_norm, dir_val, rooms=None):
    """Fighter-centered, local (±2.5 body sizes) geometry sensor dict.

    Never raises for a bad room or out-of-extent fighter: returns the unknown dict.
    A bad dir_val raises ValueError (same as league.slots.canonical_obs).
    """
    if dir_val not in (-1, 1):
        raise ValueError(f"invalid dir_val: {dir_val}")
    rooms = rooms if rooms is not None else (_PARSED["rooms"] if _PARSED else {})
    room = rooms.get(room_id) if isinstance(rooms, dict) else None
    if room is None:
        return _unknown_sensor()
    try:
        nx = float(fighter_x_norm)
        ny = float(fighter_y_norm)
    except (TypeError, ValueError):
        return _unknown_sensor()
    if not (math.isfinite(nx) and math.isfinite(ny)):
        return _unknown_sensor()

    w, h = room["width"], room["height"]

    if not (0.0 <= nx <= 1.0 and 0.0 <= ny <= 1.0):
        out = _unknown_sensor()
        out.update({
            "room_id": room["room_id"], "room_name": room["name"], "room_type": room["world"],
            "room_is_arena": room["is_arena"], "layout": room["layout"],
            "width": w, "height": h,
            "fighter_x_norm": nx, "fighter_y_norm": ny,
        })
        return out

    px = nx * w
    py = ny * h
    window_px = WINDOW_BODIES * BODY_SIZE

    floor_extent = h - py
    ceiling_extent = py

    out = {
        "room_id": room["room_id"], "room_name": room["name"], "room_type": room["world"],
        "room_is_arena": room["is_arena"], "layout": room["layout"],
        "width": w, "height": h,
        "fighter_x_norm": nx, "fighter_y_norm": ny,
        "fighter_x_px": px, "fighter_y_px": py,
        "floor_dist_down": floor_extent,
        "ground_elevation": floor_extent,
        "ceiling_dist": ceiling_extent,
        "wall_dist_left": px,
        "wall_dist_right": w - px,
        "wall_dist_ahead": None,
        "wall_dist_behind": None,
        "pit_ahead": None,
        "pit_dist_down": None,
        "door_ahead": None,
        "platform_ahead": None,
        "sensor_confidence": "heuristic",
    }

    grid = room.get("grid")
    if grid and grid.get("cells"):
        # --- vertical sensors (column-wise) ---
        below, _ = _vertical_cells(room, px, py, window_px, "down")
        pit_cells = [c for c in below if c[1] in PIT_CELLS]
        ground_cells = [c for c in below if c[1] in FLOOR_CELLS]
        if pit_cells:
            out["pit_dist_down"] = min(c[2] for c in pit_cells)
        if ground_cells:
            # the fighter lands on the ground only if it is the nearest known cell below
            nearest_known = below[0]
            if nearest_known[1] in PIT_CELLS:
                out["floor_dist_down"] = None
                out["ground_elevation"] = None
            else:
                out["floor_dist_down"] = min(c[2] for c in ground_cells)
                out["ground_elevation"] = out["floor_dist_down"]
        elif pit_cells:
            out["floor_dist_down"] = None
            out["ground_elevation"] = None
        # no known cells below at all -> keep extent fallback

        above, _ = _vertical_cells(room, px, py, window_px, "up")
        ceil_cells = [c for c in above if c[1] in CEILING_CELLS]
        if ceil_cells:
            out["ceiling_dist"] = min(c[2] for c in ceil_cells)

        # --- horizontal sensors (facing half of the window) ---
        facing, behind = (1, -1) if dir_val > 0 else (-1, 1)
        ahead, ahead_unknown = _horizontal_cells(room, px, py, window_px, facing)
        behind_cells, _ = _horizontal_cells(room, px, py, window_px, behind)
        ahead_wall = [c for c in ahead if c[2] in BARRIER_CELLS]
        behind_wall = [c for c in behind_cells if c[2] in BARRIER_CELLS]
        facing_edge = (w - px) if facing > 0 else px
        behind_edge = px if facing > 0 else (w - px)
        out["wall_dist_ahead"] = min([c[3] for c in ahead_wall] + [facing_edge])
        out["wall_dist_behind"] = min([c[3] for c in behind_wall] + [behind_edge])

        ahead_pit = [c for c in ahead if c[2] in PIT_CELLS]
        out["pit_ahead"] = min([c[3] for c in ahead_pit]) if ahead_pit else None

        if not ahead_unknown:
            out["door_ahead"] = any(c[2] == "door" for c in ahead)
            out["platform_ahead"] = any(c[2] == "platform" for c in ahead)

        # left/right extents stay extent-based except for interior barrier cells
        left_cells, _ = _horizontal_cells(room, px, py, window_px, -1)
        right_cells, _ = _horizontal_cells(room, px, py, window_px, 1)
        left_wall = [c for c in left_cells if c[2] in BARRIER_CELLS]
        right_wall = [c for c in right_cells if c[2] in BARRIER_CELLS]
        if left_wall:
            out["wall_dist_left"] = min([c[3] for c in left_wall] + [px])
        if right_wall:
            out["wall_dist_right"] = min([c[3] for c in right_wall] + [w - px])

        known, total = _known_count(room)
        out["sensor_confidence"] = "real" if (total and known == total) else "heuristic"

    return out
