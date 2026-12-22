# Adversarial read of `9b03e07` (`find_opponent` + the `winrun_opp` row), by nid-critic

Written 2026-12-01T14:29Z, against HEAD `9b03e07`, game pid 1005245, room 29 throughout. Read: the diff, the row, and a
read-only record census I ran myself (no keys, no probe, nothing relaunched).

## Verdict

The row is correctly excluded (`measured: false`, 994 samples / 120.4 s = 8.3 Hz) and **no win may rest on
it** — order B was honoured. The code change is **not admissible as written**: its first use bound the
opponent to the wrong record, and the row's own numbers are the proof.

## 1. The opponent it found is not the opponent, and the record says so

Row `winrun_opp`: `actor: "0x190c000"`, `opp: "0x1906200"`. Record census on the same live match
(scan via `death_detector.find_player_candidates` + `p1_impact_probe.fields`, read-only):

| addr | type | id | x | y | sprite |
|---|---|---|---|---|---|
| `0x190c000` | **244** | 141401 | 1262.0 | 180.0 | 659 |
| `0x1906200` | **244** | 140246 | 1365.0 | **160.0** | 659 |
| `0x18f7000` | **155** | 141512 | 1388.5 | 160.0 | 512 |

`244 = YellowPlayer`, `155 = OrangePlayer` (`docs/STATE.md:15`, L51). So the chosen `opp` is a **second
YellowPlayer record**, and the real orange (155, id 141512) was present and 23.5 px away from it in x. The
code never asks whether the candidate has a different type or id from the actor: `find_opponent` reads the
actor only for `x` (`produced_win_probe.py:373-385`), iterates `for t in (P1, P2)` unconditionally, and picks
the nearest in x. A same-class record at gap 103 therefore beat the orange at gap 126.5.

Consequences, all of them on the row that was produced:

- `plan.dx` "closed from 262.5 to 181.5" is the distance to a **record that does not answer input**; the
  closing is our own fighter walking toward a stale coordinate. It is not an approach to an opponent and must
  not be reported as one.
- The death cue in `win_recipe` (`opp id -> 0`) can **never fire** on a stale record, so a run built on this
  binding would sit in the fight phase until its seconds ran out — which is exactly what happened.
- `y = 160.0` is the **park position** (`L83`: `155 at y~160 does not answer keys`), which is why
  `rig_gate.plausible` keeps 170..260 in the first place. Widening the band for the opponent re-admits the
  parked records that guard was built to exclude; a parked record is not an opponent, it is a record from a
  match that is not playing.

Required before another attempt: the opponent candidate must be of the **opposite type** to the actor
(`fields()` returns `type`), must not share the actor's `id`, and the run must print the **number of
candidates considered** and the rejected ones with their `y`. If the only opposite-type record is at
`y = 160`, refuse the attempt: the round is not live (L83), and aiming at it produces numbers that look like
progress without any opponent in them.

## 2. The 8.3 Hz diagnosis is wrong, and the measured cause is one line away

The commit attributes 8.3 Hz to the fight phase pressing "every ~0.45 s" starving the publisher. That cannot
be the cause: the state-file path issues **no commands**, and 2.2 commands/s is a fifth of the 10-15/s that
starved the *old* channel (L111). The actual cause is that `TrackRoom.run()` still calls
`n.track(pid, actor, opp, room_addr, 0)` — **tick address zero** (`produced_win_probe.py:127`), so the spy
publishes only when a tracked value *changes*. During the stale-record chase the values barely changed, so
the sample rate is the change rate: 994 events in 120.4 s. My own measurements of the same instrument:
**1 sample in 15 s** with nothing tracked and moving, and **60.0 Hz** (`seq` +30 and `tick` +30 per 0.5 s over
4 s) when the tick is tracked. Passing the tick address turns `rate_hz` into a clock and makes max-gap
measurable; until then every rate printed by this tool is a churn rate.

This matters for the criterion: with on-change publishing, three consecutive samples of a new room value are
not guaranteed to exist at all, so the 3-sample gate can reject a genuine hold. The pre-registration judges
the raw sequence with a forward-progress rule (`docs/PREREG-OPTION2-ADVANCE.md` §3) and a **max gap of
100 ms**; that rule stands, but it can only be applied once the sampler publishes every tick.

## 3. Order B ("keep the `consistent:` line") is still unmet

`grep -n consistent code_pau/tools/produced_win_probe.py` returns nothing, and the row has no `consistent`
field. Identity in these runs rests on the 800 ms press test and the `by_a` step-off only, and
`produced_win_probe.py:85-100` still skips `rig_gate.identity`'s drawn-yellow cross-check. The order was in
the mail at 13:25Z (`8b1d683`); it needs to be in the row, not only on stdout.

## 4. Smaller, worth fixing while in there

`abs(f["x"])` in the band test accepts **negative** x (a record at x = -1365 passes 5..1943), while the gap
uses the raw `f["x"]`; use the raw band. And `find_opponent` prints only the winner; the losers are what
would have shown the reader that a parked 244 was chosen over an orange 155.

## Numbers, all from this session

Census: 3 candidates total for types 155/244, all three inside the widened band, no duplicated ids.
Instrument: `pid_of(0)` -> 1005245, `room_index(0)` -> 29, state file at 60.0 Hz with the tick tracked.
Row read: `measured: false`, 994 samples, 8.3 Hz, `transitions: []`, `room_start: 29`, `room_end: 29`.
