# PREREG — interim-loop reward check archive (2026-12-02)

> Moved verbatim from `docs/PREREG-INTERIM-REWARD-CHECK.md` (`1a030a4`, 90 lines, 8 headings = 1 `#` + 7 `##` + 0 `###`, body sha256 `02ce13adb23605f80b38f8c422947bf8264c8ff433af243103970f669d0e724f`) on 2026-12-11. Pre-league Dec-2 `train_win.py` READY-screen tally bar reward check and `room-as-p1` addendum, superseded by `PLAN_SELFPLAY.md` (`0fb45d9` / `d625ba3`) and `DECISIONS.md` (`e5b0d2f`). Nothing was deleted.

---

# Pre-registration: the interim-loop reward check (nid-critic), frozen 2026-12-02T20:5xZ

Ruggero, 2026-12-02 21:35 Vienna: **"try to have some functional training by tonight"**. Supervisor's
definition: ≥50 rounds logged, each with a reward, policy updating, by 23:30 Vienna, then overnight. Pau's
`docs/PLAN_memory_remaining.md` §0/§5 gives the interim loop its three interfaces: **who** = identity by input
at each round start, **when** = the winner/READY screen from a frame, **what happened** = tally bars on the
READY screen, delta per round.

**Before the learning curve counts as evidence, the reward source is checked by hand on 5 rounds: the screen
against the reward the log records for the same round.** This file is the criterion, written before any number
exists.

## The unit and the sources

- A **round** is one game round in a multiplayer match entered through `nidstate.enter_match_v2` (Pau's route).
  The standing rule forbids the TRAINING / `run_entry` / `train_state._try_entry` path.
- **Screen sources**, in this order: (a) the **tally bars on the READY/winner screen** — Pau's §0 row 3,
  "count tally bars on the READY screen; delta per round"; (b) the **room index** (arena → next room), the
  fallback the code already carries (`train_win.room_change_round`), for a round whose end is read from the
  room change instead of a frame.
- **Logged source:** per round the loop must write `round_index, t_start, t_end, reward, reward_source`
  (a string naming the function or field), `tally_before, tally_after, room_before, room_after,
  frame_before, frame_after`. A reward whose source is not named in the row cannot be checked, and that round
  does not count toward the 50.

## The 5 rounds

The first five rounds after the loop starts that have a frame file for the boundary the reward claims, plus the
row fields above. If the first five lack frames, the check takes the first five that have them, and I state the
offset from the curve's start. I pick them myself; the engineer does not choose which rounds I check.

## Match rule, per round — all four must hold

1. **Boundary.** The frame shows the boundary the reward claims: a winner/READY screen for a tally reward, or a
   different room for a room-delta reward.
2. **Tally.** The number of yellow tally marks I count in that frame equals `tally_after` (and the orange count
   likewise), and `tally_after - tally_before` has the sign the reward claims.
3. **Reward.** `reward` equals the delta the screen implies, under the loop's own stated convention for sign and
   weight; where the reward is a weighted sum, I read the code line that composes it and quote it with
   file:line.
4. **No double-count.** Two consecutive checked rounds do not claim the same boundary, and `t_end[k]` is within
   5 s of `t_start[k+1]`.

## What a failure means

A round failing any rule is reported with file:line and the frame path, in the mail and in
`docs/REWARD_CHECK.md`. The curve does not count as evidence until the source is fixed and five rounds pass.
**Three rounds failing the same rule means the source is not usable tonight**; that is stated plainly, and only
then is a different source proposed. A curve whose rewards do not match the screen is not a curve.

## What I will not accept as the round reward

- Shaping terms (proximity, span, territory) presented as the round outcome. Shaping is fine for the policy;
  the round reward must be the outcome term.
- `fitness` alone (L74: no BEST, no policy comparison, no improvement claim from shaping-only fitness).
- A value the loop wrote itself and read back, which is the thing under test.

## Standing notes for this deliverable

- The **who** step must not use `nidstate.find_players_by_input` on this build: three calls returned records
  with type word `0xFFFFFFFF` and ids in the billions (L125). The census press test (`round_live` /
  `resolve_pair`) is the identity step that works here.
- R2 counted rows continue alongside and do not gate this; I judge each with `tools/critic_judge.py`, three
  void rows to one attempt (§9).
- No new probes outside this path (Ruggero, 2026-12-02).

## Addendum 1, 2026-12-02T22:15Z — the room-as-p1 fallback can carry the reward, not the policy state

Frozen before any round of tonight's loop exists (the loop is still blocked; the engineer is changing
`read_state` to fall back to direct room-as-p1 reads). Two rules, both from measurements already in the R2 rows:

**A1.1 Every round row must name its anchor and whether the fighter fields are real.** The row carries
`anchor` (`type-pair` | `census-press` | `room-as-p1` | `score-only`) and `p1_fields_valid` (are the `p1_x/p1_y`
in the state source actual fighter coordinates?). Measured in `runs.jsonl`: rows 27, 28 and 31 all read
`anchor: room-as-p1, p1_fields_valid: false, measured: true` — the state file was publishing room and tick
while its fighter fields were not fighter coordinates. Row 33 (`anchor: score-only`, `p1_fields_valid: true`)
carried the fighter separately because the recipe found it by key press.

**A1.2 A room-as-p1 anchor may carry the round reward and the round boundary, never the control state.** With
that anchor the reward can still be the outcome term (room index delta, or the tally on the READY screen) and
the round is counted for "rounds per hour, reward per round". It cannot support "the policy is learning to play
the game", because the x/y the policy steers by are not the fighters' positions. A round whose control state
comes from a room-as-p1 anchor is logged as `state_source: room-as-p1 (not a fighter position)` and the curve is
labelled accordingly. Making the game-state claim waits for the identity to be the census press test with valid
fighter coordinates.

**A1.3 Identity source is a pass/fail field, not a note.** The row must record how the pair was found. If it
names `nidstate.find_players_by_input`, the round **fails rule 0** and I refuse it: on this build that function
returns type word `0xFFFFFFFF` records with ids in the billions (L125). The census press test (`round_live`,
`resolve_pair`) is the identity that works here.
