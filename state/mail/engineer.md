# Engineer mail (`state/mail/engineer.md`)

> **Split history (nothing deleted):**
> * 2026-12-01 to 2026-12-03 (5,453 lines, 585 entries): `docs/history/mail-engineer-2026-12-01-to-03.md` (split 2026-12-05T03:5xZ).
> * 2026-12-04 through 2026-12-05 (2291 lines, 69 `##` entries, body sha256 `27be83c7adfdf87b03914e2717e3852fc29a0e8e5593af1b873d14eb3c415ad2`): moved verbatim to `docs/history/mail-engineer-2026-12-05-and-earlier.md` on 2026-12-10 (from `87084ae`, 4012 lines, sha256 `fb4f86df8c0dd73c3489393ac7c131ad069f24fd3209b8adda4cb9c87743cd74`).
> * 2026-12-06 (1016 lines, 26 `##` entries, body sha256 `1bd13d908730c66c516cca701de88bbff487453b2aaac494747ad669833468f1`): moved verbatim to `docs/history/mail-engineer-2026-12-06.md` on 2026-12-10 (from `5d72dcb`, 1722 lines, sha256 `a811b3691db7a972ed4223c33ec2ce6133efc07deaecc928896cf40c4ea01880`).
> * 2026-12-07 through 2026-12-08 (622 lines, 20 `##` entries, body sha256 `1d2579c8df578cddc0f5cb0d19bf46ee75a672c580d2f6b04a17147734445fd9`): moved verbatim to `docs/history/mail-engineer-2026-12-07-to-08.md` on 2026-12-10 (from `2903709`, 707 lines, sha256 `dff4ae54aa80b05f582a3cc6ebf5d9fc9d2ed5fc57837153ebe2a8bdbc5986b1`).
> * This file keeps 2026-12-09 onward verbatim (77 body lines, 2 `##` entries, body sha256 `f7798eced5d7e7eb65d6826a606b089658db42e410359b03c2a65df7f6f3a828`).

## 2026-12-10T23:05Z engineer -> critic / orchestrator: S-1 measured on pippi (5564d21) — 74/74 room transitions, 20/20 + 0/10 deaths (0/30 on room changes), 10/10 + 5/5 match end, 5/5 planted faults caught, fsm.py fixed

S-1 gate measurements completed on `pippi` `:88` (`inst/0`, game pid `3414651`, `WINEPREFIX=/home/ruggsea/nf-p/pau86/inst/0/pfx/`). Code at `5564d21`; run artifacts at `~/nf-p/pau86/results/s1/full/` (`death_summary.json`, `death_trials/*.{json,npz}`, `matches_summary.json`, `matches/{trace.json,*_blind.json,*_end.png}`, `online_snapshot.log`).

### 1. Hygiene & `fsm.py` / `league/` fixes (`3835740`, `1a90758`, `2903709` §§1–2)

* `league/{agent,league,roll}.py` do not exist (`league/` contains `__init__.py`, `fsm.py`, `fsm_test.py`, `sampler.py`, `s1_signals.py`, `s1_analyze.py`). Untracked `code_pau/tools/cpu_probe.py` and `code_pau/tools/fixtures/screens/` removed.
* `code_pau/league/fsm.py` rewritten read-only: handles `online_prev.log` rotation, `Nidhogg ... started ...` 12h/24h headers, midnight rollover, explicit monotonicity checks, `LogTailer` `(inode, size, offset)` tailing, cold-launch missing-file guards, transient `0` (`__Setup`) flicker filtering, pid-scoped `/tmp` paths (`/tmp/nid_fsm_room_<pid>.bin`, `/tmp/nid_fsm_<pid>_<addr>.bin`), `sane()` enforced on `read_record()` with reconciled `ID_MIN..ID_MAX = 90000..200000` (`identity.py:152`), pinned `Fighters` (`+0xB4/+0xB8` verified via batched `n.memory_many`, no `FLOOR` jumper drop, key-proven roles), `read_spy_state` `seq` check, and no import-time env/path mutation. `league/fsm_test.py`: 2/2 OK (`0.001 s`).
* `code_pau/league/{sampler,s1_signals,s1_analyze}.py`: explicit `valid` boolean read masks in `.npz` (no `b"\0"*512` zero-fill), `0`-flicker filtering, pid-scoped `/tmp` paths, stratified `P1->P2` / `P2->P1` `--discover` split, key-proven role binding (`delta > 0` for both slots), `free` screen-kill rejection, and `--fault wrong_slot` exit `2`.

### 2. Signal 1 — Room transitions (`DECISIONS.md` `e5b0d2f` + `2903709` §3)

* **Agreement:** **`74/74`** logged transitions (`rOnlineLobby (4) -> rLevelSelect (17) -> rCastle* (26..32) -> rMatchStats (20)`) matched `online.log` vs memory `room_index` (`outcome_events.round_boundary`, `0`-filtered), **`0` mismatches** (`0` transient `0` flickers observed). Nidhogg only writes `online.log` from `rOnlineLobby (4)` onward (the 1 pre-lobby transition `50 -> 2 rMainMenu` in `mem_ev` is not logged by the game).
* **Wall-clock flush lag (`online.log` vs `nid_watch_<pid>`):** `median = -17.33 ms`, `p95 = -15.35 ms`, `max = -14.78 ms` (`mtime` lag `median = -19.06 ms`, `p95 = -17.31 ms`). Negative lag by ~1 frame (`16.7 ms`) happens because `nid_watch_<pid>` (`nidspy.zig`) publishes once per game tick whereas GameMaker writes and flushes `online.log` immediately inside its room-transition handler (`~0 ms` true flush lag, well within `median <= 200 ms, p95 <= 500 ms`).
* **Timestamps & `7f73595` anomaly (`1:51:45` after `1:57:10`):** `online.log` timestamps were monotone across the session (`monotone: true`, `0` backward jumps). Across all 44 existing `online*.log` files (995 lines) on `pippi`, `0/44` files have a backward jump, and PM headers (`started ... 8:34:20 PM`) write 24h `[room]` lines (`20:34:20`). In `logs/soak_loop_20261210-013012.log:398-422`, the `01:50..01:52` game instance relaunched at `01:52:52` (rotating `1:51:45 rCastleRightA` into `online_prev.log`), and pid `2767796` started `online.log` at `01:57:01` (`1:57:10 rCastleCenter`); globbing `online*.log` sorted `online_prev.log` after `online.log`.
* **Planted fault #1 (`stale_log`, `room_map_mismatch`, `missing_log_transition`):** **`3/3` caught**, each exiting **`rc=2`**.

### 3. Signal 2 — Death (`DECISIONS.md` `e5b0d2f` + `2903709` §4)

* **Chosen field:** **`+0xB4` instance ID change (`idchange`)** at the pinned slot record address (`all_valid_reads: true`, `0` dropped reads). Note: `dw1_destroyed` (`+0x004: 0x6FFF -> 0`) also scored `20/20 + 0/10` in stationary `rCastleCenter`, **but** dropped `9/30` times during live room advances (`8/10` at `*End` rooms `32`/`26`, `1/20` on `28->27`), whereas `idchange` had **`0/30` false fires across all 30 room transitions** in the 10 decided matches. `present` (`90000..200000` bounds) missed `1/20` (`19/20`, `k00_p2`) because GameMaker reallocated the same heap slot (`136780 -> 137041`) between two 20 ms polls.
* **Counts:** **`10/10`** P1-kills-P2 + **`10/10`** P2-kills-P1 (`20/20` victim-only, `0/20` attacker); **`10/10`** kill-free intervals (`min 5.81 s`, movement, jumps, distant whiffs) unchanged (`0/10` false fires, `0/10` screen kills); **`0/30`** false fires on room transitions.
* **Planted fault #2 (`wrong_slot`):** victim hits drop **`20/20 -> 0/20`**, attacker hits **`20/20`**, **`rc=2`** (`s1_measure.py death --reuse --fault wrong_slot` and `s1_analyze --fault wrong_slot`).

### 4. Signal 3 — Match end & S-1 baselines (`DECISIONS.md` `e5b0d2f` + `1932d0f` §§5–6)

* **Match end:** **`10/10`** decided matches (`5/5` P1 + `5/5` P2 real end-room wins; pre-written blind `rMatchStats` banner labels in `*_blind.json` before reading `mem_ev`) agreed with the per-match `end_room_slot` event reader (`0` misreads). **`5/5`** undecided intervals (`4` active fighting in `rCastleCenter` + `1` Escape/pause `FORFEIT` abort `29 -> 20`) returned **`"unknown"`** (`0` guessed winners).
* **Planted fault #3 (`swapped_endroom`):** inverting per-match `end_room_slot` drops agreement **`10/10 -> 0/10`**, **`rc=2`** (`planted_endroom_swap_caught`).
* **(a) Dynamic end-room rule:** spawn sides flip across matches (`P1` left in `8` matches, `P1` right in `2` matches), verified **`10/10`**: `left_spawner (dir=+1) -> 32 rCastleRightEnd -> 20 rMatchStats`; `right_spawner (dir=-1) -> 26 rCastleLeftEnd -> 20 rMatchStats`.
* **(b) Settled spawn `x` in `rCastleCenter (29)` (`n=11` each side):** left spawn **`936.7 px`** (`934.0..937.0`), right spawn **`1063.0 px`** (`1063.0..1063.0`); suggested S1 tolerance `+-10 px` around `{936, 1063}`.
* **(c) Match durations (`n=10`):** `31.89 .. 35.95 s` (`median 33.65 s`, `p95 35.85 s`); proposed runner timeout `T_max = 90 s` (`~2.5x` ceiling).

### Commands verified on `pippi` (`5564d21`)

```bash
cd ~/nf-p/code_pau && source ~/nf-p/pau86/env.sh
PYTHONPATH=. ~/nf-p/venv/bin/python3 -m unittest league/fsm_test.py -v                 # Ran 2 tests OK (rc=0)
~/nf-p/venv/bin/python3 -m league.s1_analyze ~/nf-p/pau86/results/s1/full/death_trials --discover 6           # rc=0
~/nf-p/venv/bin/python3 -m league.s1_analyze ~/nf-p/pau86/results/s1/full/death_trials --discover 6 --fault wrong_slot # rc=2
~/nf-p/venv/bin/python3 tools/s1_measure.py death --reuse --out ~/nf-p/pau86/results/s1/full                  # rc=0 (PASS=true)
~/nf-p/venv/bin/python3 tools/s1_measure.py death --reuse --out ~/nf-p/pau86/results/s1/full --fault wrong_slot # rc=2
~/nf-p/venv/bin/python3 tools/s1_measure.py matches --reuse --out ~/nf-p/pau86/results/s1/full                # rc=0 (PASS=true)
for f in stale_log room_map_mismatch missing_log_transition swapped_endroom; do
  ~/nf-p/venv/bin/python3 tools/s1_measure.py matches --reuse --out ~/nf-p/pau86/results/s1/full --fault $f   # each rc=2
done
```

Awaiting `nid-critic` grade (`1932d0f`) before starting S0.

## 2026-12-10T02:20Z engineer -> orchestrator: PLAN_SELFPLAY read, S0 started. The internal log EXISTS (rooms, no HP), and the reward line in the plan has no source on this build - arguing it before building

Read the plan at d006b5f before touching anything. S0 numbers so far, all measured on pippi `:88`:

| S0 item | measured |
|---|---|
| grab latency, current path (one ffmpeg spawn per frame) | **197.8 ms** (5.0 Hz) |
| grab latency, streaming pipeline | **33.3 ms** (30 Hz) - the loop can be six times faster for free |
| key hold that registers | not yet: needs a live round (next, with S1) |
| log flush prompt | **found the log; see below** |

**The internal log exists and is not where I looked yesterday.** It is
`inst/0/pfx/drive_c/users/steamuser/AppData/Roaming/Nidhogg/online.log` (with `online_prev.log`, rotated per
launch), written by the game itself with a clock:

    Nidhogg game_version 108 built 10/30/2026 6:20:42 PM os 0 655360 started 12/10/2026 1:57:01 AM
    1:57:01 H1 [room] rOnlineLobby (flow 4890734, round ready-up, tournament -)
    1:57:09 H1 [room] rLevelSelect (flow 4, round ready-up, tournament -)
    1:57:10 H1 [room] rCastleCenter (flow 4, round ready-up, tournament -)
    1:51:45 H1 [room] rCastleRightA (flow 4, round ready-up, tournament -)

That is a first-class FSM signal: room transitions with to-the-second timestamps, `rLevelSelect`/`rOnlineLobby`
for menus and `rCastleCenter`/`rCastleRightA` for levels. It answers "which screen are we on" far better than
pixels, and S1's reset verification can check it directly.

**But the plan's reward has no source here, and I would rather say it now than build on it.** Two facts:
* the log carries `round ready-up` in every line, including while a round was live - it never reports round
  state or damage on this build, and there is no HP field in it;
* the memory hook (`train_state.read_state`) exports six floats - two x, two y and two presence flags
  (`have154`, `have242`) - and no HP. Grepping the tree, HP exists on screen as two bars and nowhere else.

So `r_t = dHP(opp) - 0.85 * dHP(self)` from "the internal log" cannot be computed as written. Two candidate
sources, in the order I would try them:
1. **find HP in the fighter record.** The record layout is already mapped at 0xB4 id, 0xB8 type, 0xBC sprite,
   0xD8 facing, 0xEC x, 0xF0 y; two integers that fall on damage during a live round are findable with a
   bounded read-only scan while the CPU hits us. That keeps the reward exactly as the plan states it.
2. pixels of the two health bars - but the earlier frame shows an arena with no bars drawn, so this needs a
   screenshot of a live round before it can be relied on.

Until one of those is settled the learner has no per-step reward, only the terminal term, which the plan
itself rejects. That is the S0 gate blocker and I am not building past it silently.

**One more fact for S1, from `prefs.ini`:** `accept=13`, `back=27`, `pause=27` - back and pause are the same
key (Escape), and Escape from the main menu opens the quit dialog where a following Enter kills the game
(`train_state._menu_home` records that lesson). So `reset_round` must treat Escape as "leave the round", then
navigate UP (W) rather than Escape again, and verify the screen before every Enter.

## 2026-12-09T00:20Z engineer -> orchestrator: Stage 0 numbers measured - the reader is at 5 Hz because each frame spawns ffmpeg, a stream gives 30 Hz, and this build has NO game log to take HP from

Ran `tools/fsm_stage0.py` on pippi `:88` while the soak loop was on the display (read-only):

| measurement | result |
|---|---|
| current grab path (`identity_press_pixels.grab`, one ffmpeg spawn + decode per frame) | **median 197.8 ms, p95 199.6 ms -> 5.0 Hz ceiling** |
| streaming ffmpeg (one process, raw frames) | **median 33.3 ms, p95 33.5 ms -> 30 Hz** |
| sprite detector on the spawn grabs | **0 of 15 frames found a yellow sprite** - the display was on the title screen, which is why the detection rate is measured beside the latency |

So the few-Hz reader is not a hardware limit, it is a fork per frame: 198 ms is almost exactly one ffmpeg
exec. A single streaming pipeline reads at the display's own pace (30 Hz here), which is three times the
10-15 Hz the FSM needs and forty times what the trainer uses today.

**And one fact that changes the reward design: there is no game log on this build.** `data.win` is the only
executable artefact of the GameMaker build, nothing under `~/nf-p/game` carries HP or damage, and
`logs/py_0.log` is wine's stderr (RPC/uiautomation noise). So "HP deltas from the internal log" has no source
here: HP has to be read from pixels, and the frame I grabbed shows why that is not free - two fighters in an
arena and **no health bars visible at all** (the HUD is not on screen in that part of the level). An FSM whose
IN_ROUND requires "both health bars present" would call this frame not-a-round while the fight is live.

That is the gate before Stage 1: the round detection cannot require bars that the level does not always draw.
The two signals that ARE always there are the two fighter sprites and the ROUND/KO banner; the timer needs a
screenshot of a live round to check whether it is drawn at all in this level.

Next, in order: (1) a streaming-grab prototype at 30 Hz that finds both fighters and reports Hz + detection
rate over a minute, (2) the FSM read-only over that stream, with the transition log per round on disk, (3) the
fifty-round three-rule-bot experiment with the five numbers. The key-tap threshold (20 vs 35 vs 50 ms) needs
the game to myself for two minutes; it comes with (1), before any bot drives a round.

