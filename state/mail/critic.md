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

## 2026-12-10T20:53Z — Untracked `cpu_probe.py` & `fixtures/screens/` verdict, plus pass/fail test specs for S-1 planted faults and match-end (`10+5`)

### 1. Untracked `code_pau/tools/cpu_probe.py` and `code_pau/tools/fixtures/screens/`

* **`code_pau/tools/cpu_probe.py` (3,585 B, 78 lines, Dec 10 02:29): DO NOT COMMIT — retire/remove.** It drives `SINGLE PLAYER -> TRAINING` (`ENTRY = [(13, 2.4), (87, 2.4), ...]`) and measures yellow/orange screen-centroid travel via `tools.identity_press_pixels`. `AGENTS.md` sheds `TRAINING-vs-CPU`, and `PLAN_SELFPLAY.md` (`0fb45d9`) replaces screen-centroid travel with `online.log` + `nid-league`. No file in the tree imports it.
* **`code_pau/tools/fixtures/screens/{rA,rB,rC}.png` (28.6 KB, 19.3 KB, 22.2 KB, Dec 10 02:29): DO NOT COMMIT as untracked.** Inspected directly: `rA.png` and `rB.png` are 640x480 letterboxed title screens (`PRESS ENTER`), and `rC.png` is the main menu with `MULTIPLAYER` highlighted (`SELECT`). Nothing references them today. Retire them with `cpu_probe.py`, **or** keep them only if `league/reset_test.py` (S1) uses them explicitly as offline menu-classification fixtures (with expected label assertions in git).

### 2. Concrete pass/fail specs for the three missing S-1 planted faults

Each planted fault must run against the **same** reader/verifier code S-1 grades and fail loudly (`exit != 0` / `PASS = False`) rather than silently passing.

1. **Room transitions planted fault (`log_vs_index_mismatch` / `stale_log`):**
   * *Inject (all three cases tested):* (a) point `online_log()` at a stale log (`online_prev.log` or a pre-transition slice whose lines precede `t_start`), (b) swap two room IDs in the room-index-to-name map (e.g. `28 <-> 30`, `rCastleLeftA <-> rCastleRightA`), (c) drop one transition line from `online.log` while keeping `room_index` transitions intact.
   * *Pass:* Verifier detects and rejects **3/3** injected faults (`exit != 0`) and prints the exact failing tag (`stale_log` / `room_map_mismatch` / `missing_log_transition`).
   * *Fail:* Any injected fault exits `0` or returns `PASS = True`.
2. **Death planted fault (`wrong_slot_attribution`):**
   * *Inject:* On the recorded S-1 kill trials (`10` P1-kills-P2 + `10` P2-kills-P1), evaluate the chosen death detector with swapped slot attribution (`addr[1] <-> addr[2]` or victim `3 - vic`).
   * *Pass:* Victim-slot fire rate drops to **`0/20`** (`0/10 + 0/10`), attacker-slot fire rate rises to **`20/20`**, and the S-1 death-gate script **exits non-zero** (`planted_wrong_slot_caught`).
   * *Fail:* Swapped-slot run exits `0`, or victim fires remain non-zero under the wrong slot (meaning the field fires symmetrically on both fighters rather than tracking the dying fighter).
3. **Match-end planted fault (`swapped_endroom_or_winner`):**
   * *Inject:* Swap the slot-to-end-room mapping (`P1_end <-> P2_end`, e.g. `rCastleRightEnd <-> rCastleLeftEnd`) or invert the winner rule on the 10 known-outcome traces.
   * *Pass:* Ground-truth agreement drops from **`10/10` to `0/10`**, and the S-1 match-end verifier **exits non-zero** (`planted_endroom_swap_caught`).
   * *Fail:* Any known outcome still reads as matching, or the verifier exits `0`.

### 3. Concrete pass/fail spec for S-1 match-end (`10 known + 5 undecided`)

* **Inputs & blind ground truth:**
  * **10 decided matches:** `5` where P1 reaches P1's end room + `5` where P2 reaches P2's end room (must be real room-end wins on both sides — **not forfeits only**). For each match, grab and label the end-of-match / `rMatchStats` winner screen **before** reading the event log, and store both.
  * **5 undecided intervals:** `5` traces where no fighter has reached either end room (e.g. active fighting in `rCastleCenter` / `rCastleLeftA` / `rCastleRightA`, plus at least 1 Escape/pause abort without a natural win).
* **Pass:**
  * Winner reader outputs `"P1"` or `"P2"` matching ground truth on **`10/10`** decided matches (`5/5` P1 + `5/5` P2, `0` misreads).
  * Winner reader outputs **`"unknown"`** on **`5/5`** undecided intervals (`0` guessed winners).
  * S-1 report records **(a)** the measured end-room name and memory `room_index` sequence per slot (confirming which `rCastleLeft*` / `rCastleRight*` / `rMatchStats` rooms belong to P1 vs P2), **(b)** spawn `x` per slot in `rCastleCenter` (with tolerance), and **(c)** all `10` match durations (wall-clock from `rCastleCenter` start to end room) used to set the runner timeout before S2.
  * Planted fault #3 above exits non-zero.
* **Fail-stop:** `< 10/10` on known outcomes, `< 5/5` `unknown` on undecided intervals (any guess fails), one-sided/forfeit-only `10`, or uncaught planted fault stops S-1 before any S0/league code runs.

## 2026-12-10T21:07Z — Read-only audit of `code_pau/tools/outcome_events.py` (`round_boundary`), `code_pau/tools/fast_state.py`, and `cpu_probe`/`fixtures/screens` grep

### 1. `code_pau/tools/outcome_events.py` (`round_boundary`, lines 23–65)

* **Transition table across `menu <-> arena <-> rMatchStats` (`ARENA_ROOMS = range(26, 78) - {69, 78}`, `MATCH_STATS_ROOM = 20`):**
  * `prev is None` or `cur is None` or `prev == cur` -> `None` (`:54-55`).
  * `prev not in ARENA_ROOMS` (`menu -> arena`, `menu -> rMatchStats`, `rMatchStats -> menu`, `rMatchStats -> arena`, `menu -> menu`) -> **`None`** (`:56-57`).
  * `arena -> different arena` -> `{"kind": "round_advance", "from": prev, "to": cur, "from_name": room_name(prev), "to_name": room_name(cur), "advanced_right": cur > prev}` (`:58-61`).
  * `arena -> 20 (rMatchStats)` -> `{"kind": "round_match_end", "from": prev, "to": 20, "from_name": ..., "to_name": "rMatchStats"}` (`:62-64`).
  * `arena -> other non-arena` (e.g. `0 __Setup`, `17 rLevelSelect`, `2 rMainMenu`, `69`, `78 rMods`) -> **`None`** (`:65`).
* **Defects / hardcoded assumptions affecting S-1 (`fsm` / `sampler` / `s1_signals`):**
  1. **Transient `0` (`__Setup`) or `None` room flicker drops real transitions:** In `round_boundary`, `29 -> 0 -> 30` returns `None` then `None` (because `0 not in ARENA_ROOMS`, `:56-57`). `sampler.py:53-55` skips `idx is None` so `self._room` stays `29`, **but does not filter `idx == 0`**, so a single `0` flicker (`LIMITATIONS.md:36`) overwrites `self._room = 0` and causes `round_boundary(0, 30)` to miss a `round_advance` or `round_match_end`.
  2. **Hardcoded `ARENA_ROOMS`, `MENU_NAMES`, and `advanced_right: cur > prev` (`:24-28, 61`):** `room_name` only names menus (`MENU_NAMES`) and emits `arena_<n>` for all `26..77`, while `cur > prev` assumes higher room ID means rightward win — `PLAN_SELFPLAY.md:76, 131` requires S-1 to measure slot-to-end-room mapping instead of assuming `cur > prev`.
  3. **Natural win vs forfeit indistinguishable (`:62-64`):** Any `arena -> 20` transition returns identical `round_match_end` whether reached via an end-room win or Pause -> forfeit (`LIMITATIONS.md:33`), and `arena -> 17 (rLevelSelect)` returns `None`.
  4. **Stateless across launches:** If a caller retains `prev` across a relaunch that misses intermediate menu rooms (`0/1/2/17`), `round_boundary(old_arena, new_arena)` emits a false `round_advance`.

### 2. `code_pau/tools/fast_state.py` (437 lines)

Note: `league/{fsm,sampler,s1_signals}.py` do **not** import `fast_state.py` (`s1_analyze.py:9` only borrows the `have154/have242` naming from its docstring). If any S-1 or S0/S1 code calls `fast_state`, five cross-launch / state-leak hazards apply:

1. **Global `_ARM` and `_STALE_T` leak across launches and instances (`:25, 298-304`):** `_ARM` holds stale `{pid, ids, addrs}` across relaunches unless `forget(iid)` or `ensure()` clears it; `_STALE_T = [0.0, False]` (`:304`) is a single module-level cache shared across all `iid`s for `0.25 s`; and `_entry(iid)` (`:298-301`) falls back to `next(iter(_ARM.values()))` when `len(_ARM) == 1`, ignoring `iid`.
2. **Hardcoded `/tmp/` dump collisions (`:273, 330, 426`):** `room_now` (`/tmp/nid_fs_room.bin`), `stale` (`/tmp/nid_fs_stale.bin`), and `ensure` (`/tmp/nid_fs_id.bin`) omit `pid`/`iid`, colliding across S4 instances or overlapping restarts; `~/.nidfarm/tick_{pid}.txt` (`:24`) persists across PID reuse.
3. **`read()` / `room()` rely on silent `n.state` (`:190-212, 218-220, 285-288`):** `fast_state.py:218-220` itself notes `n.state(pid)` (`/tmp/nid_state_<pid>`) returns `None` on this Linux build, and if a stale `/tmp/nid_state_<pid>` exists on disk, `read()` depends on `seq` advancing (`:193-195`).
4. **`read_direct()` checks `me_id` only, not `them_id` (`:250-265`):** `read_direct` verifies `f_me["id"] == a["ids"][0]` (`:252`), **never** `f_them["id"] == a["ids"][1]`, and hardcodes `have242 = 1` and `have154 = 1 if f_them else 0` (`:264`). On opponent death/reallocation, `f_them` can silently read a wrong/reused slot record.
5. **Hardcoded `LIVE_Y = 192.0`, `LIVE_Y_BAND = 24.0` (`:55-56`) and `ident` fallback (`:117`):** `arm` calls `tools.enter_live.census` (not updated for S-1 `league/fsm.py`).

### 3. Grep over `code_pau/` for untracked `tools/cpu_probe.py` and `tools/fixtures/screens/`

* `grep -rn "cpu_probe\|fixtures/screens\|fixtures\\screens" code_pau/` -> **1 hit total**, `code_pau/tools/cpu_probe.py:14` (its own docstring). Zero tracked files in `code_pau/` import or reference either path.

## 2026-12-10T21:24Z — Read-only audit of untracked `code_pau/tools/s1_measure.py` (490 L) against S-1 gates (`e5b0d2f`), planted faults (`87084ae`), and `round_boundary`/`fast_state` pitfalls (`c5520e9`)

### Coverage summary

| S-1 gate (`DECISIONS.md` `e5b0d2f` & `state/mail/critic.md` `87084ae`) | Status in `s1_measure.py` |
|---|---|
| Death: 10+10 kills, 10 kill-free intervals, planted fault #2 | Partial — `death` runs 10+10 and 10 `free` (`>= 5.6 s`), but always exits `0`, leaves `free` screen kills ungraded, and tests planted fault #2 only via an un-re-evaluated `id_changed` slice |
| Room transitions: `online.log` vs `round_boundary`, lag, monotonicity, planted fault #1 (3 cases) | **Not implemented (0%)** — `TransitionWatcher` collects `mem_ev`/`log_ev` and discards both; `0` flicker bug present; no lag, monotonicity, `online_prev.log`, or planted fault |
| Match end: 10 decided (5+5) + 5 `unknown`, blind screen label, S-1 baselines (a)/(b)/(c), planted fault #3 | **Not implemented (0%)** — docstring (`:6`) advertises `matches`, `main()` (`:482`) accepts only `death`; `winner_banner()` and `match_outcome()` are unused; spawn `x`, end rooms, and match durations are not saved |

### Specific defects and gaps

1. **Always exits `0` (`:464-467, 480-490`):** `run_death_suite` writes `death_summary.json` and returns normally even when `p1_kills < 10`, `p2_kills < 10`, `free_false > 0`, or `planted_fault_caught` is `False` (`87084ae` requires non-zero exit).
2. **Death suite bugs (`:162-171, 255-477`):**
   * *Planted fault #2 (`:451, 463-464`):* `planted_inv_hits` checks `r["id_changed"][r["att"]]` inside the saved `all20` dicts rather than re-running the chosen death detector with swapped slot attribution (`addr[1] <-> addr[2]` or `3 - vic`), and ignores `direct_present_dropped` and `spy_have_dropped` if one of those is the passing field.
   * *`free` suite gaps (`:391-444`):* `staged = stage_flat((910.0, 1130.0))` (`:395`) has no `if not staged:` guard (`:396` raises `TypeError` on `None`), and `summary` ignores `rec["kill_seen_on_screen"]` (`:438`), so an accidental screen kill during a kill-free interval neither fails `free_false` nor stops the run.
   * *Dropped reads and empty-sample crash (`:339, 358, 410`):* avoids `s1_signals.py`'s `b"\0" * 512` zero-fill, but silently skips failed/short `n.memory()` calls without recording a dropout count; `samples == []` makes `raw_arr` 1D and crashes at `:373`/`431` (`IndexError`).
   * *Role-binding and `id` bounds (`:153-171, 473-477`):* `bind_roles_by_press` (`:168`) takes `max(..., key=lambda t: x1[t] - x0[t])` without checking `delta > 0` or P2 key response; `newest_by_type` (`:154`) scans `50 <= y <= 250` without filtering non-fighter objects; `s1_signals_present` (`:477`) caps `id <= 400000` (disagreeing with `identity.py:152` `200000`); `id_changed` (`:373`) masks on `rm_arr == rm0`, hiding an ID change if a kill pushes into an adjacent room.
   * *GO-arrow staging race and dead read (`:124-131, 304-322, 359-362`):* `arrow()` uses uncalibrated RGB thresholds on `a[:55]` and discards pixel counts; `att` is picked opposite `cur_arrow` before `stage_flat` (`:304-309`) while `before_arrow` is read after (`:322`); `:359-360` is immediately overwritten by `:362`.
   * *`fast_state` / `n.state` hazards (`c5520e9`):* calls `fs.arm()` (`:260, 319, 399`) and reads `n.state(pid)` (`:337, 356, 408`) without checking `st.seq` advancing (`n.state` returns `None` on this Linux build, and any stale `/tmp/nid_state_<pid>` returns frozen flags).
3. **Room-transition defects in `TransitionWatcher` and `parse_online_log` (`:28-119`):**
   * `TransitionWatcher` (`:78-119`) collects `mem_ev` and `log_ev`, and nothing in `s1_measure.py` saves, compares, or grades them (no flush-lag check, no `0` mismatch check, no planted fault #1).
   * `:103` filters `rm is not None` and **not `rm != 0`**, repeating the `sampler.py:53-55` `__Setup` (`0`) flicker bug from `c5520e9` so `round_boundary(0, 30)` drops real transitions.
   * `read_watch_room` (`:42-52`) never checks watch tick/seq freshness (`u[1..4]`), and `parse_online_log` (`:55-75`) still drops `online_prev.log`, lacks AM/PM handling on `H:MM:SS` (`:71-73`), and does not verify timestamp monotonicity (`ROOM_MAP` at `:28-33` also covers only 14 rooms).
4. **Match-end dead code and unrecorded S-1 baselines (`:34, 133-142, 174-208, 255`):**
   * `END_ROOM_SLOT = {32: 1, 26: 2}` (`:34`) is assumed rather than measured, `winner_banner()` (`:133-142`) is uncalibrated and never called, `enter_from_lobby_or_any` returns `spawn` and `:255` discards it (so spawn `x` is unrecorded), and `match_outcome()` (`:174-181`) is unused, breaks if `0` flickers between `32`/`26` and `20` (`[..., 32, 0, 20]`), returns `1`/`2` instead of `"P1"`/`"P2"`, and stops on the first `cur == 20` in `room_seq`.

## 2026-12-10T21:38Z — S-1 Gate Grading Checklist (one-pass PASS/FAIL rubric: `e5b0d2f` + `87084ae` + `1a90758` + `3835740` + `5d72dcb`)

When `nid-engineer` reports S-1 results, grade against every row below in one pass. **PASS** requires every item in §§1–6 to hold on committed code and saved run artifacts; any single miss or uncaught planted fault is **FAIL-STOP** (no S0 or `league/{agent,league,roll}.py` code runs).

### 1. Submission & hygiene prerequisites

* [ ] Exact `pippi` command(s), commit hash, and run directory (`npz` / `json` / PNG screen grabs / `online.log` copy) provided so `nid-critic` can re-run or verify from disk.
* [ ] No `league/agent.py`, `league/league.py`, or `league/roll.py` exists yet (`DECISIONS.md` `e5b0d2f`).
* [ ] Untracked `code_pau/tools/cpu_probe.py` retired; `code_pau/tools/fixtures/screens/` retired or explicitly asserted in S1 (`87084ae`).
* [ ] Grading/measurement scripts exit `0` only on full pass and **`!= 0`** on any failed count, missing sample, or uncaught planted fault (`87084ae`, `5d72dcb`).

### 2. Reader & instrumentation defects resolved (`1a90758` + `3835740` + `c5520e9` + `5d72dcb`)

* [ ] **No `b"\0" * 512` zero-fill or silent dropout masking (`1a90758`, `5d72dcb`):** failed/short `n.memory()` reads carry an explicit `valid` mask or dropout counter rather than zero bytes (`s1_signals.py:231, 273`) or silent skips without accounting (`s1_measure.py:339, 358, 410`), and empty `samples` cannot crash (`raw_arr` `IndexError`).
* [ ] **`fsm.py` `online_log()` defects resolved (`3835740`):** handles `online_prev.log` rotation, `Nidhogg ... started ...` launch header, `(inode, offset)` tailing, cold-launch missing-file guard, AM/PM + midnight-rollover parsing (`H:MM:SS`), and explicit monotonicity checking (cannot ignore backward jumps like `1:57:10 -> 1:51:45`).
* [ ] **`Fighters` / record-reader defects resolved (`3835740`, `5d72dcb`):** pins `(addr, initial_id, type_word)` at `+0xB4`/`+0xB8`, enforces `sane()` with reconciled `id` bound (`<= 200000` in `identity.py:152` vs `<= 400000` in `fsm.py:83` / `s1_signals.py` / `s1_measure.py:477`), does not drop jumpers via one-shot `FLOOR` filtering (`fsm.py:94-97`), and proves P1/P2 role-to-type binding by key response (`delta > 0` for both slots, not assumed `{1: 155, 2: 244}` or `max` on zero delta).
* [ ] **Room flicker & `/tmp` / `n.state` hazards resolved (`3835740`, `c5520e9`, `5d72dcb`):** filters transient `0` (`__Setup`) and `None` before `outcome_events.round_boundary` and `match_outcome` (`TransitionWatcher` `:103`, `sampler.py:53-55`), scopes `/tmp/` dumps by `pid`/`iid` (no `/tmp/s1_%x.bin`, `/tmp/s1_sm_%x.bin`, `/tmp/nid_pyroom.bin` collisions), checks `st.seq` advancing if `n.state(pid)` is ever read (`5d72dcb`, `c5520e9`), and verifies watch tick/seq freshness (`u[1..4]`).
* [ ] **Signal-driver hygiene (`1a90758`, `5d72dcb`):** GO-arrow / winner-banner pixel thresholds calibrated with pixel margins saved; multi-attempt `rows` cleared on `stage()` before `press_split`; `auto` mode does not deadlock when initial `arrow` is `None`; `--discover` split is stratified balanced across `P1->P2` and `P2->P1`; `free` staging guards `None` return (`s1_measure.py:395-396`).

### 3. Signal 1 — Room transitions (`e5b0d2f` + `87084ae`)

* [ ] `online.log` agrees with memory `room_index` (`outcome_events.round_boundary`, `0`-filtered) on **every transition** across menus and arena rooms (**`0` mismatches**; `TransitionWatcher` `mem_ev` vs `log_ev` actually saved and graded).
* [ ] Wall-clock flush lag (`online.log` vs memory transition): **median <= 200 ms** and **p95 <= 500 ms**.
* [ ] `online.log` timestamps are **monotone non-decreasing** across the session (`0` unexplained backward jumps).
* [ ] **Planted fault #1 (`log_vs_index_mismatch` / `stale_log`) — `3/3` caught (`exit != 0`):** (a) stale `online_prev.log` / pre-`t_start` lines, (b) swapped room map IDs (e.g. `28 <-> 30`), (c) dropped transition line from `online.log`; exact failing tag printed for each.

### 4. Signal 2 — Death (`e5b0d2f` + `87084ae`)

* [ ] **10 P1-kills-P2 + 10 P2-kills-P1 (`20/20` total):** chosen death field (`have154`/`have242` `1 -> 0` or mapped death field, pinned per slot) fires on **victim only** in **`20/20`** (`10/10` + `10/10`).
* [ ] **10 kill-free intervals (`>= 5.0 s` each with movement, jumps, whiffs):** **`0/10`** false fires on the chosen death field **and** `kill_seen_on_screen == False` verified and graded on **`10/10`**.
* [ ] **Planted fault #2 (`wrong_slot_attribution`) — caught (`exit != 0`):** re-evaluating the **same** chosen death detector with swapped slot attribution (`addr[1] <-> addr[2]` or `3 - vic`) on the `20` kill trials drops victim fires **`20/20 -> 0/20`** (`0/10 + 0/10`), puts attacker fires at **`20/20`**, and exits non-zero (`planted_wrong_slot_caught`).
* [ ] *(If no field achieves `20/20 + 0/10 + fault`, S-1 records dropping `r_kill` (`r = r_room + r_T`, `PLAN_SELFPLAY.md:80`) in writing rather than using a proxy.)*

### 5. Signal 3 — Match end (`e5b0d2f` + `87084ae`)

* [ ] **10 decided matches (`5` P1 + `5` P2 reaching end room, real wins, not forfeits only):** blind screen label of the winner (`rMatchStats`) written to disk **before** reading the event record (`online.log` / room index); event-record reader outputs `"P1"` / `"P2"` matching ground truth on **`10/10`** (`5/5` + `5/5`, `0` misreads).
* [ ] **5 undecided / in-progress intervals (including `>= 1` Escape/pause abort):** event-record reader returns **`"unknown"`** on **`5/5`** (`0` guessed winners).
* [ ] **Planted fault #3 (`swapped_endroom_or_winner`) — caught (`exit != 0`):** swapping slot-to-end-room mapping (`P1_end <-> P2_end`) or inverting the winner rule on the `10` decided matches drops agreement **`10/10 -> 0/10`** and exits non-zero (`planted_endroom_swap_caught`).

### 6. Baseline measurements recorded on disk (`e5b0d2f` + `87084ae`)

* [ ] **(a) Slot end-room map:** measured `room_index` sequences and room names per slot (`rCastleLeft*` / `rCastleRight*` -> `rMatchStats (20)`).
* [ ] **(b) Spawn `x` per slot in `rCastleCenter (29)`:** settled spawn `x` values and tolerance for P1 and P2 (saved, not discarded).
* [ ] **(c) Match durations & runner timeout:** all `10` wall-clock match durations (`rCastleCenter` start -> end room) recorded to set the S2 runner timeout.

## 2026-12-10T21:54Z — Adversarial review of `PLAN_SELFPLAY.md` (`0fb45d9`) for reward-hacking, credit-assignment, symmetry, and S4 traps

Reviewed `PLAN_SELFPLAY.md` (`0fb45d9`, 151 lines) against real Nidhogg mechanics, `DECISIONS.md` (`e5b0d2f`), and `AGENTS.md`. Eight concrete traps found before league code is written.

### 1. Symmetry and slot-swap traps (`:84, 92-94`)

* **Learner-only-P1 (`:84`) contradicts perspective swap (`:92-94`):** `:84` fixes `P1 = current policy, P2 = frozen opponent`, while `:92-94` swaps the observation and "our end" direction when the learner is in P2. Because P2 runs frozen snapshots of the same single-weight policy, **every match exercises both P1 and P2 perspectives**. If the learner trains only in P1, it never trains on P2's spawn position, key-delivery lag (sequential P1/P2 X11 key sends), or direction mapping, yet its snapshots are evaluated and played inside P2.
* **Right-spawning P1 breaks hardcoded left->right swaps:** `nid-engineer` observed P1 spawning on the right at higher `x` attacking left while P2 spawns left attacking right (the inverse of `s1_measure.py:34` `END_ROOM_SLOT = {32: 1, 26: 2}`). Reflecting `x -> X_MAX - x` around an assumed room width (note `fsm.py:83` uses `1943` while `identity.py:43` uses `2200`) or hardcoding `+x` as forward for P1 breaks `dx`, `facing`, `r_room`, and `advance/retreat` key mapping (`slots.py`) unless canonicalization reads the S-1-measured attack direction (`+1` or `-1`) per slot and tests both slots symmetrically.
* **Mitigation before S2:** Randomize learner slot 50/50 between P1 and P2 (or alternate per match), canonicalize observations and `advance/retreat` actions by S-1-measured slot attack direction rather than `slot == 1`, and verify P1-vs-P2 mirror invariance with a unit test on live S-1 spawn coordinates.

### 2. Discounted reward-shaping and timeout traps (`:51, 72-80, 97`)

* **Discounted room ping-pong (`r_room = +-0.5`, `gamma = 0.995`):** Undiscounted `r_room` sums to `0` across a room advance and loss, **but** with `gamma = 0.995`, advancing `+0.5` at step `t` and losing `-0.5` `k` steps later yields `+0.5 * (1 - 0.995^k) > 0`. At 15 Hz (`k = 75` steps = 5 s), one back-and-forth nets **`+0.157`** (larger than `r_kill = +0.1`); 4 cycles before timeout yield ~`+0.63`, exceeding `r_T`.
* **`gamma = 0.995` swamps terminal rewards `r_T = +1.0 / -1.0 / -0.2`:** The half-life of `gamma = 0.995` is `ln(0.5) / ln(0.995) = 138.3` steps (`9.2 s` at 15 Hz, `4.6 s` at 30 Hz). Across a 30 s (`450`-step at 15 Hz) or 60 s (`900`-step) match across 3 rooms (`29 -> 30 -> 31 -> 32`):
  * At 30 s (15 Hz): `gamma^450 = 0.105` -> `r_T = +1.0` discounts to **`+0.105`**, while a single early `r_room = +0.5` (say at 3 s) is worth **`+0.40`** (`4x` larger than winning the match!). At 30 Hz (`900` steps), `gamma^900 = 0.011`.
  * At 60 s timeout (15 Hz): `gamma^900 = 0.011` -> `r_T = -0.2` discounts to **`-0.0022`** (near zero). An early kill (`+0.1`) plus loss (`-1.0 * 0.034` at 45 s) even nets positive return (`+0.066`). Thus `Q` rewards rushing one early kill/room advance and stalling to timeout rather than risking `-0.5` to finish the match.
* **Timeout treated as terminal `done = True` without `t_remaining` (`:51, 66, 74`):** Ending a wall-clock timeout with `r_T = -0.2` and zero bootstrap makes the MDP **non-Markovian** unless `t_remaining / T_max` is in `agent.py`'s observation vector (otherwise the agent cannot distinguish `t = 5 s` from `t = 59 s` when `-0.2` arrives).
* **Room-transition reallocation can double-fire `r_kill` (`:72-73`):** If GameMaker reallocates or moves both fighters' records when changing rooms (why `s1_measure.py:373` masked `id_changed` on `rm_arr == rm0`), `r_kill` fires on the winner during a room advance unless S-1 proves the death signal does not fire on room boundaries.
* **Mitigation before S2:** Either raise `gamma` to match actual step horizon (`1 - 1 / median_steps`, e.g. `0.998–0.999` at 10–15 Hz) or shrink `r_room` (`<= 0.1–0.2`) so `3 * r_room < r_T`, include `t_remaining / T_max` in the obs, and verify `r_kill` has `0` fires across room-transition traces.

### 3. RL algorithm and replay-buffer traps (`:97-100`)

* **5-step returns over a 300k off-policy multi-opponent buffer (`:97-100`):** 5-step returns are on-policy estimators without importance sampling. At 15 Hz, `300k` frames spans **5.5 hours** (~500–1,000 matches) across many policy versions and changing PFSP opponents (`P2`), yet the Q-network does not observe opponent ID. Early 5-step returns collected against weak snapshots (`+0.5` for walking forward) corrupt Q-targets against strong snapshots.
* **Discrete SAC entropy-survival bias:** Inside Bellman backups with `gamma = 0.995`, Discrete SAC adds `alpha * H(pi)` per step (`~200 * alpha * log|A|` in `V`), paying policies to prolong rounds unless `alpha` is tiny or targeted near `0`. Double-DQN (1-step or 3-step, no per-step entropy bonus) avoids both entropy stalling and `alpha` collapse on small discrete action spaces.
* **Frame stacking across episode and room boundaries (`:98`):** Stacking single frames from the buffer on sample (`idx - k .. idx`) must mask at `episode_id` boundaries (repeating `frame[0]` at episode start, never pulling from a prior match or another S4 instance) **and** handle room transitions where `x` jumps discontinuously (`~1900 -> ~100`) across 1 frame.
* **Partially observable GO-arrow & sword state (`agent.py`, `:19-24`):** Memory fields mapped so far (`room, x, y, facing, spr, have154/have242`) omit **who holds the GO arrow** (right-of-way, currently read only from screen pixels in `s1_signals.py`/`s1_measure.py`) and explicit armed/sword-height state (raw `spr` ID integer is non-numeric across animation IDs). Without GO-arrow ownership, `(me_x, them_x, room)` conflates "run off edge to score `+0.5`" with "blocked at wall until opponent dies".

### 4. League, PFSP, anchor, and S4 traps (`:84-91, 102-122, 144-148`)

* **10% anchor cadence vs S3 1,000-match / 500-match windows (`:88, 117, 144-145`):** At 10% anchors, 500 matches yield only `~50` anchor matches, and the "last 100 anchor matches" primary metric (`:117`) takes `~1,000` matches just to fill once (averaging match-1 policy with match-1,000 policy). Separate periodic fixed-seed anchor eval bursts or higher initial anchor share avoids lag.
* **Alarm #3 compares PFSP self-play against the fixed S2 anchor (`e5b0d2f` + `:121`):** 90% of a trailing 100-match window is PFSP against changing snapshots, not the S2 anchor; defensive snapshots naturally shift kills/match relative to the S2 anchor. Compute Alarm #3 on **anchor matches** (or match-type-stratified baselines) rather than pooling 90% self-play with 10% anchor.
* **Snapshot eviction (`> 95%` against nearest neighbour, `:90-91`):** Dropping a *new* snapshot when it wins `> 95%` against its nearest neighbour deletes breakthrough policies instead of retiring the obsolete older neighbour, and measuring `> 95%` reliably needs ~20+ dedicated matches per candidate. Also specify the PFSP floor explicitly (`>= 0.05`–`0.10` or uniform mix) so cyclic rock-paper-scissors policies cannot collapse onto 1 opponent (`> 60%` Pool Collapse).
* **Residual `TRAINING`/CPU wording (`:85`):** *"the game CPU (if this build offers one offline)"* conflicts with `AGENTS.md` (multiplayer 2P versus only, never `TRAINING`-vs-CPU); lock the baseline to a deterministic scripted policy in `slots.py`.
* **S4 single-file-cap vs multi-instance coordination (`:102-113, 147-148`):** Seven files `<= 300` lines have no actor-learner IPC or atomic replay/checkpoint synchronization for S4 (`Many Xvfb :88+i instances`). Without an explicit single-learner / multi-actor queue (or one-process multi-iid `roll.py`), independent S4 instances will either diverge into separate learners or race on replay/snapshot/metrics files. `agent.py` (obs canonicalizer + frame stack + n-step replay + Double-DQN/SAC) is also tight under 300 lines.

## 2026-12-10T22:08Z — Proposed amendments to `PLAN_SELFPLAY.md` (`0fb45d9`) and `DECISIONS.md` (`e5b0d2f`) to apply as S-1 closes

Drafted from `7ec2d2c` for approval / application alongside the S-1 closing lock entry in `DECISIONS.md`.

### (a) Remove residual "game CPU" wording (`PLAN_SELFPLAY.md:85, 88`)

* **Old (`:85`):** `Pool: the game CPU (if this build offers one offline; else a scripted baseline) plus snapshots.`
  **Proposed (`:85`):** `Pool: a deterministic scripted baseline in league/slots.py plus snapshots (multiplayer 2P versus only; never TRAINING-vs-CPU per AGENTS.md).`
* **Old (`:88`):** `10 % anchors - the CPU or scripted baseline and the best-known snapshot - so today's number means the same thing tomorrow.`
  **Proposed (`:88`):** `25 % anchors - the scripted baseline and the fixed S2 anchor snapshot - so today's number means the same thing tomorrow.`
* **`DECISIONS.md` (`e5b0d2f`):** keep `anchor` terminology and state explicitly that S2's baseline opponent is the scripted policy in `league/slots.py`.

### (b) Reward, discount, and algorithm parameters (`PLAN_SELFPLAY.md:72-80, 97` + `DECISIONS.md:793, 834`)

* **Algorithm (`PLAN_SELFPLAY.md:97`):** Use **Double-DQN** with **1-step** off-policy TD targets (replacing `Discrete SAC or double-DQN, 5-step returns`). Removes Discrete SAC's `alpha * H(pi)/(1-gamma)` survival bonus and removes un-corrected 5-step off-policy return bias across changing PFSP opponents in the 300k buffer.
* **Discount & reward scale (`PLAN_SELFPLAY.md:72-74, 97`, `DECISIONS.md:793, 834`):**
  * Set **`gamma = 0.999`** (half-life `692.8` steps = `46.2 s` at 15 Hz; `0.999^450 = 0.6375` at 30 s, `0.999^900 = 0.4064` at 60 s).
  * Set **`r_room = +-0.15`** (`3 * 0.15 = 0.45 < 1.0 = r_T`), **`r_kill = +-0.05`** (or `0` if dropped at S-1), and **`r_T = +1.0` (win) / `-1.0` (loss) / `-0.5` (timeout draw)**. At 60 s (`900` steps at 15 Hz), discounted timeout is `-0.5 * 0.999^900 = -0.2032` (now larger in magnitude than any single room/kill term), and a 5 s (`75`-step) room ping-pong shrinks `14.5x` (`+0.157 -> +0.0108`).
  * **Optional zero-arbitrage alternative for `r_room`:** potential-based shaping `r_room = gamma * Phi(room') - Phi(room)` with `Phi(d) = 0.15 * d` (`d in {-3..+3}` from `rCastleCenter`), which telescopes any closed room loop to **exact `0.0`** in discounted return.
  * Update `DECISIONS.md:834` (`Timeouts` alarm description) from `timeout -0.2 vs loss -1.0 under gamma = 0.995` to match the locked `r_T = -0.5` and `gamma = 0.999`.

### (c) Eviction, anchor share, buffer masking, `t_remaining`, canonicalization, and S4 coordination

* **Snapshot eviction (`PLAN_SELFPLAY.md:90-91`):** Never evict a new snapshot for *beating* its predecessor. Evaluate each candidate `S_new` over `K = 20` matches against its nearest active predecessor `S_prev`: discard `S_new` if it loses `> 95%` (`<= 1/20` wins); if `S_new` wins `> 95%` (`>= 19/20` wins), **keep `S_new` and evict `S_prev`** (never evict an anchor). Set explicit PFSP probability floor `>= 0.05` (uniform mix floor) over active pool members.
* **Anchor share & Alarm #3 (`PLAN_SELFPLAY.md:88, 117, 121, 144-145` + `DECISIONS.md:824-836`):** Raise anchor share from `10%` to **`25%`** (`~125` anchor matches in the first 500 matches, filling the 100-anchor-match primary metric inside S3's 500-match no-alarm window, and `~250` in 1,000 matches). Restrict Alarm #3 (`kills or rooms collapse while win rate holds`, `DECISIONS.md:836`) to trailing **anchor matches** (`>= 50` anchor matches) rather than pooling 90% self-play against changing snapshots against the fixed S2 baseline.
* **Replay `episode_id` stacking mask (`PLAN_SELFPLAY.md:98`):** Store `(episode_id, step_idx, room_id, obs, action, reward, done, slot, opp_id)` per frame; on `k`-frame stack sampling, clamp any `j < idx` with `episode_id[j] != episode_id[idx]` to the first frame of `episode_id[idx]` (never crossing match boundaries or S4 instances), and zero bootstrap at terminal `done`.
* **Timeout observation (`PLAN_SELFPLAY.md:51, 74, 108`):** Include `t_remaining / T_max` in `[0, 1]` inside `agent.py`'s observation vector so the timeout penalty `r_T = -0.5` is Markovian.
* **Dynamic slot & attack-direction canonicalization (`PLAN_SELFPLAY.md:84, 92-94`):** Randomize learner slot **50/50** between P1 and P2 across matches (replacing P1-only training at `:84`). Canonicalize `dx`, `facing`, `r_room`, and `advance`/`retreat` keys (`slots.py`) using the **S-1-measured slot attack direction `dir_of[slot] in {+1, -1}`** (not `slot == 1` or reflection around an assumed `X_MAX`), verified by a unit test on live S-1 P1/P2 spawns.
* **S4 coordination (`PLAN_SELFPLAY.md:102-113, 147-148`):** Specify single-process `roll.py` for S0–S3 and multi-`iid` async collection inside one learner process (or a disk actor-to-learner queue) for S4 before launching `> 1` instance.

## 2026-12-10T22:24Z — S-1 Closing Verdict Template (links `2903709` checklist + `2f3b3a3` amendments; dynamic spawn-side end-room rule)

Use this template to record the final `PASS` / `FAIL-STOP` verdict in `DECISIONS.md` + `state/mail/critic.md` as soon as `nid-engineer` reports the committed code, commands, and run directory.

### Key live finding affecting grading (`2903709` §5 & §6a–b)

* **End-room mapping is dynamic per match, not fixed per slot:** live S-1 output showed P1/P2 spawn sides and end rooms flipping across matches (`dir={1: 1, 2: -1}`, `end={32: 1, 26: 2}` in one match vs `dir={1: -1, 2: 1}`, `end={26: 1, 32: 2}` in another).
* **Consequence for grading S-1 Match End (`2903709` §5) and Planted Fault #3 (`87084ae`):** `match_outcome()` cannot hardcode `END_ROOM_SLOT = {32: 1, 26: 2}` (`s1_measure.py:34`). It must bind `dir_of[slot]` / `end_room_of[slot]` **per match** from initial settled spawn positions (`spawn_x[left] < spawn_x[right]` -> left-spawner attacks right toward `32 rCastleRightEnd`, right-spawner attacks left toward `26 rCastleLeftEnd`), and Planted Fault #3 must invert that **per-match resolved mapping** (`end_room_of[1] <-> end_room_of[2]`).
* **Consequence for S1 reset verification (`DECISIONS.md` `e5b0d2f`):** check `{spawn_x[1], spawn_x[2]}` against the measured `{left_spawn_x, right_spawn_x}` set (within tolerance) rather than assuming P1 always spawns left.

### Fill-in verdict template (verify every line against `2903709` before marking PASS)

```markdown
## <YYYY-MM-DDTHH:MMZ> — S-1 Verdict: <PASS | FAIL-STOP> (`DECISIONS.md` `e5b0d2f`, checklist `2903709`)

* **Commit & artifacts:** code commit `<sha>`; run dir `<pippi path>`; command(s) `<cmd>`; `exit=0` on clean run, `exit!=0` on all 3 planted faults (`<cmds>`).
* **Hygiene & reader fixes (`2903709` §§1–2):**
  * `league/{agent,league,roll}.py` absent: `<yes/no>`
  * `cpu_probe.py` retired, `fixtures/screens/` retired or asserted: `<yes/no>`
  * `1a90758` zero-fill / silent dropout masking fixed (valid mask / dropout count): `<yes/no, dropout count>`
  * `3835740` `fsm.py` (`online_prev.log`, header/offset, 12h/AM-PM + monotone check, `Fighters` `+0xB4/+0xB8`, `sane()` id bound reconciled, `FLOOR` jumper safety, `/tmp` pid-scoping) + `0` `__Setup` flicker + `n.state` `seq` checks fixed: `<yes/no>`
* **Signal 1 — Room transitions:** `<N/N>` transitions matched `online.log` vs `round_boundary` (`0` mismatches); flush lag `median = <X> ms` (`<= 200`), `p95 = <Y> ms` (`<= 500`); monotone timestamps `<yes/no>`; Planted Fault #1 (`stale_log`, `room_map_mismatch`, `missing_log_transition`) caught **`<3/3>`** (`rc != 0`).
* **Signal 2 — Death (`<chosen field>`):** `<10/10>` P1->P2 + `<10/10>` P2->P1 (`<20/20>` victim-only); `<10/10>` kill-free `>= 5.0 s` intervals unchanged (`0/10` false fires, `0/10` screen kills); Planted Fault #2 (`wrong_slot_attribution`) victim fires `<0/20>`, attacker `<20/20>`, **`rc != 0`** (or `r_kill` dropped per `e5b0d2f` if no clean field).
* **Signal 3 — Match end:** `<10/10>` decided (`<5/5>` P1 + `<5/5>` P2 real end-room wins, pre-written blind screen labels before log read) matched per-match `end_room_of[slot]`; `<5/5>` undecided intervals (incl. `<n>` Escape abort) returned `"unknown"`; Planted Fault #3 (`swapped_endroom_or_winner`, inverting per-match resolved end rooms) dropped `<10/10 -> 0/10>`, **`rc != 0`**.
* **Locked S-1 baseline measurements:**
  * **(a) Dynamic end-room rule:** per-match spawn side (`left_spawner -> dir=+1 -> 32 rCastleRightEnd -> 20 rMatchStats`; `right_spawner -> dir=-1 -> 26 rCastleLeftEnd -> 20 rMatchStats`), observed flipping across slots (`P1` left in `<k1>` matches, `P1` right in `<k2>` matches).
  * **(b) Spawn `x` bands in `rCastleCenter (29)`:** left spawn `<xL +- tol>`, right spawn `<xR +- tol>`.
  * **(c) Match durations & runner timeout:** 10 durations `<min..max, median, p95>` s -> locked `T_max = <T> s`.
* **Close actions on PASS:**
  1. Apply `2f3b3a3` amendments to `PLAN_SELFPLAY.md` (`0fb45d9`) and `DECISIONS.md` (`e5b0d2f`): scripted baseline only (`:85, 88`), 1-step Double-DQN (`:97`), `gamma = 0.999`, `r_room = +-0.15` (or potential `gamma*Phi'-Phi`), `r_kill = +-0.05` (or `0`), `r_T = +1.0/-1.0/-0.5`, `25%` anchors + anchor-only Alarm #3, keep dominant new snapshots / evict `S_prev`, `episode_id` stacking mask, `t_remaining / T_max` obs, 50/50 P1/P2 learner slot + dynamic `dir_of[slot]` canonicalization, S4 single-learner coordination.
  2. Clear `S0` start (`nid-engineer`).
```

## 2026-12-10T23:25Z — S-1 Verdict: PASS (`5564d21`, checklist `2903709`) — S0 plumbing cleared

Verified `5564d21` (`code_pau/league/{fsm,fsm_test,sampler,s1_signals,s1_analyze}.py`, `code_pau/tools/s1_measure.py`) byte-for-byte against `pippi:~/nf-p/code_pau` and re-ran all checks against `pippi:~/nf-p/pau86/results/s1/full/`.

* **Commit & commands verified on `pippi`:** `5564d21`; `league/fsm_test.py` `2/2 OK (0.001 s)`; `league.s1_analyze ... --discover 6` `rc=0` / `--fault wrong_slot` `rc=2`; `tools/s1_measure.py death --reuse` `rc=0 (PASS=true)` / `--fault wrong_slot` `rc=2`; `tools/s1_measure.py matches --reuse` `rc=0 (PASS=true)` / `--fault {stale_log,room_map_mismatch,missing_log_transition,swapped_endroom}` each `rc=2`.
* **Hygiene & reader fixes (`2903709` §§1–2):**
  * `league/{agent,league,roll}.py` absent: **yes** (both Mac and `pippi`).
  * `cpu_probe.py` and `fixtures/screens/` retired in git: **yes** (*minor cleanup for `nid-engineer`: `rm ~/nf-p/code_pau/tools/cpu_probe.py` on `pippi` where the pre-`5564d21` untracked file still sits*).
  * `1a90758` zero-fill / silent dropout masking fixed: **yes** (`all_valid_reads: true`, explicit `valid` masks verified on all 20 kill + 10 free `.npz` files).
  * `3835740` `fsm.py` (`online_prev.log`, header/offset, 12h/24h + midnight + monotone check, `Fighters` `+0xB4/+0xB8` + `ID_MIN..ID_MAX=90000..200000`, `sane()`, `FLOOR`-free `Fighters`, pid-scoped `/tmp/`) + `0` `__Setup` flicker + `n.state` `seq` checks fixed: **yes**.
  * *(Minor note: `s1_measure.py:114` skips lines `404-405` on `--reuse`, omitting `role_type_map`/`role_colour_map` if `matches_summary.json` is rewritten via `--reuse`; blind labels in `matches/*_blind.json` still preserve slot/colour truth.)*
* **Signal 1 — Room transitions:** **`74/74`** logged transitions (`4 -> 17 -> 26..32 -> 20`) matched `online.log` vs `round_boundary` (`0` mismatches, `0` zero-flickers; 1 pre-lobby `50 -> 2` unlogged); flush lag `median = -17.33 ms`, `p95 = -15.35 ms`, `max = -14.78 ms`; `online_snapshot.log` (`250` rows) and **`45/45`** `online*.log` files scanned under `~/nf-p` (`1,296` room lines, `33` PM-header 24h logs) strictly monotone (`0` backward jumps); Planted Fault #1 (`stale_log`, `room_map_mismatch`, `missing_log_transition`) caught **`3/3`** (`rc=2`).
* **Signal 2 — Death (`+0xB4` `idchange`):** **`10/10`** P1->P2 + **`10/10`** P2->P1 (**`20/20`** victim-only, **`0/20`** attacker, independently confirmed across all 20 `.npz` arrays); **`10/10`** kill-free (`5.81..5.85 s`, `kill_seen_on_screen == False`) unchanged (**`0/10`** false fires); **`0/30`** false fires across 30 room transitions (`dw1_destroyed` dropped `9/30` on room advances, `present` missed `1/20`); Planted Fault #2 (`wrong_slot`) victim **`0/20`**, attacker **`20/20`**, **`rc=2`**.
* **Signal 3 — Match end:** **`10/10`** decided (`5/5` P1 + `5/5` P2 real end-room wins; `*_blind.json` mtimes verified `0.93..0.96 s` after `mem_ev` `room=20` and strictly before `trace.json`, banner pixels `2680` vs `0`) matched per-match `end_room_of[slot]`; **`5/5`** undecided intervals (4 active fighting + 1 Escape/pause `FORFEIT` `29 -> 20`) returned **`"unknown"`**; Planted Fault #3 (`swapped_endroom`) dropped **`10/10 -> 0/10`**, **`rc=2`**.
* **Locked S-1 baselines & close actions completed:**
  * Dynamic end-room rule (`left_spawner -> dir=+1 -> 32 -> 20`; `right_spawner -> dir=-1 -> 26 -> 20`, `P1` left in `8`, `P1` right in `2`), spawn `x` bands (`{936.7, 1063.0} +- 10 px`), and `T_max = 90 s` (`31.89..35.95 s`, median `33.65 s`, p95 `35.85 s`) recorded in `DECISIONS.md`.
  * Applied `2f3b3a3` amendments to `PLAN_SELFPLAY.md` + `DECISIONS.md`, advanced `docs/STATE.md` to **S0 (plumbing)**, and refreshed `docs/README.md`.
  * **`nid-engineer` is cleared to start S0 (plumbing).**

## 2026-12-11T00:42Z — Audit of `fd9f4fe` (`state/mail/engineer.md` §§1–3: PBRS terminal boundary, GO-arrow/sword obs, and S0 `s0_measure.py` design)

Reviewed `fd9f4fe` (`state/mail/engineer.md:10-40`) against `Ng et al. (1999)`, `PLAN_SELFPLAY.md` (`d625ba3`), and `DECISIONS.md` (`e5b0d2f` / `0124e1d`).

### 1. Required math fix — PBRS terminal boundary (`fd9f4fe:24`)

* **Do NOT force `r_room = 0.0` on `done = True` (`end_room -> 20` or timeout).** Setting `r_room = 0.0` on terminal transitions is mathematically equivalent to `Phi(s_terminal) = Phi(s_{T-1}) != 0`, which breaks Ng et al. (1999) policy-invariance telescoping (`sum_{t=0}^{T-2} gamma^t r_room(t) = gamma^{T-1} * Phi(s_{T-1}) != 0`):
  * Wins (`d = +3`, `Phi = +0.45`) effectively pay `+1.45` and losses (`d = -3`) pay `-1.45`.
  * **Critical timeout arbitrage:** at `60 s` (`900` steps, `gamma = 0.999`, `gamma^899 = 0.4068`), timing out at `d = +3` earns `Phi(+3) * gamma^899 = +0.1831` against `r_T = -0.5 * gamma^899 = -0.2034`, erasing **90%** of the timeout penalty (`-0.0203` net vs `-0.2034`) and paying the agent to stall ahead rather than risk losing.
* **Required rule (`Ng et al. 1999` Theorem 1):** define **`Phi(s_terminal) = 0.0`** on ALL terminal transitions (`done = True`: win, loss, AND timeout), and map `rCastleSuddenDeath (33)` to `d = 0` (`Phi = 0.0`). On `done = True`, **`r_room(T-1) = gamma * 0.0 - Phi(s_{T-1}) = -Phi(s_{T-1})`**:
  * Telescoping sum from `rCastleCenter` (`Phi(0) = 0`) is identically **`0.0`** for every win, loss, timeout, and room ping-pong (`r_T = +1.0 / -1.0 / -0.5` preserved exactly; timeout at `d = +3` returns `-0.2034`, zero stalling arbitrage).
  * **No negative win-step penalty:** at `32 -> 20` (`d = +3`), `+0.45` was *already* paid across `29 -> 30 -> 31 -> 32`; returning `-0.45` on `32 -> 20` leaves `r_{T-1} = +1.0 - 0.45 = +0.55 > 0` (`max |Phi| = 0.45 < 1.0`). Crossing `32 -> 20` immediately gives `Q = +0.55`, whereas stalling 1 step in `32` gives `(0.999 - 1) * 0.45 + 0.999 * 0.55 = -0.00045 + 0.54945 = +0.54900 < +0.55` (`+0.001` immediate advantage, identical to unshaped `+1.0 - 0.999 * 1.0`).
* Made `Phi(terminal) = 0` and `d=0` on room `33` explicit in `PLAN_SELFPLAY.md` and `DECISIONS.md`.

### 2. Audit of `fd9f4fe` §1 (GO-arrow / sword obs) & §3 (`s0_measure.py` vs `e5b0d2f`)

* **§1 GO-arrow & sword/armed state:** `idchange`-derived `arrow_owner` cross-checked with `FrameStream.arrow_and_dir()` is sound; note two edge cases before wiring `fsm`/`slots`:
  1. **Mutual kills:** if both slots change `+0xB4` in the same interval, `arrow_owner` must resolve from `FrameStream.arrow_and_dir()` (or `0`/unknown) rather than defaulting to either slot.
  2. **High platforms in `rCastleLeftA/B`/`rCastleRightA/B`:** confirm `[:55]` HUD crop remains fighter-free when fighters stand on raised ledges, not only on `rCastleCenter` floor (`y = 192 -> 150`).
* **§3 `s0_measure.py` requirements before S0 grading (`DECISIONS.md` `e5b0d2f`, `0124e1d`):**
  1. **Both P1 and P2 + signed `walk`:** `20/20` active and `20` suppressed trials must test **both slots** (e.g. `10` P1 + `10` P2 per action; `50 + 50` lag presses) and **both directions** for `walk` (`advance` + `retreat`). Replace `|dx * sign| >= 2.0` (`fd9f4fe:35`) with **signed** `dx * expected_sign >= 2.0 px` (`0124e1d`: *"the record step matches the key's sign"*), otherwise an inverted-key fault passes `abs()`.
  2. **Live-arena suppressed controls (`0/20`):** include `20` live-arena silent/wrong-slot intervals (idle/opponent-moving, no target key sent) using the **exact** same `walk`/`jump`/`attack` detectors to prove `0/20` false positives.
  3. **`attack` criterion (`dx * facing >= 1.5` + sword ROI):** verify in the sweep that `dx * facing >= 1.5 px` holds `20/20` from standstill, near walls, and whether unarmed vs armed differs; report silent-control pixel margin for the sword-extension ROI.
  4. **100-press lag (`median <= 100 ms, p95 <= 200 ms`) & `60 s` loop Hz:** report `t_mem - t_send`, end-to-end `t_screen - t_send` (`t_frame_ready - t_send`), and `FrameStream` inter-frame `dt` (`median, p95, max`) separately; verify `FrameStream` does not queue/lag buffered `x11grab` frames over the `60 s` full read+act loop (`e5b0d2f` fails on an unverified loop rate or `p95 > 200 ms`). Also confirm simultaneous P1+P2 `n.spy_key` (`XTEST`) sends do not drop or stick keys.
  5. **Planted faults (`exit != 0`):** test at least `--fault wrong_sign` (inverted `left <-> right` caught by signed `walk`), `--fault wrong_slot` (swapped P1/P2 keys/records), and `--fault lag_exceeded` (`+250 ms` synthetic screen lag caught by `p95 <= 200 ms`).

### 3. Doc hygiene cleanup (`README.md`, `PROVEN.md`, `ROOM_NAMES.md`, `PROTOCOL.md`, `code_pau/docs/`)

* Rewrote stale root `README.md` (`train_win.py` / `neuro.py` / `TRAINING` / `I1 red` / `NOTES.md`) for `nid-league` (`PLAN_SELFPLAY.md`, `docs/README.md`, `docs/STATE.md`, `DECISIONS.md`, `docs/history/INDEX.md`).
* Added provenance/archive header notes in `docs/PROVEN.md` (and fixed stale `docs/PLAN_SWARM.md` link at `:21` -> `docs/history/PLAN_SWARM.md`) and `docs/ROOM_NAMES.md` (`NOTES.md` -> `docs/history/NOTES-2026-11-and-earlier.md`, `fsm.py` `ROOM_MAP`).
* Verified `docs/PROTOCOL.md` (`412` L, zero stale pointers) and `code_pau/docs/` (upstream `origin/main` mirror, kept untouched per `AGENTS.md` rule 8).

## 2026-12-11T14:28Z — Read-only audit of `code_pau/tools/s0_measure.py` (`629` L) & pre-league `docs/` archive cleanup

### 1. Read-only audit of `code_pau/tools/s0_measure.py` (untracked locally; left untouched)

Checked `code_pau/tools/s0_measure.py` (`AST OK`) against `1a030a4` (`state/mail/critic.md:30-55`) and `DECISIONS.md` (`e5b0d2f` / `0124e1d`). Note: `pippi:~/nf-p/pau86/results/s0/s0_raw.json` (and `s0_summary.json`) could not be inspected yet and `--reuse` / `--fault` could not be re-run because `idealab-login` bastion port 22 is timing out (`bastion=down artemis=down pippi=down` in `lab-watch.log`); live S0 grading waits on SSH recovery.

* **What matches `1a030a4` & `e5b0d2f`:**
  * **Both slots & signed `walk` (`run_action_gate` `:207-296`, `verify_s0` `:504-531`):** runs `20` active + `20` live-arena suppressed (`10` silent + `10` opponent-moving at `:240-247`) per action (`120` total), balanced **`10` P1 + `10` P2** (`:215`). `walk` checks signed `(dx * sign) >= 2.0` (`:507-509`) across both `sign = +1` and `-1` (`:222-226`).
  * **Suppressed controls & `attack` ROI (`:523-529`):** suppressed trials use the exact same `eval_action(t)` detector (`0/20` required) and `s0_summary.json` logs `roi_l1_active_min_med` vs `roi_l1_supp_med_max`.
  * **100-press lag (`run_press_lags` `:377-439`):** `count=100` balanced **`50` P1 + `50` P2** (`:383`), waits for a fresh `TimedFrameStream` frame (`:387-390`), and reports `mem_lag_ms` (`t_mem - t_send`) and end-to-end `screen_lag_ms` (`t_scr - t_send`) against `median <= 100 ms, p95 <= 200 ms`.
  * **Loop Hz (`run_hz_benchmark` `:299-374`):** benchmarks `unthrottled` (`10 s`) + `paced_15hz` (`60 s`) full read+act loop (`nid_watch_<pid>` room, batched `Fighters.read()`, `TimedFrameStream`, `LogTailer`, atomic P1+P2 `kd`/`ku`) and records `true_hz`, `grab_dt_ms_{median,p95,max}`, `frame_age_ms_{median,p95}`, and `read_drops`.
  * **Planted faults (`:504-577`, `:623`):** `--fault {wrong_slot,wrong_sign,suppressed_fake,lag_exceeded}` all exist and exit `2` (`sys.exit(2)` at `:572`) without overwriting `s0_summary.json` on `--reuse --fault`.

* **Gaps / edge cases to address or inspect alongside `s0_raw.json`:**
  1. **`hz_ok` ignores `FrameStream` lag/stall metrics (`:542`):** `hz_ok` asserts only `true_hz >= 14.0` and `read_drops == 0` on `paced_15hz`; `grab_dt_ms_p95` and `frame_age_ms_p95` (`:365-369`) are logged but unasserted, so a stalled/buffered `x11grab` pipe would pass `hz_ok`.
  2. **`lag_ok` permits 5 dropped presses with right-censored percentiles (`:540-541`):** `len(mem_lags) >= 95 and len(scr_lags) >= 95` filters out `None` (> `400 ms` timeouts) before computing `median`/`p95`, understating `p95` if any press times out (`e5b0d2f` specifies 100 presses; require `100/100` or censor misses at `400 ms`). Also `:411, :416` use `abs(...)` rather than signed delta, and `t_scr - t_mem` is not summarized separately.
  3. **Silent `facing` fallback & OR-gate on `attack` (`:284, :512-513`):** if `find_body_records` (`:83-99`, type `74` `id == fighter_id + 1`) misses a slot or `face0` is `None`, `:284` falls back to `sign` (`idx % 2`, not actual facing) without recording a `body74_bound` count in `s0_summary.json`; `attack` ORs `roi_l1 >= 80000` with `spr_changed` without reporting `spr_changed` counts. `verify_s0` also does not assert per-slot `10+10` / `50+50` balance explicitly.
  4. **Simultaneous P1+P2 `n.spy_key` (`:167-204, :330-345`):** `run_hz_benchmark` sends batched `kd`/`ku`, not `n.spy_key` (`key <sym> <ms>`). Acceptable if `league/slots.py` uses `spy_edge` (`kd`/`ku`) exclusively (confirm explicitly at S0 close).
  5. **Minor `/tmp` leftovers (`:89, :448`):** `/tmp/s0_b74_{pid}_{a:x}.bin` and `/tmp/s0_sib_{pid}_{a:x}.bin` are pid-scoped but not unlinked after region scans.

### 2. Pre-league `docs/` archive pass (`docs/history/INDEX.md`)

* **Verified already archived / active-pointer:** `docs/REWARD_DESIGN.md` and `docs/PREREG-ROUND-TALLY*.md` (`5` files) were already 5-line archive stubs; `docs/FINDINGS.md` and `docs/EXPERIMENTS.md` were already 1-line canonical pointers to `code_pau/docs/`.
* **Kept active:** `docs/PROTOCOL_GAPS.md` (`27` L) stays in `docs/` (referenced by `AGENTS.md:18` and `docs/README.md:51` as the standing `PROTOCOL.md` gap list).
* **Archived verbatim -> `docs/history/` with 5-line stubs & sha256/count verification:** `OUTCOME_MANIFEST.md` (`68` body L, `7` headings, sha256 `253913641fbef92b140f7e4e47553d16a60678a66e1c69f6f6368467a9aac003`), `PREREG-INTERIM-REWARD-CHECK.md` (`90` body L, `8` headings, sha256 `02ce13adb23605f80b38f8c422947bf8264c8ff433af243103970f669d0e724f`), `PREREG-OPTION2-PRODUCED-WIN.md` (`99` body L, `8` headings, sha256 `6f2ba0159419763e11dd7795b478129d71b11e1353ca3db6f6a489fc19f2b9cd`), `TOOLS_INVENTORY.md` (`93` body L, `6` headings, sha256 `be8626667af6d97d520cc2db60c4fea4c529a4ad2a51e18d6b716aebc4ae9c0e`). Updated `docs/history/INDEX.md` (`39` files, `23,852` lines) and `docs/README.md`.

## 2026-12-11T14:43Z — Cleanup inventory: remaining `docs/` archive + `code_pau/tools/` pre-league audit

### 1. Remaining `docs/` inspection & archival (`docs/history/INDEX.md`)

* **Kept active:** `docs/REPO_QUALITY.md` (`47` L) and `docs/REPO_SCORE.md` (`42` L) stay in `docs/` (linked by `AGENTS.md:61` and `docs/README.md:51` alongside `docs/PROTOCOL_GAPS.md`; `REPO_SCORE.md` dates from `2026-11-26` I1 v3 and awaits a `nid-league` rescore after S0). `docs/nn_diagram.{png,svg}` stay in place per `results/README.md` (`docs/STATE.md` item 6).
* **Archived verbatim -> `docs/history/` with 5-line stubs & sha256/count verification against `5faffff`:**
  * `INTERFACE.md` (`78` body L, `4` headings = `1# + 3## + 0###`, body sha256 `69e61dddc5d76f1e44f86465422dfe08b6df435e146683e3d5e6e5070069c2a3`)
  * `LINUX.md` (`52` body L, `5` headings = `1# + 4## + 0###`, body sha256 `f722b04de1fbe2b7b71552c5716beed253ca14730ce2f2441ce67c157ac1379a`)
  * `PAU_TRAIN_SETUP.md` (`77` body L, `8` headings = `1# + 7## + 0###`, body sha256 `68d9e833f0545e8c335ad0ec0b638d9e70e791916f302676af4b72d0b0df8e70`)
  * `RUN_RECIPE.md` (`40` body L, `1` heading = `1# + 0## + 0###`, body sha256 `19cf55a441dc9d38dcc90fa1567a1735c7c3f0359ecf38d43d03aab74fe9a3ab`)
  * `nn_diagram.md` (`67` body L, `2` headings = `1# + 1## + 0###`, body sha256 `8ad75e0c1d62e38283c700e8956519a0a98402ae9394c9e0960d98798850a7a1`)
* Updated `docs/history/INDEX.md` (`44` files, `24,195` lines) and `docs/README.md`.

### 2. Read-only `code_pau/tools/` & `code_pau/` pre-league inventory (no code edited/deleted)

* **`code_pau/tools/` (`124` files = `123` tracked + untracked `s0_measure.py`; `22,314` lines total):**
  * **Upstream Pau (`origin/main:tools/`, `4` files, `489` L):** `check_env.py`, `claim.py`, `export_session.py`, `montage.py` — keep untouched (`AGENTS.md` rule 8).
  * **Active `nid-league` / core runtime (`5` files, `2,523` L):** `doctor.py`, `identity.py`, `outcome_events.py`, `s0_measure.py` (untracked), `s1_measure.py`.
  * **Claim-cited pre-league (`17` files, `4,358` L + `11` transitive imports/refs from claim scripts & root `tools/`):** `_check_flags.py`, `enter_live.py`, `entry_health.py`, `entry_health_test.py`, `gml.py`, `outcome_events_test.py`, `parse_names.py`, `plan03_live_fit.py`, `press_map_proof.py`, `produced_win_probe.py`, `rederive_path.py`, `role_probe.py`, `round_outcome_proof.py`, `round_outcome_test.py`, `round_source_proof.py`, `score.py`, `travel.py` (plus transitive `death_detector.py`, `defect_checks.py`, `entry_swap_check.py`, `i1_fighter_identity.py`, `match_present_probe.py`, `p1_impact_probe.py`, `pair_frame_table.py`, `rig_gate.py`, `room_sequence_proof.py`, `round_tally_probe.py`, `smoke20.py`) — keep until recorded claim commands (`state/claims.jsonl`, `state/_claim_*`, root `tools/`) are explicitly retired.
  * **Remaining dead pre-league probes/scripts (`87` files = `21` record-only non-transitive + `66` unreferenced):** zero callers in `code_pau/league/`, `nidstate.py`, `nidlinux.py`, `state/claims.jsonl` / `state/_claim_*`, or their transitive imports (`train_win.py` `3,973` L, `train_state.py` `1,749` L, and `neuro.py` `216` L remain untouched for provenance and deleted-from-loop per `PLAN_SELFPLAY.md`). Safe future cleanup candidate for `nid-engineer` (`git show` recovers any removed script).

## 2026-12-11T15:02Z — Read-only audit of `1017290` (`s0_measure`), `e6c5193` (`league/slots`), `3a167e3` (`league/reset`) & `code_pau/tools/archive/` batch

Locally verified `29/29` unit tests pass (`0.516 s`) via `.venv/bin/python -m unittest league/fsm_test.py league/slots_test.py league/reset_test.py league/league_test.py league/metrics_test.py tools/s0_measure_test.py -v` (`2 + 7 + 4 + 5 + 6 + 5`), plus `bash state/_claim_entry_health_test.sh` (`14/14 OK`, `0.028 s`).

### 1. Audit of `1017290` (`code_pau/tools/s0_measure.py` `689` L + `s0_measure_test.py` `193` L vs `5faffff`)

All five `5faffff` gaps are addressed in code and tested offline (`5/5` tests pass, all 5 CLI `--fault {wrong_slot,wrong_sign,suppressed_fake,lag_exceeded,hz_stalled}` exit `2`):
* **Fixed:** `hz_ok` (`:593-600`) now gates `grab_dt_ms_p95 <= 60.0`, `frame_age_ms_p95 <= 80.0`, `p1_moved_steps > 0`, `p2_moved_steps > 0`, plus `--fault hz_stalled`; `lag_ok` (`:580-591`) requires `100/100` hits (`50` P1 + `50` P2), censors misses at `400.0 ms`, uses signed `(x - x0) * sign` (`:437, :442`), and reports `scr_minus_mem_{n,median,p95}`; `attack` (`:242-244, :302-303, :534-538`) tracks `body74_bound`, drops the `sign` fallback and `or spr_changed` OR-gate (`ATTACK_ROI_L1_MIN = 80000` mandatory), and verifies `10+10` / `>= 4` walk dir balance; `actuation_mode = "spy_edge"` is explicit (`:319, :383`); `_unlink_quiet` cleans `/tmp/s0_*` scans.
* **Minor edge note:** `run_press_lags` (`:414-415`) calls `st0 = ft.read()` after the `0.15 s` frame wait without guarding `st0.get(sl, {}).get("rec")` (safe unless a transient read drop occurs there). Live S0 grading awaits `pippi` SSH recovery to inspect `s0_raw.json` and run `--reuse` + `--fault` on `pippi`.

### 2. Audit of `e6c5193` (`code_pau/league/slots.py` `254` L + `slots_test.py` `103` L)

* **Matches `PLAN_SELFPLAY.md` (`d625ba3`) & `1a030a4`:** `254` L (`<= 300`); `bind_match_dirs` (`:50-62`) dynamically maps `left_spawner -> dir=+1 -> 32`, `right_spawner -> dir=-1 -> 26`; `pbrs_room_reward` (`:78-82`) sets `Phi(terminal) = 0.0` on `done=True` and `d=0` on `rCastleSuddenDeath (33)` (`slots_test.py` verifies discounted telescoping sum `0.0`); `SlotDispatcher` (`:173-242`) batches atomic `kd`/`ku` (`spy_edge`) across disjoint P1/P2 keys with `HOLD_MS = 80` and >= 1-step impulsive `ku -> kd` edge; `canonical_obs` + `scripted_action` pass mirror invariance (`7/7` tests pass).
* **Two items to verify on `pippi` before S2:**
  1. **`155/244` `+0xD8` facing (`slots.py:148-149` vs `s0_measure.py:102-104`):** `fsm.Fighters.read()` reads `+0xD8` from the `155/244` controller record, whereas `s0_measure.py` bound `type 74` body records (`id == fighter_id + 1`) for `facing`/`spr` (and `fd9f4fe` showed `+0xBC` `spr` frozen on `155/244`). Confirm on `pippi` that `155/244` `+0xD8` flips `-1.0/+1.0` dynamically in play (not frozen like `+0xBC`); if frozen, read `type 74` `+0xD8` or drop `me_face`/`them_face`.
  2. **Minor notes:** `SlotDispatcher.apply` (`:218-230`) can hold `a`+`d` simultaneously for 1 step (`< 80 ms` hold window) on an immediate reversal; `me_pos` (`:135`) normalizes around `X_MAX / 2 = 971.5` vs `rCastleCenter` spawn midpoint `999.85` (`0.482` vs `0.453`, benign for `scripted_action`).

### 3. Audit of `3a167e3` (`code_pau/league/reset.py` `292` L + `reset_test.py` `168` L vs S1 gate `e5b0d2f`)

* **Matches S1 structure (`4/4` tests pass):** `292` L (`<= 300`); `Escape`-once guard (`:217-220`) + `ALLOWED_MENU_KEYS` + pre-`Return` screen+`last_log_room` gate (`:221-227`); `verify_reset` (`:91-124`) enforces all 4 post-reset checks (post-`reset_t0` `rCastleCenter` log + monotone, `room==29` + `1/1` alive, `{936.7, 1063.0} +- 10 px` + `y >= 186.0`, unchanged `expected_type_of`); `5/5` planted faults (`wrong_menu_key`, `stale_log_line`, `missing_presence`, `bad_spawn_x`, `changed_type_ids`) rejected; `2` consecutive failures raise `ResetFailStop` (`:289-292`).
* **Gaps to fix/verify before running the 50-reset S1 gate on `pippi`:**
  1. **`pause_highlight_y(...) is None` blindly sends `Return` (`reset.py:261-265`):** if `pause_highlight_y(fr)` returns `None` (e.g., on the `"FORFEIT -> YES/NO"` confirmation prompt or if the highlight box misses `85:142, 85:120`), `if ym is not None and ...:` is False and falls through to `send_checked("Return", ..., screen_ok=True)` without knowing which row is selected (could hit `RESUME`, `RESTART`, `NO`, or `QUIT`). Require an explicit non-`None` highlight match (or separate `FORFEIT` vs confirm check) before sending `Return` in `ARENA_ROOMS`.
  2. **`park_on_ready` hardcodes `1=yellow, 2=orange` (`reset.py:236`):** `LiveResetEnv.__init__` accepts `col_of` (`:142`) but never uses it; `park_on_ready` assumes `1 -> yellow -> left` and `2 -> orange -> right`. Pass/use empirical `col_of` (and check actual READY-screen colour/side behaviour on `pippi`) so a swapped colour binding never chases the wrong sprite.
  3. **`rMainMenu` / `rMultiMenu` (`rm in (2, 3)`) untested (`reset.py:268-273`, `reset_test.py:124-131`):** `ResetTest` covers 6 states (`match_stats`, `castle_center`, `off_center`, `pause_menu`, `lobby`, `level_select`) but neither exercises `rm in (2, 3)` (`rMainMenu`/`rMultiMenu`) nor verifies `box[2] <= box[0] + 24` selects `MULTIPLAYER -> LOCAL VERSUS` (not `TRAINING` or `SINGLE PLAYER`). Defer/verify `rm in (2, 3)` explicitly or delegate cold menu entry to `nidstate.enter_match_v2`.
  4. **`LiveResetEnv.read_fighters` default (`reset.py:185`):** always pass key-proven `expected_type_of` (falling back to `{1: 155, 2: 244}` when `None` is unsafe across swapped-type launches).

### 4. Cleanup — moved `36` strictly unreferenced dead pre-league `code_pau/tools/` scripts to `code_pau/tools/archive/`

* Grepped the entire active repository (excluding `docs/history/`, `state/mail/`, `loop/`, `results/`) to confirm **0** callers and **0** active doc/claim/tool references for all `36` moved files (`3,905` lines; added `code_pau/tools/archive/README.md`). Kept `train_win.py`, `train_state.py`, `neuro.py`, `identity_test.py`, `travel*_test.py`, upstream Pau tools (`4`), active `nid-league` tools (`5`), and all `17 + 11` claim-cited tools untouched. Re-verified `29/29` `league/*_test.py` + `tools/s0_measure_test.py` pass (`0.516 s`) and `state/_claim_entry_health_test.sh` (`14/14 OK`) after the move.

## 2026-12-11T15:30Z — Read-only audit of `46989b3` (`league/league`) and `c25839c` (`league/metrics`), plus `29`-tool archive batch 2

Locally verified `29/29` unit tests pass (`0.629 s`) on `552fea7` via `.venv/bin/python -m unittest league/fsm_test.py league/slots_test.py league/reset_test.py league/league_test.py league/metrics_test.py tools/s0_measure_test.py -v` (`2 + 7 + 4 + 5 + 6 + 5`) and `32/32` (`0.564 s`) post-archive on `fc95e8c` (`2 + 7 + 7 + 5 + 6 + 5`), plus `bash state/_claim_entry_health_test.sh` (`14/14 OK`, `0.009 s`).

### 1. Audit of `46989b3` (`code_pau/league/league.py` `218` L + `league_test.py` `118` L vs `PLAN_SELFPLAY.md` `d625ba3` & `DECISIONS.md` `e5b0d2f` / `2f3b3a3`)

* **Matches `PLAN_SELFPLAY.md` & `DECISIONS.md` (`5/5` tests pass):** `218` L (`<= 300`); starts with `scripted_anchor` (`:72`) plus optional `s2_anchor` (`:79-82`, never evicted); `sampling_distribution()` (`:114-130`) allocates `anchor_share` (`0.25` default, mutable for `0.50` alarm response) uniformly across active anchors and switches non-anchors from uniform (`len(active) < 5`) to PFSP `(1 - win_rate)^2` with weight floor and uniform mix floor `0.05` (`:44-53`); `snapshot_every` validated in `[200, 400]` (`:60-61`); `evaluate_candidate` (`:154-184`) enforces `K = 20` against `nearest_predecessor()`, discards `<= 1/20`, keeps both on `2..18/20`, keeps candidate and evicts `S_prev` on `>= 19/20` unless `S_prev.is_anchor`, and persists atomically (`save`/`load` `:186-218`).
* **Cross-module bug + minor gaps to fix before `roll.py` wires `league.py` + `metrics.py`:**
  1. **Outcome string & timeout-score mismatch (`league.py:137-151` vs `metrics.py:21, 55`):** `LeaguePool.record_match` accepts only `("win", "loss", "draw")`, raising `ValueError` on `"timeout"` (the string `metrics.py:21` requires in `VALID_OUTCOMES`), and scores `"draw"` as `0.5` in `opp.win_rate`, whereas `metrics.summarize_slice` (`:55, 59`) computes `win_rate = wins / n` (counting `"timeout"` as `0.0`). Align on `"timeout"` (or map `"timeout"` explicitly in `record_match`) and decide whether PFSP `opp.win_rate` scores timeouts as `0.0` (matching `metrics.py` `win_rate`) or `0.5`.
  2. **`LeaguePool.__init__` bounds (`:59-64`):** `anchor_share` is not validated in `[0.0, 1.0]`, and `pfsp_probabilities` (`:51`) mixes `(1 - 0.05) * (w / w_sum) + 0.05 / n` before scaling by `1 - anchor_share` (benign for small pools; per-member floor shrinks as `1/n` once `n > 15` non-anchors accumulate).

### 2. Audit of `c25839c` (`code_pau/league/metrics.py` `206` L + `metrics_test.py` `155` L vs `PLAN_SELFPLAY.md` `d625ba3` & `DECISIONS.md` `e5b0d2f` / `0124e1d`)

* **Matches `PLAN_SELFPLAY.md` & `DECISIONS.md` (`6/6` tests pass):** `206` L (`<= 300`); streaming flushed JSONL (`:33-44`); `compute_metrics` (`:79-91`) excludes invalid/aborted outcomes from `valid` (`aborted_n` counted separately) and computes primary trailing-100 anchor win rate plus `kills_per_match`, `kill_ratio` (`k_ours / k_theirs`), `net_rooms_per_match`, `rooms_per_match`, and `median_match_length_s`; `bootstrap_s3_ci` (`:94-118`) resamples `n_boot=10000` over anchor matches for ratio-of-means `kr_diff` and `wr_diff` with `pass_s3` requiring both 95% lower bounds `> 0.0`; `evaluate_alarms` (`:121-174`) implements exact thresholds (`timeouts > 0.30` on `n >= 100`, `mutual_pacifism >= 0.10` of timeouts with `0` kills and `0` rooms, `kills_or_rooms_collapse` on `>= 50` anchor matches with `win_rate >= baseline` and kills or rooms `< 0.70 * baseline`, `pool_collapse > 0.60` single opponent); `AlarmTracker` (`:177-206`) requires 2 consecutive clean evaluations and records both `cleared_by` windows on the fire record.
* **Three edge cases to handle before S3 / `roll.py` wiring:**
  1. **`AlarmTracker.update` window-cadence contract (`:184-203`):** `update(window_id, records)` treats every call as a new window. If `roll.py` calls `update()` on every match over a sliding window, two consecutive matches crossing `31/100 -> 30/100` clear an alarm in 2 matches instead of two 100-match windows (`DECISIONS.md:5324, 829`). Document/enforce per-window cadence in `roll.py`, and add `AlarmTracker` state persistence or log reconstruction across S3/S4 restarts.
  2. **`mutual_pacifism` single-timeout sensitivity (`:133-135`):** matches the literal `DECISIONS.md:835` formula (`>= 10%` of timed-out matches), so `1` zero-kill/zero-room timeout out of `100` matches (`timeout_n=1`, `pac_rate=1.0`) triggers `stop_collecting`. Confirm whether a minimum `timeout_n` floor is wanted before S3, or keep literal.
  3. **`bootstrap_s3_ci` zero-denominator crash (`:108-110`):** raises `ValueError` if any of the `10,000` resamples draws `kt_sum == 0` (possible on a `50`-anchor sample if a strong policy concedes `<= 2` opponent kills total).

### 3. Cleanup — archived `29` dead pre-league `code_pau/tools/` scripts (`65` total in `code_pau/tools/archive/`)

* Verified `0` callers in `code_pau/league/`, `nidstate.py`, `nidlinux.py`, `train_win.py`, `train_state.py`, `neuro.py`, `state/claims.jsonl`, `state/_claim_*`, root `tools/`, `scripts/`, `bin/`, and `0` active-doc references (`README.md`, `AGENTS.md`, `PLAN_SELFPLAY.md`, `docs/{README,PROTOCOL,PROTOCOL_GAPS,PROVEN,ROOM_NAMES,REPO_QUALITY,REPO_SCORE}.md`, `docs/STATE.md` active top block, `code_pau/DEPLOYED_AT.md`, `code_pau/docs/`), then moved `29` scripts (`3,939` lines) via `git mv` to `code_pau/tools/archive/` (committed alongside `nid-engineer`'s `fc95e8c`; `65` files, `7,844` lines total) and updated `code_pau/tools/archive/README.md`.
* Kept `60` files in `code_pau/tools/`: `4` upstream Pau, `6` active `nid-league` (`doctor.py`, `identity.py`, `outcome_events.py`, `s0_measure.py`, `s0_measure_test.py`, `s1_measure.py`), `17 + 11` claim-cited/transitive, `15` `train_win.py` imports / kept tests (`fast_state*`, `hold_*`, `i1_ready_nav.py`, `identity_press_pixels.py`, `identity_test.py`, `nid_state_bridge.py`, `row_outcome*`, `travel*_test.py`), and `7` legacy farm/protocol-referenced scripts (`entry_census_probe.py`, `nidstate_entry_test.py`, `run_detached.sh`, `run_pid.sh`, `run_train.sh`, `run_train_loop.sh`, `stall_watch.py`).
* Re-verified post-move on `fc95e8c`: `32/32` unit tests pass (`0.564 s`, `league/{fsm,slots,reset,league,metrics}_test.py` + `tools/s0_measure_test.py`) and `bash state/_claim_entry_health_test.sh` passes (`14/14 OK`, `0.009 s`).

## 2026-12-11T15:45Z — Read-only audit of `1f03f95` (`league/agent`), `c3b71b9` (`league/roll`), `75d51c3` (`044ea3e` fixes), and `docs/REPO_SCORE.md` refresh

Locally verified `42/42` unit tests pass (`0.646 s`) on `75d51c3` via `.venv/bin/python -m unittest league/fsm_test.py league/slots_test.py league/reset_test.py league/league_test.py league/metrics_test.py league/agent_test.py league/roll_test.py tools/s0_measure_test.py -v` (`2 + 7 + 7 + 5 + 6 + 5 + 5 + 5`) and `bash state/_claim_entry_health_test.sh` (`14/14 OK`, `0.008 s`). All 7 `code_pau/league/*.py` modules sit `<= 300` lines (`fsm` 261, `slots` 260, `reset` 288, `league` 223, `metrics` 222, `agent` 279, `roll` 296).

### 1. Audit of `1f03f95` (`code_pau/league/agent.py` `279` L + `agent_test.py` `157` L)

* **Matches `PLAN_SELFPLAY.md` (`d625ba3`) & `DECISIONS.md` (`e5b0d2f`):** `279` L (`<= 300`); `obs_vector` (`:27-32`) delegates to `slots.canonical_obs` (`OBS_DIM=10`, mirror-invariant under `dir_of[slot]`, `arrow_owner in {-1, 0, +1}`, `t_remaining / T_max` clamped to `[0, 1]`); `ReplayBuffer` (`:44-126`, capacity `300_000` single frames) stores `(episode_id, step_idx, room_id, obs, action, reward, next_obs, done, slot, opp_id)`; `stack_at` (`:83-104`) uses `max_back = (idx - _ptr) % capacity` on full buffers and requires `episode_id[j] == ep` and `step_idx[j] == s0 - off` so prefixes clamp cleanly to the episode start without crossing episode boundaries or ring-wrap seams; `DoubleDQN` (`:153-280`) implements 1-step Double-DQN (`gamma = 0.999`, Huber loss, online argmax + target Q-eval with `(1 - done)` zero bootstrap, verified by finite-difference gradient and decoupling checks in `agent_test.py` `5/5 OK`), Adam + grad clip `10.0`, hard target sync (`500`), and atomic `.npz` `save`/`load` (`tmp` ends with `.npz` so `np.savez` does not append a second suffix).

### 2. Audit of `c3b71b9` + `75d51c3` (`code_pau/league/roll.py` `296` L + `roll_test.py` `186` L)

* **Matches `PLAN_SELFPLAY.md`, `DECISIONS.md`, & `1a030a4` (`5/5` tests pass):** `296` L (`<= 300`); 50/50 P1/P2 learner slot randomization (`:73`) with dynamic `dir_of`/`end_room_slot` (`:75`); PBRS `slots.pbrs_room_reward(..., done=done)` (`:146-147`) sets `Phi(terminal) = 0.0` so `disc_room_sum == 0.0` across wins, losses, and timeouts; `+0xB4` `idchange` (`:106-110`) fires victim-only `r_kill = +-0.05` and calls `env.repin`; mutual kills (`died[1] and died[2]`, `:121-122`) fall back to `env.read_arrow_owner()`; `rm == 20` with `winner not in (1, 2)` classifies as `"aborted"`, excludes `ep_trans` from `ReplayBuffer` (`:154, :159`), and skips `pool.record_match` / `alarm_tracker` (`:261`); streams every match row to `matches.jsonl` (`:259`).
* **Items to fix/verify before S2 live runs on `pippi`:**
  1. **`LiveMatchEnv._init_fighters` re-scans `ident.census` with `max(id)` (`roll.py:46-56`):** `run_match` clears `env.ft = None` (`:76-77`) immediately after `reset_sess.reset_round()`, and `_init_fighters` calls `ident.census(self.pid)` taking `max(..., key=id)` among `50 <= y <= 250`. Because live rounds can hold multiple `155`/`244` instances (`critic.md:26`), pass the verified `{addr, id, type}` records directly from `reset_round()` (or filter near `spawn_x`) so `_init_fighters` cannot bind a non-fighter statue.
  2. **`LeagueRunner` drops `AlarmTracker` state, `_ep_counter`, and `FrameStream` in CLI `main()` (`roll.py:215-219, 245-275, 290-291`):** `75d51c3` added `AlarmTracker.to_dict()/from_dict()`, **but `LeagueRunner` never saves/loads `alarm_tracker`** and initializes `_ep_counter = 0` even when `matches.jsonl` already has rows (colliding `episode_id` across restarts). Also `main()` constructs `LiveMatchEnv(iid=a.iid)` with `frame_stream=None` (so `read_arrow_owner()` always returns `0`, `reset_round` falls back to 5 Hz single-frame `fsm.s.frame()`, and `ResetSession` defaults `col_of={1: "yellow", 2: "orange"}` without `--col-of`). Note: if `bootstrap_s3_ci` emits `inf` upper bound on sparse opponent kills (`metrics.py:109`), avoid strict `allow_nan=False` JSON serialization when logging CI summaries.

### 3. Verification of `75d51c3` (`044ea3e` audit fixes)

* **`league.py:63-64, 135, 145-147` (`league_test.py` `5/5`):** `anchor_share` validated in `[0.0, 1.0]`; `record_match` now accepts `"timeout"` and scores it `0.0` (matching `metrics.summarize_slice`); `roll.py:263` passes `rec["outcome"]` directly.
* **`metrics.py:106-116, 213-222` (`metrics_test.py` `6/6`):** `bootstrap_s3_ci` handles `kt_sum == 0` resamples cleanly (tested on 1-kill/50-match `sparse` fixture; fails only if `kt.sum() == 0` across the whole sample); `AlarmTracker.to_dict()/from_dict()` added (note shallow `dict(v)` copy in `from_dict` and un-wired in `roll.py`); `roll.py:264-265` now calls `alarm_tracker.update()` once per `window` (`valid_n % window == 0`). (`mutual_pacifism` remains literal per `DECISIONS.md:835` with no `timeout_n` floor.)

### 4. Cleanup — archived `2026-11-26` `REPO_SCORE` snapshot & refreshed `docs/REPO_SCORE.md`

* Archived `docs/REPO_SCORE.md` (`2026-11-26T19:04Z`, `33` lines, `2421` B, sha256 `4651d0d7cd9c73f81c3aab8c8d9070aad4df08a2e7516a863979bda10def526d`) verbatim to `docs/history/REPO_SCORE-2026-11-26.md` and updated `docs/history/INDEX.md` (`45` files, `24,228` lines).
* Refreshed `docs/REPO_SCORE.md` against `docs/REPO_QUALITY.md` at `75d51c3` (`58 / 72`, weighted mean `1.61`, **HOLD** on `Q03 = 0` stale `state/mail/mission_status.txt` and `Q09 = 1 / Q12 = 1` pending `pippi` SSH recovery for live S0–S3 runs).
## 2026-12-11T17:50Z — S0 Verdict: PASS (`a61bff4`, `pippi:~/nf-p/pau86/results/s0_v2/`) -> `docs/STATE.md` advanced to S1 + `Q03` cleared

Independently verified `a61bff4` (`code_pau/tools/s0_measure.py`, `708` L, sha256 `2ec28566b2af66a6456a3518582113b2aa2b4d978d4ddfc1b85928d03118ad77`, byte-identical between Mac and `pippi`) and `pippi:~/nf-p/pau86/results/s0_v2/` (`s0_raw.json` sha256 `d45a1779c90aa50d0e15b01042bb510694e12e522e042673f9b93a770fabe42b`, `s0_summary.json` sha256 `0b917f91bf1e79835cba41e009bedc98ce87bfb7e7fccb50d3c15af376f0f28c`) via read-only `ssh pippi` inspection, `--reuse` re-evaluation, and `5/5` `--fault` runs.

### 1. S0 Audit & Verification (`DECISIONS.md` `e5b0d2f` + `1a030a4`)

* **Code & artifact checks (`a61bff4`):** `TimedFrameStream` (`:37-67`) captures `320x200` at `60 Hz` with `-fflags nobuffer -flags low_delay`, `run_action_gate` (`:315-322`) waits for jump landing recovery (`y >= 191.5` + `0.22 s`), and `run_press_lags` (`:426-427`) guards `st0.get(sl, {}).get("rec")` (closing `552fea7` §1). `s0_measure.py run --reuse` on a `/tmp` copy of `s0_raw.json` exited `0` and matched `s0_summary.json` (`diff -u` empty, `PASS: true`); all `5/5` `--reuse --fault` runs (`wrong_slot`, `wrong_sign`, `suppressed_fake`, `lag_exceeded`, `hz_stalled`) exited `2` (`PLANTED FAULT CAUGHT: ...`).
* **Independent `s0_raw.json` tally:**
  * `role_type_map = {1: 155, 2: 244}`, `role_colour_map = {1: "yellow", 2: "orange"}`, `LOCKED HOLD_MS = 80` (`spy_edge` `6/6`, `send_med = 84.13 ms`, `p95 = 84.39 ms`).
  * `walk`: `20/20` active (`dx * sign >= 2.0`, `dirs = (5, 5, 5, 5)`), `0/20` suppressed (`10` silent + `10` opp-active).
  * `attack`: `20/20` active (`dx * facing >= 1.5`, `roi_l1 >= 80000` `[176265, 255408]`, `body74_bound = 20/20`, `spr_changed = 20/20`), `0/20` suppressed (`body74_bound = 20/20`, `spr_changed = 0/20`, `roi_l1` `[49189, 168422]`).
  * `jump`: `20/20` active (`dy >= 15.0`, `min_dy = 38.0`), `0/20` suppressed (`max_sup_dy = 0.0`).
  * `press_lags`: `100/100` (`50` P1 + `50` P2, `0` None), `mem` `32.92 / 37.29 ms` (max `38.14`), `scr` `80.36 / 96.65 ms` (max `97.05`), `scr - mem` `47.89 / 63.68 ms`.
  * `hz_bench` (`spy_edge`): `unthrottled = 413.87 Hz` (`4140` steps, `0` drops); `paced_15hz = 14.98 Hz` (`899` steps, `60.01 s`, `grab_dt` med/p95/max `16.67/16.84/18.03 ms`, `frame_age` med/p95 `7.42/15.75 ms`, `0` drops, `p1/p2_moved = 897/898`).
  * Unit tests: **`42/42 OK`** on `pippi` (`0.860 s`) and Mac (`0.689 s`), plus **`14/14 OK`** (`state/_claim_entry_health_test.sh`, `0.017 s`).
* **Verdict:** **PASS** filed in `DECISIONS.md`; `docs/STATE.md` advanced to **S1** (`reset_round` 50-reset gate: `10x5` states, `median <= 10 s`, `p90 <= 20 s`, `0` manual interventions, `5/5` planted faults). Carry-forward before S2 (`roll.py` live): bind `type 74` `+0xD8` facing (`155/244` `+0xD8` confirmed frozen at `1.0`), port `TimedFrameStream` `60 Hz` flags, and fix `cd6d70d` `roll.py` items (`_init_fighters`, `AlarmTracker`, `_ep_counter`, `FrameStream`, `col_of`).

### 2. Cleanup (`Q03 = 0` cleared) & `docs/REPO_SCORE.md` refresh

* Refreshed `state/mail/mission_status.txt` (`updated=2026-12-11T17:50Z`) for `nid-league` (S-1 & S0 PASS, current stage S1, I1–I4 / S-1..S4 status, `pippi` `:88` pid `3414651`, VNC, `next` pointers).
* Updated `docs/REPO_SCORE.md` (`Q03: 0 -> 2`, weighted sum **`62 / 72`**, weighted mean **`1.72`**; remaining holds `Q09 = 1 / Q12 = 1` pending S1–S3 live `pippi` runs).
## 2026-12-11T18:05Z — Independent Audit of `be65ce3` (`league/{fsm,metrics,reset,roll,slots}`)

Inspected `git show be65ce3` (`10` files, `+383/-170` lines) read-only without editing `code_pau/league/*.py`.

* **Checks run:** `wc -l code_pau/league/*.py` confirms all 7 core modules stay `<= 300` L (`fsm` 299, `slots` 268, `reset` 297, `league` 223, `metrics` 223, `agent` 279, `roll` 296). Local suite: `.venv/bin/python -m unittest league/{fsm,slots,reset,league,metrics,agent,roll}_test.py tools/s0_measure_test.py -v` -> **`48/48` OK (`0.852 s`)** (`+6` new tests); `bash state/_claim_entry_health_test.sh` -> **`14/14` OK (`0.009 s`)**.
* **Verified fixes:**
  1. `fsm.py:68-158` + `slots.py:341-360`: `type 74` body records (`id == fighter_id + 1`) bound and batched in `Fighters.read()`, invalid/mismatched body records yield `facing = 0.0, facing_ok = False`, and `slots._norm_face` guards `None`/`NaN`/`Inf`/`|f| > 1.0`.
  2. `roll.py:41-103, 177-293` + `reset.py:107-112` + `metrics.py:213-235`: `verify_reset` returns `recs`; `LiveMatchEnv._init_fighters` pins from `bindings["recs"]` (or nearest `spawn_x`) + `bind_bodies()`, `repin` refreshes `body_addr`, and `read_arrow_owner` maps `FrameStream.arrow_and_dir()` colour strings via `_slot_by_col`; `LeagueRunner` persists `runner_state.json` (`_ep_counter` floored by `matches.jsonl` + `eval_matches.jsonl`, `_last_alarm_window`, `AlarmTracker` deepcopied via `to_dict`/`from_dict`) and `main()` wires `--col-of` + `TimedFrameStream` (`60 Hz`, `320x200`) + `finally` cleanup.
  3. `reset.py:257-282`: waits for `last_log_room()` to align (`ARENA_ROOMS` / `rMatchStats` / `rLevelSelect`) before pressing `Return`.
* **Two minor pre-S2 observations (`roll.py`):**
  1. `roll.py:151-153` assigns `last_recs[sl] = rec` from the pre-repin read on respawn steps (1-step `facing = 0.0` at respawn), and `repin` triggers `find_body_records` region scans—measure mid-match `repin` latency on `pippi` before S2.
  2. `roll.py:173` lets `FrameStream.arrow_and_dir()` (`a[:55]`) override `arrow_owner` whenever `hud_arrow in (1, 2)`—verify on S2 raised ledges (`rCastleLeftA/B`, `rCastleRightA/B`) that high jumps do not false-trigger `>= 150` px in `a[:55]`.
* **Standing by** to grade live S1 (`reset_round` 50-reset gate) once `nid-engineer` lands the S1 run on `pippi`.
## 2026-12-11T19:12Z — Cleanup (`Q18`): added `TRIED.md`, updated `docs/PROTOCOL_GAPS.md` §1, refreshed `docs/REPO_SCORE.md` (`63 / 72`, mean `1.75`)

* Created [`TRIED.md`](../../TRIED.md) indexing active `nid-league` stages (`S-1`..`S4`) and retired/superseded approaches (`TRAINING`, `_P2_MIRROR`, `train_win.py` / `150 px` / proxy rewards, `FLAG_P1/P2` & `dw1_destroyed`, frozen `155/244` `+0xBC/+0xD8`, sibling/sword partial-observability limit, `I1` park-dose, `HP`/SAC, `FrameStream` `30 Hz` lag, archived tools/docs) with verdicts and evidence paths.
* Updated `docs/PROTOCOL_GAPS.md` §1 (`TRIED.md` landed) and refreshed `docs/REPO_SCORE.md` (`Q18: 1 -> 2`, **`63 / 72`**, weighted mean **`1.75`**). Untouched `code_pau/league/*` while `eng` works on S1.
## 2026-12-11T19:26Z — Cleanup (`Q13`): added `tools/plan.py`, synced `PLAN.md` to `state/plan.json` (`9/25`), refreshed `docs/REPO_SCORE.md` (`64 / 72`, mean `1.78`)

* Added [`tools/plan.py`](../../tools/plan.py) (`show`, `next`, `render`, `done --evidence`, `block --reason`) and rendered [`PLAN.md`](../../PLAN.md) directly from `state/plan.json` (`9/25` done: `04, 08–10, 13–14, 22–24`; `02/03` remain open `done=false`; `05–07, 11–12` remain `pending I1-I4`), noting that active `nid-league` stage gates live in `PLAN_SELFPLAY.md` + `docs/STATE.md`.
* Refreshed `docs/REPO_SCORE.md` (`Q13: 1 -> 2`, **`64 / 72`**, weighted mean **`1.78`**). Untouched `code_pau/league/*` and `code_pau/tools/s1_reset_measure*`.

## 2026-12-11T19:40Z — Cleanup: archived 3 zero-reference pre-league root scripts to `tools/archive/`

* Audited all `22` `.py` scripts in root `tools/` for callers/references across the active tree; archived `3` verified-dead scripts (`502` lines: `supervise.py` 176 L, `score_finder.py` 206 L, `fitness_rederive.py` 120 L) to [`tools/archive/`](../../tools/archive/README.md) with zero broken references (`19` `.py` scripts kept in `tools/`, including `pr_update.py`/`milestones.py`/`verified.py`/`workers.py` because `loop/`, `state/claims.jsonl:121`, and `code_pau/docs/PLAN_SWARM.md:93` still cite them).
* Left `code_pau/*`, active docs, and `docs/REPO_SCORE.md` untouched while `eng` runs the live S1 `50`-reset gate on `pippi`.

## 2026-12-11T19:55Z — Cleanup (Batch 2): archived `dead_runs.py` and `critic_judge.py` to `tools/archive/`

* Audited the remaining `19` `.py` scripts in root `tools/`; archived `2` verified-dead scripts (`238` lines: `dead_runs.py` 49 L, `critic_judge.py` 189 L — zero callers, zero `code_pau/`/`claims.jsonl`/`loop/`/active-doc references, only historical notes in `state/CLEANUP_DEAD_RUNS.md:3` and `docs/reviews/R2-attempt3b-audit-20261201.md:24`) to [`tools/archive/`](../../tools/archive/README.md) (`5` archived total, `740` L; `17` `.py` kept in `tools/`).
* Kept `milestones.py` (`loop/check_progress*.sh`, `claims.jsonl:121`), `export_session.py` (upstream Pau), `nidmem_room.py`/`game_rounds_forfeit.py`/`game_linux.py`/`plan03_live_fit.py` (`code_pau/` imports + `docs/STATE.md`), `round_reward.py` (`claims.jsonl:140`), `plan02_room_watch.py` (`docs/STATE.md:166`), and `drawn_reads_guard.py` (`DECISIONS.md:705`, `LIMITATIONS.md:305`); untouched `code_pau/*` while `eng` finishes S1 on `pippi`.

## 2026-12-11T20:10Z — Audit of `d288814` & `ea6c605` + Root `tools/archive/` Batch 3

* **Code audit (`d288814`, `ea6c605`):** verified all `7` core `code_pau/league/*.py` modules `<= 300` L (`fsm` `299`, `slots` `268`, `reset` `298`, `league` `223`, `metrics` `223`, `agent` `279`, `roll` `298`); **`52/52` OK (`2.491 s`)** local unit tests (`+4` in `reset_test.py` + `s1_reset_measure_test.py`) + **`14/14` OK (`0.010 s`)** (`state/_claim_entry_health_test.sh`). Reviewed dark-arena `menu_box`/`pause_highlight_y`/`forfeit_confirm_open`, `wall_x` white-sky guard, `{897.0, 1023.0}` spawn band, side-linked type check, `press_pair` READY parking, `s1_reset_measure.py` 50-reset/5-fault harness, and `ea6c605` winner-banner key-spam fix; recorded full audit in `DECISIONS.md`.
* **Cleanup Batch 3 (`tools/archive/`):** verified zero active callers, zero `code_pau/` imports, and zero `state/claims.jsonl` `--cmd`/`--falsifier` citations for the Nov 10 `artemis` self-loop quartet (`pr_update.py` 199 L, `verified.py` 76 L, `milestones.py` 197 L, `workers.py` 290 L; `762` L total); archived to [`tools/archive/`](../../tools/archive/README.md) (`9` archived / `1,502` L total; `13` `.py` kept in `tools/`, including `export_session.py`, `nidmem_room.py`, `game_linux.py`, `game_rounds_forfeit.py`, `plan02_room_watch.py`, `plan03_live_fit.py`, `round_reward.py`). Untouched `code_pau/*`; standing by to grade live S1 on `pippi`.

## 2026-12-11T20:28Z — S1 Verdict: PASS (`ea6c605`, `d288814`, `641dcca`, `pippi:~/nf-p/pau86/results/s1_reset/`) -> `docs/STATE.md` advanced to S2

* **Verified on `pippi` (`read-only`):** `s1_reset_measure.py`, `reset.py`, `slots.py`, `fsm.py` byte-identical to Mac; `s1_reset_raw.json` (`82caab8c...`) + `s1_reset_summary.json` (`736a2f51...`) re-run via `--reuse` (`rc=0`, empty `diff -u`, `PASS: true`), all **`7/7` `--reuse --fault` runs** exited **`2`** (`PLANTED FAULT CAUGHT: ...`), and `52/52` unit tests passed on `pippi` (`2.842 s`) and Mac (`2.457 s`) + `14/14` (`0.008 s`) on `_claim_entry_health_test.sh`.
* **Independent `s1_reset_raw.json` tally:** `50/50` resets (`10/10` per state across `match_stats` `5.187/6.906 s`, `castle_center` `10.378/15.585 s`, `off_center` `9.689/11.657 s`, `pause_menu` `9.232/15.981 s`, `lobby` `4.223/6.041 s`), overall **`median = 9.322 s <= 10 s`**, **`p90 = 13.860 s <= 20 s`**, `max = 20.139 s`, `0` manual interventions, `50/50` unique monotone `rCastleCenter_log_t`, `50/50` exact untouched `{897.0, 1023.0}` spawns & `dir_of` consistency. (Batch `changed_type_ids` fired `['timeout']` at `18 s`, while `reset_test.py:423`, `eng`'s `25 s` live check, and `--reuse --fault changed_type_ids` verified `type_mismatch`.)
* **Advanced records to S2:** filed PASS verdict in `DECISIONS.md`, advanced `docs/STATE.md` & `state/mail/mission_status.txt` to **S2** (including pre-S2 `roll.py` `repin` latency `:151-153` and `a[:55]` raised-ledge `:173` checks), updated `TRIED.md` (`S1 -> valid (PASS)`), and refreshed `docs/REPO_SCORE.md` (`Q09`/`Q12` kept at `1` pending S2–S3 live runs + `claims.jsonl` rows; `64 / 72`, mean `1.78`).
* **Root `tools/` sweep check:** verified all `13` remaining `tools/*.py` files across `code_pau/`, `docs/`, `state/`, `code_pau/scripts/`, `results/README.md`, `DECISIONS.md`, `LIMITATIONS.md` — `0` additional dead files eligible to move (every survivor is upstream/core, claim-cited, or active-doc/`state/` referenced; `milestones.py` & `workers.py` already archived in `c2be7d3`); updated [`tools/archive/README.md`](../../tools/archive/README.md).

## 2026-12-14 — Cleanup Batch 4 (local; hosts unreachable): archived 18 zero-caller pre-league scripts (`2,675` L)

* Checked the remaining `13` root `tools/*.py` scripts and `state/*.py`/root Mac-era scripts against `code_pau/`, `docs/`, `state/`, `scripts/`, `tools/`, `bin/`, `loop/`, `*.py`, `*.sh`, `state/claims.jsonl`, `DECISIONS.md`, `LIMITATIONS.md`: `12` root `tools/*.py` stay (all upstream/claim-cited/active-doc/import-chain referenced; root `export_session.py` was a byte-identical duplicate of `code_pau/tools/export_session.py` with zero callers).
* Archived to [`tools/archive/`](../../tools/archive/README.md): root `tools/export_session.py` (89 L), `8` zero-caller Mac-era root scripts (`findstate.py`, `hunt_live.py`, `hunt_paused.py`, `pokehunt.py`, `plot_progress.py`, `video_build.py`, `video_tmstyle.py`, `agent_play.py`; `1,407` L) -> `tools/archive/root_scripts/`, and `9` zero-caller Nov-27 `state/_patch_*.py`/`attest_loop.py`/`tally_read_pau86.py` (`1,268` L) -> `tools/archive/state_scripts/`. Kept root `agent.py`/`nav.py`/`train_state.py` import chain and `evaluate.py`/`summarize.py` claim scripts untouched. Hosts checked once at start: `pippi` DOWN, `bastion` DOWN.

## 2026-12-15T15:27Z — Audit of `2c12eda` + `11ff957` (pre-S2 `roll.py` checks + `s2_measure`): S2 HOLD (blocker: vacuous `false_live` detector; live run/hosts pending)

* **Scope:** `2c12eda` (`league/fsm.py` `297` L, `league/roll.py` `300` L, `tools/s2_measure.py` `469` L, tests) and `11ff957` (`state/mail/engineer.md`, `mission_status.txt`); hosts `pippi`/`artemis`/`bastion` unreachable (SSH port 22 closed at `15:24Z`), no live S2 artifacts exist, `docs/STATE.md` stays **S2**.
* **Tests/line caps:** **`62/62` OK (`3.110 s`)** local (`league/{fsm,slots,reset,league,metrics,agent,roll}_test.py` + `tools/{s0_measure,s1_reset_measure,s2_measure}_test.py`), `14/14` `_claim_entry_health_test.sh` (`0.011 s`); all core `code_pau/league/*.py` `<= 300` L (`roll` 300, `fsm` 297). `s2_measure` planted faults `6/6` exit `2` on synthetic raw; clean synthetic passes.
* **BLOCKER (`s2_measure.py:82-95`):** `_audit_live` computes `live = fsm.is_live(rm, st, paused=paused)` (where `is_live` already requires `not paused and rm in ARENA_ROOMS`) and then checks `if live and (paused or rm not in ARENA_ROOMS)`. That condition is logically impossible, so `checks["false_live"]` can never fire on a live run; only the synthetic `verify_s2 --fault false_live` sets it. Demonstrated locally: paused `rCastleCenter` frame with both fighters alive -> `paused_steps=1`, `fsm.is_live(29, st, paused=False)=True`, `false_live` remains `0`. **Must fix before S2 live run** (compare plain `is_live(rm, st)` against paused/arena conditions and add a unit test where `_audit_live` increments `false_live`) per `docs/PROTOCOL.md` detector-fires requirement.
* **Code fixes accepted for audit (re-measure live on return):** local 2 MB window fast scan in `find_body_records` with full-region fallback (`fsm.py:199-232`), `repin` returns refreshed rec and `last_recs` updated after `repin` (`roll.py:64-74, 121-130`), `rebind` on missed reads `(2,15,45)` (`roll.py:76-85, 118-127`), paused-aware `fsm.is_live` (`fsm.py:287-288`), HUD arrow override only when `arrow_owner == 0` or mutual kill (`roll.py:133-135`). Minor notes: `rebind` census lacks y-band filter; `finish_match` synthetic `20` append labelled `event_source=online.log`; `pool_ok` doesn't require `s2_anchor >= 1`; no unit test of `run_forfeit_control` live path.
* **Unverified live claims / remaining pre-S2 work:** `repin` `92.24 -> 3.46 ms` and `rm=30` ledge `min_y=115.0`, `0/108` flips are engineer prose from Dec 11 with no committed raw artifact, and `pippi` is down; `rCastleRightB (31)`, `rCastleLeftA (28)`, `rCastleLeftB (27)` ledges remain unmeasured. On network return: sync `2c12eda`, fix `false_live` detector + test, re-measure `rm=27/28/31` ledges, then run `tools/s2_measure.py run --out ~/nf-p/pau86/results/s2 --matches 50`.

## 2026-12-15T16:04Z — Follow-up audit `fa50f95` + `3cc27e3`: `false_live` blocker cleared; S2 HOLD only on live `pippi` work

* **`fa50f95` verified:** `_audit_live` uses `live_plain = fsm.is_live(rm, st)` and fires when `live_plain and (paused or non_arena)`, with `live` kept only for examples. Local re-check: paused `rm=29` both alive -> `paused_steps=1, false_live=1` (`live_plain=True, live=False`); clean arena control -> `false_live=0`. New unit test covers firing on paused arena, firing on buggy-classifier `rm=20` (patched `is_live=True`), and silent controls on clean arena + clean `rm=20`.
* **Checks:** **`63/63` OK (`3.190 s`)**, **`14/14` OK (`0.011 s`)** `_claim_entry_health_test.sh`; core `league/*.py` all `<= 300` L. `3cc27e3` mail/mission_status matches observed code/tests.
* **Remaining S2 blockers (all on `pippi`, offline at `16:04Z`):** measure `rm=31/27/28` ledge arrow probes + save raw artifacts for `repin`/`rm=30`; then run `tools/s2_measure.py run --out ~/nf-p/pau86/results/s2 --matches 50` and grade artifacts. No code-side blocker remains; minor notes deferred (`rebind` y-band, synthetic `20` `event_source`, `pool_ok` `s2_anchor >= 1`, live smoke of `run_forfeit_control`).

## 2026-12-15T16:24Z — Audit `1f47ef9` + `8207018`: three notes closed, S2 has no code-side blocker left (waits only on pippi)

* **`1f47ef9` verified:** `roll.py:79` `rebind` census now filters `50 <= y <= 250` (matching `_init_fighters` `roll.py:50` and `reset.py:177`) with y=260/y=40 decoy records in `roll_test.py`; `s2_measure.py:145-157` labels synthetic `20` as `event_source="online.log+synthetic_20"` + `synthetic_20: bool` while leaving `log_rooms` actual (`test_env_finish_match_labels_synthetic_20_honestly`); `s2_measure.py:364-369` `pool_ok` now requires `s2_anchor >= 1` (`test_pool_requires_s2_anchor_sample` exits 1). `8207018` mail/mission_status matches code.
* **Checks:** **`65/65` OK (`3.085 s`)** local suite; **`14/14` OK (`0.012 s`)** `_claim_entry_health_test.sh`; core `league/*.py` all `<= 300` L (`roll` 300); working tree clean.
* **Verdict:** **S2 has no code-side blocker left.** Recorded in `DECISIONS.md` (`2026-12-15T16:24Z`) and `docs/STATE.md` (updated `2026-12-15T16:24Z`). S2 still not passed; waits only on `pippi` (port 22 closed at `16:24Z`): ledge probe `rm 27/28/31` + raw artifacts for `repin`/`rm=30`, then 50-match `tools/s2_measure.py run --out ~/nf-p/pau86/results/s2 --matches 50` and critic grading.

## 2026-12-15T16:44Z — Audit `8cf7a36` + `a34439c`: `run_forfeit_control` fake-env live-path test accepted (66/66); S2 still waits only on pippi

* **`8cf7a36` verified:** new `test_run_forfeit_control_live_path_passes_on_fake_env` drives the real `run_forfeit_control` (`s2_measure.py:193-282`) through a fake reset session, fake LiveResetEnv key state machine (`Escape`/`Down`/`Return`/`Return` -> `rm=20`, `rMatchStats`), fake `Fighters`, and patched menu helpers; asserts `passed=True`, `outcome="aborted"`, `start_live=True`, `paused=True`, `live_paused_plain=True`, `live_paused=False`, `rm_end=20`, `live_end=False`, winners `"none"`, `mem_rooms=[29,20]`, `log_rooms=["rCastleCenter","rMatchStats"]`, key sequence, and `control_forfeit.json` equals returned record. `a34439c` mail/mission status matches.
* **Checks:** **`66/66` OK (`3.079 s`)**; **`14/14` OK (`0.011 s`)** `_claim_entry_health_test.sh`; core `league/*.py` all `<= 300` L. Working tree clean.
* **State updated:** `DECISIONS.md` (`2026-12-15T16:44Z`) and `docs/STATE.md` (`updated 2026-12-15T16:44Z`, `66/66`) record acceptance; no code-side blocker left; S2 waits only on `pippi` (port 22 closed at `16:44Z`): ledge probe `rm 27/28/31` + raw artifacts (`repin`/`rm=30`), then 50-match rollout and grading.

## 2026-12-15T17:24Z — Audit `08e6309` + `27ab318`: s2_summary holds all S2 gate numbers (69/69); no code-side blocker

* **Verified `08e6309`:** summary now includes `action_streams` (per-slot totals/min/non-empty, identical matches, `ok`), `anchor_matches`/`anchor_fraction`, `pool_ok`, `live_checks_ok`, and explicit `gates` `{matches_50_of_50, both_slots_dispatched, action_streams_both_non_empty_and_distinct, anchors_25pct_pool, blind_event_agreement_50_of_50, false_live_zero, forfeit_control_aborted}` with `PASS = all(gates.values())`; all prior fields (`total_matches`, `valid_outcomes`, `aborted_matches`, `learner_slot_counts`, `both_slots_driven`, `blind_event_agreement`, `decided_n`, `timeout_n`, `bad_details`, `live_checks`, `control_forfeit_ok`/`control`, `pool`) remain. `event_mXX.json` / `s2_raw.json["details"]` now carry `stream_sequences` (action IDs 0..8) + `stream_digests` (sha256 of bytes) so action streams can be recomputed independently. `27ab318` mail/mission_status matches.
* **Non-blocking observations:** `anchors_25pct_pool` checks configured `anchor_share == 0.25` + `>=1` match per pool member, not a band on actual `anchor_fraction` (synthetic 0.4 passes, actual fraction reported); `both_slots_dispatched` checks each slot `>=5` (actual counts reported); summary omits `pid`/seeds (in `s2_raw.json`).
* **Checks:** **`69/69` OK (`3.135 s`)** explicit full suite; **`14/14` OK (`0.009 s`)** `_claim_entry_health_test.sh`; core `league/*.py` all `<= 300` L; planted faults still `6/6` rc=2. Working tree clean.
* **State updated:** `DECISIONS.md` (`2026-12-15T17:24Z`) and `docs/STATE.md` (`updated 2026-12-15T17:24Z`, `69/69`); S2 waits only on `pippi` (port 22 closed at `17:24Z`): probe `rm=27/28/30/31` + raw `repin`/`rm=30`, then 50-match rollout and grading.

## 2026-12-15T17:44Z — Audit `cf45815` + `d2f0f70`: league cleanup accepted (fsm 284 L; 69/69)

* **Verified `cf45815`:** removed dead `fsm.clock_now`/`fsm.read_spy_state` and unused `time` import (repo grep: only prose refs, no callers or claim commands); `roll.py`/`reset.py` `read_room` now call `fsm.which_room(iid, prev=...)`, identical to `room(..., filter_zero=True)`; `fsm.py` `297 -> 284` L; `roll 300`, `reset 298`, `slots 268`, `league 223`, `metrics 223`, `agent 279`. `d2f0f70` mail/status matches.
* **Checks:** **`69/69` OK (`3.158 s`)**; **`14/14` OK (`0.011 s`)** `_claim_entry_health_test.sh`; working tree clean.
* **Verdict:** accepted, no behaviour change, no code-side blocker; `DECISIONS.md` (`2026-12-15T17:44Z`) and `docs/STATE.md` (`updated 2026-12-15T17:44Z`) updated. S2 waits only on `pippi` (port 22 closed at `17:44Z`).

## 2026-12-15T18:04Z — S2 1-pass grading procedure (artifact -> gate -> threshold; live run pending `pippi`)

Written by nid-critic while hosts are down (port 22 closed at 18:04Z) so grading the eventual live S2 artifacts is mechanical. Every gate maps to `DECISIONS.md` `e5b0d2f` (§S2) and/or the new explicit `s2_summary.json` `gates`; no gate is inferred from prose. Paths on `pippi` = `~/nf-p/pau86/results/s2/`, Mac mirror = `~/nf-p/pau86/results/s2/` (same layout, `--exclude='checkpoints/' --exclude='*.npz'`).

### 0. Provenance before reading numbers

| artifact file | check | threshold / expected |
|---|---|---|
| `run.log`, `exit.log` | `s2_measure.py` finished; `exit.log` rc | `exit.log` last line `rc=0`; `run.log` contains `S2 VERIFY:` twice (clean + no fault marker); no traceback; `fault_injected: null` |
| `s2_raw.json` | JSON loads; `pid` is the live game pid; `n_matches` | `pid` matches the running `Nidhogg.exe` pid recorded in `run.log`/mail; `n_matches == 50`; `len(matches) == len(details) == 50` |
| `s2_summary.json` | parse; compare to `s2_raw.json` | `PASS is True`, `fault_injected is None`, `all(gates.values()) is True` |
| Mac/pippi sha256 | `s2_measure.py`, `s2_measure_probe.py`, `league/{fsm,roll,reset,slots,league,metrics,agent}.py`, `s2_raw.json`, `s2_summary.json`, `run.log`, `probes/exit.log`, `probes/*.json` | byte-identical Mac vs `pippi` (sha256) |
| `matches.jsonl` | line count and outcomes | exactly `50` rows; all `outcome in {win, loss, timeout}`; `sum(outcome) == valid_outcomes` |
| `blind_mXX.json`, `blind_mXX.png`, `event_mXX.json` | files present for `XX=00..49`; blind written before event | `50` of each JSON (`blind` PNGs present where screen captured); for every match `mtime(blind_mXX.json) <= mtime(event_mXX.json)` and `event_mXX.json["blind_file"] == "blind_mXX.json"` (e5b0d2f: blind label written before event record; a label read after is a copy, not a check) |

### 1. Pre-S2 probes (`probes/`, required before S2 artifacts count)

| artifact file | gate (DECISIONS `e5b0d2f` pre-S2 carry-forward + runbook) | threshold |
|---|---|---|
| `probes/exit.log` | probe run completed | `rc=0` |
| `probes/repin.json` | mid-match `repin` latency does not stall `15 Hz` loop; 1-step respawn `facing_ok` fixed | `n >= 1`; `all_facing_post_ok == true`; `max_repin_ms < 10.0` (15 Hz step = 66.7 ms; report `max_find_body_fast_ms`, `max_find_body_full_ms`, raw `samples`) |
| `probes/ledge_rm27.json`, `ledge_rm28.json`, `ledge_rm30.json`, `ledge_rm31.json` (and corrected `probes_v2/` from `eb25021` +) | `a[:55]` `FrameStream.arrow_and_dir()` on raised ledges must not trigger `>=150 px` / overwrite `idchange`-derived `arrow_owner` | each: `reached == true`, `samples_n > 0`, `len(samples) == samples_n`, `false_flips == 0`, `same_colour_intrusion_ge150_n == 0`, `owner_mismatch_n == 0` (idchange-provenance only; `owner_source_n` reported), `jump_samples_by_slot` both slots > 0; report `min_y_by_slot`, `max_arrow_top55`, `max_arrow_extra_top55`, `max_non_arrow_top55`, `owner_known_n`; missing room (`reached=false`) fails pre-S2 (rerun `s2_measure_probe.py ledges --budget 90`); see `36ba516`/`eb25021` audits below |

### 2. S2 summary gates (`s2_summary.json`, exact fields)

| artifact file -> field | DECISIONS `e5b0d2f` gate | threshold | explicit `gates` key |
|---|---|---|---|
| `s2_summary.json`: `total_matches`, `valid_outcomes`, `aborted_matches` | 50/50 unattended matches | `total_matches == 50`; `valid_outcomes == 50`; `aborted_matches == 0` | `gates.matches_50_of_50 == true` |
| `s2_summary.json`: `learner_slot_counts` | both slots driven (50/50 learner/opponent slot dispatch) | `learner_slot_counts["1"] >= 5`, `["2"] >= 5`, `both_slots_ok == true`; report actual `1`/`2` and `both_slots_driven` | `gates.both_slots_dispatched == true` |
| `s2_summary.json`: `action_streams` + per-match `event_mXX.json` | each slot's key stream non-empty and not identical to the other's | `slot1_total_actions > 0`, `slot2_total_actions > 0`; `slot1_min_per_match > 0`, `slot2_min_per_match > 0`; `slot1_non_empty_matches == 50`, `slot2_non_empty_matches == 50`; `identical_stream_matches == 0`; `action_streams.ok == true`; `both_slots_driven == "50/50"`; spot-recompute `sha256(bytes(stream_sequences[sl])) == stream_digests[sl]` for `event_mXX.json` | `gates.action_streams_both_non_empty_and_distinct == true` |
| `s2_summary.json`: `blind_event_agreement`, `bad_details`, `decided_n`, `timeout_n`; `event_mXX.json` | event record agrees with blind screen label on 50/50 | `blind_event_agreement == "50/50"`; `bad_details == []`; `decided_n >= 1`; `decided_n + timeout_n == 50`; every `event_mXX.json`: `agreed == true`, `blind_winner_slot == log_winner_slot == mem_winner_slot` (values in `{1,2,"none"}`); report `timeout_n`, and flag any `synthetic_20 == true` rows (expected `0`; those use `event_source="online.log+synthetic_20"`) | `gates.blind_event_agreement_50_of_50 == true` |
| `s2_summary.json`: `live_checks` + `live_checks_ok` | 0 false live-match classifications | `live_checks.false_live == 0`; `live_checks.start_live_n == 50`, `start_live_ok == 50`; `live_checks.end_live_n == decided_n`, `end_live_ok == decided_n`; `steps_audited > 0`; `live_checks_ok == true`; report `paused_steps`, `non_arena_steps` | `gates.false_live_zero == true` |
| `s2_summary.json`: `control_forfeit_ok`, `control`; `control_forfeit.json` | forced forfeit / Escape exit classifies as ended/aborted non-win, never live/win | `control_forfeit_ok == true`; `control.passed == true`, `start_live == true`, `paused == true`, `live_paused == false`, `rm_end == 20`, `live_end == false`, `event_winner == "none"`, `mem_winner == "none"`, `outcome == "aborted"`; `control_forfeit.json` equals `control` (field-by-field JSON) | `gates.forfeit_control_aborted == true` |
| `s2_summary.json`: `pool_ok`, `pool`, `anchor_matches`, `anchor_fraction` | pool + 25% anchors + sampling wired | `pool_ok == true`; `pool.anchor_share == 0.25`; `members` contains `scripted_anchor`, `s2_anchor`, and `>=1` non-anchor; `opp_counts.scripted_anchor >= 1`, `opp_counts.s2_anchor >= 1`, `sum(opp_counts[k] for k not in (scripted_anchor, s2_anchor)) >= 1`; `sum(opp_counts.values()) == 50`; report actual `anchor_matches` and `anchor_fraction` (expected near 25%; summary gate checks config + >=1 per member, not a fraction band) | `gates.anchors_25pct_pool == true` |
| `s2_summary.json` overall | all S2 gates | `PASS is True`; `set(gates) == {matches_50_of_50, both_slots_dispatched, action_streams_both_non_empty_and_distinct, anchors_25pct_pool, blind_event_agreement_50_of_50, false_live_zero, forfeit_control_aborted}` | all `true` |

### 3. Independent recompute / fail-stop decision

Mechanical command on the Mac mirror (does not alter `~/nf-p/pau86/results/s2/`):
```bash
d=$(mktemp -d); cp ~/nf-p/pau86/results/s2/s2_raw.json "$d/";
cd ~/Projects/nidhogg-pau/code_pau && PYTHONPATH=. ../.venv/bin/python tools/s2_measure.py run --out "$d" --reuse
# expected rc=0, summary matches live s2_summary.json on all fields except paths/fault_injected
for f in blind_mismatch slot_not_driven false_live control_counts_live missing_match timeout_as_win; do
  PYTHONPATH=. ../.venv/bin/python tools/s2_measure.py run --out "$d" --reuse --fault "$f" >/dev/null; echo "$f rc=$?" # expected 2 each (6/6)
done
```
Then re-read raw independently (do not trust summary alone): `s2_raw.json["matches"]`, `["details"]`, `["checks"]`, `["control"]`, `["pool"]`, `event_m00..49.json`, `blind_m00..49.json`, `control_forfeit.json`, and probe raw `samples`. First discrepancy stops the run.

**Fail-stop (`e5b0d2f`):** any `false_live != 0` or any blind/event disagreement stops S2 and those matches are not used for learning, regardless of other numbers. Any other gate false -> S2 FAIL; do not advance stage. Only when **all** rows in sections 0-3 pass: record S2 PASS in `DECISIONS.md` with exact artifact sha256s and numbers, advance `docs/STATE.md` to **S3**, update `TRIED.md` (`S2 -> valid (PASS)`), `state/mail/mission_status.txt`, and `docs/REPO_SCORE.md` evidence; note S3 baseline anchor match stats (`N_baseline` at least 50 anchor matches) from the same artifacts.

## 2026-12-15T18:24Z — Audit `7afe353` + `9ab7a6c`: league test cleanup accepted (testkit.py; 69/69)

* **Verified `7afe353`:** new `league/testkit.py` (18 L, test-only) supplies `assert_line_cap` and `make_rec`; six test files use `assert_line_cap`; four local record builders and inline packing in `fsm_test.py` replaced with `make_rec` (same `fsm.REC` layout; spr=659 and face=-1.0 cases preserved); dead imports/locals removed; no test names/assertions/fixtures changed. `9ab7a6c` mail/status matches.
* **Checks:** **`69/69` OK (`3.224 s`)**; **`14/14` OK (`0.009 s`)** `_claim_entry_health_test.sh`; `testkit.py` 18 L, core `fsm 284`, `roll 300`; working tree clean.
* **Verdict:** accepted, no code-side blocker; `DECISIONS.md` (`2026-12-15T18:24Z`) and `docs/STATE.md` (`updated 2026-12-15T18:24Z`) updated. S2 waits only on `pippi` (port 22 closed at `18:24Z`); 1-pass grading procedure at critic.md `2026-12-15T18:04Z`.

## 2026-12-15T18:44Z — Audit `bbff2a9` + `3e81f64`: stale docs sweep accepted (69/69)

* **Verified `bbff2a9`:** `README.md` plan row (`S-1/S0/S1 passed; S2 live pending pippi`), league module/tool lists, and `docs/README.md` date (`2026-12-15`), stage `S2`, S2 probe/run commands, 6 planted fault names, and detached-run pointer all match the tree/code. Zero active references to removed `fsm.clock_now`/`read_spy_state`; only dated history/mail/DECISIONS prose mentions them. `3e81f64` mail/status matches.
* **Minor precision note:** `archive/README.md` counts `60`/`66` exclude the two `fixtures/*.jsonl` (tracked totals `62` at `044ea3e`, `68` now; six stage tools added is correct). Non-blocking wording nit.
* **Checks:** **`69/69` OK (`3.073 s`)**; **`14/14` OK (`0.009 s`)** `_claim_entry_health_test.sh`; working tree clean.
* **Verdict:** accepted, docs only; no code-side blocker. `DECISIONS.md` (`2026-12-15T18:44Z`) and `docs/STATE.md` (`updated 2026-12-15T18:44Z`) updated; S2 waits only on `pippi` (port 22 closed at `18:44Z`).

## 2026-12-15T19:04Z — Review of S3 training-driver design (`4f30851`, design only): aligned core, six gaps/rulings needed before code

Reviewed `state/mail/engineer.md` 2026-12-15T18:44Z against `PLAN_SELFPLAY.md` and `DECISIONS.md` `e5b0d2f`/`2f3b3a3`. Design-only commit (`4f30851` touches only `engineer.md` + `mission_status.txt`); no code changed. Core is aligned with the locked spec: 15 Hz / `T_max=90`, `gamma=0.999`, 10-D canonical obs + `k=4`, 9 actions, unchanged PBRS/kill/terminal rewards, 50/50 slots, 25% anchors + PFSP floor 0.05, snapshot every 250 valid matches, K=20 candidate eval, target hard-sync every 500 optimizer steps, valid-only replay push, streaming logs/atomic writes, no `train_win.py`/new entry path. **S3 code should not start until the following are ruled and recorded in DECISIONS** (all pre-S3, after S2 PASS):

1. **Baseline conflict (`e5b0d2f` §S3 vs S2 gate count) — blocking.** `e5b0d2f` requires the S2 baseline over **at least 50 anchor matches**; the 50-match S2 gate at 25% anchors yields only ~12-13 anchor rows, so S2 artifacts cannot supply it. The proposed pre-S3 anchor-only block is the right shape, but needs a written DECISIONS ruling before code: exact `N_baseline >= 50`, same anchor set (scripted baseline + fixed S2 anchor snapshot, paths/hashes recorded), `eps=0`, no training pushes, and **which frozen learner** is the baseline. The design does not say what policy S3 starts from (fresh `DoubleDQN(seed)` vs the S2 gate's trained checkpoint); baseline and S3 start must be the same declared policy/weights. Also record whether baseline rows are `eval_matches.jsonl` (`eval_type=baseline`) and excluded from training counts/alarms.
2. **Gate counting and metric window undefined — blocking ambiguity.** `e5b0d2f` says "within 1,000 matches ... no alarm in the first 500 matches"; PLAN §Metrics says primary is "match win rate against the anchor set, last 100 anchor matches." The design proposes 1,000 valid training matches excluding eval/baseline/aborted (reasonable, but not yet ruled), yet does not state whether the S3 bootstrap CI uses the **last 100 anchor matches** (PLAN primary / `metrics.compute_metrics`) or **all** anchor matches from the 1,000 (~250). Specify both the gate sample and the alarm sample, and handle `kills_theirs == 0` (current `metrics.bootstrap_s3_ci` raises if total opponent kills is 0). Record in `s3_summary.json` explicit gates analogous to S2.
3. **Alarm #3 is disabled as written — blocking bug.** `league/roll.py:205` constructs `metrics.AlarmTracker()` with `baseline=None`, and `metrics.evaluate_alarms` only triggers `kills_or_rooms_collapse` when `baseline != None` and `len(anchor) >= 50`. The design says "update AlarmTracker every 100 valid matches" but never passes the S2 baseline stats (`win_rate`, `kills_per_match`, `rooms_per_match`) into `AlarmTracker` or persists them; without that, Alarm #3 can never fire. Wire `baseline=baseline.json` stats into `AlarmTracker` (save in `runner_state`), add a planted test where the alarm fires, and log baseline stats. Also reconcile consequences with the `DECISIONS.md` alarm table: `timeouts` = freeze promotion + inspect timeout `-0.5` vs loss `-1.0` and match lengths; `kills_or_rooms_collapse` = treat as regression and report kills/rooms beside win rate (not merely "freeze promotion"); `pool_collapse` = raise `anchor_share` to 0.50 and re-baseline, with win rates either side not comparable/at one line. This conflicts with the design's "fixed config, no mid-run tuning" unless stated as a pre-registered alarm exception with recorded config/baseline change.
4. **Resume commit is not atomic across files — blocking crash gap.** The design writes `matches.jsonl`/transition, then `latest.npz`, `pool.json`, then `runner_state.json` as the commit point. A crash after `latest.npz` or `pool.json` but before `runner_state.json` leaves newer weights/pool with an older state; resume's own fail-fast on hash mismatch then makes the run unrecoverable. Use commit-versioned files (`latest_<seq>.npz`, `pool_<seq>.json`) referenced by atomic `runner_state.json`, or keep/restore the previous version; include `alarms.jsonl` (and `run.log` offsets) in the truncation list, and define `commit_seq` <-> `global_match` mapping for deleting newer transition files. Resume has no offline crash-point tests; per `docs/PROTOCOL.md` these need planted faults.
5. **File/line-cap plan is not concrete — blocking before code.** `league/roll.py` is exactly `300` L, `agent.py` `279`, `metrics.py` `223`; adding the tick driver, transition persistence/resume, config, and S3 logging while keeping `<=300` L is not shown. "Move checkpoint/replay serialization helpers into agent.py / summary helpers into metrics.py" needs a line/function budget; PLAN_SELFPLAY says no file over ~300 L and an eighth module must be argued before it is written. Include the planned tests (fake-clock deadline/drift, train-step slack policy, epsilon resume, target-sync resume phase, alarm fires, baseline replay) in the plan before coding.
6. **Missing artifact definitions — minor but needed for grading.** The logging table omits `baseline.json` (mentioned under gate accounting) and does not state its fields (`N_baseline`, win rate, kill ratio, kills/match, net rooms/match, policy/anchor hashes, seed, config hash, row file pointer); define whether baseline rows live in `eval_matches.jsonl` or a separate file. `s3_summary.json` should carry explicit PASS gates and provenance (`pid`, commit, seeds, artifact hashes) like `s2_summary.json`. `run_config.json` advertises a baseline pointer before the baseline block is described as running; state the ordering. Define the "measured train-step time" estimator/warm-up for the slack check so systematic `train_skips` cannot silently starve learning; log `train_steps`/`train_skips` and add a test. Specify epsilon clamp after 1,000 for any authorised extension.

## 2026-12-15T20:11Z — Audit `36ba516` (probe metric/pixel changes): new `false_flips` is only a partial test and loosens gate if used alone; S2 run IS valid to grade, pre-S2 check 2 still open

Audited `36ba516` (`code_pau/tools/s2_measure_probe.py` `+103/-50`, `s2_measure_probe_test.py` `+9/-`, tests `69/69` OK `3.131 s`) against the `e5b0d2f` pre-S2 check: "verify on `rCastleLeftA/B` and `rCastleRightA/B` that high jumps do not trigger `>=150 px` in `a[:55]` and overwrite `idchange`-derived `arrow_owner`."

* **What changed:** `summarize_room` now puts **owner colour mismatches** in `owner_mismatch_n` (old `false_flips` counted those; 19:48 rm30 showed `26`) and makes `false_flips` count frames where the **opposite colour** to `arrow_and_dir`'s chosen colour has `non_px >= 150` in `a[:55]`. `_drive_side`/`probe_repin` steering/repin polling also changed (not the cause of the metric question).
* **Live 19:56 rerun facts (read from `pippi:~/nf-p/pau86/results/s2/probes/`):** all 4 ledges reached (`rm27/28/30/31` samples `62/65/75/60`), `min_y` `42.0/105.0/103.0/40.0`, `max_arrow_top55` `885/745/759/885`, `max_non_arrow_top55` `0/37/52/0`, `owner_known_n` all samples, `false_flips = 0` everywhere, `owner_mismatch_n = 0/0/22/0`; `repin.json` `n=1`, `all_facing_post_ok=true`, `max_repin_ms=7.12` (`dt_find_body_fast_ms=3.95`, full `88.45`).
* **Does the new metric test the gate?** Only the **non-arrow pixel clause**, and only partially:
  1. `false_flips` counts frames where `yellow_px >=150` **and** `orange_px >=150` (because `arr_col` is the larger colour and `non_px` is the other one); it cannot count a jump that adds >=150 px of the **same colour as the arrow**. Live data show why this matters: on rm27/rm31 the jumping **win/arrow-side** fighter reached `y=40/42`; `max_arrow_top55=885` is `745` arrow pixels **+140** jump pixels, uncounted by `false_flips`. It is 10 px below 150; there is no margin test for same-colour jumps.
  2. The probe's `owner` is not proven `idchange`-derived: `_drive_side` seeds `owner` from `arr_col` when `owner == 0`, so `owner_mismatch_n` mixes HUD-initialised owner with idchange owner. On rm30 the 22 mismatches are at `t=15.838..19.814` with **unchanged ids** and fighters at `y=136/160` (not jumping; min_y `103` at `t~14.7` was earlier with no mismatch); the HUD arrow colour flipped orange→yellow while ids stayed constant. That is not a jump overwrite; `roll.py:133-136` already prevents HUD from overwriting a non-zero idchange owner except on mutual kill (offline test covers it). Still, moving those 22 out of `false_flips` after seeing `26` means the new `false_flips=0` **loosens the registered gate if treated as the sole pass criterion**.
  3. The rerun did not exercise a high jump by the **non-arrow side** (non-win side min y `136/160`); the prior Dec-11 run did (`min_y=115`, non-arrow pixels 0), but the current 19:56 raw artifact alone does not.
* **Verdict on probe:** `false_flips == 0` + max_non_arrow `< 150` establishes the non-arrow-overlap clause with margin; it does **not** by itself verify the full registered check. Pre-S2 check 2 remains **open** unless either (a) probe is corrected to track idchange-derived owner provenance separately, count same-colour top55 intrusion (extra pixels over arrow baseline) and make the non-arrow side jump on all four ledges, then re-run, or (b) a written DECISIONS ruling narrowed the check to non-arrow pixels + `roll.py` guard, which is a post-hoc loosening and must be recorded as such.
* **S2 run validity:** **valid to grade** for the 50-match gates. `36ba516` touches only `s2_measure_probe.py` + its test, not `s2_measure.py` or `league/*`; pippi sha256s match Mac HEAD (`s2_measure.py 0667bafa...`, `league/{fsm,roll,reset,slots,league,metrics,agent}.py` identical; probe `8b8f32a9...` = `36ba516`). S2 run pid `887176` started `19:58Z`; at `20:09Z` it had `m00..m06` blind/event files. Grade artifacts with the 1-pass procedure when complete, but **do not close S2 PASS on pre-S2 check 2 until the probe/owner issue is resolved or ruled**, and record the `owner_mismatch_n=22` caveat in the S2 verdict.

## 2026-12-15T20:48Z — Audit `eb25021` + `77e2dd4`: corrected probe answers the `97c9832` ruling (70/70 tests); live `probes_v2` rerun still needed, S2 run undisturbed

* **Audited `eb25021` (`s2_measure_probe.py` `+82/-30`, test `+45/-`; `70/70` tests OK `3.515 s`) and `77e2dd4` mail/status.**
* **idchange-only provenance — yes:** `update_owner(prev_ids, ids, owner, owner_src)` updates owner only on a single-slot `+0xB4` id change (`3 - changed_slot`), returns `(0,"ambiguous")` when both change, ignores missing ids, never seeds from HUD `arr_col`; samples carry `arrow_owner_src`; `summarize_room` counts `owner_known_n`/`owner_mismatch_n` only when `src == "idchange"` and reports `owner_source_n`. Unit test covers no-HUD-seed, single change, dual change, missing id.
* **same-colour intrusion — yes:** `summarize_room` reports `arrow_baseline_px=745`, `max_arrow_extra_top55`, `same_colour_intrusion_n` (`extra > 0`), `same_colour_intrusion_ge150_n` (`extra >= 150`), alongside opposite-colour `false_flips` / `max_non_arrow_top55`. Live test data from `36ba516` (`rm27/31 max_arrow 885 = +140`) would now be counted as intrusion at `max_extra=140`, `ge150=0`; baseline 745 matches the observed no-jump arrow glyph across all four rooms/colours. Note: 745 is a hardcoded calibration constant; if the glyph varies, recheck against no-jump samples.
* **both-side jumps — yes in code:** in every target room (`rm in samples`, 27/28/30/31) `_drive_side` now presses `wk["jump"]` and `lk["jump"]` every `0.85 s` (when `now-last_stab > 0.25`), in addition to existing jump branches; summary adds `min_y_by_slot` and `jump_samples_by_slot` (`y < 150`) so the live rerun can prove both slots jumped. No unit test drives `_drive_side`; live `probes_v2` is the proof.
* **Verdict:** answers all three `97c9832` asks. Pre-S2 check 2 stays open until `probes_v2` is run on `pippi` after S2 exits and shows `reached/samples`, `false_flips=0`, `same_colour_intrusion_ge150_n=0`, `owner_mismatch_n=0`, both-slot `jump_samples_by_slot > 0` on all 4 ledges, plus repin gate (`n>=1`, `all_facing_post_ok=true`, `max_repin_ms<10`).
* **S2 run unaffected:** `eb25021` touches probe/test only; running pid `887176` uses the `36ba516` probe already on `pippi` and `s2_measure.py`/league hashes unchanged; 50-match artifacts remain valid to grade with the procedure, carrying the `owner_mismatch_n=22` caveat and the open check-2 note.

## 2026-12-15T21:30Z — S2 live grading: FAIL (`s2_raw.json` sha256 `e6208bed...`; all 50 timeout, false_live 37, probes2 check 2 fails)

Graded `pippi:~/nf-p/pau86/results/s2/` (Mac mirror identical; `s2_raw.json 1,137,263 B e6208beddc66c2c20de078920558d69a5e6f2005e6a4825a56f8b3c97672bb74`, `50` blind + `50` event files, `exit.log rc=1`, run `19:58:04Z..21:22:07Z`, pid `887176`) by `verify_s2` local re-run and raw inspection. **S2 FAIL; remain at S2, S3 not cleared.**

* **Passing:** `total_matches=50`, `valid_outcomes=50`, `aborted_matches=0`; both slots dispatched (slot1 17, slot2 33; both_slots_ok); action streams slot1/2 totals `40,865` each, min `495`, non-empty `50/50`, identical `0`; anchors `13`/`0.26` (`s2_frozen 37`, `s2_anchor 8`, `scripted_anchor 5`); forfeit control `aborted/passed`; start live `50/50`.
* **Failing:** all 50 `timeout` (`decided_n=0`, durations `90.092..91.610 s`, kills ours `0..15`/theirs `0..6`, rooms only `29..27`/never `32/26/20`), so `blind_event_agreement` is `none/none` on 50/50 but `gates.blind_event_agreement_50_of_50=false` (needs `decided_n>=1`); `false_live=37` (examples matches `2/34/40/41/42`, `rm=29`, `paused=True`, `live_plain=True`, both alive; `paused_steps=71`, `non_arena_steps=0`, `end_live_n=0`), `live_checks_ok=false`; `s2_summary.json` missing (verify exits before write).
* **Probes2 (`eb25021`, rc=0):** repin passes (`n=1`, `all_facing_post_ok=true`, `max_repin_ms=7.39`, fast `3.29`, full `68.76`). Ledges: rm27 `false_flips=2` (`max_non_arrow=151`, extra `149`, owner_mismatch `7`, jumps `62/45`); rm28 `false_flips=0` but slot2 jumps `0` (`min_y_by_slot 105/160`); rm30 `false_flips=0` (`jumps 7/13`); rm31 `false_flips=3` (`max_non_arrow=165`, extra `136`, jumps `511/17`); same-colour `ge150=0` all. Check 2 fails.
* **Fixes before rerun:** (1) tighten paused detection in `_audit_live`/`menu_box` and save frames so live frames don't count `false_live` (keep firing test); (2) make S2 policy setup produce decided matches (currently three untrained random `DoubleDQN`s; only 5 scripted matches) so blind winner path is exercised, `decided_n>=1`; (3) write `s2_summary.json` on fail; (4) pass pre-S2 check 2 (`rm27/31` non-arrow `<150`, `rm28` both-side jumps, rm27 owner mismatch resolved), rerun probes2 + 50-match gate in fresh output dir.

## 2026-12-15T21:50Z — Rulings on `b9d5e1f` S2 fixes: (1) pause predicate bug fix APPROVED; (2) scripted learner = S2 harness amendment APPROVED with conditions; (3) arrow >=150->>=400 = post-hoc criterion change, allowed only as registered measurement correction with old+new reporting; rerun conditions listed

* **1.** `reset.pause_menu_open = pause_highlight_y is not None or forfeit_confirm_open` is a bug fix correcting `menu_box` false positives on dark arena frames, not a loosening, provided positive pause/forfeit firing tests and negative dark-arena controls pass; debug PNGs + `menu_box_frames` + no-Escape-action test accepted; `s2_summary.json` before `sys.exit(1)` accepted.
* **2.** Scripted learner adapter is a **harness change needing new registration**, approved only as the S2 plumbing amendment: deterministic `ScriptedLearner` in `s2_measure.py`, id/hash recorded; unchanged `T_max=90`, `decided_n>=1`, 50/50 slots, 25% anchors, pool members, streams distinct, false_live=0, blind/event agreement, forfeit control. Must verify scripted-vs-scripted does not produce identical slot streams; at least 1 decided match (prefer rooms 32 and 26); S3 still uses `DoubleDQN`. Loop-rate/rebind throttle fix required (5.5-11 Hz / read_drops 54-86 vs S0 14.98 Hz/0 drops); report steps/match, Hz, read_drops, rebind_ms.
* **3.** Probe independent per-side jump timer = instrument bug fix, approved. Raising live arrow threshold to >=400/shape is a **post-hoc criterion change** after rm27/31 failed >=150; acceptable only as an explicit measurement correction/re-registration (live consumer only, keep `s1_measure.py` locked) with tests (body 150/151/165 -> no arrow, 745 arrow -> arrow, 745+140 -> arrow, S1 calibration re-check), side-by-side old `>=150` and new `>=400`/shape counts, and all same-colour/owner metrics reported. Does not fix rm27 `owner_mismatch_n=7`/ambiguity; must resolve or explain separately. If refused, check 2 remains FAIL.
* **Rerun:** yes, after accepted fixes are implemented and audited (not from `b9d5e1f` alone), fresh output dir (`s2_v2`), preserving failed `s2/`; must report full setup, decided/timeout counts, all 7 gates, loop diagnostics, adapter hash, repin, and probe old+new metrics. No S3 advance until critic PASS.

## 2026-12-15T22:09Z — Audit `675ecb2` + `11b4319`: accepted (`73/73` tests); remaining S2 fix items still pending per 21:50Z rulings

* **`675ecb2` verified:** `reset.pause_menu_open` (pause highlight or forfeit confirm) wired into `S2Env._audit_live` and `run_forfeit_control`, `menu_box_frames` diagnostic kept, debug `paused_m{idx}.png` saved on paused false-live frame; `verify_s2(..., summary_path=...)` writes `s2_summary.json` before `sys.exit(1)` on failure (live + `--reuse`), tested; probe `due_jumps` independent per-side timers wired, tested. `reset.py` 299 L, `s2_measure.py` 520 L, `s2_measure_probe.py` 439 L; **`73/73` OK (`4.025 s`)**, `14/14` claim health (`0.014 s`). Minor note: debug PNG is one per match (`paused_m{idx}.png`, no step) on first paused+live_plain frame, not every paused frame as `paused_m{match}_{step}.png`.
* **Still to land/audit before rerun:** scripted-learner S2 amendment + `identical_stream_matches=0`/decided proof + loop/rebind throttle (`rebind_ms`, steps/Hz/read_drops); live arrow `>=400`/shape measurement correction with old `>=150` + new counts and tests/S1 calibration; rm27 `owner_mismatch_n=7` explanation. `11b4319` mail says prepared patches await rulings — rulings already are in DECISIONS `2026-12-15T21:50Z`.
* **State:** no rerun yet; `pippi` untouched; S2 FAIL remains until fixes audited and rerun (`s2_v2`) graded.

## 2026-12-15T22:30Z — Audit `46c52f6` + `d900c9a`: accepted (80/80 tests); S2 rerun (`results/s2_v2/`: fresh probes2 + 50 matches) MAY START

* **Verified:** `ScriptedLearner` S2 harness amendment (`s2_measure.py`, default `--learner scripted`, id/sha/step_start info, deterministic scripted_action, no-op train/save; adapter in raw/summary; tests deterministic/distinct/no-Escape); `fsm.cached_census` TTL 0.5s + `rebind` uses it + `rebind_ms` + `loop_diagnostics`/`learner_adapter` in summary; `s0_measure.ARROW_MIN_PX=400` override (`TimedFrameStream.arrow_and_dir`, locked S1 untouched) + probe side-by-side old `>=150`/new `>=400` counts + tests. **`80/80` tests OK (`3.315 s`)**, `14/14` claim health (`0.011 s`); `fsm 299`, `roll 300`, `reset 299`.
* **Conditions/caveats:** live rerun must show `identical_stream_matches=0`, `decided_n>=1`, `false_live=0`, all 7 gates true, `loop_diagnostics` near 15 Hz/low drops, adapter id/hash, repin check 1, and fresh probe check 2 with old+new counts, both-side jumps all rooms, same-colour ge150=0, and rm27 `owner_mismatch_n=7` resolved/explained (threshold change does not fix it). If unexplained, carry check 2 open.
* **Go:** fresh `~/nf-p/pau86/results/s2_v2/probes2...` first; launch 50-match run only after fresh probe passes; preserve failed `results/s2/`; no S3 advance until critic grades rerun PASS.

## 2026-12-15T23:10Z — Rule: STOP in-flight `s2_v2`; `pause_menu_open` still false-positives; fresh `probes2` passes amended check 2; loop/rebind still stalls

* **STOP pid `1610868` (`s2_v2`):** paused debug frames prove false positives: `m01` = grey transition wipe (`menu_box=None`, `pause_highlight_y=113` from uniform grey 163); `m06` = live arena both fighters (`menu_box=(73,136,None)`, `forfeit_confirm_open=True` from bright floor + dark sky). 15 paused frames/11 matches -> `false_live>=1` guaranteed, gate cannot pass. Preserve partial as diagnostic; fresh dir after fixes.
* **Pause key:** require dark centered menu box + highlight/text inside box (or compact confirm text/button row inside box); reject near-uniform wipes and live arenas (GO arrow/fighters/broad floor band). Add m01/m06 as negative fixtures, real pause/confirm frames as positive firing fixtures; keep firing tests + debug PNGs.
* **Fresh `probes2` valid (check 2 under amended criterion):** repin `n=1 all_facing_post_ok=true 7.14ms`; all 4 ledges both-side jumps (`28/28,11/8,7/10,25/87`); new `false_flips_ge400=0`, `same_colour_ge150=0`, `owner_mismatch=0`; old `>=150`: rm31 `false_flips=2` (`max_non=150`, extra148), others 0 (149/40/44). Record side-by-side old/new; not a pass of old gate.
* **Loop still bad:** partial `s2_v2` `rebind_ms 6.6–34.7s`/match, `read_drops 6–67`, `steps 305–908` (~3.4–10 Hz) despite 0.5s cache. Scripted learner works (3 wins/12, rooms 32/26). Diagnose `rebind`/cache retry before next 50-match run; require near-S0 15Hz/low drops and report loop diagnostics. Next successful gate run goes in fresh `s2_v3/` after fixes; keep `s2/` failed and `s2_v2/` aborted.

## 2026-12-15T23:31Z — Audit `e0041ee` + `ad407ae`: dialog geometry fix accepted (rejects m01/m06; 80/80 tests); loop fix pending, `s2_v3` blocked until audited

* **`e0041ee` verified:** `menu_box` geometry `top<=60, bot>=135, height>=75` required for `pause_menu_open`/`forfeit_confirm_open`; positive fixtures pause `(55,143,93)` and confirm `(50,148,None)` pass; grey wipe (`menu_box None`) and arena band `(73,136)` height63 reject; actual `/tmp/paused_m01.png` and `/tmp/paused_m06.png` now both `pause_menu_open=False`. `reset.py 300 L`, `80/80` tests OK (`11.690 s`; working tree has uncommitted `s2_measure_test.py` edits left untouched), `14/14` claim health. Caveat: geometry heuristic, keep debug PNGs and real-frame fixtures.
* **Loop still open:** `ad407ae`: stopped `s2_v2` mean `7.75 Hz`, `read_drops=306`, `rebind_ms=189,421 ms`/11 matches (10.9–34.7 s/match); TTL cache ineffective. Scripted learner works (3 wins/12, end rooms 32/26). **`s2_v3` may NOT start until loop/rebind fix is committed and audited**; fresh probes2 check 2 already passes amended >=400 (old rm31 false_flips=2 reported, both-side jumps all rooms). Preserve `s2/` and `s2_v2/`.

## 2026-12-16T01:32Z — Audit `a80bd81`/`7a91dfa`/`43b4ffc`: local rebind scan + cached fallback accepted (82/82); S2 rerun `s2_v3` MAY START

* **Verified:** `identity.find_type_near` local ±2MB 0x200-stride scan (id/x/y filters) used first by `rebind`; cached census ttl 2.0 fallback only when no local candidate; tests local hit, prefer-local no census, fallback, `rebind_ms`/loop diagnostics; `7a91dfa` mock geometry matches `e0041ee`. **`82/82` OK (`3.176 s`)**, `14/14` claim health (`0.011 s`); `roll 300`, `fsm 299`, `reset 300`.
* **Notes:** local scan omits spr/full discriminator checks (Fighters.read validates ids); missing-region old addr falls back to ±2MB memory read; ttl 2s can delay far respawns ≤2s. Watch first 3 matches of `s2_v3` (`steps`/`rebind_ms`/`read_drops`) — if still far below 15 Hz/high rebind_ms, stop and fix before 50.
* **Go:** fresh `results/s2_v3/`, fresh `probes2_v2` first, then 50 matches `--learner scripted`; sync approved files + offline tests on pippi; preserve `s2/` and `s2_v2/`; report all 21:50Z/5ee6dfe items, decided_n>=1, streams distinct, false_live=0, all 7 gates/PASS=true, adapter, loop diagnostics, repin, old+new probe counts. No S3 advance until PASS graded.

## 2026-12-16T02:06Z — Audit `9a5d9bf`/`0ba9bc9`/`7e9b9a9`: pid-cache room fix + rollover accepted (84/84); fresh `s2_v3` MAY START with early loop check

* **Verified:** `fsm._PID_CACHE` 5 s TTL used by `room` (test skips repeated `pid_of`; live `which_room 122.7->14.0 ms`), `cached_census` moved to `identity` (`rebind` fallback uses `ident.cached_census ttl=2s`); `0ba9bc9` day rollover handles `23:10:19->01:46:00` (`monotone=True`, delta 2h35m41s; broad >=12h-><12h heuristic noted); `s2_v3` aborted at 2/50 showed local rebind working (`read_drops=4`, `rebind_ms=23.9 ms`) but 8.6 Hz due pid scan. **`84/84` OK (`3.164 s`)**, `14/14` health (`0.010 s`); `fsm 296`, `roll 300`, `reset 300`.
* **Probe:** fresh `probes2_v2` passed amended >=400 (repin 7.86 ms, all 4 ledges both-side jumps, new false_flips 0, same-colour ge150 0, owner_mismatch 0; old >=150 rm27=1 reported). Valid to reuse.
* **Go:** fresh 50-match `s2_v3` `--learner scripted` in fresh dir; preserve `s2/`, `s2_v2/`, `s2_v3_aborted_8hz/`; **early check first 3 matches** for steps/Hz/rebind_ms/read_drops — stop if still far below 15 Hz/high stalls. Report all 21:50Z/5ee6dfe items + loop diagnostics; no S3 advance until PASS graded.

## 2026-12-16T04:25Z — Audit `3818100` (s2_v3 crash diagnosis): verified partial numbers; `s2_v4` blocked on exception-safe summary + reset failure + fallback stall fixes

* Independently verified `pippi:~/nf-p/pau86/results/s2_v3/`: 17 rows (5 win,1 loss,11 timeout), 17 blind/event, 0 paused PNGs, no `s2_summary.json`; Hz mean 14.434 (10.463–14.886), read_drops 388, rebind_ms 21,441.6 total (ep14 4,882 ms, ep16 2,371 ms, ep17 13,576 ms/212 drops); match-18 reset uncaught `ResetError ['fighter_presence_not_1_1']` after 23s at rCastleCenter. `3818100` mail-only.
* **Before s2_v4:** (1) exception-safe raw/summary on any runner exception with partial details/checks/traceback/PASS=false + planted test; (2) root-cause/fix/test reset presence failure (check `LiveResetEnv.read_fighters` max-id pinning without live-dw1 filter + stuck `rm=29` loop) and re-run S1 reset regression; (3) bound fallback census stalls (`ident.cached_census` repeated full scans) and early-check first 3 matches near 15Hz/low drops.
* Probes2_v2 valid/check2 passed; preserve s2/s2_v2/s2_v3_aborted_8hz/s2_v3. No rerun until fixes audited; no S3 advance until PASS.

## 2026-12-16T05:45Z — Audit `5a83ee7`/`828ee0d`: failure wrapper + vectorized fallback accepted (86/86); reset-FSM title/attract recovery approved with conditions; `s2_v4` waits for that fix audit

* **`5a83ee7` verified:** partial failure raw+summary on uncaught runner exception (atomic files, traceback, PASS=false, adapter/checks) with safe `finally` cleanup; `find_type_anywhere` vectorized per-region scan replaces census fallback, no census on rebind path; tests 86/86 (`3.716 s`), claim health 14/14 (`0.019 s`); `fsm 296`, `roll 300`, `reset 300`. Minor notes: helper tested directly not run_s2 exception path; failure summary lacks loop diagnostics; torn JSONL line risk in loader; all-region fallback still needs live timing check.
* **Match-18 diagnosis accepted:** title/attract screen with `which_room=29` and 0 census records; `rm==29 and log_seen` verify branch waited 23s without menu recovery.
* **Reset-FSM recovery approved in principle:** trigger only after grace (~2s) + no both-alive fighters + frame evidence title/attract; recover via evidence-certified menu path only (no D/A outside arena, no blind Return, preserve Escape-once/fail-stop); bounded 1-2 retries then ResetError; save debug frame/log count; tests with fake rCastleCenter+empty fighters+title frame + negative arena/wipe/pause controls; re-run S1 50-reset suite and 7/7 faults on pippi.
* **Go:** `s2_v4` starts only after reset-FSM fix committed/tested/audited. Probes2_v2 valid; preserve prior dirs; fresh `s2_v4/` with early first-3 loop check and all 21:50Z/5ee6dfe reporting.

## 2026-12-16T10:09Z — Audit `6c91fba`/`f734e71`: title/attract reset recovery accepted (89/89); `s2_v4` may start after pippi S1 regression + 7/7 faults pass

* **Verified `6c91fba`:** `title_attract_screen` positive on actual title, negative on arena/wipe/pause/confirm; recovery only in `rm==29 and log_seen` after continuous 2s with both not alive + title evidence; saves debug PNG, prints `TITLE_RECOVER`, sends `Return` through `send_checked` (`title_attract_screen` evidence, no D/A/blind Return), resets timer/log/escape state, bounded max 2 then `ResetError`; tests cover success, exhaustion, arena-no-keys. `reset.py 300 L`; **`89/89` OK (`5.312 s`)**, `14/14` health (`0.018 s`); working tree clean.
* **Live caveat:** `Return` exiting real title/attract is only faked so far; pippi S1 50-reset regression (starting from current title screen) must show `TITLE_RECOVER` success + 50/50/median<=10s/p90<=20s + 7/7 faults before `s2_v4`. If Return fails on title, fix recovery path first.
* **Go:** sync + run pippi S1 regression/faults; then fresh `s2_v4/` `--learner scripted`, probes2_v2 valid, preserve prior dirs, early-check first 3 matches for 15Hz/low drops (new any-region fallback untested live), report all 21:50Z/5ee6dfe items + title_recoveries + failure summary if any; no S3 advance until PASS graded.

## 2026-12-16T15:23Z — Review of reset pause/staging commits (`6a2ac55`/`bf99b7e`/`fce24d6`/`673831b`) — read-only, guidance for engineer

* **Common root cause:** `pause_highlight_y` (`code_pau/league/reset.py:53-59`) averages **all** neutral-grey rows in cols `85:112`/`210:225`, rows 85..142. In dark/off-center rooms, a fixed background band at rows 128-141 (~45) is merged with the real 10-row selection bar (16-23). Evidence from saved frames: `q_esc_back.png` true highlight rows 89-98 (CHANGE COLOR) -> detector `117.42` (inside FORFEIT target 109..118); `q_down1/2.png` -> `121.58/125.75` (true 103.5/113.5); `state10/state11.png` true bar is 16-17 (below `>=18`), so only rows 128-141 qualify and detector returns `134.5`. With `fce24d6`, false `117.4` is stable 0.12 s -> `Return` pressed on CHANGE COLOR -> Change Color submenu (`q_submenu.png`/`state9.png`); `pause_menu_open` is False there and `escape_used=True`, so reset sleeps at `reset.py:245-248` until the 30 s timeout.
* **Why the four commits do not fix it:** `6a2ac55` narrows columns both bands share; `bf99b7e` changes geometry only; `fce24d6` makes false targets fire sooner; `673831b` waits for any newer frame (same wrong average on every fresh frame) and does not wrap raw `_stage_off_center` sends. `q2_down1-4` worked only because that room lacks the fixed rows 128-141 band.
* **Separate staging failure:** `regress8/12` fail in `_stage_off_center` (`s1_reset_measure.py:76-136`), not reset: 13:20 `online.log` has no `rCastleRightA`/`rCastleLeftA`, three 18 s attempts return `rm=29`, and fallback resets succeed (MatchStats->LevelSelect->rCastleCenter at 13:21:36/39, 13:22:04/06, 13:22:31/35). Raw `fsm.n._send` bypasses pause geometry and `wait_frame`; `416f2ce` jump timing is a suspect. Add per-loop diagnostics (rm, both x/y/alive, held keys, attacks/jumps, arrow) and stop after one failed attempt.
* **Action items for engineer:** (1) replace `ys.mean()` with single contiguous highlight-run detection or frame-difference after Up/Down; (2) `reset.py:207` must not authorize `Return` from bare `pause_highlight_y` without `pause_menu_open` + single target run; (3) save real frames under fixtures and add the tests listed in DECISIONS `2026-12-16T15:23Z` (`state10/11`, `q_down2`, `q_esc_back`, `q_submenu`, `q2_down1-4`, `pz_before/after`); (4) fail fast after ~2 s no progress or `escape_used` + `paused=False`, saving `/tmp/reset_fail_*.png` and printing `rm/last_log_room/escape_used/menu_box/ym/pause/confirm`; (5) `wait_frame` should confirm selection row changed, not merely `frame_ts`; (6) align `forfeit_confirm_open` geometry (`bot>=135,height>=75`) with pause geometry (`115/55`) after checking a live off-center confirm frame; (7) `title_attract_screen` returns True on live arena frames `dbg_stage.png`, `now8.png`, `/tmp/critic_now2.png` — add as negative fixtures and tighten before S2.
* **Hold:** do not start the 50-reset rerun until one off-center stage + reset passes with diagnostics and correct pause selection; `title_recover` live evidence still pending.

## 2026-12-16T17:23Z — Audit `156912e`/`915667d`: room-4 park median fix accepted (`98/98`); `s2_v5` may start

* **`156912e` accepted:** `reset.fighter_screen_x` median (was mean). On `/tmp/room4fail.png` orange mean `255.63` vs median `309.0` (stray left lantern x76-82), yellow `54.0`; room-4 park oscillation explained; synthetic stray-pixel test added. `98/98` unit tests OK; `14/14` claim health; `reset 299 L`, production/fsm/roll/probe hashes on pippi match HEAD (`reset.py 6cb171cb...`); minor: pippi `reset_test.py` not synced with new test; median assumes body pixels > stray.
* **`915667d` verified:** pippi `s1_reset_regress29_20261216`: `50/50` resets (10/10 each of 5 states, start rooms 20/29/30/29/4), `bad_trials=[]`, median `9.109 s`, p90 `14.906 s`, max `21.711 s`, `5/5` planted faults + fail-stop, `rc=0`; S1 run predates median fix (16:13Z vs 17:08Z), post-fix live lobby resets 4.20/8.28/8.94 s and arena 8.86 s reported. `s2_v4` partial verified: 30 matches (8 win/22 timeout), `partial=true`, `false_live=0`, `start_live 30/30`, failure `RESET_FAIL` room 4 / `rOnlineLobby` at 25.808 s, `ResetError timeout`, `s2_summary.json` partial `PASS=false`, `exit rc=1` 16:59:07Z.
* **Go:** `s2_v5` may start in fresh `results/s2_v5/` with `--learner scripted`, preserving all prior dirs; `probes2_v2` check 2 valid while probe/arrow code unchanged; early-check first 3 matches for Hz/rebind/drops, report all original items + `title_recoveries` + failure summary; no S3 advance until graded PASS.

## 2026-12-16T19:03Z — Audit `9a816a8`/`caaf3e5`: end-live counter fix is a BUG FIX, not a loosening; `s2_v6` may start

* **`9a816a8` accepted as bug fix:** old `end_live_n == match_idx` broke after any timeout match (no end frame), so `s2_v5`'s 16 decided matches ended with `end_live_n=0/end_live_ok=0`. `_end_idx` counts one non-arena end frame per match (`_end_idx != match_idx`), ignores duplicate frames in the same match, and preserves `verify_s2` gates `end_live_n == decided_n`, `end_live_ok == decided_n`, `end_live_ok` only when `not fsm.is_live`, `false_live == 0`, all start-live checks. No threshold/predicate was loosened. **`99/99` tests OK**, `14/14` health; `s2_measure.py` pippi hash matches HEAD (`5b03d33c...`).
* **`caaf3e5` verified:** `pippi:.../results/s2_v5/`: 50 matches (13 win/3 loss/34 timeout), 50/50 blind agreement (`decided_n=16`, `timeout_n=34`), streams 56360 each distinct, anchors 12, `false_live=0`, `paused_steps=11`, `menu_box_frames=280`, `start_live 50/50`, control aborted/passed, loop 14.492 Hz, `read_drops=1826`, `rebind_ms_total=70571`; `partial=null`, 6/7 gates true, only `false_live_zero=false` due `end_live_n=0/end_live_ok=0`; `PASS=false`, `exit rc=1` 18:53:29Z. End-live frames were never audited in v5, so v5 cannot be retro-passed.
* **Go:** `s2_v6` may start in fresh `results/s2_v6/` with `--learner scripted`, preserve all prior dirs, probes2_v2 valid, early-check first 3, report all original items + `title_recoveries` + failure summary if any + all 7 gates/PASS=true; no S3 until graded PASS.

## 2026-12-16T20:43Z — Audit `cda7626`/`c22b9b2`: ID cap 200000->1_000_000 is safe/correct; `s2_v7` may start

* **`cda7626` accepted:** live fighter IDs reached `200996/200993` after 47 matches (grow ~43/match); `fsm.ID_MIN, ID_MAX = 90000, 1_000_000` is shared by `fsm.sane`, `identity._scan_type_buf`/`find_type_near`/`find_type_anywhere`, and `identity.census` (closing earlier `sane` vs `identity` bound mismatch); `s0/s1_measure/s1_analyze` read fsm constants. Known junk IDs below 90k / above 1.5M (and `1061486592`) still rejected; position/32-bit-address/type/sprite checks unchanged. Live after fix: census returns 5 records (real `201139/201136` at `(1023, 897)` plus older same-sprite records), max-id-per-type picks the live pair; live reset 10.31 s. `99/99` unit tests OK, `tools.identity_test` 31/31, `14/14` claim health; pippi hashes match HEAD. Non-blocking: legacy `rig_gate.py`/`role_probe.py`/`produced_win_probe.py` still hardcode 200000 (not used by league); title detector still returns true on live arena frames but is gated by `recs_n==0`.
* **`c22b9b2` verified:** `pippi:.../results/s2_v6/`: 47 matches (`12 win/3 loss/32 timeout`), 47 blind + 47 event JSON, 0 paused PNGs, `partial=true`, `PASS=false`, error `ResetError fighter_presence_not_1_1`; `RESET_FAIL` room29 elapsed 10.642, `recs_n=0`, `title=true`, `TITLE_RECOVER 1`; checks `start_live 47/47`, `end_live 15/15`, `false_live=0`, `paused_steps=7`; `exit rc=1` 20:29:50Z. Root cause = ID cap, not a safety regression; s2_v6 partial diagnostic only.
* **Go:** `s2_v7` may start fresh `results/s2_v7/` `--learner scripted`, preserve all prior dirs (s2..s2_v6), probes2_v2 valid, early-check first 3 matches, report all original items + `title_recoveries` + failure summary + all 7 gates/PASS=true; no S3 until graded PASS.

## 2026-12-16T21:43Z — Audit `1dc947e`/`6911b5e`: arena-floor `_confirm_yes` false positive fixed; `s2_v8` may start

* **`1dc947e` accepted.** `_confirm_yes` now also requires `>=10` bright pixels in rows `120:135,165:220`. Verified on saved `s2_v7` frames: rows `137-144` hold all 410 floor pixels, 0 in `120:135`; old `_confirm_yes` True, new False (`pause_menu_open False`). Real confirm frames `state18/14/15.png`: top counts 73/430/415 and still `forfeit_confirm_open True`. Synthetic pause/confirm tests pass. Clean game pid `3491638`: live `pause False`, `confirm False`, `box None`, `title_recovery_ready False`; census 2 IDs `102642/102639`. `100/100` tests OK, `14/14` health; `reset.py 299 L`; Mac/pippi sha256 `803f8839...` match.
* **`6911b5e` verified.** `pippi:.../results/s2_v7/`: 22 matches (`6 win/16 timeout`), 22 blind + 22 event, mean 14.484 Hz, max drops 83, max rebind 10581.1 ms, 3 paused PNGs at match 20 (all the same arena-floor false positive); stopped manually 22/50, no `s2_raw/s2_summary` (diagnostic only, not gradeable); preserve dirs.
* **Go:** `s2_v8` may start fresh `results/s2_v8/` `--learner scripted`; preserve all prior dirs; probes2_v2 valid; early-check first 3; report all original items + `title_recoveries` + failure summary + all 7 gates/PASS=true; no S3 until PASS graded. Non-blocking: title detector live-arena false positive remains guarded by `recs_n==0`.
