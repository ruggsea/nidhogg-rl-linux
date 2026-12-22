# LIMITATIONS archive (resolved/closed entries dated 2026-12-05 and earlier)

> Split verbatim from `LIMITATIONS.md` (`c5520e9`, 1,016 lines, sha256 `3a8afe1e6daac9df7233cde4ef76e9bbb774120905f5f22aa02349d2878f3497`) on 2026-12-10. Holds 47 resolved/closed/historical numbered items from 25–125 (218 lines, sha256 `d343f971f072101dfb41428b7da608495a22a6045d9d0649cbfade0bf05880b0`) and 18 dated `##` sections from 2026-12-03 through 2026-12-05 (488 lines, sha256 `3757b6aa33e42939a0b5ef466f53dae6d475de6a8a1d46c4981a4c339ef86a92`). All 24 standing items (1–24), all 54 `OPEN` items, and all 6 `2026-12-06+` `##` sections stay in `LIMITATIONS.md`.

---

### Archived resolved/closed/historical items (from 25–125)

25. **CLOSED** — Attack and jump did nothing: `train_state.press`'s Linux key map had no entry for 70 (F, attack) or 71 (G, jump), so `act`'s output went to `/tmp/nid_keys_*.txt`, a file Linux never reads. Fix: the map now carries `70:"f", 71:"g"` and unmapped codes are logged, not written to a file (`code_pau/train_state.py:686`, `:693`; call path `act` `:1471/1475` → `mgr.press(...)` `:1603`). Proven by 82baf92 (claim rc=0 / falsifier rc=1; G lifts `p1_y` 144→176).
34. **FIXED (2026-11-28T12:40Z, same commit as the 20-episode run)** — `smoke20.py` no longer sets `who_won` from `round_counter`: it now names a winner only for (a) a `round_advance` (from its `advanced_right` hint, tagged as a hint, not a kill) or (b) a `round_match_end` tagged `via: forfeit` (yellow forfeited, so P2); any other recorded boundary leaves `who_won=None`. Previously `code_pau/tools/smoke20.py:226-227` would have set `who_won="P2"` for any boundary because `round_counter` includes `room_rounds` while `rounds_won`/`rounds_lost` stay 0 (the alive flags never drop, L28). The fix is exercised by the 20-episode run below (10 forfeit match ends, `who_won="P2"` each, correctly labelled).
38. **CLOSED (60db70a, 2026-11-28)** — `who_won` from `advanced_right` is no longer set: `code_pau/tools/smoke20.py` now leaves `who_won` and `who_won_source` None for every episode and keeps the `advanced_right` hint only inside the `round_advance` event. The prior `adv[-1]["advanced_right"]` assignment is removed. No measured win source exists on this stack (alive flags never drop, L28; room index has no winner), so nothing is named.

39. **CLOSED (60db70a, 2026-11-28)** — the inferred `who_won="P2"` and the forfeit-vs-win conflation are gone: `smoke20.py` no longer hardcodes `who_won="P2"` on a forfeit, and `via="forfeit"` is now set inside `forfeit_round` only after a `round_match_end` boundary is actually recorded. `p1_wins`/`p2_wins` are therefore 0 unless a real winner read exists (`who_won_measured`). Re-verified by the 20-episode run below: `who_won` None in all 20, `p2_wins` 0.

42. **FIXED (2026-11-28T16:35Z)** — the entry gate now verifies the second player. `code_pau/nidstate.py` `in_match` requires both `pl.get("P1")` and `pl.get("P2")` instead of `bool(pl)`, so a `{"P1": addr, "P2": None}` dict is rejected (the Right arrow must move a second record). `in_match`'s docstring states the wall is the READY discriminator and the room index the arena discriminator. Proof: `code_pau/tools/nidstate_entry_test.py` (`InMatchBothPlayers`: `{"P2": None}` rejected, no-players rejected, both accepted), rc=0 on local `.venv` and pippi `~/nf-p/venv`.

43. **FIXED (2026-11-28T16:35Z)** — entry no longer accepts a non-arena screen. New `nidstate.live_match(i)` = `in_match(i)` AND `room_index(i) in ARENA_ROOMS`; `enter_match_v2` accepts only through `live_match` at all four return points (already-live, no-READY, spawn poll, after attempts). `ARENA_ROOMS` is imported from the single definition in `tools.outcome_events`; `room_index` reads `exe_base(pid) + ROOM_OFF` (lazily imports `nidmem` to avoid the module cycle). Proof: `code_pau/tools/nidstate_entry_test.py` (`LiveMatchRoomGate`, `EnterMatchV2RoomGate`: menu room 4 rejected, room 29 two-player accepted, unreadable `None` rejected), rc=0 local `.venv` and pippi `~/nf-p/venv`.

45. **FIXED (fbd2c6f, 2026-11-28)** — the two `ARENA_ROOMS` definitions are one, and the reward docstring matches the code. `code_pau/train_win.py:28` imports `ARENA_ROOMS` from `code_pau/tools/outcome_events.py`; the local `range(26,78)` (which counted non-arena room 69) is gone, and `train_win.py:1-16` documents today's reward (60/30 room-change outcomes, no teleport death, continuous shaping). Proof (local `.venv` and pippi `~/nf-p/venv`): `room_change_round(29,20)` lost and `(29,35)` won unchanged, `(69,70)` won → None, `set(train_win.ARENA_ROOMS) ^ set(outcome_events.ARENA_ROOMS)` = [].

50. **FIXED (2026-11-28T17:55Z, no rerun)** — the kill-sweep swing logger dropped swings whose `cpu_after` had not settled before the next swing was appended: `smoke20.py` only checked `rec["swings"][-1]`, so of 137 swings in `smoke20_20261128T164557Z.jsonl` only 41 had a usable `cpu_after`. Fixed with an explicit `pending_swing`: the first sample after a press settles that swing's `cpu_after`, so every swing gets an after (the decide block already blocked for the key holds). No behaviour change to training; the concluded kill result (L48) stands and the sweep is not rerun, per the stop rule.

51. **WRONG NAMES RETIRED (2026-11-28T18:30Z, nid-critic; source `~/.pi/agent/handoff/nid-rounds/ROUND_STATE_MACHINE.md` + its name tables).** Three earlier CRITICAL claims rested on names the game does not have, and were checked read-only against the binary's own name tables:
   - `dead`, `myroundswon`, `hisroundswon` (**L28**, L31, L33) are **absent** from the 5,785 variable names (`grep -x <name> gml_variable_names.txt` → no match for each). The macOS `byname` hook "resolved" them only because `FindOrAllocValue` allocates a fresh zeroed slot for any unknown string (`code_pau/docs/archive/NOTES_macos.md:1730-1740`). The real names, checked **present**: `leadingPlayerIndex`, `matchOver`, `winner`, `winningPlayerIndex`, `kills`, `deaths`, `suicides`, `yellowInstance`, `orangeInstance`, `alive`.
   - `code_pau/nidmem.py:230-236` `master_ok` docstring calls object **155/244** a "live held-sword instance"; the object table says 155 = `OrangePlayer`, 244 = `YellowPlayer`. `nidmem._is_body` (`:247-252`) checks object **74** and calls it the fighter "body"; object 74 = `FleshCollisionMask`, the hit mask that copies the player's x each tick. So the "master" the code finds is the **player**, and the record the spy tracks is the **hit mask** — the wrong record to watch for a death.
   - `code_pau/tools/outcome_events.py:15` "A death is the end of a round: the survivor wins it" models a game that does not exist: **there are no rounds inside a match.** A kill gives the killer the lead; only the leader being eaten on the last screen ends the match (handoff sections 1-2). The outcome variable stays the room index, but with the **per-stage table** (handoff section 5: castle 26..29..32, 20=stats; yellow win 29,30,31,32,20; orange win 29,28,27,26,20; else no outcome), not a death/kill flag.
   - Confirmed against `object_names.tsv` (74 `FleshCollisionMask`, 106 `Match`, 155 `OrangePlayer`, 244 `YellowPlayer`), `room_names.tsv` (26..33, 20 `rMatchStats`, 25 `rPreMatch`), `sprite_names.tsv` (243 `sManCollapse`, 445 `sManSwordAttackMed`). Critic verdict on the handoff: findings 1-4 SUPPORTED against the code. **No fourth patch** of a FLAG / room-index-as-round-end / kill-signature detector (Ruggero 2026-11-28 19:10); the different way is the room-index table plus the section-4 discovery plan.
80. **CLOSED as a failure — the impact probe is a failed outcome source in its own terms, and it never got the 2 drivable episodes its own rule required.** Pre-registered rule (critic 10:14Z, unchanged before every run): >= 2 qualifying events in >= 2 independent episodes, each with distance <= 60 px, our attack active <= 200 ms before the change, the opponent's x jump >= 100 px, and our object's id and x unchanged. Twelve runs of `tools/p1_impact_probe.py` in four attempts, three of them after the distance fix: **only one episode (p1_impact3, 11:50Z, episode 0) was drivable**, and the rest each printed `moved 0.0 px, drivable=False` with 0 attacks in range because no live match was up (`RELAUNCH stuck instance 0`, `no 155 answered the keys` after every candidate was tested). **Verdict FAIL** as the script prints it: `events=3 pass=2 fail=1`. The rule cannot be satisfied from one episode, and the failing clause ("any event with ... 155 jumping too") is the third event, which is our own death, not a round restart. **The rig, not the kill channel, is the blocker** — and the same rig is the precondition for the goal-line route.

81. **UNCONFIRMED, single episode, one run — what `p1_impact3` episode 0 measured (not a result, no BEST).** Episode 0 of `~/nf-p/pau86/logs/p1_impact3_20261130T103923Z.log` (game pid 3653574, instance 0, display `:88`, 184 ticks, 94 attacks pressed in range, min |dx| 25 px, drivable gate x155 1112 -> 1112 -> 1071 = 41 px) produced three events in 26.6 s, distance from direct `+0xEC`, 155 = us, 244 = opponent:
    - `t=12.7s` d=25 px, attack 4 ms before: **our death** — object 155 re-created, id 102642 -> 103611, x 1067 -> 1344 (jump 277); 244 unchanged (id 102639, jump 0).
    - `t=19.5s` d=33 px, attack 2 ms before: **kill by us** — object 244 re-created, id 102639 -> 103719, x 1042 -> 784 (jump 258); 155 not re-created (id 103611, x moved 5 px).
    - `t=26.6s` d=32 px, attack 4 ms before: **kill by us** — object 244 re-created, id 103719 -> 103827, x 784 -> 512 (jump 272); 155 not re-created (x moved 39 px).
    This is the first kill signature the project has measured and it is **one episode, one run, never reproduced**: p1_impact4/5/6 in the same hour produced 0 events because the entry was dead. It is recorded so it cannot be lost, and it is not evidence for a training result, a reward term, or a BEST until a drivable rig reproduces it in a second episode.

82. **MEASURED — the input path does not die: the binding to 155's record goes stale within about a second, while the opponent's keys keep working.** `tools/input_window.py`, one live match, game pid 3909588, instance 0, display `:88`, `~/nf-p/pau86/logs/input_window2_20261130T114430Z.log`. One press every ~0.35 s on the bound 155 (`0x190da00`, id 102642) with `d`/`a`, recording `+0xEC` before and after each press:
    - `t=0.00s` press `d`: x 1072.0 -> 1069.0, **moved** (3 px).
    - `t=0.29s` press `d`: x 1069.0 -> 1069.0, **no movement**. At that same instant: room **29**, game process **alive**, ids unchanged (155 = 102642, 244 = 102639), and a single P2 press `Right` moved object 244 by **130 px**. So the game is still in the arena and its input path is still live; only our view of 155 stopped changing.
    - `t=1.89s` press `d`: x 1072.0 -> **0.0**, i.e. the bound record had cleared (x zeroed), and the next read was lost — the fighter is no longer at that address. That is a re-allocation to a new 0x200 slot, the same thing that moved 155 `0x190da00 -> 0x1902400` in the earlier idle control.
    **Answer to the question the routes need:** the **longest interval in this episode during which a press moved the fighter through a fixed binding was 0.29 s**; the input path itself outlived it (opponent 130 px at the boundary). A route therefore does **not** have to finish inside ~1 s per press — it has to re-bind 155 continuously (on any zero or lost read) instead of once at entry. The rig-gate loop in the same hour (6 launches, **1 pass**, `rig_gate_loop_20261130T111922Z.log`) fails for the same reason: a binding that survives 30 s (launch 6: 1370 px under d/a, 129 px under P2 keys) is the minority case, not the normal one.

84. **CENSUS, pippi, 2026-11-30T12:15Z (for Ruggero; no patch made, nothing running from this project after it).** The rig fails at ENTRY, before the re-binding logic runs.
    - **Live Nidhogg instances: 1.** `Nidhogg.exe` pid **4007020** under the proton wrapper **4005783** (started 12:08:41), `DISPLAY=:88`, `WINEPREFIX=/home/ruggsea/nf-p/pau86/inst/0/pfx/`. `pgrep -c Nidhogg.exe` = 4 is that one instance's chain (proton, `steam.exe` staging, `Nidhogg.exe`, proton shim), not four games. `inst/1` exists but holds no process.
    - **Stale wine helpers inside that same prefix: wineboot 13, winedevice 10, tabtip 4, explorer.exe 2, wineserver 2, services.exe 2, svchost 1, plugplay 1, conhost 1, rpcss 1.** The oldest are from **2026-11-26 16:40:57**, then today 00:59:40, 02:28:33 — one set accumulates per relaunch and none exit. Every launch in this project's loops goes to `inst/0/pfx`, so the helper backlog and the failing launches are in the same prefix.
    - **Displays: 7 display-side processes.** `:88` (game; x11vnc 5988 -> websockify 6088), `:85` (Xtigervnc 960x600 -> websockify 6085) and `:89` (**Xvfb, pid 1906726, leftover**).
    - **Playwright/chromium: 127 chromium processes, 145 playwright, 26 node**, oldest started **12:00:17** (inside the loop window), 118 MB RSS for the largest. Not launched by anything in this project (`rig_gate`/`input_window`/`p1_impact` use ffmpeg for grabs and nidlinux for memory); left from another session.
    - **Fresh pid or old pid per launch: fresh every time.** The six failing launches report game pids **3930286, 3946372, 3962475, 3977300, 3992231, 4007020** — six distinct, monotonically increasing pids, one per launch window (11:54:36 -> 12:08:36, 2 min 45 s apart), and launch 6's pid is the process still running with `WINEPREFIX=inst/0/pfx` started 12:10:02. The same shape is visible in an uncut log (`input_window2`: `wrapper 3907737` -> `game_pid_after 3909588`, and 3909588 is the pid that then failed the bind). **So no launch attached to a stale instance; the failure is in what the freshly launched prefix does, not in which pid was picked.** Load average 10.00, 53 of 1511 GB RAM used.
    - **2026-11-30T12:45Z, refreshed after the cleanup and the six-launch gate** (`rig_gate_clean_20261130T122252Z.log`, `LOOP DONE launches=6 passes=0 2026-11-30T12:39:45Z`; the six lines are pasted in the engineer mail at 12:52Z).
      - **Object table** (`tools/object_census.py`, read-only, launch 6's instance pid 4123646, `logs/object_census_20261130T124020Z.log`): `CENSUS records=2164682 type155=5 type244=2 objlike=8039` over every anonymous rw region at 0x200 alignment. The three real objects sit in the main heap `016a0000-08200000`: `155@0x190ce00 id=102750 spr=512 x=1335.5 y=160.0` (the parked record of L83), `155@0x190da00 id=102642 spr=512 x=1025.0 y=192.0`, `244@0x190e200 id=102639 spr=659 x=1047.0 y=192.0`. The other four type-155/244 hits are **look-alikes, not objects**: `155@0x55556a07e800 id=23 spr=12` with context words a run of small integers `[-1,0,-1,0,321,25,238,23,155,12,72,1,-1,0,-1,0]`, `244@0x55556bb13c00 id=21845 spr=73732`, and `155@0x7e746c0adc00` / `155@0x7e746c0da000` with `id=32372 spr=73729`. The launch-1 candidate `155@0x10861600 id=153 x=nan` (and launch 5's `0x10815200 id=153 x=0.0`) are that class — a 155 word in a non-object array, implausible id, no coordinates — not a second fighter.
      - **Processes (12:45Z):** 1 live instance, `Nidhogg.exe` **4139494** (ppid 1, started 12:41:57, `DISPLAY=:88`, `WINEPREFIX=inst/0/pfx/`, wrapper 4138174), `pgrep -c Nidhogg.exe` = 1. The helper backlog is **back in the clean prefix**: wineboot 12, winedevice 9, tabtip 3, explorer.exe 1, wineserver 1, services.exe 1, svchost/plugplay/conhost/rpcss 0 = 27 processes (it was 0 at 12:19Z), so one set accumulates per launch and none exit. Displays: `:88` (5 procs — proot+Xvfb 2167511/2167512 from Nov 25, x11vnc 87596/87598, websockify 449478), `:85` (Xtigervnc 481393 + websockify 482390), `:10` (Xvfb 2996680/2996681, Nov 27, leftover). Playwright/chromium 127 / 145 / node 19 belong to **user hussam** (`/home/hussam/.cache/ms-playwright`, `/home/hussam/.local`), oldest 12:29:46 today: not ours, untouched. Load 7.04, RAM 44 of 1511 GB. Launch pids fresh every time: 4047212 / 4062280 / 4077993 / 4093966 / 4108840 / 4123646, then 4139494 for the trace below.

85. **The cleanup and the loop that follows it are traceable: `code_pau/tools/rig_cleanup.sh` at commit `f268c81` (pushed).** What that commit's script did on 2026-11-30T12:19Z: helper counts in `inst/0/pfx` were already **0 for every helper name** (wineboot, winedevice, tabtip, explorer.exe, wineserver, services.exe, svchost.exe, plugplay, conhost.exe, rpcss) and the live game chain was **gone**, i.e. the backlog recorded in L84 had exited on its own in the four minutes after the census; the prefix was moved aside (`pfx -> pfx.bak.20261130T121949Z`) for a clean launch, and leftover `Xvfb :89` (pids 1906726 proot + 1906727 Xvfb) was removed. `:88` (4 procs) and `:85` (1 proc, Xtigervnc) were left untouched, and the playwright/chromium processes were left alone as instructed. The clean-prefix launch then failed the same way: `GATE FAIL no 155 answered the keys at entry (best 0.0 px) on pid 4032647 room=29 candidates=155@0x190da00 id=102642 x=1112.0 y=192.0` — and on that live instance a press with holds **0.12, 0.30, 0.25 and 0.50 s all left x at 1112.0 (dx +0.0)**, so in this state the press length is not the cause and the fighter is at the arena floor (y=192), not parked. The 6-launch loop on the cleaned prefix was started at 12:22:52Z (`rig_gate_clean_20261130T122252Z.log`) and its per-launch lines are in that log.

87. **MEASURED — the start-of-round staged timeline (critic 13:4xZ): keys do produce one +17/+18 px step, ~1 s after the press, and the trace's own probe window was too short to see it; the round is live and idle, not frozen.** `code_pau/tools/round_start_trace.py` rewritten to the staged protocol (md5 `efc557ac62de08364d5d20c02cd0016f`), one launch at 2026-11-30T12:47:51Z, game pid **4160632**, `run_exit rc=0`, log `~/nf-p/pau86/logs/startgate_20261130T124751Z.log`, json `results/runs/startgate_20261130T125123Z.json`, 67 samples, 1 re-bind, 10 probes, 3 screenshots.
    * **Entry:** `stage select during park (yellow=True orange=True)` -> `live_match after Return +8.2s` -> `how=already`, room 29 before and after.
    * **Bind:** the two plausible 155 records were press-tested first: `155@0x190ca00 id=102750 y=160.0 d -> dx=0.0`, `155@0x190da00 id=102642 y=192.0 d -> dx=0.0`; the floor one was bound with `how=none-answered`, `244@0x190e200 id=102639`. **At t=1.5 s the floor record stopped validating and the binding re-bound to `0x190ca00`/id 102750 (y = 160.0)** — so the record the gate has been failing on is the one that disappears within 1.5 s of the walk starting, and the survivor is the y = 160.0 one.
    * **Probe window too short (my measurement fault):** 10 of 10 probes printed `dx155 = 0.0` (two `None` on a failed read) and `dx244 = 0.0`, because the probe re-reads 0.15 s after keyup. The 0.5 s sample series shows every probe followed, 0.5-1.1 s later, by **one** step: 155 `x` 1335.5 -> 1353.5 -> 1370.5 -> 1388.5 -> 1406.5 -> 1420.5 -> 1438.5 -> 1456.5 (steps +18, +17, +18, +18, +14, +18, +18) and 244 `x` 1115 -> 1133 -> 1151 -> 1168 -> 1186 -> 1204 -> 1218 -> 1236 (steps +18, +18, +17, +18, +18, +14, +18), flat between probes. So `rig_gate.press_test` (`fields`, `key hold=0.12`, `fields`, **no settle**) measures before the step lands: that alone can produce `best 0.0 px` on every launch.
    * **Both records move together, so the trace cannot say whose key did it:** each probe pressed `d` (on 155) and `Right` (on 244) in the same window, and both records took the same step at the same instant; a room/world scroll produces exactly that and the no-press intervals do not separate the two.
    * **Stage C is explained, not informative:** the pause-menu `Escape` at 28.2 s opened the menu (frame 12:51:11 shows `PAUSED / CHANGE COLOR / VARIANTS / FORFEIT / OPTIONS / QUIT` over the arena), and from 27.2 s to 39.7 s nothing moved at all, so the 0 px in stage C says the menu absorbed the keys, not that the round was locked.
    * **Post-run on the same pid, no relaunch (menu state verified by frames):** after `Escape` closed the menu (frame 12:55: menu gone, live arena, drawn yellow at screen x 75 with a blood splat, drawn orange at 550, `GO` arrow top right), four presses with 0.30 s hold and 1.6 s settle gave `d` -> dx155 +0.0 / dx244 +1.0, `d` -> +0.0 / -1.0, **`a` -> +0.0 / -18.0**, **`a` -> +0.0 / -17.0**; a 3.0 s hold of `d` gave 155 span +0.0 (x 1474.5, room 29). The end frame shows the drawn **yellow** collapsed at the far left (blood moved): the yellow fighter died during those presses without an attack press from us.
    * **The response is not reproducible within the instance:** in the immediately following block, menu closed, both fighters drawn (yellow centroid 211.3, orange 424.6), four presses (`d`, `a`, `d`, `d`, 0.30 s hold, 1.6 s settle) moved **nothing**: `155@0x190ca00` (id 102750) 1474.5/160.0, `155@0x190da00` (id 102642) 1025.0/192.0, `244@0x190e200` (id 102639) 1262.0/180.0 all constant, drawn centroids constant to 0.3 px.
    * **What this does and does not settle.** It settles that the state is a live, idle round in a goal-side room, that a press can take 0.5-1.1 s to move a record by one +17/+18 px step, and that the gate's immediate re-read cannot see that. It does **not** settle which record our keys drive: the two `a` presses moved 244 and 244 only (sign matching the key), with `155@0x190ca00` static at y = 160.0 throughout, while L76 measured the drawn yellow moving with x155 (-43.0 px under `a`) on a different pid/state (3012306). Both are measurements, they disagree, and this session has no isolated single-key test on a state where nothing else moves.

88. **MEASURED — input focus is NOT the missing thing on :88 (it is already the game window, and forcing a Wine-visible focus cycle changes nothing), and our movement keys move record 244, not 155, in two fresh entries.** Two parts, both on this host, both logged with ids.
    - **Focus, live instance pid 4160632** (`tools/x_focus.py`, new, `check` then `set`): `FOCUS before focus=56623105 ('Nidhogg (2026-10-30 18:20)') game=56623105 same=True wm=False`; after explicit `XSetInputFocus(game, RevertToParent, CurrentTime)` the read-back is **identical** (`same=True`), i.e. the game window already had input focus and the set is a no-op. `:88` has **no window manager** (no `_NET_SUPPORTING_WM_CHECK`), and it has exactly **one** visible window: 56623105, named `Nidhogg (2026-10-30 18:20)`, geometry 320x200 at (160,149). A Wine-visible focus cycle was then forced (`XSetInputFocus` to the root -> focus 543, then back to the game -> 56623105) and a `d` press before and after moved **nothing**: 155@0x190ca00 (id 102750) 1474.5/160.0, 155@0x190da00 (id 102642) 1025.0/192.0, 244@0x190e200 (id 102639) 1262.0/180.0 all constant across both presses, drawn centroids within 0.3 px.
    - **One fresh launch with focus set at entry** (`tools/focus_entry_test.py`, game pid 4183610, log `~/nf-p/pau86/logs/focus_entry_20261130T125537Z.log`, `run_exit rc=0`): `FOCUS at entry {focus 56623105, same=True, wm=False}`, `FOCUS after set` identical. Two `d` presses (0.30 s hold, **1.6 s settle**, L87): **`244@0x190e200 id=102639 x 1032.0 -> 1050.0 -> 1068.0` (+18, +18)** while **both** 155 records stayed put (`155@0x190cc00 id 102750` 1327.0/160.0 and `155@0x190da00 id 102642` 1025.0/192.0, unchanged in both presses), room 29 throughout. The same state earlier in this session gave the mirror result under the opposite key: two `a` presses moved `244` by **-18.0 and -17.0** while 155 stayed at 1474.5. So in three measurements today `d` moves 244 by +17/+18 and `a` moves it by -17/-18 — **sign matches the key, on 244** — and no 155 record ever moved on its own account (the one exception is the startgate trace where both records took the same +17/+18 step at the same instant, L87, which the camera/world-scroll reading explains and which that trace cannot attribute).
    - **The `GO` arrow is not an intro overlay.** It is drawn in a frame where the round is demonstrably running: after closing the pause menu at 12:55Z the frame shows the castle with the `GO ->` sign at the right end and both fighters mid-room; ten seconds and a few presses later the drawn **yellow** is collapsed at the far left with the blood splat moved (`/tmp/g1_closed.png` -> `/tmp/g2_after.png`). The sign is the room's goal marker and persists across both frames.
    - **What this does not settle.** It does not name which *drawn* fighter record 244 is: the orange-centroid read is not trustworthy in these frames (it jumped 466.3 -> 186.9 on a press that also had no P2 key sent, and the colour predicate also matches torches and blood), so the role attribution needs a stricter per-frame pairing, not this centroid. It also contradicts L76's finding on pid 3012306 (drawn yellow tracked x155, -43.0 px under a hold): both are measurements, on different states, and which governs is the critic's call.

89. **MEASURED ON PIXELS — the drawn yellow advances with record 244 (id 102639, sprite 659), not with 155; L76/L77's role rule does not survive, and the third record (id 102750 at y = 160.0) is a parked READY leftover that must never become "our x".** One launch, one `d` press, frames before and after, `tools/identity_press_pixels.py` (md5 `c67db61a2ea7054598ee89c6671d166b`), game pid **76217**, `how=already`, room 29, log `~/nf-p/pau86/logs/identity_20261130T131444Z.log`, `run_exit rc=0`; frames `/tmp/id_t1.png` (before) and `/tmp/id_after.png` (after) are 320x200 window grabs.
    - **Baseline, 1.5 s with no key:** drawn yellow centroid 168.6 -> 168.5 (**-0.1 px**), drawn orange 470.6 -> 470.6 (0.0), `155@0x1908200 id=102750 spr=512 x=1335.4 y=160.0` -> unchanged, `244@0x190e200 id=102639 spr=659 x=1032.0 y=192.0` -> unchanged. So the noise floor for both channels is 0.0-0.1 px and nothing drifts on its own.
    - **After `d` (0.30 s hold, 1.6 s settle):** drawn yellow 168.5 -> **177.4 (+8.9 px)**; drawn orange 470.6 -> **461.5 (-9.1 px)**; `244@0x190e200` x 1032.0 -> **1050.0 (+18.0)**; `155@0x1908200` x **1335.4, unchanged (0.0)**. Offline cluster analysis of the two frames (band y 145-170 yellow, 113-138 orange) gives the same in window pixels: yellow `x 1-18 n=168 mean 8.6` -> `x 10-27 n=170 mean 17.5` (**+8.9**), orange `x 301-318 n=171 mean 310.6` -> `x 292-309 n=170 mean 301.6` (**-9.0**). The 160 px between the tool's numbers and the offline ones is the window's screen offset (window at 160,149, 1:1, no scaling).
    - **The one record that moved is 244, and the yellow's two positions fit it exactly:** a single line `screen = 0.494*x - 501.4` puts record 244 at 8.6 px before and 17.3 px after (measured 8.6 and 17.5), i.e. +18 world units draw as +8.9 px. The drawn orange moves the other way by the same amount (-9.0 px = -18.2 world units), which is the shove: our fighter advances 18, the opponent is pushed back 18. So the magnitude question ("+18 vs +8.9") is the world-to-pixel scale of 0.494 in this session, not a disagreement; the *sign and the exclusivity* are the evidence, and both point at 244.
    - **The third record, `155@0x1908200 id=102750 spr=512 x=1335.4 y=160.0`, is a parked READY leftover, not a fighter slot.** `y` is exactly **160.0**, the park row `enter_ready` writes (wall ∓ 0.333 W, L83); sprite **512 = `sOrangePlayerMatchEntry`** (the match-entry sprite, L54); the same id **102750** with the same x (1327.0-1335.5) appears at 12:11Z, 12:47Z and 13:14Z today, i.e. it survives relaunches unchanged; and it moved on **no key in five measurements today**, including the 40 s staged timeline. It must never be accepted as "our x": a press-test with a settle rejects it by construction, and the gate must not fall back to a candidate at y ~ 160.
    - **Which entry survives:** L88 (the key-driven record is 244 today, `d` +17/+18, `a` -17/-18) survives and this test is its pixel confirmation. **L76/L77's role rule (155 = ours) does not survive as a rule**, and the earlier annotated check was **followed wrong**: it credited the drawn yellow's travel to `x155` while the 155 record it read sat at the park height with a static x, and the conclusion drawn from it — that the type word `155` identifies our fighter — is what put every gate launch since on the wrong record. What is stable is not the type number but the response: the fighter is the record whose x moves with the drawn yellow under a key, measured per session. L51's naming (244 `YellowPlayer`) agrees with today's pixels; sprite 659 on 244 is `sYellowPlayerMatchEntry`, and 244 is the record our keys move.
    - **Cross-session caveat kept:** the affine offset and scale are **session/room dependent** (this session `screen = 0.494*x - 501.4` for 244; L76's session reported `screen = 0.9812*x - 619.7` for x155), so neither the offset nor the scale may be carried across sessions. Only the per-session pairing test may.

90. **Goal-line walk from a passing launch: the actor walks from x 1042-1058 to x 1262 and stops there — 1262.5, 1262.0, 1262.5 in three separate processes — and room 29 never changes in 60 s of held `d`.** Gate with the fixed criterion (L89 identity, actor span >= 150 px, room 29) passed **3 of 6** (14:39:56Z, log `rig_gate_walk_20261130T141820Z.log`): spans **230, 232, 234 px**, room 29 in 60/60, 57/57, 46/46 samples. Walk inside each passing launch (same process, `d` held, 60 s window): furthest x **1262.5 / 1262.0 / 1262.5**, x_end 1254.5 / 1258.0 / 1262.5, 148 / 156 / 151 samples, room 29 in 147/150, 152/156, 146/152 (the others returned no read; a readable non-29 value would have ended the walk, so no room was ever observed changing), `room_left=none` in all three. So goal-line reach does not happen inside one 60 s window from the spawn x: the actor covers +204 to +220 px and then sits at the same ceiling to half a pixel across three processes. Not yet known whether 1262 is a wall, the camera's scrolling limit, or the opponent blocking (an oscillation of +18 forward and -18 shove would stop the stall test from firing while netting zero, which is what the 220 px over 60 s at 3.7 px/s average suggests); the per-tick run logs every sample's x and the direction-flip count to settle it.

91. **The walk's ceiling at x 1262 is the opponent, at contact range — not a wall: goal-line reach means passing the opponent, and jumping is the key the game gives for it.** Three separate passing processes stop at **1262.5 / 1262.0 / 1262.5** after +204..+220 px from the spawn x (1042-1058) while `d` is held (L90), in an arena that runs **0..1943** with the goal line far beyond 1262; the opponent record sits at **x 1236** (the critic's read of the opponent; the plausible-record scan in those launches returned no second record, so 1236 is not this tool's own number and is carried here as context, not as a measurement of ours). Stopping at the same x to half a pixel in three processes, about one contact range short of the opponent, is contact with a statue rather than a boundary: a wall would have to sit at 1262 by construction, and the walk's average 3.7 px/s against the 20-26 px/s the gate shows means the actor is pushed back as fast as it advances (the +18 advance / -18 shove seen in L89). So the measurement to make is not "walk further" but "pass the opponent": jump at contact with `d` held, keep walking, and treat a room change out of 29 as the outcome. Which key jumps is probed per launch (`w` first, then `space`) rather than assumed.

92. **No key in the 11-key sweep lifts the fighter off y = 192 while keys are demonstrably being received (d moves x +17 in the same launch), so the jump is not reachable through this key set on this build; and `nidlinux.in_menu` is a false positive in a dark arena, so Return is not a pause menu.** One passing launch, log `~/nf-p/pau86/logs/rig_enum2_20261130T154335Z.log` (gate: actor `type244@0x190e200` id 102639, span **231 px**, room 29 in **72/72**), `d` released, fixed 1.5 s gaps, a 0.12 s press and five 0.2 s samples per key:
    | key | y_before | y_min | y_max | x_moved | lifted |
    |---|---|---|---|---|---|
    | w, space, s, Up, Down, k, j, shift, ctrl, x, Return | 192.0 | 192.0 | 192.0 | -0.0 | False |
    Positive control immediately after the sweep, same actor and process: `KEY d_control x_before=1049.5 x_after=1066.5 dx=+17.0 keys_received=True`. So the injection path was live to the millisecond before and after the sweep (a 1.6 s settle moves x by 17), and it is the keys themselves that do nothing: none of the 11 changes y by even 1 px, and none changes x. A second passing launch with the same order (`rig_enum_20261130T153818Z.log`) produced the same eleven lines (y 192.0, x_moved 0.0).
    - **Return is not a pause menu here.** The frame grabbed after it, `/tmp/menu_controls.png` (320x200), is the **arena**: drawn yellow at screen x 30, drawn orange at screen x 300 under the `GO` arrow, no text box. `nidlinux.in_menu` flags a menu when the block [100:175, 100:295] is more than 35% near-black, which a cave arena satisfies, so it returned True on an arena. The game's own `online.log` in the prefix (`drive_c/users/steamuser/AppData/Roaming/Nidhogg/online.log`) records the flow around that press: `rOnlineLobby 15:45:23` -> `rLevelSelect 15:45:58` -> `rCastleCenter 15:46:04`, i.e. Return leaves the match into the castle level-select flow. Therefore the walk's "skip if a menu is up" guard must not be based on `in_menu`, and no controls screen was read.
    - **Build pinned:** `online.log` header says `Nidhogg game_version 108 built 10/30/2026 6:20:42 PM os 0 655360`; the binary runs as `/home/ruggsea/nf-p/game/Nidhogg.exe` through `/home/ruggsea/nf-p/proton/proton waitforexitandrun` with cwd `~/nf-p/pau86`. The prefix holds only `misc.ini` (`p1color`/`p2color`) — no keymap file.

93. **The jump is not reachable from our injection on this build: four frames around a `w` press keep the feet on the floor (bottom y = 169 in all four) and the record window shows no height or vertical-velocity field moving — only one integer animation index at +0x058, 33 -> 49 and back.** One passing launch, log `~/nf-p/pau86/logs/rig_jumpdiag_20261130T155437Z.log` (gate: actor `type244@0x190e200` id 102639, span **231 px**, room 29 in **61/61**), frames in `results/jumpdiag_20261130/`:
    | frame | yellow pixels (x<120) | y range | centroid |
    |---|---|---|---|
    | `wjump_0_before.png` | 211 | **141..169** | (29.8, 154.0) |
    | `wjump_1_150ms.png` | 229 | **138..169** | (36.0, 152.6) |
    | `wjump_2_400ms.png` | 219 | **137..169** | (32.5, 153.0) |
    | `wjump_3_800ms.png` | 198 | **142..169** | (25.1, 154.0) |
    The **bottom stays at 169 in every frame** — the feet never leave the ground — while the top rises 4 px (141 -> 137) and comes back, so `w` produces a small in-place motion (arm or body), not a jump. Nothing in any frame shows airtime.
    - **Record window, +0x00..+0x140, 4 repeated `w` presses, 4-byte offsets compared against a no-key baseline and against the value 1.5 s after the last press:** `noisy_offsets=2` (excluded, they move with no key), `oscillating_and_returned=1`, and it is the only one: **`off=0x058 base_int=33 int_range=33..49 float_range=0.0..0.0 returned=True`**. As a float the same bytes are 0.0 across the press, so +0x058 is a small integer that animates during the press and returns to 33 — an animation or state index, not a height and not a vertical velocity. No other offset in the window both changed during a press and returned. (The second window +0x1A0..+0x260 was not dumped because this window is not sparse: 2 noisy of 80 offsets.)
    - **Consequence:** with `y` at 192.0 in the record, `d` moving `x` +17 in the same launch (L92) and no key of the 11-key sweep nor any record offset behaving like a jump, the reading is that our injection cannot jump on `game_version 108`. Passing the statue therefore cannot be done by jumping from where we stand; that route decision is the critic's.

94. **FINAL for this channel: fifteen keys, each held 600 ms with samples inside the hold, never move the animation index at +0x058 out of 33..49 — so no key reaches a jump animation on `game_version 108`, and the walk to contact (x 1262.5 reproducible in three processes) is all this build gives through our injection.** One passing launch, log `~/nf-p/pau86/logs/rig_anim_20261130T161432Z.log` (gate: actor `type244@0x190e200` id 102639, span **239 px**, room 29 in **62/62**), `d` released, 7 samples of 0.1 s taken inside each 600 ms hold:
    | key | idx_min | idx_max | outside 33..49 | samples |
    |---|---|---|---|---|
    | w | 33 | 49 | none | 33,49,33,49,49,49 |
    | space | 33 | 49 | none | 33,49,33,33,33,33,33 |
    | s | 33 | 33 | none | all 33 |
    | Up | 33 | 33 | none | all 33 |
    | Down | 33 | 49 | none | 33,33,49,49,49,49,49 |
    | k | 33 | 33 | none | all 33 |
    | j | 33 | 33 | none | all 33 |
    | shift | 33 | 49 | none | 33,33,49,49,33,33 |
    | ctrl | 33 | 49 | none | 33,33,33,33,49,33,33 |
    | x | 33 | 49 | none | 33,33,33,33,33,49,49 |
    | l | 33 | 33 | none | all 33 |
    | o | 33 | 33 | none | all 33 |
    | q | 33 | 33 | none | all 33 |
    | e | 33 | 49 | none | 49,49,33,33,49,49,33 |
    | z | 49 | 49 | none | all 49 |
    `ANIM_RESULT jump_key=none`. Control in the same launch, right after the sweep: `ANIM d_control dx=68.0 keys_received=True` (a 600 ms `d` hold moves x by 68 px), so the injection was live throughout and it is the keys that do nothing beyond the walk index.
    - **The 4-byte friends:** `0x64` moved for **every** key, including `s`, `k`, `j`, `l`, `o`, `q` which never touched the index — so 0x64 is a free-running counter, not input. `0x58` moved only for w, space, Down, shift, ctrl, x, e. Nothing else in 0x48..0x78 responded to input.
    - **Reading, and its limit:** across all fifteen keys the index takes only two values, 33 and 49, which is the shape of a two-frame ambient animation rather than a per-action animation index. So the probe can exclude "a key starts a jump *animation* in this field" but it cannot exclude "a jump replaces the sprite" — that would show at +0xBC, and our actor's +0xBC stayed 659 (`sYellowPlayerMatchEntry`) in every state recorded today. Making that distinction is the critic's call; no further keys are worth sweeping blind.
    - **Four-frame visual evidence, verbatim:** "bottom y=169 in all four frames, top rises 4 px and returns."

95. **ACCEPTED — roles are per launch, not per type.** Same host, same room 29, thirteen minutes apart: `184535` measured `155@0x190da00 id=102642` as the record a `d` press moves (+18.0 px, drawn yellow +8.1 against 8.9 predicted, `consistent=yes`), `185526` measured `244@0x190e200 id=102639` (+17.0 and +18.0, drawn 7.9-9.0 against 8.4-8.9). The actor is measured every episode and the row records which; a role carried from the previous launch can be the opponent.
    - **Evidence:** `results/runs/20261130-184535-p1515834/episodes.jsonl` `g0i0r0` `actor_line`; `results/runs/20261130-185526-p1560771/episodes.jsonl` rows `g0i0r0`-`g0i3r0` `actor_line` (five `ACTOR` lines in `results/runs/train_shaping_20261130T185526Z.log`); `code_pau/train_win.py` `_MEASURED_TYPE`, `_roles()` (commit `81afce3`).

96. **ACCEPTED — the identity measurement is inside the episode.** 2.0 s idle baseline + `d` 0.30 s + 1.6 s settle + `a` 0.30 s + 1.6 s settle is about 5.8 s before the policy's first action, so a 45 s episode carries ~39 s of play and starts displaced from the arena's start. The presses are identical for every policy, so route (b)'s comparisons stay like-for-like, but no episode begins where the round begins.
    - **Evidence:** `code_pau/train_win.py` `ident_measure` (`time.sleep(2.0)`, `_n.key(0, "d", hold=0.30)`, `IDENT_SETTLE = 1.6` twice); `DECISIONS.md` 18:31Z, last paragraph.

97. **ACCEPTED — the 150 px floor is applied to the episode, not only to the launch.** In `185526` three of seven rows have our measured range below the floor (`g0i0r0` 120.0, `g0i0r1` 120.3, `g0i2r1` 108.0 px) and are `invalid:not-live` with `fitness: null`, while the floor's value came from launches that moved 231-259 px. A short real episode is discarded as not live, and a row can also be labelled `invalid:not-live` when the policy is frozen (`g0i1r0`, 417.0 px measured by the probe against 0.0 px in the bridge) or when the identity was unmeasured (`invalid:actor-attribution`, `g0i1r1`, `g0i2r1`).
    - **Evidence:** `results/runs/20261130-185526-p1560771/episodes.jsonl` rows `g0i0r0`, `g0i0r1`, `g0i1r0`, `g0i1r1`, `g0i2r1`, `g0i2r0`, `g0i3r0` `id_me_span` (`120.0, 120.3, 417.0, 234.0, 108.0, 1173.2, 167.0`) with `validity` and `fitness`; floor `P1_X_RANGE_MIN` in `code_pau/tools/death_detector.py`; launch spans in L90 (230, 232, 234 px) and L94 (239 px).

98. **ACCEPTED — under route (b) the opponent does not play.** `inert_opponent` is information, not a discard (loosened check, to be restored at self-play), so the opponent-position and proximity terms are measured against a fighter that ignores keys, no round or match can resolve in this build, and the kill count is 0 in every route (b) row to date. The one non-zero death count is not a fight: `g0i2r0` has `deaths: 3` on our own 244 with 6 id transitions and 19 zero reads, which is the recreation churn of L55, not a combat death. Extends L74.
    - **Evidence:** `results/runs/20261130-185526-p1560771/episodes.jsonl` `g0i0r0`-`g0i3r0` (`kills: 0` in all seven, `opp_span: 0.0` in `g0i1r0`, `inert_opponent: true`); `g0i2r0` `id_change` (`p2_244_transitions: 6`, `p2_244_zero_reads: 19`, `ids_last P2: 103074`) and `death_acts: ['F_attack', 'F_attack']`; `LIMITATIONS.md` L55; `results/runs/20261130-184535-p1515834/episodes.jsonl` `g0i0r0` (`kills: 0`, `opp_span: 91.0`).

99. **ACCEPTED — `id_me_span` is not our fighter's span; it is object 155's travel during the identity probe.** The row writes `id_me_span = id_change.p1x_range`, and `p1x_range` is the x-range of object **155** over the ~2 s probe, while on a launch whose measured actor is 244 object 155 is the *other* fighter. So the field name promises "our span" and delivers another object's travel: in `212906` the discarded row `g0i1r1` reads `id_me_span: 414.0` (155 travelling 1330 → 765) while our own actor never moved (`me=[831..831]`, `frozen_agent: true`, so the discard reason was the frozen-agent check, not a span). The live row of the same run reads 167.0-167.19, which happens to look like a real travel because 155 moved about that much. Any reading of `id_me_span` as a fighter span, in particular as a value above the fighter range, is wrong on actor-244 launches.
    - **Evidence:** `results/runs/20261130-212906-p2439957/episodes.jsonl` `g0i1r1` (`id_me_span: 414.0`, `me_span_range: [831.0, 831.0]`, `frozen_agent: true`, `validity: invalid:not-live`, `screen_why: "room 29 = arena, x legal to 1943"`, `room: 29`) and the same run's log `results/runs/train_shaping_20261130T212905Z.log` (`g0i1r1: DISCARDED - our fighter moved only 0.0 px in 116 samples`, `id_change ... 'p1x_range': 414.0, 'p1x_first_last': [1330.0, 765.0]`, `screen=arena (room 29 = arena, x legal to 1943)`); field name in `train_win.py` row dict (`"id_me_span": _rng`); L97.

100. **ACCEPTED (test design, mine) — R1's admissibility gate cannot be satisfied; the tally reader can.** The frozen round-tally test required `tally.py` `ready: true` on both digit rectangles at both reads, plus tally-vs-bars agreement within 1. `ready` is `drawn == 2` (`code_pau/scripts/tally.py:63`), and a player with zero wins draws nothing in its rect, so a one-sided forfeit keeps `ready` false for a whole match; and `score_state.bars()` counts 8 and 9 runs for the same displayed 4 because it counts column runs across the whole block (`code_pau/scripts/score_state.py:31-32`). Measured: 5 rounds attempted in three runs (`~/nf-p/pau86/logs/round_tally_final_20261201T002329Z.log`, `round_tally_r1_20261201T002638Z.log`, `round_tally_r1b_20261201T003209Z.log`), 0 admissible, every reason one of these two; on the saved frames the yellow rect matches 0 of 384 px and the orange rect 90 of 384, so the HUD itself is readable (orange 4 bars). Consequence: R1 is unusable as frozen, not failed; a corrected gate must be written and frozen before any round is played, and Ruggero decides whether to correct and rerun or drop the route. The corrected gate proposed at 01:05Z was reviewed independently (`gemini-4-hydrogen-xhigh`) and refused as a loosening of this criterion (`docs/reviews/R1b-gemini-judge.md`); the one check that cannot be repaired from our side is the `score_state.bars()` cross-check (8 and 9 runs for the same displayed 4), which is Ruggero's to keep, recalibrate or drop. R1c (`docs/PREREG-ROUND-TALLY-R1c.md`, 01:40Z) keeps this gate as written and moves only the end read to the READY screen after the round end, so `ready: true` at both reads remains the admission condition and rounds before both colours carry a win are replaced, not admitted.


101. **ACCEPTED (instrument, mine) — while a colour has zero wins, the HUD draws nothing in its digit rect, so `ready: true` cannot hold and no round can be adjudicated from the tally in that state.** The frozen gate admits a round only if `tally.py` reports `ready: true` at both reads (R1 item 1), and `ready = drawn == 2` requires **both** digit rects to show their text colour (`code_pau/scripts/tally.py:27,54-63`). Measured tonight: every one of the 10 rounds recorded across the five attempts was rejected with "read pair without ready:true" (`results/r1_attempts_20261201/all_rounds.txt:3, 5, 8, 11, 14, 17, 20, 23, 26, 29`), and re-reading five saved frames of the last run gives `ready=False YELLOW=0 ORANGE=4` for `r1_start_0`, `r1_end_a`, `r2_start_0`, `YELLOW=0 ORANGE=0` for `r3_start_0`, `ORANGE=4` for `r3_next_0` (`code_pau/results/runs/round_tally_20261201T003209Z/`). The yellow rect is empty in every frame because yellow never won a round; the reader is not the fault — it reads orange 4 correctly (90 of 384 px of the documented colour). Consequence: a session in which one colour never wins yields no admissible round, and the only way to satisfy this gate as written is to give both colours a win before the five counted rounds.
    - **Evidence:** `results/r1_attempts_20261201/all_rounds.txt` lines above; `code_pau/scripts/tally.py:27,54-63`; frames re-read at the source on pippi with `~/nf-p/venv` and `PATH=$HOME/nf-p/nidroot/wrap-bin` (output quoted above).

102. **ACCEPTED (instrument, mine) — the arena test was applied to the pre-entry READY frame, so "round start" was room 4 (or the stats screen, 20) and the same-room check compared that frame with the forfeit room 29.** The rooms actually read were 4, 20 and 29 only: start rooms 4 at `results/r1_attempts_20261201/all_rounds.txt:3, 11, 14, 17, 20, 26`, 20 at `:8, 23, 29`, 29 at `:5`; end rooms 29 at `:3, 5, 11, 14, 20, 26, 29`, 4 at `:17`, 20 at `:23`. The arena is 29 (R1's `26..77`); 4 is the READY screen and 20 is `rMatchStats` (`code_pau/nidmem.py:34,36`). The check `room in 26..77` on that frame is therefore false by construction whenever the read is on READY or the stats screen, and the "round changed room" rejection fired in 9 of 10 rounds because the frame's room (4/20) can never equal the forfeit room (29) (`code_pau/tools/round_tally_probe.py:156-159, 180-181`). The round itself is played in 29, which the sampler recorded as the entry (4→29, 20→29). Consequence: the arena and same-room checks must be evaluated from the 20 ms sampler at round start and at the forfeit, never from a tally frame.
    - **Evidence:** `results/r1_attempts_20261201/all_rounds.txt` lines above (verbatim `"round did not start in an arena (room 4)"`, `"room changed between the start read and the forfeit"`); `code_pau/tools/round_tally_probe.py:156-159, 180-181`; `code_pau/nidmem.py:34,36`.

103. **ACCEPTED (criterion rule, Ruggero 01:25Z) — the only admissible change to R1 is the instant of the read; any other difference is a loosening and must be refused, even if it makes the test runnable.** The first correction (R1b, `6ff9d74`) changed four things besides the timing — `ready: true` dropped at both reads, the bars cross-check made advisory, the winner screen relaxed to "room 20 or the HUD drawn while not in an arena", the same-room check removed — and was refused by the independent review: "**FAIL** … loosens the frozen criterion … removes frozen admissibility checks, makes rounds easier to admit, weakens the `rMatchStats` winner-screen requirement, and makes key failures unnameable" (`docs/reviews/R1b-gemini-judge.md`, points 1-4). The second (R1c) restores all of them and moves only the end read, and was accepted: "**PASS** … does not loosen the frozen criterion … makes no round easier to admit, lowers no threshold, removes or weakens no admissibility check" (`docs/reviews/R1c-gemini-judge.md`). Consequence: no future version of this test may trade a gate for runnability; if a gate cannot be satisfied, that is recorded as an instrument limit and goes to Ruggero, not fixed by editing the criterion.
    - **Evidence:** `docs/reviews/R1b-gemini-judge.md`; `docs/reviews/R1c-gemini-judge.md`; `docs/PREREG-ROUND-TALLY-R1c.md:14-20` (the one change); `DECISIONS.md` 2026-12-01T01:15Z and 01:40Z. The practical form of the same limit: only arrows are proven for P2 (`docs/PROVEN.md:27`) and no record shows P2 opening the pause menu, so with the P1-only forfeit (`code_pau/game_rounds_forfeit.py:42-51`) the yellow rect never draws and the gate cannot be satisfied at all; and the rects are drawn only on READY (`docs/PROVEN.md:33`), which is the sole reason R1c moves the end read.


104. **ACCEPTED (instrument limit) — R1c's gate is unreachable with the forfeit we can send, so this instrument can produce no admissible round, and the round-tally route yields no number today.** R1c froze `tally.py`'s `ready: true` (`drawn == 2`, both digit rects, `code_pau/scripts/tally.py:27,54-63`) as the admission gate and moved the end read to the READY screen, which is the only screen that draws the score rects (`docs/PROVEN.md:33`). The only forfeit available is P1's (`code_pau/game_rounds_forfeit.py:42-51`; `"forfeiting": "yellow"` hardcoded at `code_pau/tools/round_tally_probe.py:211`; no colour option at `:297-301`), so orange wins every round, the yellow tally stays 0, its rect draws nothing (`ready=False YELLOW=0` on every saved frame of `code_pau/results/runs/round_tally_20261201T003209Z/`), and `drawn == 2` is false at both reads for all 10 rounds recorded across five attempts (`results/r1_attempts_20261201/all_rounds.txt:3,5,8,11,14,17,20,23,26,29`). Verdict recorded in the frozen vocabulary as **DISPLAY-UNUSABLE**, with the cause named as the input path and the both-rects gate, not the display: the reader read orange 4 from 90 of 384 px of the documented colour. Unblocking is instrument work with a cost, listed in `docs/ROUTE_B_STATUS.md` §02:20Z: a documented orange/P2 forfeit (one minute to test, ~15 lines if the menu accepts P2), a two-sided round end (needs a kill, none ever produced, L48), or a reader that does not require both rects (a loosening the review refused; needs Ruggero's word).
    - **Evidence:** `docs/ROUTE_B_STATUS.md` §02:20Z; `docs/PROVEN.md:33`; `code_pau/scripts/tally.py:27,54-63`; `code_pau/game_rounds_forfeit.py:42-51`; `code_pau/tools/round_tally_probe.py:211,297-301`; `results/r1_attempts_20261201/all_rounds.txt`; frames re-read at the source on pippi.

105. **ACCEPTED (instrument limit, mine) — R1d's warm-up is not reachable either: no key set advances the room, so there is no yellow win to serve as the warm-up, and the counted rounds cannot be made admissible.** R1d froze R1c unchanged plus one yellow round won outside the counted five (`docs/PREREG-ROUND-TALLY-R1d.md`, `c38948f`), with the hard precondition that the 20 ms room sampler read `29→30→31→32→20` and the READY screen after it show yellow ≥ 1 with both rects drawn. Measured on instance 0, display :88, inside the critic's 15-minute cap: entry worked (pid 3796932, room 29, `live_match` true); holding the P2 key `Right` for 127 s left the room at 29 in 5,455 samples; then, key by key, `d`, `a`, `Right`, `Left` (4 s each) and `f` (4 s) — `Left` re-created the 155 record and moved the scene (`id 102750 → 102753`, `x 1011 → 1552`, `y 192 → 160` = the park position of L83), no room changed; then all four movement keys in 2 s legs with attack taps for 240 s, 9,262 samples, distinct rooms `[29]`, **0 transitions**. A yellow win needs four screen advances, each requiring a kill, and no kill has ever been produced (L48); the arena is bound but the fighter is parked (L52, L83), so the precondition fails by the same mechanism as the entry gate. Consequence: R1d ran as frozen and produced no counted round — no per-round table, nothing adjudicated — and the R1c DISPLAY-UNUSABLE verdict stands unchanged. The warm-up tool is `code_pau/tools/warmup_win_probe.py` (md5 `a3013460e2bf08540e31644ee9f9f82b`); its drawn-centroid role test is itself an instrument limit recorded here: both key sets moved the drawn yellow, so the role could not be decided from pixels and the attempt drove both key sets instead.
    - **Evidence:** `results/runs/r1d_warmup_20261201T040302Z/` (`alt_play.json` `distinct [29] transitions [] samples 9262`; `alt_play.log`; `hold_check.out`; `before_left.png`, `after_left.png`; `run2-stdout.log` with the 127 s hold); `results/runs/r1d_warmup_20261201T040005Z/warmup.jsonl` (first attempt, aborted by a `KeyError` in my role test before any play); `code_pau/tools/round_tally_probe.py:92-114` (the sampler); L48, L52, L53, L83.

106. **ACCEPTED (instrument limit, mine) — P2 has no pause-menu path through the keys proven for it, so an orange forfeit cannot be sent through the documented menu, and R1e's arm B has no input.** R1e froze R1c unchanged plus forfeits by both colours (`docs/PREREG-ROUND-TALLY-R1e.md`, `bc62ac7`) on the explicit precondition that P2's keys can operate the pause menu, to be measured first with one press on the READY screen. Measured on instance 0, display :88, one run, room read on every frame (`results/runs/p2menu_20261201T1025Z/`): READY (room 4, `YELLOW WINS:` and `ORANGE WINS:` both blank), then `Down` → frame unchanged, `Return` → frame unchanged, room 4 both times; the control `Escape` → the pause menu (`CHANGE COLOR / VARIANTS / REM TOURNAMENT / OPTIONS / QUIT`), and a second `Escape` → READY again. So the rig sees a menu when one opens (control passes) and P2's proven key set opens nothing. Consequence: R1e is recorded as **blocked on this measurement**, not run, nothing loosened, DISPLAY-UNUSABLE (L104) unchanged; no colour flag was added to `game_rounds_forfeit.py` or `round_tally_probe.py` because the input it would drive does not exist. Untested here: whether the arrows navigate the menu once open (irrelevant to arm B, whose missing piece is the opener), and whether the menu's first item `CHANGE COLOR` can swap which colour P1 controls — if it can, an orange forfeit may be reachable without P2, but that is a new input and needs its own line in a prereg before any round is played.
    - **Evidence:** `results/runs/p2menu_20261201T1025Z/` (`A_ready.png`, `B_down.png`, `C_return.png`, `D_escape.png`, `E_escape.png`, `steps.json` with `room: 4` and `ready: false`, `yellow: 0`, `orange: 0` on all five); the same five frames on pippi at `~/nf-p/pau86/results/runs/p2menu/`; `code_pau/tools/p2_menu_probe.py`; `docs/PREREG-ROUND-TALLY-R1e.md` ("What would falsify it"); `docs/PROVEN.md:27` (only the arrows are proven for P2).

107. **ACCEPTED (instrument limit, mine) — the colour swap makes an orange forfeit and a yellow win possible, but every reader and every entry check in the stack is bound to the documented colours, so R1c's admission cannot be satisfied through the swap and the tally it reports is relabelled.** Measured in one bounded run (`results/runs/color_swap_20261201T1115Z/`, 67 frames on pippi at `~/nf-p/pau86/results/runs/color_swap/`): with P1 recoloured to orange, P1's documented forfeit sequence in the arena brings up the dialog **`ORANGE FORFEITS?`** (orange text, NO/YES), and confirming YES ends the round with exactly one transition `29 → 20` on the 20 ms sampler and `WINNER` drawn in the winner's colour. The number then appears **in the winner's own column, drawn in the winner's own colour**: a green `1` under `GREEN WINS:` and, after recolouring that player yellow, a yellow `1` under `YELLOW WINS:`. `code_pau/scripts/tally.py:28-29` reads each fixed rectangle for one documented text colour (`yellow` 166,166,0 at `[56,14,80,30]`, `orange` 166,104,42 at `[214,14,238,30]`) and `:63` sets `ready = drawn == 2`, so the very same `1` reports `yellow 0, orange 0` when it is drawn yellow and `orange 1` when the same player is set back to orange — the reader follows the ink, not the column, and its two labels name the wrong players after a swap. That is R1's COLOUR-MAPPING condition in the verdict vocabulary, not a pass. The swap is also reversible and fully restorable (P1 yellow↔orange, P2 orange↔green↔lime↔orange, headers following live), and the palette skips the colour the other player holds, so P1 can only be made orange after P2 leaves it. Separately: a recoloured session cannot enter a round through our entry path at all — `nidstate._fighters_visible` requires a yellow mask **and** an orange mask (`nidstate.py:918-929`), so `enter_match_v2` returned `False` (`not on READY`) twice while the game sat on READY room 4, and `Return` alone does nothing on that screen; this run entered with the default colours and recoloured inside the round. No reader, threshold or criterion was changed: `tally.py`, `score_state.py`, `game_rounds_forfeit.py` and `round_tally_probe.py` are untouched.
    - **Evidence:** `results/runs/color_swap_20261201T1115Z/` (`47_forfeit_dialog.png`, `48_dialog_yes.png`, `49_confirm_forfeit.png`, `50_ready_after.png`, `57_return_try.png`, `67_close_default.png`, `steps.jsonl` with the `[(t, 29, 20)]` transition); `code_pau/tools/color_swap_probe.py`; `code_pau/scripts/tally.py:28-29,63`; `code_pau/nidstate.py:918-929`; `docs/PREREG-ROUND-TALLY-R1e.md`; L104, L106; commit `06181c7` (the ruling that authorised this run).

111. **CLOSED — the read path is split from the keypress path, and the persistence gate is in (critic's two orders, `8b1d683`, implemented the same afternoon).** Measured 2026-12-01T14:0xZ, live game pid 1005245, `code_pau/tools/produced_win_probe.py --mode samprate`.
    - **The split exists because the spy already supports it.** `nidspy` publishes `/tmp/nid_state_<pid>` from its own 1 kHz thread, once per game tick, with two u32 "score" fields read at caller-chosen addresses (`nidspy.zig:363-365, 554-558`). Passing `base + ROOM_OFF` as the score address makes the room a per-tick value in that file, so `TrackRoom` samples by reading 128 bytes and never touches `/tmp/nid_cmd_<pid>` — the channel the recipes use. Enabled with `n.track(pid, actor, opp, base + mr.ROOM_OFF, 0)`, stopped with `n.untrack`.
    - **Measured under a load harsher than any recipe** (10 presses/s for the whole window, `--mode samprate --seconds 30`): **87.3 Hz, 2,620 samples in 30.0 s**, gaps p50 **8.4 ms**, p95 **18.6 ms**, max **83.6 ms**; `sampler: "state-file"`. The same tool's spy-path mode measured **9.5 Hz** on `win_240s`, so the starvation was the shared command channel and nothing else. The 83.6 ms max gap is one game-tick publish stall out of 2,620 samples; every row now carries `rate_hz`, `sampler`, and `measured: rate >= 30 Hz`, and a row below 30 Hz is not a rejection (it is "not measured", per the critic).
    - **Persistence gate in, one-sample changes are blips.** `confirmed_transitions(samples, min_run=3)` counts a change only when the new value holds for three consecutive samples and returns anything shorter separately; rows carry `transitions_gate`, `blips`, and the confirmed list. Shown on a planted series: `29→31` lasting one sample is a blip, while `29→30` (5 samples) and `30→20` (4) are confirmed. The criterion is untouched: same rooms, same documented steps, same one-transition-to-20 rule.
    - **Evidence:** `results/runs/r2_20261201T1120Z/runs.jsonl` rows `samprate_30s` (87.3 Hz) and `sampler_split`; L110; `docs/PREREG-OPTION2-PRODUCED-WIN.md` unchanged.
    - **Confirmed in the mode that must produce the win** (`winrun_split2`, 2026-12-01T14:2xZ): **120.1 s, 7,949 samples, 66.2 Hz, `sampler: "state-file"`, `measured: true`, zero blips**, actor `0x1901800`, room 29 throughout. The run itself did not advance: `x_start` 1262 (pinned at the wall the old recipe died on), the stall-jump rule carried it to **x_max 1434.9** (previously 1262), then two respawns (x 1367 → 1057, x 1368 → 0.0) and `opp: null` — one plausible record only, so the recipe never had an opponent to fight and the yellow died twice while running. Remaining R2 work is the fighting recipe, not the instrument.

112. **CLOSED — `pid_of(0)` no longer dies when a probe runs without the farm env; the registry is a hint, not a requirement.** Fixed 2026-12-01T14:4xZ on `code_pau/nidlinux.py`.
    - **Cause:** `_game_pid(i)` and `_env(i)` indexed `_pids()[str(i)]`, and `_pids()` reads `FARM/procs.json` where `FARM` comes from `NIDFARM` (`nidlinux.py:33,41,50`). A probe launched without sourcing `~/nf-p/pau86/env.sh` gets `FARM=~/.nidfarm`, no `procs.json`, `_pids() == {}`, and `KeyError: '0'` at `pid_of(0)` — the game (pid 1005245) was running the whole time. Reproduced and falsified: with `NIDFARM`/`NID_DISPLAY_BASE` unset, `n._pids()['0']['display']` still raises **`KeyError: '0'`**.
    - **Fix:** `_display_of(i)` uses the registry entry when present and `DISPLAY_BASE + i` otherwise; `_scan_games()` reads `/proc/*/comm` + `environ` for every `Nidhogg.exe` and its `DISPLAY`; `_game_pid(i)` matches on display and, when nothing matches, accepts the **only** Nidhogg.exe running (this farm is one game per instance) while still returning None when two are running and the registry cannot break the tie.
    - **Measured:** same command with the env stripped now prints `display :10`, `game pid 1005245`, and `pid_of(0) == 1005245`; with `env.sh` sourced it still prints `1005245`. Nothing about the registry or the launcher changed.
    - **Evidence:** `/tmp/falsify.sh` transcript above; `code_pau/nidlinux.py` (`_display_of`, `_scan_games`, `_game_pid`, `_env`).

113. **CLOSED — the publish stall is the tracked anchor, not the presses: the spy only publishes while its tracked region check passes, and the fighter record stops passing it a few seconds in.** Fixed 2026-12-01T14:5xZ in `code_pau/tools/produced_win_probe.py:TrackRoom`.
    - **Isolated in 5 s buckets, same game, same press load (45 presses in 20 s):** with the **actor record** as `p1` the publish rate fell **118.2 → 49.6 → 2.4 Hz** and then stopped; with the **room counter** as `p1` it held **118.2, 118.2, 118.2 Hz** for the whole window. That is `nidspy.zig`'s `publish`: `inRange(&g_p1)` is re-checked every sample, and the fighter's record stops satisfying `regionEnd` once the game's allocator moves it, after which `if (snap.flags & (flag_p1 | flag_p2) == 0) return;` publishes nothing at all.
    - **Why the earlier numbers looked like press starvation:** `winrun_opp` (8.3 Hz) and `win_240s` (9.5 Hz) both tracked a fighter record, so their rate decayed within seconds and the average was taken over the decay. `--mode samprate` looked healthy (87.3 Hz) only because it is a 30 s window that starts fresh.
    - **Fix:** `TrackRoom` anchors on the room counter itself (`n.track(pid, room_addr, 0, room_addr, 0)`), a static `.data` address that always passes the region check, and reads the room from the score field. Fighter positions keep coming from the spy dump path the recipes already use; `self.frames` is no longer meaningful and is not used by any row.
    - **Measured after the fix** (`--mode samprate --seconds 30`, 10 presses/s): **3,200 samples in 30.0 s = 106.5 Hz**, gaps p50 **8.4 ms**, p95 **16.7 ms**, max **18.9 ms** (was 83.6 ms). Injection cost is real and separate: key presses via `key` cost the game frames (19.3 Hz publishes at 7 presses/s through the spy, 5.7 Hz through xdotool, against 118 Hz idle), so the recipe cadence still shapes the frame rate — but it no longer stops the publisher.
    - **Evidence:** `results/runs/r2_20261201T1120Z/runs.jsonl` (`samprate_30s` row above); L111, L112.

115. **CLOSED — the multi-second publish holes were a second process reconfiguring the spy, not the game.** `tools/nid_state_bridge.py` (pid 3143163) had been running for **1 day 7 h at 40.8% CPU** and calls `n.track(...)` with its own p1/p2/score/tick (`nid_state_bridge.py:107,145`) and `n.untrack(pid)` (`:142`). `track` is process-wide and last-writer-wins on one shared spy, so every sampler run was being overridden mid-window: the state file was rewritten with another configuration or deleted outright.
    - **Measured:** with the bridge alive, `biggest_hole` came out at **6,413 ms** (attempt 21), **6,557 ms** (`goal_rerun_100`) and **17,297 ms** (attempt 22), and a `read_room` returned `None` mid-window. After `kill 3143163`, the same rig, same game, same code: **19,107 samples in 40.0 s = 478 Hz, largest gap 5.1 ms**.
    - **Left alone deliberately until now** because the census had it listed as a project helper, not as a second writer. It is not restarted by anything automatic (its own wrapper kills and relaunches it), and no training run is using its output (route (b) is not running, L74).
    - **Evidence:** `/tmp/cleanish.sh` output in this session; `results/runs/r2_20261201T1120Z/runs.jsonl` attempts 19-23.

116. **The four machinery defects nid-critic listed in `6732a82` are fixed, each with a planted test that shows it now refuses what it used to accept.** (commit `9d3f2c1`-era, code `code_pau/tools/produced_win_probe.py`.)
    - **1. A sub-resolution row could be `measured` on the 125 Hz fallback with no tick address.** `measured` is now `measure_window(...) and tick_ok(...)`, and `tick_ok` returns `ok: False` with "no tick address passed" when `tick_addr == 0`. Planted test: 500 samples, 20 ms gaps, no tick -> `gap ok=True, tick ok=False`, row not measured. **PASS**
    - **2. A cached tick was never re-validated, so one right at the start was trusted to the end.** `tick_ok` now checks the counter per quarter of the window and needs at least two distinct values in every quarter. Planted test: a series that advances to the midpoint then freezes -> `quarters [63, 63, 1, 1]`, `ok=False`. **PASS**
    - **3. `biggest_hole` was called without ticks, so the hole was an estimate.** It now takes the tick sequence parallel to the samples and reports `tick_delta` across the hole. Planted test: a planted 600 ms gap with 36 ticks across it -> `{'at_s': 0.64, 'gap_ms': 600.0, 'tick_delta': 36}`. **PASS** (`TypeError` on the first attempt because the tick list was ints, not tuples; fixed before this line was written.)
    - **4. `None` counted as an unchanged room.** `filter_reads(raw)` drops a `None` (or out-of-range) read and counts it in `dropped_reads`, so two real timestamps become adjacent and the hole appears in the gaps instead of as a fabricated "29 again". Planted test: `[29, None, 29, None, 30]` -> 3 kept, 2 dropped, sequence `[29, 30]`. **PASS**
    - Test file: `/tmp/fixtest.py` (session-scoped); the assertions and their output are quoted above verbatim.

119. **R2 attempt 3c, row 31: the pre-registered measurement now succeeds and the round does not advance.** Measured 2026-12-02T15:24:51Z, `--mode goal --ident --require-live --seconds 180`, tag `r2_attempt3c_20261202T152112Z`, row 31 of `results/runs/r2_produced_win/runs.jsonl`, log `~/nf-p/pau86/logs/r2_attempt3c_20261202T152112Z.log`.
    - **The row:** **10,752 samples in 180.1 s = 59.7 Hz**, gaps p50 16.6 / p95 18.6 / **max 22.9 ms**, sampler `state-file`, anchor `room-as-p1`, pid 2881736 unchanged, tick validated (`ok: true`, 10,752 distinct, 2,688 per quarter), `dropped_reads: 0`. `window.measured: true`. Recomputing from the row's own samples file gives max gap 22.8 ms and **0 of 10,751 gaps over 100 ms**. The room value is **29 for all 10,752 samples** (`raw_walk.rule: no distinct change in the window`). Both judges agree: `tools/critic_judge.py` -> **measured: True, NOT-ADVANCE**; the probe's own row -> `measured: true`, `raw_walk.advance: false`.
    - **What is left is not the instrument.** R2's question ("can this rig produce an advance out of arena 29 in yellow's direction") is answered **no** as of the checkpoint, on a row that passes §2 in full.
    - **Second defect, in the same row and in row 30:** the recipe drove nothing. `plan: x_start 1016.1, x_max 1016.1, x_end 1016.1`, 178 jumps, 178 stalls, `record_dx: 0.0`, `drawn_dx: 0.0` (row 30: tracked record 1004.0 flat while the drawn yellow moved +140.0 px, `consistent: false`). `identify()` had just pressed the same record and moved it 157 px, so the address is right at identification time and stops moving when the window opens. Cause not established; candidates are a round that ends or freezes in the ~2 s between identification and the sampler starting, and a tracked record that is a copy of the live fighter.
    - **Evidence:** the two logs and two rows above; `code_pau/tools/produced_win_probe.py` (`round_live`, `answers`); `results/figures/` has no figure for this yet.
120. **The entry route and what a live round costs, measured 2026-12-02.** `entry_health.relaunch` -> `entry_health.settle_ready` -> `nidstate.enter_match_v2` (origin/main nidstate.py:1171) reached room 29 in every one of seven tries today, with the opponent record present and answering a P2 arrow (Left -140 to -143 px) and our fighter answering our own key (-47.9 to -157 px) in the three tries that were gated immediately after entry. `nidstate.find_fighters_verified` cannot report any of this: it groups records by the type pointer at +0x88 and skips groups that do not hold exactly two members, and Pau's own comment on it records that live P1 and P2 sit in **different** type groups, so it returned None on three fresh room-29 entries with two records on the floor and `match_state` read `ready`/`unknown`. `nidstate.find_players_by_input` alone is also not sufficient: it returned a full pair on a round whose two fighter records were frozen and answered none of `d`, `a`, `Right` (the 0.4 -> 1552.0 x sweep in its trace is the camera, which also moves while a key is held and stops when it is released). The gate that does work reads the fighter records themselves.
121. **The sampler does not block our keys, measured in the drivable state; the fighter parks on the ledge at x=1262.** Tested 2026-12-02T15:44Z, pippi, `code_pau/tools/sampler_key_probe.py`, log `~/nf-p/pau86/logs/sampler_key_probe_20261202T154408Z.log`, room 29.
    - **Method, which is the part the first attempt got wrong:** the test enters a fresh round (`relaunch` -> `settle_ready` -> `enter_match_v2`, room 29), finds the record our key moves, **asserts it answers a walk key before starting the sampler**, and only then holds `d` for 3 s with the sampler up and again with it stopped. The earlier run (`/tmp/sampler_key_test.py`, 15:35:52Z) did none of that: it ran on a parked round where all three fighter records sat at y = 160 and answered nothing, so its 0.0 px both ways proved nothing about the sampler.
    - **Result:** the actor `0x190e200` (type 244, id 102639) answered `d` with **+158.0 px** (985.5 -> 1143.5, y = 192). **With `TrackRoom` running, the same key moved it +118.5 px** (1143.5 -> 1262.0). With the sampler stopped, the same key moved it **0.0 px** — because the first hold had parked it **on the ledge at x = 1262, y 192 -> 180**, where no walk key is answered. So the with-sampler half is decisive and the without-half is void; the probe's own verdict line reads INCONCLUSIVE for that reason, and the reading above is the honest one.
    - **What this establishes:** the state-file sampler does not starve the key channel, so row 31's inertia is not the sampler. It also shows the trap in miniature: one `d` hold of 3 s walks our fighter from the arena floor onto the ledge at **x = 1262** and it stops answering there. Every run today that drove right ended at or near that x, and the room stayed 29.
    - **Still open:** why rows 30 and 31 recorded **zero** movement (row 31 `x_start = x_max = x_end = 1016.1`) when the same record moved 118-158 px under the same key minutes before and after. The ledge explains stopping at 1262, not stopping at 1016.
122. **Two defects, both named from measurements, and both left unfixed at the checkpoint.** Row 33 (`r2_attempt3c_20261202T161309Z`, t_start 2026-12-02T16:16:55Z, pid 3310815, `--mode goal --ident --require-live --seconds 120`, log `~/nf-p/pau86/logs/r2_attempt3c_20261202T161309Z.log`).
    - **A held key does not reach the game; a press does.** `/tmp/hold_test.py` (log `hold_test_20261202T155534Z`, 15:55:34Z) entered a fresh round, asserted the record answered a 1.2 s press (**-87.0 px**), then sent one `spy_keydown("d")` and left it down: the record moved **0.0 px** over the next 10 s (and the record then zeroed to (0,0)). Rows 30 and 31 recorded exactly that signature for a whole window (`x_start == x_max == x_end`). Fixed in `goal_recipe` by re-pressing `d` with `spy_key(pid, "d", ms=300)` every 0.3 s instead of holding it, and the fix is visible in row 33: **`x_start 699.0 -> x_max 742.0`, `record_dx 43.0`, `drawn_dx 21.8`, `consistent: true`** where rows 30 and 31 had 0.0.
    - **When the drive was fixed the sampler froze, and the anchor says why.** Row 33: `sampler: state-file`, `anchor: score-only`, **`n_samples: 1`**, `tick.ok: false` ("fewer than two samples"), so the row is not measured. The same `TrackRoom` on rows 31 and 32 (actor type 244) published 10,752 samples with `anchor: room-as-p1`; on row 33 the identified actor was a **type-155** record (`IDENT actor=0x190d800 id=102642 type=155`), and the anchor handshake settled on `score-only`, the anchor that is measured to publish once and freeze unless the spy's publish gate sees a player flag. So the actor's type word is what decides whether the spy publishes, and the type word is not a stable label (L88/L89) - `identify()` picked a type-155 record that answered our key and moved +43 px during the window, so it was driving something, and the sampler could not publish for it.
    - **State of R2 at the checkpoint:** one judged attempt (row 31, measured, NOT-ADVANCE), three not-measured rows (25, 30, 33), no advance. Option 2 is "not produced" in the pre-registration's words.
    - **Qualified by the critic, and my wording yields to theirs (`cf277e0`, `6119aa2`, `docs/R2_VERDICT.md`):** the constant actor x in rows 30 and 31 is a **stale-address artefact** — the address reads `(0.0, 0.0)` twelve seconds after a press — so the void reason is "the probe could not see the fighter it steers by", a read-side failure, and **the room reading is independent of it and held 29 for all 10,752 samples**. The hold test's own `HOLDS_WORK` verdict line must not be quoted: `sane()` accepts the degenerate `(0.0, 0.0)` read, so a dropped record counts as -1025 px of movement, the same defect class as `6732a82` point 4 on a path that was not fixed. What still stands from this entry is the re-press change in `goal_recipe` and its effect in row 33, which the critic has not contradicted. What settles stale address against stopped world is the all-records-per-second hold the critic asked for.
123. **The two measured defects are fixed in code and shown failing on planted faults, and neither is measured in a run yet — the freeze forbids one.** 2026-12-02T17:3xZ, `code_pau/tools/win_probe_machinery_test.py` **37/37 pass** on pippi (`SUMMARY ALL PASS (37/37)`, rc 0).
    - **Defect 1, the stale actor address.** `actor_stale(x, last_move_ago, since_resolve)` decides when the address must be re-found: `x` is None (a failed read — including the degenerate `(0.0, 0.0)` that `fields()` now drops) or the tracked x has not changed by 1 px in 4 s, and at least 5 s have passed since the last re-resolution. `resolve_pair()` then calls **Pau's own** `nidstate.find_players_by_input` (origin/main nidstate.py:1096 — each player's key must move a record and the record must stop when the key is released), and `goal_recipe` switches the address it steers by and records every address it used in the row (`actor_addresses`, `re_resolved`).
    - **Defect 2, a held key.** `goal_recipe` now presses the walk key with **Pau's own path**, `n.key(pid, "d", hold=0.12)`, re-sent every 0.3 s, instead of one `spy_keydown`. `nidstate.held` presses with exactly `hold=0.12` and never leaves a key down. **The `ledge` sweep still holds `d` and is not changed**; it is a diagnostic, not a win recipe, and saying so here is the point.
    - **Also fixed, the defect class the critic found unfixed:** `p1_impact_probe.sane()` now rejects `(0.0, 0.0)` — the origin is inside the x/y bounds by construction, so the earlier bounds-only rule accepted a freed record as a fighter standing at the origin, which is how the hold test turned a dropped record into -1025 px of movement (`docs/reviews/R2-holdtest-20261202.md`). Test line `OLD sane rule on the origin -> would have kept it: got True`, i.e. the change is load-bearing.
    - **Not done, and it is the honest limit of this entry:** not one of these three changes has been through a live run, because the supervisor's freeze forbids new attempts and new probes while Ruggero decides. They are in place, unit-tested on planted faults, and unmeasured.
124. **Correction inside the freeze: the "held key" defect is not established as a key-delivery defect; what the evidence shows is a read-side artefact, and the press-path change stands on Pau's convention instead.** 2026-12-02T17:4xZ. L123 says the two measured defects are fixed; this entry says which half of that is actually measured, because the two must not be confused in the record.
    - **What is measured:** the hold test that reported `0.0 px` under a held `d` read its own record as `(0.0, 0.0)` twelve seconds in, i.e. the same stale/freed record as the critic's `docs/reviews/R2-holdtest-20261202.md`. The critic's amendment 3 attributes rows 30/31's constant x to the **stale actor address**, not to key delivery. So the strongest claim the evidence supports is: *a held key was never shown to keep driving the fighter*, and one observation that looked like a delivery failure is explained by the read. **Delivery vs read stays undecided, and the honest sentence in any future paper is "the probe could not show that a held key drives", not "a held key does not reach the game".**
    - **What the code change is therefore justified by:** Pau's own `nidstate.held` presses with `hold=0.12` and never leaves a key down, so pressing and re-sending is the path this codebase's own training loop uses; matching it costs nothing and removes the reliance on an unproven hold. `goal_recipe` does that now (L123).
    - **Where a single bound actor address is still trusted for a whole window** (file:line, `code_pau/tools/produced_win_probe.py`, read at 17:45Z): `chase_recipe` 568, `win_recipe` 612, `throw_recipe` 755, `sprint_recipe` 851, `duel_recipe` 888 and 902, `winrun_recipe` 1054, `ledge_test` 1125/1137. `goal_recipe` (986) is the only one that re-resolves; `find_opponent` (679/693) already re-reads per call. Not changed now: each is a loop I cannot measure while the freeze forbids runs, and an unmeasurable edit to four more recipes is more untested surface, not more fixed defect. The next run's recipe (`goal`) is covered.
125. **The two measured defects, checked in the live game with short checks (no attempt, no row): one is fixed, the other is refuted by measurement.** 2026-12-02T19:0x-19:5xZ, `tools/defect_checks.py` (new, committed `718e399`…, writes no row, calls the recipes directly), `win_probe_machinery_test.py` **45/45 pass**.
    - **Defect 1, the stale actor address — fixed.** Two parts. (a) The re-resolution was built on `nidstate.find_players_by_input`, which **returns non-records on this build**: three calls in one live round gave `0x7bf7c46b1400`, `0x7bf7c4614e00`, `0x7bf7c4643c00`, none in the floor-band census, all with type word `4294967295` (`0xFFFFFFFF`), ids in the billions, one call with no P1. Its `_all_record_xs` scan (nidstate.py:1106) is the broken part; that is why the first key table reported 895 px of LEFTWARD movement at y=50 px — it was reading heap. `resolve_pair()` now calls `round_live` (type-word census in the floor band, then a key press that must move a record while held and stop when released). Measured stable: `0x18fee00` (type 155, id 105652) on three calls in one round, `0x190e200` (type 244, id 102639) in another. (b) With the fault planted in the live game — `goal_recipe` started on `0x1cfee00`/`0x1d0e200`, which read None — it re-resolved at t=0.0-0.2 s, landed **in the census**, and then drove: 47 samples, x 1238→1262, 4 jumps. `ACTOR VERDICT RECOVERED`.
    - **Defect 2, held keys — refuted, and the path I had switched to is the slowest of four.** One round, settled floor baselines at y=192, one 1.0 s interval each: **spy `keydown` held 1.0 s +128.0 px; `n.key` hold 1.0 s +130.0 px; three spy presses of 300 ms +112.0 px; three `n.key` presses of 0.12 s +14.0 px.** A held key reaches the game and moves the fighter, so L124's correction was right and the claim as worded is dead. `goal_recipe` now re-sends `n.spy_key(pid, "d", ms=300)` every 0.3 s, the path measured fastest of those and the one rows 31 and 33 drove with.
    - **Two faults of my own, both found by these checks, both silent in production.** (1) `n.key` takes the **instance index**, not a pid: `n.key(pid, "d", hold=0.4)` moved the fighter **0.0 px** while `n.key(0, "d", hold=0.4)` moved it **40.0 px** in the same round, because `nidlinux._env(i)` builds DISPLAY from the index — no exception, no key, no movement. (2) `goal_recipe`'s flat-x guard aborted a run that was driving correctly, because the fighter was pinned at the L109 ledge at x=1262 where no walk key is answered; the guard now asks the census whether the address is still a floor-band fighter record and continues jumping if it is (`FLAT at the wall, census still owns 0x190e200: jumping, not aborting`).
    - **What is still not known:** the rounds available for these checks are in the L109/L121 state (our fighter on the ledge at x≈1262, the opponent stationary at y=160), so a free run across the arena was not exercised; the keys table was taken in a round where the fighter walked freely at y=192; and `find_players_by_input` being broken says nothing yet about `nidstate.in_match`, which uses it.

## 2026-12-03T06:0xZ — the episodes are run in a state with no opponent on the floor

Size: every episode of the 04:59Z run (`logs/train_win_20261203T045940Z.log`,
`results/runs/20261203-045940-p*/episodes.jsonl`, row `g0i0r0`: 6 samples, `no_match: true`,
`validity: invalid:not-live`, reward null).

Evidence, three measurements from the same run and the same game process:
- the census at the end of the run reads `[(102833,155,1889,96), (103457,244,1026,192),
  (102698,244,1922,96)]`: ONE record on the round floor (103457, y=192), the other two at y=96, which is
  the select overlay's band, and no type-155 record on the floor at all;
- the identity press measured `actor=155@0x18e9200 id=103460 key_d_delta=3.0 ... consistent=yes`, and
  that id is absent from the census a minute later; a second episode measured `actor=None
  key_d_delta=None consistent=no`;
- earlier the same evening, in the state where a full round was up, the same test measured
  `actor=244 id=103457 key_d_delta=18.0 consistent=yes` with the opponent 103568 moving 1338->1382.

Consequence: with no opponent on the floor there is no round to fight and no reward to compute, and the
pair falls back to the type word, which puts an overlay sprite in `me` (`me=[1112..1112]`, 24 px span in
the row). The press threshold (`>= 3.0` px accepted, `consistent=yes`) is also too loose: the real drive
measured 15-18 px on this build and 3 px is within the reader's noise.

Sentence for the paper: not used; this is a server-side limitation of the training loop, not a result.

## 2026-12-03T06:5xZ — cut after three: `round_now`'s press-movement guard

One line: the probe read the census around one `d` press and required a floor record to move >= 10 px;
it measured "our press moved nothing >= 10 px (best 0.0)" on at least three passes, before and after the
Return/walk drive sequence, in the same run that Pau's own `enter_match_v2` turned from an empty room 1
into a room 29 round with two floor fighters - so the measurement cannot separate the two causes it
faces: an arena screen the game will not leave (no input accepted at all), versus a game that is
drivable but never receives our key (the spy's input path or the window's focus). Cutting it after three
passes per standing rule; the next measurement must separate input landing from screen content rather
than infer both from the same census read.

## 2026-12-03T07:0xZ — input lands; our key set is what does not drive (measured, both proofs)

The discriminator, run once in room 29 with two floor fighters (pid 3016530, `:88`), separating the input
path from the screen:
- spy alive: `n.ping(3016530)` -> `pong 3016530`;
- window focus: `xdotool getwindowfocus getwindowname` -> `Nidhogg (2026-10-30 18:20)`;
- `spy_key d` -> drawn yellow xc 470.6 -> 470.6, records 0.0 px; `n.key(0,"d",hold=0.4)` -> the same 0.0;
- `spy_key Right` -> record `244@0x190e200` id 102639 x 997.0 -> 1012.0 (+15.0 px) **and the rendered
  orange sprite moved 357.4 -> 372.5 (+15.1 px)**.

So the cause is neither an arena screen the game will not leave nor a deaf window: input reaches the game
and moves a fighter, but not for the keys our policy presses. In this launch the arrows drive the fighter
and `d`/`a` drive nothing; at 02:54Z the same test measured `key_d_delta=17.0` for `d`. The player slot
that accepts our key set is per launch, so a row cannot be valid until the episode discovers which keys
drive our fighter and sends the policy's actions through that set.

Sentence for the paper: not used; server-side limitation of the training loop.

## 2026-12-03T15:5xZ — the census reads nothing because the in-game spy is dead, not because no match is on screen

Question (supervisor): does the game ever present a match to read, or is it sitting in a lobby/pause state,
and which of the two — with one cheap probe. Probe: `tools/match_present_probe.py` (30 s passive + two
Returns + 10 s), file `results/match_present_20261203T155430Z.txt` on pippi, verbatim:

```
# match_present_probe 2026-12-03T15:54:30Z game_pid=1691179 spy=None phase=passive seconds=30.0
t= 20.0s room=29 census=None  read_s=20.0 BLOCKED > 20s
t= 40.0s room=29 census=None  read_s=20.0 BLOCKED > 20s
# passive: 2 reads in 30s, 0 with records
after Return 1: room=29 census=None  read_s=20.0 BLOCKED > 20s
after Return 2: room=29 census=None  read_s=20.0 BLOCKED > 20s
```

So: neither. The third possibility is the true one — the read path itself is unavailable. The game process
is alive (15:16 elapsed, wine cmdline Z:/home/ruggsea/nf-p/game/Nidhogg.exe) and a direct memory read still
returns the room counter (29), but `n.ping(pid)` is None: the in-game spy `spy/nidspy.so` is not answering.
The census scans *through* the spy, so every census call waits out its timeouts (4 of 4 blocked at the 20 s
deadline in this probe) and reports nothing. Every earlier "census 0 records" in this state therefore means
"no answer", not "no fighters"; whether a match is on screen cannot be told while the spy is down.

Accepted limit: the identity rule (press test, then jump) cannot be exercised, and the rows cannot be
written, while the spy is not answering. Cheap fix applied: `enter_live.spy_alive(pid)` gates `census`, so
the same read now returns [] in 0.0 s with the reason printed instead of blocking for minutes, which lets a
relaunch happen in seconds rather than after a chain of blocked reads.

Open, for the next round or for Ruggero: why the spy dies. It answered on this pid at 15:52Z (menu-walk
probe) and was gone by 15:54Z. Hypothesis worth one probe: `fast_state.arm` sends `track p1 p2 room tick`
and the spy samples those addresses every tick, so a stale or unmapped address could kill it — test by
pinging every 5 s across an arming. If the spy dies without our arming, that is the spy's stability under
proot/wine on this rootfs, which is an environment question and not ours to fix.

## 2026-12-05 — `samples` is not comparable across the item-2 change

Rows written before `b5cad79` sampled at ~2.5/s because every decision paid `mgr.press`'s 0.12 s hold plus
its focus sleep; rows after it sample at ~35-50/s (`results/runs/20261205-013225-p1746539`: 2155 and 1311
samples in a 45 s window, against 114-115 before). The `150 px` liveness floor is a span, not a rate, so it
still applies, but any comparison of raw `samples` or of "px per sample" across the change is invalid.

## 2026-12-05 — a census can hold two records of each type, so the measured type word is load-bearing

A room's census can read four fighter records (two obj155, two obj244): run `20261205-020203-p1808029` row
g0i0r2 read `[(102870,155,1593,160), (102936,155,460,160), (102939,244,168,160), (102639,244,1921,160)]`.
Without a measured actor id in that census, the pair is chosen by the measured TYPE word; if that is
unknown, the picker's last resort (155) takes the wrong record and the row's `me_x` is the opponent's.
Limit accepted: the row's identity rests on the entry press test and the per-episode press test; when both
fail to name an id that is still in the census, the sample can describe the other fighter and the row is
discarded (`invalid:not-live`) rather than scored.

## 2026-12-05 — `path_px` counts jitter, and the 150 px floor sits 1.1x above the jitter measured on a near-stationary fighter

Evidence, run `20261205-093329-p2893334`, from its own rows and its own `arrays.jsonl` (ranges over the
valid samples only, via `tools/travel.span`):

| row | our x range | `path_px` | window (`n_valid` @48 Hz) | px/s | label |
|---|---|---|---|---|---|
| `g1i1r0` | **6.0** | **137.0** | 44.2 s | 3.1 | invalid:actor-attribution |
| `g5i0r2` | **6.0** | 12.0 | 43.8 s | 0.27 | invalid:actor-attribution |
| `g3i1r3` | 19.0 | 118.0 | **20.2 s** | 5.83 | invalid:not-live |
| `g4i0r3` | 50.0 | 104.0 | 43.7 s | 2.38 | invalid:not-live |
| `g2i0r3` | 66.0 | 82.0 | 43.5 s | 1.89 | invalid:not-live |

A fighter whose whole range over the episode is 6 px accumulated 137 px of path — 91% of the 150 px floor —
in one episode and 12 px in another of the same length, so the jitter is not a constant that could be
subtracted. `path_px` is proportional to window length and the floor is absolute: `g3i1r3` reached 5.83 px/s
of path over a 19 px range, and the same rate over a 45 s window reads ~262 px, above the floor, for a
fighter that never left that range.

Limit accepted because the rule is frozen (orchestrator 2026-12-05T09:35Z) and neither the 40 px step filter
nor the actor test targets jitter. **Not yet observed:** no row in this run has `path_px >= 150` with a range
under 30 px, so this is a limit on how much the label can be trusted, not a measured false positive. Change
if the freeze is lifted: the two candidate repairs (a rate floor in px/s with the window stated in the row,
or subtracting the jitter floor measured per episode) each need a DECISIONS entry in advance and a re-judge
of every row that has a persisted watch.

## L-2026-12-05 (13:19Z) — a row is a measurement, not a reproducible result: pippi's code tree has no version control

`~/nf-p/code_pau` on pippi, the directory that runs every game, **is not a git repository**, and the
record repo is synced from the Mac working tree with the commit landing minutes after the deploy
(`train_win.py` deployed 11:52:44Z, committed 11:57:52Z). A row is therefore attributable to an
**interval between neighbouring commits**, never to one blob: for `20261205-093329` (process started
09:33:28Z) the interval is `eceab07` (08:23:18Z) … `525b03f` (09:36:48Z). **What this limits:** a row
can be believed as a measurement (the match was played and the numbers came off live memory) and it
cannot be *rebuilt* as a result. **What it does not limit:** rows whose persisted watch reproduces their
own published number under the frozen travel rule (`n_valid == len(stored array)` at stride 1) are
self-evidencing on the number they published, whatever file wrote them. **Change if:** the md5 block
lands in `meta.json` (then only rows written before that cycle carry this limit).

## 2026-12-05T17:55Z — a census line that cannot tell a missing spy from an empty arena, and five suspects who were all innocent

For two hours `census look: 0 records []` was read, in turn, as five different faults. All five were false.
What it meant: the game had no spy mapped.

- **Suspect 1, "the game has no fighters"**: false. With the spy loaded the same scanner read 4, then 6,
  then 8 records in the same room (types 155, 22, 244).
- **Suspect 2, "the wrong type words are scanned"**: false. `census(types=(155,244))` is the unfiltered
  list, it reads both types, and the type 22 that appeared is a third record class, not an error.
- **Suspect 3, "the identity layer refuses the pair"** (`_pick_pair`): false. The identity layer is
  byte-identical to the repo, and the first row out carries `actor_ok: true`,
  `actor_why: probe id 103345 == press-measured id 103345`.
- **Suspect 4, "the loader md5 means the restore is absent"**: false, it was path-paired md5 confusion
  (loader path `code_pau/nidstate.py` vs loaded path `nidstate.py`).
- **Suspect 5, "the loop is playing matches"**, read from `pau86/state/rounds.jsonl`: false, that file is
  the game's own room-transition log (last write 2026-11-26T06:13Z), not the run's record.

**The real cause.** The launcher preloaded `/home/ruggsea/nf-p/spy/nidspy.so`, a path that has never
existed; the build artifact is `code_pau/spy/nidspy.so`. The loader ignores a non-existent `LD_PRELOAD`
without a word, so the game started normally with no spy.

**Why no check could see it.** `code_pau/tools/enter_live.py:74` `if not spy_alive(pid): return []` returns
BEFORE scanning, and the sentence saying so (`enter_live.py:68`, "spy not answering on pid N ... every scan
through it will block") prints only `if log is not None`, while `code_pau/train_win.py:726` calls
`census(gp)` with no `log`. The surviving line carries the count alone, which is 0 for a missing spy and 0
for an empty arena. `nidlinux.py:1049 ping` returns None after 2 s without raising.

**What would have caught it, in one command each.** Ask the dependency to speak on the same line as the
count (`spy_alive(gp)` beside `len(recs)`); read the game's own `/proc/<pid>/environ` and
`grep -c nidspy /proc/<pid>/maps` (measured: file missing, 0 mappings); read the run dir's file list (a
cycle that wrote `meta.json` alone). Naming the artefact each check read is what separates these: the log
line was the census count, the run dir was the record, `/proc` was the witness.

**Not attributed.** The 0-row cycles from 14:31:19Z to 14:43:52Z predate the tree that carried the spy fix,
and no artefact from them records the game's `LD_PRELOAD` (the log was silent and `meta.json` had no md5
block yet). They are consistent with the same cause and are not attributed to it.

**Change if:** `_census_pair` prints the spy state beside the census count, and `meta.json` keeps writing
the `md5` block it now writes.

## L77 (2026-12-05) — A SYMPTOM WAS READ AS A CAUSE, FOUR TIMES IN ONE DAY

**The limit.** Four readings today were each consistent with the failing behaviour and each was wrong.
They cost roughly six hours between the first and the fix.

| read as the cause | what it actually was |
|---|---|
| "no fighters in the arena" | the census returned `[]` **before scanning** (no spy attached) |
| "the type ids changed in this build" | never measured: the scan that would produce ids never ran |
| "the restored identity layer refuses pairs" | the identity layer was byte-identical to the tree that worked |
| "the pair-picker refuses a stranger" | the picker refused correctly; there was nothing to pair |

**Why they were all consistent.** Every one of them predicts "0 rows" and nothing else, and the only
artefact being read was the log line `census look: 0 records []`, which cannot separate "no game" from "no
spy" from "no fighters". A reading that is consistent with the failure is not evidence for a cause.

**What would have separated them in one command each.** `grep -c nidspy /proc/<pid>/maps` (measured 0),
the game's own `LD_PRELOAD` from `/proc/<pid>/environ` (named a file that does not exist), and the run
dir's file list. All three were asked only after the fourth guess.

**Change if:** a "no rows" investigation starts from a code path traced to its first I/O call and from one
`/proc` fact, instead of from a log line that several causes can produce.

## L78 (2026-12-05) — THE OUTCOME TERM WAS A CONSTANT, SO A FINISHED ROUND READ AS ABSENT

**The limit.** Until this date every row carried `outcome_term: "absent"` from a module constant, while the
window watched the room counter and the log printed `ROOM_CHANGE 29->… -> round won`. Run
`20261205-173858` g1i0r0 read `outcome_term: "absent"` beside `rounds_won: 1`: a row that plainly took a
round was labelled as if nothing had happened.

**Fix.** `code_pau/tools/row_outcome.py` computes the row's term from that episode's own round boundaries,
classified by `outcome_events.round_boundary` (arena→arena advance, arena→`rMatchStats` match end; a menu room
is navigation, not a round)
(`room_change`), plus one READY-screen tally read through `scripts/tally.py` when a transition happened
(`room_change+tally`), and `absent` only when the episode saw no boundary. The run's default is renamed in
meta.json to `outcome_term_default` and is never written as a row's term.

**Still limited.** `round_boundary` proves a boundary was crossed, not who crossed it: the won/lost label is
the fitness term's own reading of the transition, and a tally read is corroboration, not an independent
score. No round outcome may be quoted as a skill claim until a second reader (the ready-screen tally on a
labelled replay) agrees.

## 2026-12-05T19:55Z — the four alarms of today and the one rule they share

Added to the entry below (17:55Z), because all four were checks that read the wrong thing and said so
convincingly:

1. **`TABLE-MEANS FAILED`** on a file the check had not read. *Not reproducible from this tree:* `grep -rn
   "TABLE-MEANS"` finds nothing in the Mac repo or in `~/nf-p/pau86/logs` (19:5xZ), so only its shape is
   recorded here, as reported. Who reported it should name the file it read.
2. **The loader-vs-loaded-file md5.** Read `code_pau/nidstate.py` (a 26-line loader, `c4d36d32`) and
   compared it with the repo's `nidstate.py` (`22c113e1`, 1374 lines), concluded the restore was absent.
   The pair is file+path; comparing across paths was the error.
3. **"The loop is playing matches"**, read from `pau86/state/rounds.jsonl`: the game's own room-transition
   log (39 lines, last write 2026-11-26T06:13Z), not the run's record. Ten run dirs held `meta.json`
   alone while that file looked alive.
4. **The three census suspects** (no fighters / wrong type ids / identity layer refusing pairs) and the
   real cause (a nonexistent `LD_PRELOAD` path, ignored silently): the entry below.

**The rule, and it would have caught all four:** a check names the artefact it read (file, path, pid), and
any dependency that can fail silently is asked to speak on the same line as its number - pid, path, spy
state beside the census count. Evidence that this works: the one command that settled today was reading
`/proc/<pid>/environ` and `grep -c nidspy /proc/<pid>/maps` on the game itself.

## 2026-12-05T19:55Z — a row's `fitness` does not follow from the watch it persisted, while `path_px` and `live` do

Question (supervisor, 19:41Z): pick a `no_match: false` episode and check its fitness against
`arrays.jsonl`. Answer: it cannot be checked, and here is the measurement.

- `code_pau/tools/rederive_path.py` on `20261205-173858-p4056808`: **11 of 11 rows match the frozen travel
  rule to 0.5 px, exit 0**. So the number that gates `live` (>= 150 px) rests on the artefact.
- `tools/fitness_rederive.py` (new, read-only) re-derives the trainer's fitness terms
  (`train_win.py:2596-2650`) from `me_x`/`them_x`: **1 of 8 rows exactly** (`g1i1r3` 10.191 vs 10.191),
  the other seven off by 1.2 to 26.4. The trainer's own both-fighters-jump reset rule (`SPAWN_JUMP` 90,
  `train_win.py:2304`) moves two rows by under 0.3, so it is not the cause.
- Cause, measured: `arrays.jsonl` is not the series the terms were summed from. It holds a filtered series
  (`n_dropped_them` 40 on `g1i0r1`, 13 on `g1i0r2`) while `real_samples` counts unfiltered ones, and the
  `start_them` the stored fitness implies is the array's MAX (565 on `g1i0r1`), not its first sample (205):
  with 205 the terms give territory +44.8 -> clip +12 -> fitness ~ +10.7, while the stored -14.744 needs
  territory <= -12, which 565 gives.

**What this limits:** a row's fitness is a measurement of a run, not a result that can be rebuilt from the
run's own files - the same limit already recorded for rows without an md5 block, now measured on the
fitness itself. **What it does not limit:** the row's `path_px`, `live`/`validity`, `id_me_span` and its
round/kill counts, which are checkable against the stored watch. **Change if:** the term dict (or
`start_me`, `start_them`, `sum_me`, `real_samples`, `min_abs_dx`) is written with the row and the stored
series is the one the terms summed.

**Measured on the first run after the fix** (`20261205-194105-p134443`, deploy-20261205-5): the rows
carry their own outcome — `g0i0r0` `outcome_term: round_boundary`, event `round_advance 29→30` at 29.18 s
with `outcome: won` from the fitness term; `g0i0r1` `valid:live`, fitness −17.0, `outcome_term: absent`
with `events: []`; `g0i0r2` `round_boundary` beside `invalid:actor-attribution`. The same run showed the
next thing to fix, in its own fields: the two advance boundaries each paid a grab and an ffmpeg decode to
read `tally: {ready: false, yellow: 0, orange: 0}` — an arena→arena advance leaves the arena on screen, so
no tally is drawn there. The tally is now read only on a `round_match_end` (`row_outcome.needs_tally`).

## 2026-12-05T20:10Z — a live row's `fitness` cannot be produced by the arithmetic over its own stored watch (`g0i0r1`, run `20261205-194105-p134443`)

Checked at the artefact, the way item 1 asked. The row is the first live one from a match (`no_match false`,
`validity valid:live`, `exit window-complete`).

**What reconciles exactly.** `code_pau/tools/rederive_path.py` on this run dir: 3 of 3 rows match to 0.0 px
(`g0i0r0` 10.0, `g0i0r1` 250.0, `g0i0r2` 0.0). For `g0i0r1` the row's own numbers agree with `arrays.jsonl`:
`n_valid 2056` = 2056 samples, `n_dropped_me/them 0`, `id_me_span 238.0` = 1262 - 1024, `them_span_range 30.0`
= 1113 - 1083, `live_basis` range 238.0 and floor 150 both consistent. So the row's travel, its range, and the
`live` decision rest on the stored watch.

**What does not reconcile.** `me_x` in the array runs 1024 -> 1262 (mean 1213.8); `them_x` first 1108,
min 1083, max 1113. With the trainer's own terms (`train_win.py:2583-2660`, `SHAPING` 1.0) that gives
progress +2.08, advance +1.90, conceded 0.25, pushed 0.05, closeness 1.0, territory about +4.4, so fitness
about **+6.5**. The row stores **-17.0**, and -17.0 is exactly the term floor: `clip(progress, -5, 5)` at -5
plus `clip(territory, -12, 12)` at -12. No arithmetic over this array reaches the floor - territory at -12
needs `conceded` about 4.4 m = 440 px against a measured opponent span of 30 px, and progress at -5 needs
`best_me - start_me` to trail `best_them - worst_them` by 100 px, while the array gives it a 208 px lead.

**What that leaves.** One of three, and this row cannot tell which: (a) the terms were summed from a series
that is not the persisted one, (b) `start_me`/`start_them`/`best_*`/`worst_*` were carried in from an earlier
episode while `sum_me`/`real_samples` restarted (they share the initialisation block at
`train_win.py:2044-2077`, so this needs the code read, not assumed), or (c) the row's `fitness` is not this
episode's value. Yesterday's run showed the mirror image: stored -14.744 where the array's terms give +10.7.
Two rows, opposite signs, both at or beyond a clip.

**What this limits.** Until the term dict is persisted with the row, no `fitness` from this tree may be read
as evidence about an episode - not its sign, not its size, not a comparison between two rows. **What it does
not limit:** `path_px`, `range`, `live`/`validity`, `n_valid`, `n_dropped_*`, `id_me_span`, `them_span_range`
and the round/kill counts, which are all checkable against the stored watch, as above. **Change if:** the row
carries its own terms (five numbers) or the trainer writes them into `arrays.jsonl` beside the series; then a
floor value is visibly a floor value and this question answers itself in one line.

**Also correct in this row, checked because it looked like the defect:** `outcome_term: absent`. The row's own
counters agree (`rounds_won 0`, `rounds_lost 0`, `exit window-complete`: a 45 s window in which no boundary was
observed), and the value is now computed per row (`train_win.py:2886-2891`) rather than inherited from the
run default. `absent` is right here. Its weakness is only that it cannot distinguish "no boundary happened"
from "the boundary observer failed": the row does not name the observer or say how many candidates it saw and
rejected. Same rule as the census line - ask the dependency to speak beside its number.

**Follow-up, measured on the same day** (supervisor 2026-12-05T21:02Z, three items): (1) a row that played
and saw no boundary keeps `outcome_term: absent` and now says in the row why — `fitness_kind:
"shaping-only"` and `outcome_note: "no round boundary observed in this episode's window…"`; borrowing an
outcome it did not observe would be the same defect in the other direction. (2) An outcome is READ, never
inferred: `outcome_events` carries the room counter values (`from`/`to`), the classified `kind`, `at_s` and
the classifier's name, and a match end read at the window's close is labelled `at_window_close: True` —
which is a different, weaker observation than a transition seen inside the window, and the row says which
it is. (3) The row-level `validity` was already authoritative (`valid:live` on g0i0r3; `invalid:not-live`,
`invalid:actor-attribution` elsewhere); meta.json's run-level strings are `run_validity` and
`outcome_term_default`, renamed so a reader comparing rows cannot mistake them for per-row labels. There is
no row-level field literally called `valid` — the label is `validity`, and if a reader greps for `valid`
they find `validity`, `run_validity` and the `valid:*` values.

## 2026-12-05T20:30Z — the loop DOES inherit across restarts, and the inheritance cannot be attributed; the kept best also goes down

Asked to say in one line whether each batch is an unrelated soak. It is not: **every restart today seeded
2 of 2 members from `/tmp/nid_best_win.json`** (`warm_start`, `train_win.py:605`, called because
`run_train_loop.sh:85` passes `--init`). The seeded fitness across today's restarts reads
**73.44 (17:03, 17:11, 17:18, 17:25, 17:32, 19:39) -> 77.0 (19:41, 20:00)**. So each batch builds on the
previous one and the eight-generation batches are a chain, not a sequence.

Two things are wrong with the chain, and the first is what the supervisor's column asked:

1. **No row can name its parent.** `warm_start` sets `PARENT_GEN = prev.get("gen")` and the seed file on
   disk has `"gen": null`, so every row and every `meta.json` today reads `parent_gen: None` **even on a
   batch that was seeded** - including the ones whose log line says "2/2 members seeded (fitness 77.0)".
   Measured now: `/tmp/nid_best_win.json` keys `[fitness, gen, outcome_term, rounds_lost, rounds_won,
   validity, weights]`, `gen = None`, written by `train_win.py:3551` from `best_overall.get("gen")`. So
   `parent_gen` cannot distinguish "seeded by generation 4 of the previous batch" from "fresh farm" - the
   two states the field exists to separate.
2. **The kept best can go DOWN across restarts.** `best_overall` is per-process (`train_win.py:3529`), and
   `:3551` overwrites the seed whenever `best_overall` is truthy, with no comparison against the seed
   already there. Measured: the 20:00:30 batch seeded from **fitness 77.0**, and at 20:23:44 the seed file
   holds **12.0** with `gen: null`; `/tmp/nid_win_history.json` holds the single line
   `best 12.0, mean 12.0`. The 77.0 lineage is not recorded anywhere else, so it is now unrecoverable. A
   batch whose own best-so-far is worse than the seed therefore hands the next restart a worse seed, and
   the search restarts lower.

Both files are in `/tmp` on pippi (`/tmp/nid_best_win.json`, `/tmp/nid_win_history.json`); they survived
today, but a `/tmp` clean erases the chain and turns the loop back into unrelated soaks - loudly, at least:
`warm_start` prints "no previous best" and returns 0.

**What this limits.** Any statement about progress across restarts - "the best is rising", "this batch is
better than the last" - until the seed carries a generation identifier and is not overwritten downwards.
**What it does not limit:** within a batch, the rows and their watches, as before. **Change if:** the writer
compares against the seed's fitness before overwriting and writes `gen`, the row tag and the trainer's md5
into the seed; then `parent_gen` becomes a real parent and the chain is readable from the run dirs alone.

**Related, measured in the same check:** the trainer's md5 differs at every restart today -
`71e4e401` (17:38 batch), `b2129c74` (19:41), `85254a72` (20:00) - so the batches run different code as well
as different seeds, and a fitness comparison across two of them compares two programs. `meta.json` records
the md5, so this is checkable per batch; no row records it.

## 2026-12-05T20:55Z — the play-rate across batches cannot be read as a trend yet, and no row names its parent

Two limits found by measuring rather than reasoning (last three run dirs, all rows today).

1. **Play-rate 0.58 -> 0.20 -> 0.14 across the last three batches, and it is not yet a trend.** The last two
   batches are 5 and 7 rows with one playing row each, and both were killed after one or two generations -
   the generations that are weakest in every batch that ran to completion (`20261205-173858`: gen 0 played
   1 of 3, gen 1 4 of 6, gen 4 3 of 5). Each batch also ran a different trainer md5. So the comparison
   confounds the batch with the generation range and with the code. **What is not confounded:** the newest
   batch seeded 2 of 2 from the best policy so far (fitness 77.0) and its gen 0 played 1 of 3, while the
   17:38 batch seeded from 73.44 and played 11 of 19 across gens 0-4 - a fixed elite policy playing worse
   points at the environment or the pair selection, not at the policy. The three failures in the newest dir
   are of three different kinds (not-live 3, live-with-no-opponent 1, actor-layer refusal 2), and the median
   episode is full length (1676 samples), so nothing is dying: the pairs are missing.
2. **No row names its parent, anywhere.** All 311 rows in all run dirs carry `parent_gen: None`; it is the
   only parent-ish key. The seed file's own `gen` is `null` (`train_win.py:3551` writes
   `best_overall.get("gen")`), so `warm_start` sets `PARENT_GEN = None` and every restart's inheritance is
   visible only in a log line. Until a row names what it was seeded from, "the loop is a chain" is a claim
   about logs, not about the record - the same shape as the `state/rounds.jsonl` reading earlier today.

**Change if:** a row carries `parent` (tag, gen, md5) and the batch ratio is compared generation against
generation, with the md5 named beside each number. Then both become checkable from the run dirs alone.

## 2026-12-05T21:05Z — CORRECTION: the play-rate fluctuates (20-58 % across five batches); what declined is movement inside playable episodes

Corrects my own 20:55Z entry and a line the supervisor wrote at 21:47Z ("six of seven rows `no_match`"). Both
were reading the first rows of a batch that was still running, over different denominators. The full table,
five batches, measured now from every run dir (316 rows on disk in total):

| run dir | rows | play | rate | with fit | `valid:live` | med `path_px`, all rows | med `path_px`, playable | max playable |
|---|---|---|---|---|---|---|---|---|
| `20261205-093329-p2893334` | 24 | 7 | 29 % | 7 | 7 | 237.4 | 296.9 | 888.0 |
| `20261205-124022-p3366534` | 17 | 7 | 41 % | 7 | 7 | 163.0 | 202.3 | 816.5 |
| `20261205-173858-p4056808` | 19 | 11 | 58 % | 11 | 11 | 178.0 | 454.2 | 977.0 |
| `20261205-194105-p134443` | 5 | 1 | 20 % | 1 | 1 | 10.0 | 250.0 | 250.0 |
| `20261205-200035-p182376` | 12 | 5 | 42 % | 5 | 5 | 186.2 | 288.1 | 687.0 |

`playable` = `no_match: false` with a numeric `path_px`. **Definition matters and is why two readings
disagreed:** the median over *all* rows with a path (178.0 for `173858`) and the median over *playable* rows
(454.2) differ by a factor of 2.5, because most non-playing rows have paths of 0-56 px. The supervisor's
454.2 / 250.0 / 288.1 are the playable column and are reproduced here exactly; my earlier 178.0 / 10.0 / 56.0
were the all-rows column, which is the wrong quantity for "movement inside a played episode".

**What the table says.** Play-rate over the five batches: 29, 41, 58, 20, 42 % - it fluctuates between 20 %
and 58 % and does not fall monotonically; the 20 % batch has five rows, one of them playable. Movement inside
playable episodes: 296.9, 202.3, 454.2, 250.0, 288.1 px median, and 888, 816.5, 977, 250, 687 px at best.
Both are far above the 12-67 px jitter band measured on a near-stationary fighter, so every one of these
batches contains real movement. The last two batches sit below the 454.2 of the first post-fix batch, with 1
and 5 playable rows respectively, so that difference is not separable from batch-to-batch noise either -
particularly as a batch improves inside itself: in `200035`, gen 0 plays 1 of 3 (median 288.1 px), gen 1 plays
2 of 6 (median **471.0**), gen 2 plays 2 of 3 (median 293.8). Every batch since 17:38 has been killed at gen 0
or 1, so the record mostly holds each batch's weakest generations.

**What is limited.** No trend claim about play-rate or movement is available from batches that (a) differ in
training md5, (b) are compared across different generation ranges, and (c) have 1-5 playable rows. **What is
not limited:** that playable episodes exist and move 200-450 px in every batch, and that play-rate has not
collapsed. A reader who takes either my 178.0 or the "six of seven" line alone would conclude the loop had
regressed; it has not.

**L79 (2026-12-05) — THE PAIR REFUSAL WAS FIRING INSIDE ARENAS.** Measured on cycle
`soak_loop_20261205-200030` (run `20261205-200035-p182376`): the census held exactly two records —
`(103748, 155, x1440, y160)` and `(102639, 244, x1136, y192)`, one per type — and the picker printed
`pair pick: measured id 102752 left the census and the best pair (103748,102639) is 32 px off y=192 ->
REFUSED` for the whole cycle. 6 of the first 7 rows were `no_match`, and `absent` on every row of that
batch was honest for the same reason: `grep -c ROOM_CHANGE` in the cycle log = **0**. The refusal was
written to keep a row off a menu's roster sprite (y=160) or the HUD pair (y=96); inside an arena it is
wrong, and this file's own `round_pick` docstring records the counter-example (2026-12-03T04:06Z: the
opponent stood at y=160 while we stood at y=192). The height now orders the pair inside an arena and
vetoes it only outside one (`in_arena`), with both directions pinned in `train_acquire_test.py`.

**L80 (2026-12-05) — THE PARENT GENERATION WAS NEVER WRITTEN.** Every row of every batch after a restart
carried `parent_gen: null` while the log said `2/2 members seeded`. Cause: `play()`'s result dict had no
`gen` key, so the seed writer's `best_overall.get("gen")` wrote `None` into `/tmp/nid_best_win.json`, and
the next batch read that `None` as its parent. The result dict now carries `gen` and `parent_gen` (stamped
by the generation loop, which is the only place that knows the number), the seed names its `run_dir`, and
each row and meta.json carry `inherited_from` — gen, fitness, run dir and the file it came from — so a warm
start can be audited from a row instead of from a log line. The seed also moves out of `/tmp` (wiped on
reboot) to `state/best_win.json`, with the old location read once.

**L81 (2026-12-05) — A PATCH OF MINE TURNED EVERY REFUSAL INTO AN ACCEPTANCE.** The edit that scoped the
height refusal to non-arena rooms dropped the branch's `return None, None`, so the refusal set `_PICK_WHY`
and then fell through to the pair branch, which overwrote the message and returned a pair. The existing
test `test_a_measured_record_that_left_the_census_is_not_replaced_by_a_roster_record` failed on the first
run and is the reason this did not ship; a second case now asserts the refusal returns *both* `None`, so
the specific mistake cannot pass again.

## 2026-12-05T22:42Z — every round outcome on disk says "won", because the winner is read from the room index direction

MEASURED on the seven rows that carry a boundary (`20261205-213949-p406610`, `20261205-221339-p479815`,
`20261205-200035-p182376`): all seven events are `round_advance 29 -> 30, advanced_right: true,
outcome: "won"`, at 22.18-36.18 s, on rows whose own validity is `invalid:not-live` (two of them) and
`invalid:actor-attribution` (one). Cause, read at the source: `room_change_round` (`train_win.py:332`) returns
`"won" if advanced_right else "lost"` inside `if me_yellow:` - a winner inferred from the room index going up -
and `me_yellow` defaults to `True` while **no caller anywhere passes it** (`grep -rn me_yellow` in the whole
tree finds only `:332`, `:345`, `:357`, `:359`, all in that file; the call sites `:2254` and `:3665` omit it).
So the row's `rounds_won` is a monotone function of the room index increasing.

**What this limits.** Every `rounds_won`, `rounds_lost`, `matches_won`, `matches_lost`, and every fitness that
pays on them (`fitness_rounds`, `ROUND_WIN_W 60`, `ROUND_LOSS_W 30`), is unattributed: it cannot be told apart
from the room counter advancing. No row on disk today may be read as "a round was won". This is not a defect in
the boundary (the room index is the verified game variable) but in the **winner**, which the boundary does not
carry - `outcome_events.py`'s own docstring says so ("the room index does not say who won"), and the two
modules disagree.

**Change if:** the row's `outcome` is `null` for an advance and carries a winner only with a named basis
(`ready-tally` from `scripts/tally.py`'s WINS-bar read at a match end, `left-arena` for the forfeit branch).
Named as the step-2 commit with its acceptance test in `state/mail/engineer.md` (22:40Z).

**L82 (2026-12-05) — THE TALLY READER WAS NEVER RUN ON THE MACHINE THAT HAS NO ffmpeg.** `scripts/tally.py`
decoded every grab by shelling out to `ffmpeg`. pippi has no ffmpeg (`which ffmpeg` empty, exit 127), so the
decode returned None and `row_outcome.tally_read` recorded `{"ready": None, "why": "decode failed"}` on every
call — which is why `round_boundary+tally` never appeared on a row and why the two match-end rows of
`20261205-194105-p134443` looked like a grab that read an empty screen. Pillow 13.0.0 was in the farm venv
the whole time. `load()` now uses ffmpeg when it is on PATH and the pillow path otherwise, and names which
decoder answered in `DECODER`, which the row records in `outcome_tally.decoder` and `outcome_source`. The
fixture test builds the PNG with Pillow and reads it back with no external process, and a wrong-colour glyph
must not count as a bar.

