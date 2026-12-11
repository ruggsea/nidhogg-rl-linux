# Pre-league outcome manifest archive (2026-11-29)

> Moved verbatim from `docs/OUTCOME_MANIFEST.md` (`1a030a4`, 68 lines, 7 headings = 1 `#` + 6 `##` + 0 `###`, body sha256 `253913641fbef92b140f7e4e47553d16a60678a66e1c69f6f6368467a9aac003`) on 2026-12-11. Pre-league `tools/death_run.py` / `nid_state_bridge.py` / 150 px liveness gate manifest (hardcoded 244=yellow, 155=orange), superseded by `PLAN_SELFPLAY.md` (`0fb45d9` / `d625ba3`) and `league/fsm.py` (`5564d21`). Nothing was deleted.

---

# Outcome manifest — player-instance id-change death source (PROTOCOL §8)

Written 2026-11-29 for the nidhogg-pau training outcome, on the critic's 07:43Z ruling.
One page. The run folder (`results/runs/`) holds the JSONL + summary + a per-run
`manifest_death_run_<stamp>.json` emitted by `tools/death_run.py`.

## The event

| | |
|---|---|
| What a death is | a change of the game's **player-instance id** at `+0xB4`, counted **through the 0 read** the game leaves at the destroyed instant |
| P1 (us) | **yellow**, object **244** |
| P2 (them) | **orange**, object **155** |
| Tracker | `code_pau/tools/outcome_events.InstanceDeathTracker` (pure; `dropped` / `recreated` / `respawn`) |
| Watcher | `code_pau/tools/death_detector.py` finds objects 155/244 by `+0xB8`, watches `+0xB4` (id) and `+0xBC` (sprite) per tick |
| Why through the 0 read | each recreation passes through 0, so a nonzero→nonzero-only count undercounts (L55: 1 printed vs 58 real) |

The **collapse-sprite channel (`+0xBC`) is VOID and never counted** (critic 2026-11-29T06:09Z):
it stays at the creation values (orange 512, yellow 659), so "0 collapse onsets" is a dead
register, not a silent control.

## Control (idle B)

Episode 1 runs an all-idle phase (no keys) on the same entry, same watched addresses, before
its variant2 phase. The control must show **0 orange / 0 yellow transitions**. Fired: variant2;
silent: idle. Both are recorded raw.

## Liveness gate (required before a row counts)

A variant2 episode is a **row only when it passes the gate**; below the gate it is **dropped,
never recorded as 0** (I3: an inert episode must not feed a reward).

| | |
|---|---|
| Source | the bridge file `/tmp/nid_state_0.txt` (`p2_x p2_y p1_x p1_y p2_alive p1_alive`), written by `tools/nid_state_bridge.py` |
| Drivable | both `p1_x` and `p2_x` present for ≥ half the phase samples (and ≥5) |
| Motion | **P1 x-range ≥ `P1_X_RANGE_MIN = 150.0` px** over the phase |
| Live | drivable AND range ≥ 150 |

150 px is a chosen floor: P1 holding `d` for a 45 s live phase covers hundreds of px while a
static select/entry screen and read noise stay near 0. It is calibrated on the first gated run
and may be raised, never lowered to make an episode pass (recorded in DECISIONS).

## §8 run folder

| | |
|---|---|
| Command | `python ~/nf-p/code_pau/tools/death_run.py --episodes 5 --seconds 45 --idle-seconds 30` |
| Config | episodes, seconds, idle-seconds in the manifest |
| Commit | `--commit` / `NID_COMMIT`, the fork `contrib/replication-and-protocol` tip |
| Seed | `--seed` (deterministic keys; no RNG in the outcome path) |
| Data/version | game build on `pippi:~/nf-p/game`; outcome code hashes in the commit; bridge file is the live input |
| Logs | `logs/death_run_<stamp>.log` (job stdout), `results/runs/death_run_<stamp>.{jsonl,summary.json}` |
| Host | `pippi`, `~/nf-p/venv`, DISPLAY=:88 |

## Limits carried (do not close steps 02/03)

1. **Inert ambiguity** — before the gate, an inert zero was indistinguishable from a live
   no-kill zero; the gate removes inert episodes from the count but a live no-kill zero remains.
2. **Shared-reader flake** — `nidstate._all_record_xs` → `nidlinux.memory_many` intermittently
   raises `FileNotFoundError` (read loop races the spy dump write; ~1 in 3 calls). `death_run.py`
   retries the episode; the shared reader is not patched.
3. **Polarity open** — recreation happens on orange while the recipe was written for yellow to
   die; a winner is never attributed from this source.

## Verdict

Section-12 template in `DECISIONS.md`; only an independent auditor closes a result.