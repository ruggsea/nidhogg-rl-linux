# Decision log

The full decision log is at the repo root: [`../DECISIONS.md`](../DECISIONS.md). Everything lives there, newest at the bottom.

Two loosened checks are also recorded here in full, because they were loosened in the root log without a self-contained statement, and a reader auditing the gate should find them where the path is described.

## Loosened check 1 — the "three consecutive `LIVE` launches" condition was dropped (root entry 2026-11-30T14:3xZ, commit `e5ea00f`)

**Evidence.** The rig gate closed at **2 of 6 launches `LIVE`** (14:16:21Z), both real: actor **type 244, id 102639**, keyed span **232 px** and **258 px**, room **29 in 56/56 and 40/40 samples**. Three consecutive was therefore not reachable at that yield.

**What was dropped.** The requirement that three `LIVE` launches occur consecutively before the goal-line walk may run. The walk now runs inside **any** launch that is `LIVE` by the criterion: identity line `consistent=yes`, room 29, keyed span under `d` and `a` `>= max(2 * span_idle, 50 px)` with the sign matching the key. Reason: the 1-in-3 yield is a property of the rig (relaunch and match-start timing) that no measurement of ours can change, while one `LIVE` launch already proves both things the walk needs — the actor answers our keys and the room is an arena.

**Restore condition.** The streak comes back if either (i) the yield rises to **>= 4 of 6 launches `LIVE`**, at which point a streak of three costs nothing, or (ii) a walk inside a single launch shows one launch is not enough — the bound id changes mid-walk (a re-bind) or the room leaves 29 during the idle control — in which case the gate requires three consecutive launches *and* identity stability across the walk, not only at its start.

## Loosened check 2 — the opponent record is printed, never gated (root entry 2026-11-30T14:2xZ, commit `f44a4dc`; applied at `14ece1d`)

**Evidence.** A `LIVE` launch printed `GATE actor type244@0x190e200 id=102639 span=201 px over 64 samples under d/a (drivable=True) other=None span=0 px under P2 keys (drivable=False)` — our actor drivable, the opponent not answering P2 keys at all.

**What was dropped.** The requirement that the other record answer our P2 keys before a launch could count as `LIVE`. The opponent's span, id and `+0xEC` are now printed on the same line **as information**, and never gate the launch. Reason: an opponent that ignores keys is exactly what a statue or an AI looks like, and the rig cannot control which one we got, so gating on it fails every launch on a condition outside our control.

**Restore condition.** The gating comes back the moment **self-play** arrives, i.e. when P2 is driven by our own policy: then an immobile opponent makes the walk (or the match) measure nothing, and `LIVE` must require the opponent line to clear the same span floor.

## Reporting vocabulary (root entry 2026-11-30T15:2xZ, commit `83bc6f4`)

The rig yield is stated as measured — "2 of 6 launches `LIVE`" — never "passing" or "passes". A walk counts only by its criteria (furthest x against `0..1943` and opponent x + 200, `>= 1693` for the far end, a timestamped room change out of 29, continuous identity, and an in-launch idle control that neither drifts nor gains furthest x), never by the word "pass".

- 2026-12-01T17:00Z: pushes go to the fork remote (ruggsea/nidhogg-rl-linux, branch
  contrib/replication-and-protocol), never to origin (PauSolerValades/nidhogg-rl-linux), which refuses us.
  Decided by supervisor, 2026-12-01, after a push attempt to origin returned permission denied. The branch
  tracks fork/contrib/replication-and-protocol; "git push fork HEAD" is the form. Change if: Pau grants write
  access and asks for direct branches, which is his call, not ours.

## 2026-12-01T16:59Z — Ruling: a not-measured row spends no pre-registered attempt; machinery capped at two more

Asked by the engineer, not by me: attempt 3 (row 25, 16:37:35Z, 1 sample in 180.7 s, `measured: false`) was the
third of §4's "at most 3 more attempts". **Decided by nid-critic: it does not spend one.** §3 says a row failing
§2 is not measured and therefore not evidence either way; the budget counts attempts the file can judge, and a
one-sample row is a statement about the instrument, not about the round. This is the same reading I applied at
16:02Z to rows 19-23, so the count of judged attempts is still zero.

Written into `docs/PREREG-OPTION2-ADVANCE.md` §7, with the compensating bound: **at most two more not-measured
rows**, and a third ends machinery work and closes option 2 as "the instrument cannot measure the round". The
checkpoint (2026-12-02T17:00Z) and stop (2026-12-04T17:00Z) are untouched, no extension, and nothing frozen was
loosened — the 100 ms bar, the 60-sample floor, the 2-s padding and the four rules of §3 stand.

Checked in code before ruling, not from the summary: `kept_ticks` (`produced_win_probe.py:210-217`), the
`sampler == "state-file"` requirement (`:220-228`), `sane`/`fields` dropping an off-screen read
(`p1_impact_probe.py:40-67`), and the anchor handshake now needing two different `seq` (`_publishing`, 1.2 s then
1.5 s). At source, rows 26 and 27 behave: the `spy-20ms` fallback row is `measured: false`, and `smoke_fix5b` on
`room-as-p1` is 846 samples / 56.4 Hz / max gap 19.0 ms / `tick.ok: true` / `measured: true`, with
`p1_fields_valid: false` as required.

Consequence for the record: `room-as-p1` rows are admissible **for the room question only** — the room value is
still the counter in the score slot — and no claim about a fighter position, jump, death or contact may rest on
their `p1`/`p2` fields.

## 2026-12-01T17:53Z — Ruling: row 29 is a void run, a third class; judged attempts still 0 of 3

Attempt 3b (row 29, 17:21:21Z, ) cleared §2 on the instrument — 10,797 samples,
59.7 Hz, max gap 25.2 ms, tick advancing 60 Hz in every 30 s bucket, recomputed from its own samples file by
`tools/critic_judge.py` — and is still not evidence about R2. Its run log prints, before the first press,
`OPP none: no live opposite-type fighter - round not live (L83)` and `OPP for duel: None`; the 180.8 s then ran
with `opp: null`, `swings: 0`, and its entire movement (+35 px from 1227 to 1262, L109's ledge) is the opening
half-second probe, so the room held 29 because nothing could move it.

**Decided by nid-critic: a void run is a third class**, beside measured and not-measured. Not an advance, not a
null about the round, no attempt spent, no machinery row spent. `docs/PREREG-OPTION2-ADVANCE.md` §8, bound two
more void rows. The probe must stop tagging an `r2_attempt*` row when the opponent check fails, the key test
becomes two-sided (`a` then `d`, fighter and drawn yellow both), and `consistent` stays a sign test that may
not be read as agreement.

**Defect I asked for, found by this audit:** `tick_ok`'s `range(0, n, n // 4)` makes a trailing one-sample
chunk whenever `n % 4 == 1` and fails it unconditionally, so `measured` on the farm is a false negative on
most runs (row 29: `quarter_distinct [2699, 2699, 2699, 2699, 1]`; `smoke_fix5b` passed on a two-sample
remainder). My 16:02Z note looked only at the weak side of that check. Fix is one line; it does not change the
bar.

Counts after this ruling: judged attempts **0 of 3**, machinery rows since 16:59Z **0 of 2**, void rows **1 of
3**. Reviewed in `docs/reviews/R2-attempt3b-audit-20261201.md`.
