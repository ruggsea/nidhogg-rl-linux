# Current-state log (short)

The full historical session log (12,418 lines, 2026-11-04 → 2026-11-30) is kept verbatim at
`archive/SESSION_LOG_full.md`; the raw transcript export was `docs/SESSION_LOG.jsonl.gz` (deleted as a true duplicate in `ceb05d2`). This
file is the short version: newest first, one line per change, with the commit that made it.
Older entries point at the archive by date.

Two copies of the old long log still exist outside this repo's authoritative docs:
`code_pau/docs/SESSION_LOG.md` (Pau's tree, untouched) and a pointer stub at
`legacy/docs_macos/SESSION_LOG.md`. Only this file and the archive are maintained.

## 2026-11-30

- Adopted Pau's plan as the path; read its section 5 and recorded what we already have. `b15105d`
- R1 pre-registration re-issued on Pau's readers: `scripts/tally.py` primary, `score_state.py` second, the three dword copies as the second check; 5 of 5 rounds, frozen. `1787f76`
- Read Pau's tree on outcomes: none of his trainers uses a memory score; the tally is his reward source. `f0b8fea`
- R1 pre-registration v1 (memory copies first) written before execution, then superseded on Ruggero's order. `03fbb53`
- Measured episode rates from three runs' timestamps (4.6–7.9 min per row at window 45). `f81fc34`
- `gen`/`iid`/`rep`/`ep` proved on rows written by `20261130-215527-p2560482`. `1339f43`
- Row writer fixed: `iid` and `rep` written, `ep` unique within a generation. `145c29a`
- Route (b) status: gen 0 present, two scored rows meet the row condition, discard note generic, 414 px is span-disagreement, key `(gen, ind, ep)`. `14e6487`
- `gen`/`ep` proved by a written row; the two pre-writer-fix rows stay as evidence. `262a6d9`
- Row writer fixed: rows carry `gen`, `ind`, `ep` (the writer could not see the loop's counter). `c47aa8e`
- Route (b) status: first two content-valid rows admissible as episode evidence; null gen/ep a writer defect proved from the log. `199386a`
- The 76-minute route (b) outage was the `d3ea20b` name collision, not the rig. `583074f`
- Fixed the `d3ea20b` regression: the local `main_screen` shadowed the helper, every episode crashed at `:1263`. `65950b6`
- Dead-run inventory with sizes and KEEP/DELETE marks. `b666297`
- Three decision forks written: death labels follow the measured actor, the 1200 px fix allowance, no fitness on a discarded row. `4d2de8f`
- Main screen decided by span against the recorded 1943 px width, not a 1200 px cut; LIMITATIONS 95-98 written. `d3ea20b`
- State banner: first valid route (b) row; newest rows lost to the 1200 px false positive. `4be1ec8`
- Critic: first measured valid row (184535, actor 155, span 329 px); rows die on the screen false positive; four LIMITATIONS owed. `24e2cc0`
- First row with a measured ACTOR line and computed validity; roles proved per-launch; acquisition retry. `e746cb4`
- Roles are per launch, not per type; `_roles()` follows the measured actor. `81afce3`
- `_p1 is not defined` fixed; identity gates the episode; one relaunch when no record answers. `3238207`
- `ident_measure` `KeyError: 'drawn'` fixed. `53526ed`
- Critic: f896dc3 crash read, identity criterion corrected to `0.494 × key_d_delta`, measurement-inside-the-window confound. `7dfb933`
- Route (b) defects from the 17:38Z read fixed (per-episode identity, computed validity, inert opponent as information). `f896dc3`
- Critic: ruling timestamps corrected to the real clock; engineer work list. `5076ef4`
- Critic: 9 of 9 route (b) rows discarded; identity line was a declaration, not a measurement. `cd713c3`
- Rows carry `actor`/`actor_line`; no fitness on acquisition failures. `45cd9a0`, `ebabacc`
- Route (b): the kill term is 0.0, not 6.0, in both places. `41806d1`
- `ACTOR` line used `log()`, a `play()` parameter only — every episode died with NameError. `91819bf`
- Roles settled on pixels: our fighter is object 244 (the record `d` moves), them is 155. `78c3c54`
- Jump probing closed: fifteen keys held 600 ms never move the animation index +0x058 out of 33..49; the walk to contact (x 1262.5) is all this build gives. LIMITATIONS 89-94. `998243e`, `477e593`, `1cd259e`
- Goal-line walk ceiling x 1262 in three processes, room 29 unchanged. `08a5f84`
- Gate yield 3 of 6 with the fixed criterion (actor answers `d`/`a`, span ≥ 150 px, room 29). `3e9de5f`
- Identity ruled on pixels; the 10:58Z observation retracted. `8772c4c`
- `14ece1d` gate criterion fixed (opponent record printed, not gated); `e5ea00f` three-consecutive dropped. `14ece1d`, `e5ea00f`

## 2026-11-29

- Interim decision: the READY-ground fix holds (0 READY lines, 240-1294 px travel) but orange never drops in a 30 s window. `8440374`
- READY-ground fix applied in `train_win.py`; fights now real. `c2303c1`
- 44-episode run committed (gen0 + part of gen1, 0 kills, 0 deaths, id term identical). `fd67076`
- L61: the READY pre-check (`train_state.py:1332`, y<300) fired on the Linux arena ground y~192. `444c7be`
- Every training episode acquired through the proved `enter_bound` envelope. `ae7e5c3`
- Liveness-gated outcome run; id-change outcome wired into `train_win.py` (L56/L57). `22a0d9c`
- PROTOCOL §8 manifest; liveness gate for the id-change outcome. `4cc2bf1`
- `parse_names` on `data.win`: names at the source, planted control fails. `aee43ad`

## 2026-11-28

- Entry gate L42-43: `in_match` needs both players, `enter_match_v2` needs an arena room. `1bc1be5`
- Entry false-positive on stage-select proved from a room sequence (L52). `2af8d39`
- ML Experiment Protocol adopted (`docs/PROTOCOL.md`), gap list, Critic plan. `731ecbf`
- Critic ruling on ROUND_STATE_MACHINE (L51). `2229a3d`
- Entry + reward adversarial read (L42-45). `30ce489`
- `train_win` uses the single `ARENA_ROOMS` definition; docstring matches the reward. `fbd2c6f`

## 2026-11-27

- Entry: multiplayer train entry via the self-contained `entry_health` gate + `enter_match_v2`. `b27e044`
- Action map: F(70) attack and G(71) jump mapped into the game; the dead `/tmp` key-file route dropped. `82baf92`
- Critic: press-map review (L25 map supported, F/G proven, anim witness refused). `09154dd`
- Critic: LIMITATIONS 25-29 (action map, reward/selection/death/identity gaps) before any >1 generation run. `3e716e4`

## 2026-11-26

- Plan 15 probes (v5g/v5h/v5i): dose fixes, refusals and re-navigation; critic refused every probe whose `dose_ok` was false.

## 2026-11-10

- One shared definition of a verified round (`tools/verified.py`); PR updates post corroborated facts only. `441c69b`, `17e6ceb`
- Independent replication on a second host; double-check protocol for memory claims. `e25e05b`
- Score address `0xd5f57c8` stopped driving the HUD on artemis (see `docs/PROVEN.md` §2). `2673b2c`

## 2026-11-07

- Control gate: read-only, proven both directions (attract screen fails, READY passes). `d9ca364`
- Next-steps plan, interface skeleton, first session transcript export. `ec134a7`

## 2026-11-06

- State interface: type@+0x88, `find_fighters`, P1/P2 proven. `a9c5374`
- P1 record proven on READY (8/8 transitions, <1.8 px): `0x191c400`, x@+0xEC. `95bc836`
- Menu entry map, verified presses, input-correlated state finder. `f1b98d3`
- Spy argument order fixed (`add`/`hold` = addr ms hex). `f2c8bbe`

## 2026-11-04

- First commit: agent drives the real game, reads memory, injects input, GA training. `a2b1b13`
