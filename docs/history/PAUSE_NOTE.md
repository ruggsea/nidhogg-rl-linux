# If Nidhogg pauses here: what is frozen, what a resume needs, what is running

2026-12-01T07:45Z. Written from checks made at 07:40Z, not from memory. Nothing here is a new claim.

## 1. Frozen, and where it lives

| what | path | commit |
|---|---|---|
| The verdict (DISPLAY-UNUSABLE, §02:20Z) | `docs/ROUTE_B_STATUS.md` | `149a446`, timestamp fixed `0e9b900` |
| The limits it rests on: 100 (R1 test design), 101 (a zero-win rect draws nothing), 102 (arena test on the READY frame, rooms 4/20/29), 103 (the only-timing rule), 104 (R1c's gate unreachable), 105 (R1d's warm-up unreachable) | `LIMITATIONS.md` | `334963a`, `149a446`, engineer's `105` |
| R1 pre-registration, frozen 00:05Z | `docs/PREREG-ROUND-TALLY.md` | `1787f76` |
| R1c pre-registration (one change: the read instant) | `docs/PREREG-ROUND-TALLY-R1c.md` | `1821442` |
| R1d pre-registration (R1c + one warm-up win) | `docs/PREREG-ROUND-TALLY-R1d.md` | `c38948f` |
| The two independent reviews | `docs/reviews/R1b-gemini-judge.md` (FAIL), `docs/reviews/R1c-gemini-judge.md` (PASS) | `bf8b55f`, `0c92950` |
| The five-attempt log, all rounds and reasons | `results/r1_attempts_20261201/all_rounds.txt` | in the fork |
| The noon package (three sentences, evidence, three options, one recommendation) | `docs/NOON_R1_PACKAGE.md` | `cc6866a` |

Evidence runs, on pippi (`~/nf-p/code_pau/results/runs/`): `round_tally_20261201T003209Z/` (22 files: `rounds.jsonl` and the frames `r1_start_0.png`, `r1_end_a.png`, `r1_end_b.png`, `r2_*` … `r6_start_0.png` — the run the verdict's pixel table comes from), plus `round_tally_20261201T002638Z/`, `…T003006Z/`, `…T001800Z/`, `…T002329Z/`, `…map_20261201T001145Z/`, `…walk_20261201T001235Z/`. R1d: `~/nf-p/pau86/results/runs/r1d_warmup_20261201T040302Z/` (`alt_play.json`, `alt_play.log`, `before_left.png`, `after_left.png`, `hold_check.out`) and `…T040005Z/`.

## 2. What a resume needs that does not exist in the tree

- The choice itself: orange forfeit path, two-sided round end, or a reader that does not need both rects (`docs/NOON_R1_PACKAGE.md` §3). Nothing is chosen yet.
- Orange forfeit path: a P2 key set in `code_pau/game_rounds_forfeit.py` — `forfeit()` today presses P1's keys only (`:42-51`) — and a colour flag in `code_pau/tools/round_tally_probe.py`, where `"forfeiting": "yellow"` is hardcoded at `:211` and no option exists at `:297-301`. About 15 lines; no gate changes.
- A measured answer to one question: whether P2's keys open the pause menu. No file in `docs/` or `state/` records it, and `docs/PROVEN.md:27` proves only the arrows for P2. One minute on the machine.
- If the reader route is chosen instead: a new criterion and Ruggero's word — that is the loosening the independent review refused in R1b (point 1), not a code task.
- A smoke for whichever path is chosen: one round showing `ready: true` with both rects drawn at the end read, before any five-round run.

## 3. Running now (pippi and artemis, checked 07:40Z)

On **pippi**, ours:

| pid | started | what | stopping it |
|---|---|---|---|
| 3796932 | 04:04:28Z | `Z:\home\ruggsea\nf-p\game\Nidhogg.exe`, `DISPLAY=:88`, prefix `~/nf-p/pau86/inst/0/pfx` — the R1d warm-up game left open | kill 3796932, and the proton wrapper 3795390 |
| 3795412, 3795418, 3795390, 3796921 | 04:03:07Z | steam.exe, wineserver, `proton waitforexitandrun`, xalia — the same game's launcher chain | they exit with the game |
| 3143163 | 2026-11-30 08:44:15Z | `nid_state_bridge.py` (log tail 07:39:38 still reading the game) | kill 3143163 **and** its restart wrapper bash 3143161, or it respawns |
| 2167512, 2167511, 87598, 449478 | 25-26 Nov | `Xvfb :88`, its proot, `x11vnc :5988`, `websockify :6088` — the display stack a resume needs | leave them up |

No `train_win.py` process is running on pippi at 07:40Z. On **artemis**, nothing of ours is running at 07:40Z.

Not ours, leave alone: the many `wineboot.exe`/`winedevice.exe` leftovers, `Xvfb :10` (2996681) and `Xvfb :89` (3861610), and the `watchtower` processes owned by hussam.

## 4. The paragraph

Nidhogg stopped because the one route that needs no new reader — read the game's own round count off the READY screen with Pau's readers and check that a forfeited round moves it by exactly one — could not be made admissible on this build: the two score numbers are drawn only on the READY screen and only for a side that already has a win, the only forfeit the rig can send is yellow's, so orange wins every round and yellow's number is never drawn, which makes the test's own admission condition unreachable; the test itself was frozen before any round, passed its independent review, and the reader was shown to work, so the verdict is an instrument limit (LIMITATIONS 100-105) and not evidence about the display. Ten rounds were recorded across five attempts and none could be admitted; a sixth attempt with a yellow warm-up win also failed, because no key set advances the room. It restarts in one of two ways: prove that P2 can open the pause menu and add an orange forfeit path (about two hours, no gate changes, the recommended one), or decide that the criterion itself should stop requiring both numbers to be drawn, which needs Ruggero's word because it weakens the test.
