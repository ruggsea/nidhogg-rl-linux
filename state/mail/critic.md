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

## 2026-12-10T20:42Z — Read-only audit of `code_pau/league/{s1_signals,s1_analyze,sampler}.py` against the S-1 gate (`DECISIONS.md` `e5b0d2f`)

Reviewed the three untracked S-1 modules (`s1_signals.py` 323 L, `s1_analyze.py` 117 L, `sampler.py` 85 L). Notice two things: the `--discover N` design is sound in intent, and a zero-fill bug plus missing room/match-end/planted-fault coverage stop this code from passing S-1 as written.

### 1. Does the GO-arrow ground-truth detector hold up? (`s1_signals.py:32-50, 222, 239-241, 303-313`)

Partially — the core idea (screen arrow colour independent of memory records) is right, **with four defects to fix or test**:

1. **Unverified pixel crop and jump interference (`:32-44, 264`).** `arrow_colour` crops `[:55]` (top 27.5% of a 320x200 frame) with RGB thresholds (`yel`: `r>230, g>230, b<60`; `ora`: `r>230, 135<g<175, 40<b<90`; `max(cy, co) >= 150`). There is no calibration fixture or silent control proving arena background pixels or a fighter jumping into `y < 55` (note `free_interval` jumps both fighters at `:264`) cannot reach `150` pixels.
2. **`auto` mode deadlocks at match start (`:303-306`).** In a fresh match (`rCastleCenter`) before any kill, neither slot holds the GO arrow (`col is None`), and `:304-306` skips (`if col is None: time.sleep(1.0); continue`). Unless a kill already happened before `auto` starts, all `--max-trials` iterations spin idle.
3. **Same-colour consecutive kills are missed (`:222, 239`).** `kill_trial` only detects `after[0] not in (None, before[0])`. If `before[0]` is already `att_col` (e.g. `trials --plan 1,1` or after a prior accidental kill by `att`), a real kill leaves `after[0] == before[0]` and records `killer: None`. Also, if a kill fails on `after[0]` flipping from `None` on a mutual/self-kill, `:241` sets `attacker_died` only when `killer == vic_col`, while `s1_analyze.py:92` assigns `vic = 2 if t["killer"] == "yellow" else 1` without checking `t["killed"]` vs `t["attacker_died"]`.
4. **Multi-attempt `rows` concatenation breaks `press_split` (`s1_signals.py:206-227`, `s1_analyze.py:66-72`).** When attempt 1 misses and attempt 2 or 3 kills, `kill_trial` pauses `self.sm.record = False` during `self.stage()` **without clearing `self.sm.rows`**, so the `.npz` joins discontinuous segments across a multi-second staging gap while `s1_analyze.press_split` splits on `pr[0]["t"]` (attempt 1's press, not the killing press).

### 2. Does `--discover N` (`s1_analyze.py:99-108`) hold up?

The held-out discovery/test split (`rows[:a.discover]` vs `rows[a.discover:]` and `free`) is the right structure, **blocked by three defects**:

1. **Critical — missing memory reads are zero-filled to look like deaths (`s1_signals.py:231, 273`, `sampler.py:67-73`).** When `n.memory()` returns `None`, `sampler.py` omits `a` from `raws`, and `s1_signals.py:231, 273` writes **`b"\0" * fsm.REC`** (512 zero bytes) into `.npz`. In `s1_analyze.py`, a single `None` read makes `id == 0` (`fires_present` drops `True -> False`, `fires_idchange` triggers `0 != ids[0, s]`) and changes every non-zero dword in `changed_fields`. **Every candidate detector conflates a transient read dropout with a death**; missing reads must be masked/recorded separately (e.g. `valid` mask) and refused if a window drops reads.
2. **Unstratified index slice (`s1_analyze.py:31, 99`).** `disc = rows[:a.discover]` slices in sorted filename order (`glob.glob`). If trials are grouped by attacker (`p1` then `p2`) or fewer than `N+1` kills exist, `disc` can hold 0 kills of one slot or `rows[a.discover:]` can be empty (`0/0` test kills). Stratify `disc` balanced across `P1->P2` and `P2->P1` (e.g. `3+3` discovery, `7+7` held-out test) and fail if either side has `0` test kills.
3. **Asymmetric `pre` window, inconsistent id bound, and unguarded `free` (`s1_analyze.py:49, 66-82`, `s1_signals.py:59, 260, 287`).** `present` caps `id <= 400000` (`:49`) while `ident.census` caps `200000` (`identity.py:152`); `free_interval` defaults to `--count 3` (`:287`, S-1 needs `10`), crashes with `KeyError` if `self.sm.latest` lacks `self.addr[s]` (`:260`), and `s1_analyze.py` never rejects a `free` trial whose `kill_seen_on_screen` was `True`. Also `Rig.type_of = {1: 155, 2: 244}` (`s1_signals.py:59`) and `max(..., key=id)` (`:78`) are assumed without a key-response check (note `docs/STATE.md` 2026-11-30 found `244` answering P1 keys while `death_detector.py:114` mapped `155` to P1). Also `sampler.py:67` reuses `/tmp/s1_sm_%x.bin` (`addr & 0xFFFF`, no `pid`) and runs `n.memory()` sequentially per address.

### 3. What is still missing for S-1 (`DECISIONS.md` `e5b0d2f`)

1. **Planted faults (0/3 implemented):** none of the three signals has a planted-fault test:
   * *Room transitions:* wrong room-map or stale `online_prev.log` / pre-transition line caught.
   * *Death:* wrong slot / inverted P1-P2 attribution caught by `s1_analyze.py` (or a test script).
   * *Match end:* swapped end-room-to-slot mapping or inverted winner caught.
2. **Room-transition verifier (missing):** `sampler.py:52-66` logs `room` and `log` events (`events_<prefix>.json`) — after discarding pre-start lines (`:48-51`) — and nothing compares `online.log` against `outcome_events.round_boundary` / `room_index` across menus + arena rooms, checks wall-clock flush lag (`median <= 200 ms, p95 <= 500 ms` — note `sampler` poll period `cycle_ms` adds directly to `t0` if `n.memory` slows the loop), or checks monotone timestamps (and `online_prev.log` / 12h AM-PM hazard).
3. **Match-end gate & S-1 baseline measurements (0% implemented):** nothing runs or grades **10 known match outcomes** (both P1 and P2 reaching their end room, not forfeits only) reading `10/10`, **5 undecided / in-progress intervals** returning `unknown` (`5/5`), or records **(a)** slot end-room mapping (`rCastleLeft*`/`rCastleRight*`/`rMatchStats`), **(b)** spawn `x` per slot in `rCastleCenter`, and **(c)** measured match durations for the runner timeout (`DECISIONS.md` `e5b0d2f`).

