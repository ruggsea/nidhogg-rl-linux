# Route (b) status — 2026-11-30T20:40Z (read-only; no run, no code change)

## 1. What the deliverable is now

**One valid row and no generation.** `results/runs/20261130-184535-p1515834/episodes.jsonl:1` (`g0i0r0`): `no_match: false`, `fitness: 14.39`, `id_me_span: 329.0`, `room: 29`, `outcome_term: "absent"`, `validity: "valid:infra-soak"`, and a measured identity line `actor=155@0x190da00 id=102642 key_d_delta=18.0 drawn_yellow_delta=8.1 predicted_yellow_delta=8.9 consistent=yes span_idle=0.0` (log `results/runs/train_shaping_20261130T184534Z.log:16`). One generation at `--pop 8 --reps 2` is 16 episodes; no route (b) log contains a `== gen` line (0 occurrences in `train_shaping_20261130T*.log`). So the deliverable is entry + episode acquisition + one scored episode; there is no selection, no training, no policy comparison. The claim that may be made is exactly: "the training loop ran end to end on the multiplayer entry with the actor settled on pixels; the outcome term is absent in every row by declaration; no skill, kill, round or match claim is made from it" — and its first clause needs a completed generation, which does not exist.

## 2. What kills the newer rows

**The 1200 px screen classifier kills attempts, not rows; the rows die on three other checks.**

- **The classifier.** `code_pau/train_state.py:495` returns `menu` when `max(|me_x|, |them_x|) > 1200`, while the arena runs 0..1943 (L91). Four first attempts of `20261130-185526-p1560771` were discarded by it: `results/runs/train_shaping_20261130T185526Z.log:43` (`g0i0r0`, them_x 1382.4), `:73` (`g0i0r1`, 1382.25), `:187` (`g0i2r0`, 1335.5), `:255` (`g0i3r0`, 1335.5). Each slot was relaunched and then produced a row, so the bug costs game time and displaced starts, not rows.
- **The rows themselves.** All 7 rows in `results/runs/20261130-185526-p1560771/episodes.jsonl:1-7` are `no_match: true` with `fitness: null`, by `code_pau/train_win.py:1304`: 3 rows `frozen_agent` (`g0i1r0`, `g0i1r1`, `g0i2r1`), 3 rows with our span below the 150 px floor (`g0i0r0` 120.0, `g0i0r1` 120.3, `g0i2r1` 108.0), 2 rows with the identity unmeasured (`g0i1r1`, `g0i2r1`, `consistent: false`).
- **The fix.** `d3ea20b` adds `main_screen()` at `code_pau/train_win.py:544`, called at `:1263` in place of the `screen_kind` call: room 29 outranks any coordinate, and away from an arena a menu needs positive evidence (span within 10% of the 1943 px width, or both fighters inside the 1288-1365 logo band). `train_state.screen_kind` itself is unchanged (`:495`). It was judged on rows already on disk by `code_pau/tools/screen_span_check.py` (the four rows above move from `menu` to `arena` with the reason "room 29 = arena, x legal to 1943"; `184535` unchanged).

## 3. LIMITATIONS owed by number

**None owed.** 95-98 were written at `d3ea20b`, at `LIMITATIONS.md:244-256`:

- **95** Roles are per launch, not per type: 184535 measured 155 as ours, 185526 measured 244, thirteen minutes apart.
- **96** The identity measurement sits inside the episode (~5.8 s), so ~39 s of a 45 s episode is play and no episode starts at the arena's start.
- **97** The 150 px floor applies to episodes: three 185526 rows with 108-120 px are `invalid:not-live` with no fitness.
- **98** Under route (b) the opponent does not play: the position/proximity terms are against a fighter that ignores keys, no round or match resolves, and kills are 0 in every row.

## 4. What the next generation run must produce for the shaped-only reward to count as tested

A reader can check all of these in the run directory and its log:

1. A `== gen 0 …` line in the log (format from an older run: `== gen 0 best 72.59 mean -15.43 roundsW 0 roundsL 1 matchW 0`). Today every route (b) log has zero such lines.
2. One completed generation = **16 scored episodes** at `--pop 8 --reps 2`, of which **at least one** row has `no_match: false` and a numeric `fitness`.
3. That row carries `consistent: yes`, `actor` 155 or 244, `id_me_span >= 150` px, `room: 29`, `span_idle <= 3` px (measured 0.0 in the five rows that carry it), and `outcome_term: "absent"`.
4. Every discarded row in the same generation carries `fitness: null` with `fitness_note` (`train_win.py:1342-1343`), and every row carries `outcome_term: "absent"`.
5. The log shows no `DISCARDED … MAIN SCREEN` for a coordinate inside 0..1943.

Passing these means the loop selects on shaped fitness without scoring parked or menu screens. It still does not mean Nidhogg skill: the opponent is inert (L98) and the fitness is shaping-only (L74).

## 2026-11-30T21:28Z — the first two content-valid rows: admissible for the episode claim, not for the generation claim; null gen/ep is a writer defect, proved from the log

`results/runs/20261130-211211-p2359370/episodes.jsonl:1-2` (`g0i0r0`, `g0i0r1`) meet every content item of §4 — `no_match: false`, `fitness: 11.59` / `11.577`, `consistent: true`, `room: 29`, `id_me_span: 167.18` / `167.03`, `span_idle: 0.0`, `outcome_term: "absent"`, `validity: "valid:infra-soak"` — but neither carries `gen`, `ep`, `iid` or `rep`, so they cannot be placed in a generation. Ruling, three parts. **(1) Admissibility.** They are admissible as evidence that the live loop acquires a real arena episode, measures the actor, and scores it, and inadmissible, as they stand, for anything about generation 0, selection or a mean: the fields that would tie a row to a generation are absent from the file, not merely empty. **(2) Which one it is.** A logging defect, not a second execution: the row writer's dict at `code_pau/train_win.py:1324-1345` has no `gen`/`ep`/`iid`/`rep` keys at all (`grep -c '"gen"' episodes.jsonl` = 0; the earlier rows have `tag` only), the tag encodes `g0i0r0`, and the log prints the same two numbers the rows carry — `train_shaping_20261130T211211Z.log:46` `g0i0r0 (inst 0): fit=11.6`, `:76` `g0i0r1 (inst 0): fit=11.6`, `:77` `g0i0: reps=2 fits=[11.59, 11.58] mean=11.59` — from pid 2359370 running the same `train_win.py --gens 4 --instances 1 --pop 8 --window 45 --reps 2` since 21:12 (log `:1`), i.e. the in-loop `play()` at `:1539`/`:1582`. The scorer and the training loop are the same process; the rows lost their labels, not their origin. **(3) What the next rows must carry for the generation test.** Each row: `gen`, `ep`, `iid`, `rep` written from the same variables as `tag` (so `g0i0r1` reads `gen: 0, iid: 0, rep: 1`), beside the fields already present. The log: after 16 episodes (8 individuals x 2 reps) the line `== gen 0 best <fitness> mean <fitness> roundsW <n> roundsL <n> matchW <n>` — the format an older run printed as `== gen 0 best 72.59 mean -15.43 roundsW 0 roundsL 1 matchW 0` — and the 16 rows of that generation on disk with `gen: 0`. This live run cannot supply either: it is in gen 0 with 2 of 16 episodes at 21:26 and its writer emits no `gen`, so it can at most add content-valid rows (evidence for §4 items 3-5), never a completed-generation claim. A relaunch with the writer fixed is what makes item 1 of §4 testable; finishing this one first is acceptable only as content evidence.
