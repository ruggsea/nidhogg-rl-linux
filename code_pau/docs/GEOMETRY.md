# Geometry sensors — what the ROOM chunk ships and what it does not

Scope: `league/geometry.py` parses the ROOM chunk of the GameMaker data file
(`/home/ruggsea/nf-p/game/data.win`, 105,057,698 bytes) and exposes fighter-centered,
local geometry sensors. This document states, honestly, what the parser can
and cannot report.

## What the ROOM chunk ships

The chunk starts at byte `504144` (`ROOM` tag) and contains:

- a u32 (unknown sentinel; not used),
- a u32 room count (**82 rooms**),
- 82 u32 offsets pointing at 12-u32 per-room records,
- per-room records of:
  - `name_offset` — absolute u32 into the data file, null-terminated latin1 name
    (e.g. `rCastleCenter`),
  - one u32 (always 0; unused),
  - `width`, `height` — the room extents in px,
  - `0, 0, 0, 0` (four u32s; unused),
  - two small u32 counters `f4`, `f5` (values ~0x40001–0x40003; uninterpreted),
  - `last_a_offset`, `last_b_offset` — two u32s pointing at a small blob.

The blob (read at `last_a_offset`) is `10 u32s`: `[0, instance_count, ptr_to_main, ...]`
followed by an 8-pointer instance list. The first instance record is
`[1, y-like, x-like...]`-ish (e.g. room 29 main instance: `[1,0,0,320,200,0,0,1024,640,280,32,8]`)
and differs per room (320×200 in menu rooms, 1024×640 in several arena rooms).
`instances.instance_count` is reported and `instances.main_instance` is stored
verbatim. **The blob is not interpreted** — its per-field semantics are unknown.

## What the ROOM chunk does NOT ship

- **No collision tiles.** Rooms are not tile maps. The extents are not a grid of
  solid/void cells; there is nothing to index a pixel-perfect collision map from.
- **No pits, platforms, doors, ceilings or floors.** Cells cannot be classified.
- **No fighter/player placement.** There is no per-room start-line data.
- **No pit locations, no platform edges, no ceiling heights, no wall line tests.**
- **`f4` / `f5` are uninterpreted integers, not geometry.**

Consequently, the grid that `league/geometry.py` builds for real data is an
**extent grid**: cell size 10 px over `(width × height)`, every cell marked
`"unknown"`. It is a honest placeholder, not a fabricated collision map.

## What the sensors report

`room_sensor(room_id, fighter_x_norm, fighter_y_norm, dir_val, rooms=...)` returns
a sensor dict with:

- `floor_dist_down` / `ground_elevation` — distance from the fighter (px, normalized
  norms × room extents) to the nearest known non-pit cell below in the fighter's
  column, within ±2.5 body sizes (125 px). On real (extent-only) rooms this falls
  back to the distance to the room's bottom edge, i.e. `h - py`. None when the nearest
  known cell below is a pit (no floor).
- `ceiling_dist` — distance to the nearest known hard (ceiling/solid/platform)
  cell above, within the same window; else distance to the room's top edge.
- `wall_dist_left` / `wall_dist_right` / `wall_dist_ahead` / `wall_dist_behind` —
  distance to the nearest known barrier cell (`wall`) in the corresponding direction
  within the window, else to the room's edge. Ahead/behind are relative to `dir_val`;
  left/right are not.
- `pit_ahead` — distance to the nearest known pit cell in the facing window;
  `pit_dist_down` — distance to the nearest pit below. None when no known pit.
- `door_ahead` / `platform_ahead` — True when the facing window contains a known
  `door` / `platform` cell, False when the window is fully known and none exists,
  None when unknown cells are present.
- `room_type` / `layout` — name-derived classification (see below), NOT measured.
- `sensor_confidence` — `"real"` only for a fully known grid (synthetic test
  fixtures), `"heuristic"` for the extent-derived real grid, `"unknown"` for a
  bad room id, out-of-extent fighter, or a non-parseable file.

## Room classification (name heuristic, not measured)

| Prefix | World | Layout |
|---|---|---|
| `rCastle` / `rCastleStairs` / `rCaslte` | Castle | solid_ground |
| `rMines` | Mines | pit_hole |
| `rSky` | Sky | open_sky |
| `rWilds` | Wilds | mixed |
| `rCemetery` | Cemetery | solid_ground |
| exact: `rCaslteWithYardSketch` | sketch | unknown |
| exact: `rCustomA`, `rCustomB`, `rDodgeSwords` | custom | unknown |
| anything else | menu | menu |

Index ranges: Castle 26–42 (incl. `rCastleStairs`), Mines 43–52, Sky 53–60,
Wilds 61–68, Cemetery 70–77, menus/other 0–25, 78–81.

## What this is built for

This is a sensor foundation for geometry-aware training/analysis on the ROOM
chunk: `league/slots.py` (room numbering, `arena_d`, `potential`, `canonical_obs`)
and `league/fsm.py` reuse the same room ids. The sensors exist so a later step
can read "where is the fighter relative to the room" without inventing invisible
geometry. On real data every sensor value is a labelled extent fact — do not
treat them as collision measurements.

## Offsets and cross-map coverage

`league/geometry.py` reads the ROOM chunk of the given GameMaker file and exposes
`parse_rooms`, `cached_rooms`, and `room_sensor`. No Castle-only assumptions are
made; Mines/Sky/Wilds/Cemetery rooms get the same treatment (name heuristic +
extent grid). Sensors are pure functions: the only I/O is an opt-in module-level
cache populated by `parse_rooms`; `room_sensor` never opens the file.

## Why a synthetic fixture is allowed

`tools/geometry_test.py` injects fully known grids (`void`/`solid`/`platform`/
`wall`/`pit`/`door` cells) to exercise floor/wall/pit/door/mirror/ceiling semantics.
Those tests verify *sensor logic*, not game truth. The real extent-grid case is
also exercised (real room 29) to confirm the fallbacks and `heuristic` confidence.
**The real `data.win` never contains a known cell, so real-data sensors are
extent facts, labelled `heuristic`.**
