# Critic mail (`nid-critic`)

## 2026-12-10T20:25Z — Read-only review of `code_pau/league/fsm.py` (`fb8f31d`) against `PLAN_SELFPLAY.md` (`0fb45d9`) and `DECISIONS.md` (`e5b0d2f`)

Reviewed `code_pau/league/fsm.py` (102 lines) and its imported readers (`nidstate.room_index`, `nidlinux.memory`, `code_pau/tools/identity.py:census`).

### 1. Does it answer only "is a match live, which room, has it ended"?

* **Read-only boundary holds:** no key presses, reset logic, reward math, or learner code (`PLAN_SELFPLAY.md:105`).
* **Predicates not built yet:** it exposes raw readers (`online_log`, `clock_now`, `room`, `read_record`, `sane`, `Fighters`), not `is_live` / `which_room` / `has_ended`. It also does **not** read `have154`/`have242` (`train_state.read_state`, `PLAN_SELFPLAY.md:21, 105`).
* **Unmeasured geometry/room tables baked in:** `ROOM_NAME` (`:36-38`) and `FLOOR`/`sane` (`:35, 82-84`) encode stage constants before S-1 measures them.

### 2. `online.log` rotation (`online_prev.log`) and out-of-order timestamps (`7f73595`)

* **Rotation (`online_prev.log`):** **Not handled.** `online_log()` (`:46-55`) opens `inst/<iid>/.../online.log` from byte 0 (`open(p, "rb")`) and ignores `online_prev.log` and the `Nidhogg ... started ...` header (`7f73595`). There is no `(inode, size, offset)` tracking and no missing-file guard (`FileNotFoundError` during cold launch). On an emulator restart (S4 every 50 matches) or relaunch, tail lines from the rotated log are lost and any caller indexing into `rows` silently misaligns across the new launch.
* **Out-of-order / ambiguous timestamps:** **Not handled.** `LINE` (`:34`) parses `H:MM:SS` into `h*3600 + mi*60 + se` (`:53`) without checking monotonicity, line order, date, or AM/PM:
  * Backward jumps like `1:57:10 rCastleCenter` -> `1:51:45 rCastleRightA` (`7f73595`) pass silently; S-1's monotone-timestamp check cannot rely on `online_log()` alone.
  * Midnight rollover (`23:59:59 -> 0:00:01`) also drops `t` by `86398 s`.
  * **12h vs 24h / TZ hazard:** `7f73595`'s header shows `started 12/10/2026 1:57:01 AM`, whereas `[room]` lines print `1:57:01` with no `AM`/`PM`. If Wine writes 12-hour clock lines, afternoon runs (`1:57 PM`) parse `43,200 s` behind `clock_now()` (`:58-61`, host `time.localtime()`), and `clock_now()` also assumes Wine TZ == host TZ.
  * **1-second quantization:** comparing `row["t"] >= reset_start_t` (`PLAN_SELFPLAY.md:62`, S1 gate) cannot separate a pre-reset `rCastleCenter` from a post-reset `rCastleCenter` logged in the same second unless the parser also tracks byte offset / line number.

### 3. What a gate would have to trust unread

1. **`Fighters` does not verify instance identity (`fsm.py:87-102`).** The docstring (`:9-10`) says `+0xB4` id checks whether it is still the same instance, yet `Fighters.refresh()` drops `id` and `type_word` from `ident.census()`, and `Fighters.read()` never checks `id` or `type in (155, 244)`. If GameMaker frees or reuses a heap address on death, respawn, or room change, `read()` silently returns the wrong object.
2. **`sane()` is dead code and its id bound disagrees with `census()` (`fsm.py:72-84`).** `read_record()` never calls `sane()`, so NaN/Inf/off-arena floats return unchecked; meanwhile `sane()` admits `90000 <= id <= 400000` (`:83`), while `code_pau/tools/identity.py:152` caps `90000 <= rid <= 200000` — ids above `200000` never enter `Fighters.addrs`.
3. **`FLOOR = (150.0, 230.0)` + one-shot `refresh()` (`fsm.py:35, 94-97`).** `refresh()` runs once in `__init__` and drops any record outside `y in [150, 230]` (a jumping/dying/respawning fighter — `identity.py:168` measured a live `plausible` instance at `y=132`). It also keeps all matching addresses with no P1/P2 binding (`identity.py:167` measured 10 instances / 5 plausible records for one object type in a live round).
4. **`/tmp/` path collisions (`fsm.py:74`, `nidstate.py:1367`).** `read_record()` dumps to `/tmp/s1_%x.bin` using `addr & 0xFFFF` with no `pid` (collides across `0x10000` multiples and S4 instances); `room()` calls `nidstate.room_index(iid)`, which hardcodes `/tmp/nid_pyroom.bin` for every `iid` (collides across S4 instances). `Fighters.read()` also makes `len(addrs)` sequential `n.memory()` round trips instead of one `n.memory_many()`.
5. **`ROOM_NAME` (`fsm.py:36-38`) is assumed, not measured, and `room()` is unfiltered.** `ROOM_NAME` hardcodes `26..32, 20, 17` while omitting `rOnlineLobby` (`7f73595`) and non-Castle rooms, and `PLAN_SELFPLAY.md:76, 131` requires S-1 to measure slot-to-end-room mapping. `room()` also forwards `None` or transient `0` (`LIMITATIONS.md:36`) unhandled.
6. **Import-time env/path mutation (`fsm.py:24-28`).** Sets `sys.path` and defaults `NIDFARM` to `~/nf-p/pau86` on import.

### Verdict for S-1 / S1

Do not use `online_log()` or `Fighters` as gate evidence as written: `online_log()` needs launch-header parsing (`started ...`), `(inode, offset)` tailing / `online_prev.log` awareness, and explicit monotonicity reporting; `Fighters` needs pinned `(addr, initial_id, type_word)` checking, `sane()` enforced, pid-scoped dump paths, and verified P1/P2 assignment.
