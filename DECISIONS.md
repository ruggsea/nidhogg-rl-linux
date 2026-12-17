# DECISIONS

Dated forks. Format: **Chosen / Alternatives / Why / Decided by / Change if / Evidence**.

> **Pre-2026-12-06 archive:** entries from 2026-11-26 through 2026-12-05 (4561 lines, 205 `##` entries, body sha256 `23c7677b5937fabdb974449cd73da4f226e504a9118cc83dd5d9be85c0ba46c2`) were moved verbatim to `docs/history/DECISIONS-2026-12-05-and-earlier.md` (original `DECISIONS.md` at `1a90758`: 5395 lines, 231 `##` entries, sha256 `17c4e09f831c1f300c14d3bc867486e6927e99779553ddad4806488c7c5dfb9a`). This file keeps 2026-12-06 onward (26 `##` entries, body sha256 `fb83df72eb2b735c0882f6c9c7329eb9a0ba13611f4a110498c0235026050121`).

---

## 2026-12-06T14:2xZ — Cleanup item 1 **re-blocked, not closed**: the stuck decision is one rule, two relaunch triggers still bypass it

Judged at the artefact on pippi (read-only), against the 2026-12-03T01:25Z decision's own change-if: *"the four remaining
relaunch triggers are retired so that `entry_health.stuck` is the only decision."* Half of it holds and half does not.

**Landed:** `train_win.py:2123` decides stuck by calling the one rule (`_verdict, _why = _eh.stuck(mgr.iid)`), and the
inline 60 s timer the decision retired is gone (grep for the timer pattern: no hits in `train_win.py`).

**Still holding it open, two live triggers that relaunch without asking `stuck`:**
`tools/room_sequence_proof.py:79` (`enter_bound` runs `eh.relaunch(iid)` on attempt 0 as a one-relaunch retry policy) and
`train_win.py:1005` (`relaunch_cap("acquire: exception in the entry path")`, capped at 3 by `NID_RELAUNCH_CAP`). The other
two of the four named sites now *implement* the one rule (`tools/entry_health.py:322/:340` print `RELAUNCH stuck … judged=`
then stop the instance), so they are not decisions. `has_players` survives only inside `InstanceManager`/`train_state.py`,
the TRAINING path shed on 2026-11-28, not as a versus-path relaunch trigger.

**Why nobody closed it:** the 12-03T06:50Z entry recorded "landed in `41f7872` and is not closed" and the same session
moved to cleanup item 2 that morning; item 1 never got a closing pass.

**Change if:** the `enter_bound` retry and the exception relaunch both route through `entry_health.stuck` (or the decision
is amended to say a bounded enter-retry and a capped exception relaunch are not "stuck decisions"). Then item 1 closes.

## 2026-12-06T15:1xZ — Ruling: an id mismatch makes `read_state` return None, the state file stops carrying positions, and the fix is proved by one per-episode line

Decided by **nid-critic**, from the code at source on pippi (`code_pau/train_win.py` md5 `78ec6a88`, the file that
wrote the 43 rows of `20261206-100210-p1965773`). Asked by the orchestrator 15:10Z as the decision the engineer waits on.

**What `read_state` must do when the device id mismatches.** Today the mismatch is handled on one route only. The push
sample is id-guarded (`:542` `_aid_row = _MEASURED_ACTOR["id"]`, `:549-563`): a sample whose `me_id` is not the measured
actor is dropped, with a line that prints once per distinct pair for the life of the process (`_FS_ID_MISMATCH`, `:557`).
Then `:575` takes `_fs.read_direct(iid)` with **no id check at all**, and `:588` falls through to `_census_pair` — the
"exactly two plausible instances" rule, which is a different rule, not a second opinion of the same one. So a channel that
mismatched is replaced by a channel that never had to say who it was, at 1.4 s per sample (5-8 samples per 45 s window),
and the row that results is labelled `invalid:not-live`: a verdict about the game produced by a failure of the reader.

Ruling: the id condition gates **every** route, and when a measured actor id exists and no route produces a sample
carrying it, `read_state` returns **None with reason `id_mismatch`**. It does not substitute a reader. The census stays
reachable only when no actor id is measured in the episode (`_MEASURED_ACTOR is None`), which is the case it was built for
(`:519` docstring: the census decides by type word plus floor band, and the press test decides which record our keys drive).

**Delete the state file as a position source; do not keep it behind a condition** (`/tmp/nid_state_{iid}.txt`, read at
`:448` in `read_state` and again at `:857`). It cannot satisfy the rule above under any condition: it publishes six floats
and no ids, and its role convention (p1=155 ours, p2=244 theirs) is exactly the convention the press test contradicted on
2026-12-02, when the file called 155 ours and the measured actor was 244 — the defect that made every row
`invalid:actor-attribution` that night. A channel that cannot name who it is describing cannot prove it describes our
fighter. Keep the read for what it does carry — room, flags, a witness line once per episode — and never return its
`me_x`/`them_x`.

**The one observable.** One exact line, once per episode, printed beside the sample reader:

```
READER iid=0 measured_id=104004 src=push accepted=118/120 mismatch=2 census=0
```

Target 2 is then re-measured on the next ten rows **over rows that print `census=0`**. A row that prints `census>0` while
a measured id exists is `invalid:reader-id-mismatch` — a reader defect — and may never be counted as `invalid:not-live`.

**The yellow numbers are two causes, and only one is about which fighter it is.** In the same press comparison on row
`g0i1r2`: the record moved +18 (`span_d 18.0`), the reverse press moved it −15 (`span_a 15.0`), and it moved 0.0 while
idle (`span_idle 0.0`). A record that answers both directions and does not drift is a record our keys drive, so the +18 is
not in doubt. `predicted_yellow_delta` is arithmetic: `pred = WORLD_TO_SCREEN * kd` (`:1262` scale 0.494, `:1376`), with no
camera term — it cannot agree while the camera scrolls, and the code's own note at `:1296` records the clamped case where
drawn and record did agree, 18.0 and 18.0. The drawn −9 (`pressed["drawn yellow xc"]`) is the other question: which sprite
the yellow centroid followed. **So: they are not the same cause.** `consistent=False` cannot separate "wrong fighter" from
"camera", and the 7 `invalid:actor-attribution` rows are failed on a test that cannot fail correctly.

The number that separates them is missing and is one line of work: store the **reverse-press** drawn delta beside the
forward one (`drawn_yellow_delta_2` from the same comparison that already computes `span_a`). If it flips sign with the key
at a different scale, the cause is camera/scale; if it does not flip, the sprite is not ours. `hold2_px`/`pulse2_px` are
`None` on that row, so the dose arm never ran there and says nothing about this.

**Change if:** a run shows the census producing samples that both name the measured actor and keep the window live when
both id-checked routes return None (then the census is a third opinion worth keeping); or the reverse-press drawn delta
flips sign with the key, in which case the actor-attribution verdicts are withdrawn as a camera artefact.

## 2026-12-06T16:1xZ — Target 2 is **not yet measurable**

**RETIRED 2026-12-06 (record only, superseded the same day):** the verdict line of this entry was overtaken within the hour by ten post-fix rows — replaced by `addff16` (2 of the first ten `valid:live`, target 2 failed) and by `c53f886` (4 of 19). Its measurements (which file each process loaded, the `READER` line count of zero) stand as the record of that moment and are not withdrawn.: the reader fix has written no row, and the deployed test still refuses check 1

Decided by **nid-critic**, judged on rows at source on pippi, not on any report.

**Ten rows exist and none of them is the fixed reader's.** `pau86/results/runs/20261206-133544-p2425467` holds exactly
ten rows: **`valid:live` 3** (`g0i0r3` path 164.0 px, `g0i1r3` 778.0, `g1i0r3` 365.0), `invalid:not-live` 4, and
`invalid:actor-attribution` 3. They cannot count as a measurement of the fix for two independent reasons:

1. **The ruling's part was never landed.** `code_pau/train_win.py` is md5 `78ec6a88`, mtime **2026-12-06T02:26:54Z** —
   the same file that wrote the 43-row dir, untouched since before the ruling, and `grep -r "READER iid=" pau86/logs`
   finds **nothing**. There is no per-episode reader line to read, and the census substitution (`:575`, `:588`) is
   exactly as it was.
2. **The reader they did use is no longer on disk.** `code_pau/tools/identity.py` was rewritten at **13:36:39Z**, while
   the trainer that wrote these rows (pid 2425467, started 13:35:44Z, still the same pid) imports it once at module load
   (`train_win.py:35` `from tools import identity as _ident`), i.e. **55 s before** the rewrite. The rows carry the
   pre-13:36 file's behaviour; the current file has written zero rows.

So: **3/10 on the pre-fix reader** (the same count as the last complete set — no change), and **no verdict on target 2**
because the fixed reader has no rows. Ten rows that predate the fix are not a small sample of the fix; they are not a
sample of it at all.

**The deployed test still refuses check 1**, run just now (`cd ~/nf-p/code_pau && python3 ../scripts/identity_live.py 0`,
game pid 2589162, room 29):

```
   rec 0x18d6200 id 105983: PLAUSIBLE  (typ=0x9b spr=512 facing=1.0 x=1566 y=160)
   rec 0x18fb200 id 105403: unreadable (no fields this attempt)
   rec 0x18d5800 id 103158: PLAUSIBLE  (typ=0xf4 spr=659 facing=1.0 x=975 y=160)
   rec 0x1901400 id 102698: unreadable (no fields this attempt)
   rec 0x190c600 id 105584: PLAUSIBLE  (typ=0xf4 spr=659 facing=1.0 x=1262 y=192)
   identity: no instance list holds two of the census's fighters (5 seed(s) tried, 5 unresolved)
AssertionError: the engine list did not select exactly two of the census's fighters
```

Two of five records are **"unreadable (no fields this attempt)"** — the flapping read first measured at `c1f8132`
(`fields_of` reading 0x80 at `rec+0x80` instead of 0x200 at `rec`) is still the defect, and it now fails in a different
place: the walk never sees both fighters, so the pair cannot be selected. Check 1's failure is therefore still a read
defect, not a claim about the game.

**Cleanup item of this round: item 4's leftover sentence is stale and executing it would break entry.** The list
(`docs/STATE.md` item 4) says root `spy/nidspy.so` is a "16 KB tracked binary, junk nothing loads". Measured now: **no
tracked `spy/nidspy.so` exists at all**; the tracked binary is `code_pau/spy/nidspy.so` (**197,880 B**, md5
`f904075124c44f4614c7e06c1b095abf`, mtime 02:26:54Z — built in the same second as `train_win.py`), and it is the
`LD_PRELOAD` mapped into the running game (`/proc/2589162/maps` -> `/home/ruggsea/nf-p/code_pau/spy/nidspy.so`). Deleting
it stops the spy. What actually remains of the leftover is the **divergent duplicate source**: root `spy/nidspy.c` 4,627 B
(md5 `80de96f9`) against `code_pau/spy/nidspy.c` 5,037 B (md5 `1b116b1a`), and the built `.so` comes from the latter.
Corrected in `docs/STATE.md`; the duplicate source is named there as the remaining 5-minute chore (a source decision, not
a deletion of the preload).

**Change if:** `train_win.py` gains the `READER` line and the ten rows written after it are the fixed reader's — then
target 2 is judged on those ten and on `identity_live.py 0` run against the same game.

## 2026-12-06T16:3xZ — The fix is deployed, the loop is up, and it has written **0 rows**

**RETIRED 2026-12-06 (record only):** "0 rows, so not measurable" was overtaken the same evening — replaced by `addff16` (2/10, a failure) and `c53f886` (4/19, 4/10 on the newest ten). The process-start-time and md5 checks in this entry are what made the later count trustworthy and are kept.: target 2 stays not measurable

- **Deployed = the fix, verified at the artefact.** pippi `code_pau/train_win.py` md5 `8f35f0c6a013896540d824a9e0197bd6`, 217,043 B, mtime 14:50:33Z = byte-identical to `c487258:code_pau/train_win.py` (`git show c487258:code_pau/train_win.py | md5` = same).
- **Loop up and writing nothing yet.** trainer pid 2790374 launched 16:23:08Z (`soak_loop_20261206-162308.log`), run dir `20261206-162313-p2790374`, **0 rows at 16:29Z**. `grep -c "READER iid="` on the new log = 0 because no episode has completed, so the per-episode reader line cannot be checked yet.
- **The old reader's last ten (dir `20261206-133544-p2425467`, now 17 rows): `valid:live` 2/10**, `invalid:not-live` 6, `invalid:actor-attribution` 2. Context only — that dir was written by the pre-fix trainer (pid 2425467, launched 13:35:44Z, loaded `train_win.py` `78ec6a88` at import).
- **`identity_live.py 0` with the fix deployed: rc=1, check 1 still refuses.** Game pid 2790489: 3 of 4 census records PLAUSIBLE, 1 "unreadable (no fields this attempt)", then `no instance list holds two of the census's fighters (4 seeds, 3 unresolved)`. Expected: `c487258` changed the `read_state` gate, not `identity.py`'s `fields_of` read (the 0x200-at-`rec` fix from `c1f8132` is still unapplied), so check 1 fails on the read, not on the gate.

**Verdict: not yet measurable — 0 of the ten rows the fix needs exist.** Judge on the first ten rows written by pid 2790374 or its successor, plus one `READER iid=… census=` line each, plus `identity_live.py 0` against the game those rows came from.

## 2026-12-06T18:1xZ — Check 1 passes **4/4** on the deployed fix

**RETIRED 2026-12-06 (record only, one claim of it):** "target 2 has 3 rows, not judgeable yet" was replaced by `addff16` (2/10 on the first ten fixed-reader rows). The check-1 result (4/4 by the census-press fallback), the process audit and the `READER` shape are the live record and stand., every live process runs it, and target 2 has **3 rows**: not judgeable yet

**(1) `identity_live.py 0` → rc=0, all four claims.** Game pid 3019285 (started 18:03:18Z), run at 18:08Z:

```
1) census -> type -> head -> walk
   identity: census pair (one of 2 moved on 'd' (deltas [0.0, 22.0]))
   object def None -> head None; 0 instance(s) in the chain
   the two: 0x190e000(id=0x190ef,x=1284,y=160), 0x1909600(id=0x1912c,x=1566,y=160)
2) the pair is two distinct records
3) liveness: the walk is not a stale copy — attempt 1: movers ['0x190e000'] deltas [29.0, 0.0]
4) survives a round transition with ZERO identification presses — after the round: 2 instances, ids ['0x190ef', '0x1912c']
A: PASS — identity comes from the list, not from key presses
```

**The honest caveat:** claim 1 passes by the **census-press fallback** added in `d35447c`, not by the list route —
`object def None -> head None; 0 instance(s) in the chain` for the record type it started from. The pair was
distinguished by pressing 'd' on the two census records, and claims 3 and 4 then held on that pair. So the step's
criterion is met as the script states it, while the instance-list route is still empty for that type; the next
improvement, if wanted, is finding the type whose chain is non-empty, not another gate on `read_state`.

**(2) Every live process runs the post-fix file, verified at start time and hash.** One trainer only: pid 2999602,
start **17:53:44Z**, i.e. after `code_pau/tools/identity.py` (mtime 17:52:09Z, md5 `f0e3edf188d8ee178aa57becfe78e59b`
= `d35447c:code_pau/tools/identity.py`) and after `code_pau/scripts/identity_live.py` (17:50:47Z, md5 `04e2a117…` =
the `d35447c` blob). `train_win.py` is `8f35f0c6` = `c487258`. The 17 rows in `20261206-162313-p2790374` and the 17 in
`20261206-133544-p2425467` are pre-fix and stay pre-fix; nothing live predates the fix.

**(3) Target 2: 3 rows exist, so I judge nothing.** `20261206-175345-p2999602` at 18:10Z: **`valid:live` 1**
(`g0i0r1` path 240.0 px), `invalid:not-live` 2 — `g0i0r0` path 101.0 px below the 150 px floor (range 849.0) and
`g0i0r2` 25.0 px below it. Both invalid rows are **movement below the travel floor, not reader failures**: every row
has `actor_ok True`, and the three `READER` lines are the ruling's shape —
`READER iid=0 measured_id=103864 src=push accepted=1133/1135 mismatch=0 census=0`,
`… 102639 … 2107/2107 mismatch=0 census=0`, `… 2148/2148 mismatch=0 census=0`: one per episode, `census=0` throughout,
`mismatch=0`.

**One thing I did that costs a row:** claim 4 of `identity_live` forfeits the driven instance's round, so the trainer
lost one episode at 18:08Z. Its rows after that point may show one short/forfeit episode; that is mine, not a defect.

## 2026-12-06T18:3xZ — Target 2 judged on the first ten post-fix rows: **FAILS, 2/10** (`valid:live`)

Run `pau86/results/runs/20261206-175345-p2999602` (trainer pid 2999602, started 17:53:44Z, alive and writing;
ten rows at 18:30:14Z). Validity: **`valid:live` 2**, `invalid:not-live` 8. Every row carries exactly one reader
line, and `census=0` in all ten, so the ruling's observable holds; the question is what it says.

| row | validity | path_px | reader line |
|---|---|---|---|
| `g0i0r0` | not-live | 101.0 | `src=push accepted=1133/1137 mismatch=0` |
| `g0i0r1` | **live** | 240.0 | `src=push accepted=2109/2109 mismatch=0` |
| `g0i0r2` | not-live | 25.0 | `src=push accepted=2150/2150 mismatch=0` |
| `g0i1r1` | **live** | 587.0 | `src=push accepted=2199/2199 mismatch=0` |
| `g0i1r2` | not-live | none | `src=None accepted=0/15 mismatch=0` |
| `g1i0r1` | not-live | 54.0 | `src=push accepted=311/315 mismatch=0` |
| `g1i0r2` | not-live | 408.0 | `src=push accepted=787/793 mismatch=0` |
| `g1i1r0` | not-live | 54.0 | `src=push accepted=2133/2133 mismatch=0` |
| `g1i1r1` | not-live | none | `src=None accepted=0/622 mismatch=1244` |
| `g1i1r2` | not-live | none | `src=None accepted=0/624 mismatch=1248` |

**Three reasons, and only the first is the game being quiet.** (a) *Movement below the floor with the actor
consistent* — `g0i0r0` 101.0 px, `g0i0r2` 25.0 px, `g1i1r0` 54.0 px against the 150 px floor; those rows are honest
no-movement episodes. (b) *Two ids disagree inside a produced pair* — `g1i0r1` probe id 102776 vs press-measured 102773
(path 54.0 px, also below the floor) and `g1i0r2` probe 103804 vs press 103798 with **path 408.0 px above the floor**,
which does not count because the movement cannot be attributed to the actor. (c) *The reader produced nothing three
times*, and this is the new, honest class: `g0i1r2` had 15 samples in the window and accepted 0; `g1i1r1` accepted
**0 of 622 with 1244 refusals**; `g1i1r2` 0 of 624 with 1248 — the id gate is refusing every sample because the
measured id (103816, 103822) never appears in what the route carries, which before `c487258` was silently substituted.

So target 2 is **not met: 2 of the 10 required 5**, three rows short. The next fix is class (c) — **the id the route
carries against the press-measured id** for those episodes (and class (b)'s probe/press disagreement, same family),
not the travel floor, which accounts for only three of the eight.

**Change if:** ten further rows bring class (c) and (b) to zero; then the count is a measurement of the reader rather
than of the id plumbing.

## 2026-12-06T18:5xZ — The floor is not what costs target 2: moving 150 px to 100 px, or removing it, leaves `valid:live` unchanged

Written after the addff16 failure (2 of the first ten). **Target 2 is not met and nothing here says it is.** This entry
records the fork the failure opens: three of the eight invalid rows are close to the bar rather than broken, so someone
will ask whether the bar is the problem. It is not, and the arithmetic says so.

The label is `train_win.py:1830 row_validity()` fed by `_live` at `:2622`:
`live = actor_ok and n_valid >= 20 and path_px >= P1_X_RANGE_MIN (150.0)`, then `no_match` downgrades a live row to
`invalid:no-match`. Applying that recorded formula to the recorded rows:

**RETIRED 2026-12-06: the floor arithmetic in this table (first ten rows) is replaced by `add3086`, computed on the 19 rows of `20261206-185128-p3140389` — same conclusion, better sample, and it adds the `no_match` correction. The per-row reason table below stands and is the record of the 2/10 verdict.**

| floor | `valid:live` | `invalid:not-live` | `invalid:no-match` |
|---|---|---|---|
| **150.0 px (registered, current)** | **2** | 7 | 1 |
| 100.0 px | **2** | 6 | 2 |
| no floor (`path >= 0`) | **2** | 4 | 4 |

Over the first ten rows. (The dir now holds twelve and the same table gives 3 / 2 / 3 at the three floors — the two new
rows are `g1i0r3` live at 246.0 px and `g1i1r3` 101.0 px `no_match`, so the verdict is unchanged.)

**Under a 100 px floor exactly one row crosses: `g0i0r0`, 101.0 px, actor consistent, `n_valid` 1116. It does not
become `valid:live` — the episode carries `no_match: True`, so the label becomes `invalid:no-match`.** `g0i0r2` (25.0 px)
and `g1i1r0` (54.0 px) stay under 100. Remove the floor entirely and the same three rows go from `invalid:not-live` to
`invalid:no-match`; the count of `valid:live` does not move.

So a floor change relabels up to three rows and **buys zero rows toward the target**. Reaching five would take a second
definition change on top — counting episodes that ended without a match-level outcome (`no_match`) as live — which is
the opposite of measuring: those rows have no match outcome to be live for.

**Moving a registered floor (`P1_X_RANGE_MIN = 150.0`) is Ruggero's decision, not the team's and not mine**, and this
arithmetic is the argument to take to him if it is raised at all: on the evidence of these rows it changes no count.

**The other two causes are reader questions and stay separate from the floor.**
- *probe/press id disagreement*: `g1i0r1` (probe 102776 vs press 102773, 54.0 px) and `g1i0r2` (probe 103804 vs press
  103798, **408.0 px above the floor but unattributed**). No floor change touches these; `actor_ok` is False, so they are
  not live at any floor.
- *the id gate refusing every sample*: `g0i1r2` (0 of 15 samples), `g1i1r1` (0 of 622 accepted, 1244 refusals),
  `g1i1r2` (0 of 624, 1248). This is the class being fixed — the measured id never appears in what the route carries —
  and with no path at all it is unaffected by any floor.

**The eight invalid rows, one reason each** (rows of `20261206-175345-p2999602`, first ten, labels as recorded):

| row | path_px | actor_ok | `no_match` | the one reason it is invalid |
|---|---|---|---|---|
| `g0i0r0` | 101.0 | True | True | movement under the 150 px floor (and `no_match` behind it) |
| `g0i0r2` | 25.0 | True | True | movement under the floor (25.0 px) |
| `g0i1r2` | none | none | True | reader returned nothing: `src=None accepted=0/15` |
| `g1i0r1` | 54.0 | False | True | probe id 102776 != press-measured 102773, under the floor too |
| `g1i0r2` | 408.0 | False | True | probe id 103804 != press-measured 103798 — path above the floor, movement unattributed |
| `g1i1r0` | 54.0 | True | True | movement under the floor (54.0 px) |
| `g1i1r1` | none | none | True | id gate refused every sample: `0/622` accepted, 1244 refusals |
| `g1i1r2` | none | none | True | id gate refused every sample: `0/624` accepted, 1248 refusals |

**What a floor change would and would not change about the claim.** It would change the *label* of three rows
(`g0i0r0` at 100 px and any floor, `g0i0r2` and `g1i1r0` only with no floor at all), from `invalid:not-live` to
`invalid:no-match`. It would **not** change the count of `valid:live`, which stays 2 of ten at every floor tested, and it
would not touch rows `g0i1r2`, `g1i0r1`, `g1i0r2`, `g1i1r1`, `g1i1r2`, whose invalidity is the reader (`no path` or
`actor_ok False`), so the verdict on target 2 stays a failure either way.

No new probe was run for this entry; the numbers come from the rows already on disk and the formula already in the file.

## 2026-12-06T21:0xZ — The floor decision in one line: 150 px gives 4 of 10, 100 px gives the same four, no floor gives five and the fifth is 76 px of movement

For Ruggero to accept or refuse. Source: `/home/ruggsea/nf-p/pau86/results/runs/20261206-185128-p3140389/episodes.jsonl`
on pippi, first 19 rows, written by `train_win.py` md5 `0447eaf3` (the id-gate fix `a90bc41`). The sweep's snapshot was
19 lines / 54,235 bytes / sha256 prefix `0028bf3f` / mtime 2026-12-06 20:23:19Z; the file is now 23 lines / 65,530 bytes
/ prefix `3c77530f`, same inode 29140082, the four extra rows arriving after the sweep. Definition swept: only
`P1_X_RANGE_MIN`, with `live = actor_ok and n_valid >= 20 and path_px >= floor` (`train_win.py`), labels from
`row_validity`.

| floor | live rows of 19 | last ten | which rows |
|---|---|---|---|
| **150 px, the registered floor** | **4** | **4 of 10** | 10 `g1i0r3` 282.0, 11 `g1i1r3` 194.0, 12 `g2i0r0` 267.0, 18 `g2i1r3` 301.4 |
| 100 px | **4**, the same four | 4 of 10 | lowest live path **194.0**, so a 100 px floor changes nothing and can leave the discussion |
| no floor at all | **5** | **5 of 10** | those four plus 19 `g3i0r3`, **76.0 px** over a 45 s window at 48 Hz |

**Target 2 is a failure under its own registration** (4 of the newest ten where five are required), by one row. It
reaches five only if live means no floor at all, and what that admits is one single episode in which the fighters moved
**76 px**, 0.6 px per frame.

**One correction to the sweep's own column, verified before writing this:** with no floor the count of **`valid:live` is
still 4**, because `g3i0r3` carries `no_match: True` and `row_validity` downgrades a live-but-matchless row to
`invalid:no-match`. The five is the raw `live` boolean. So passing is **two** definition changes, not one — no floor
*and* counting an episode with no match outcome as live — and both are the same kind of decision.

**Moving `P1_X_RANGE_MIN = 150.0`, or dropping `no_match`, is Ruggero's to accept or refuse, not the team's and not
mine.** A definition that counts 76 px of movement as a live fight is his to accept or refuse; nothing here changes the
registered value, which stays 150.0 in `code_pau/tools/death_detector.py:53` until he says otherwise.

**The orchestrator's correction, recorded:** he had called that nineteenth path absent and it was not absent — his search
ran at depth three and the file sits at depth four — and **the checksum in the source line is the right way to settle
it**, because it names the exact bytes the count came from. Verified here by recomputing all six numbers from the same
first 19 rows: 4 / 4 / 5 with the four row identities and the 194.0 minimum reproduced exactly, plus the label
difference at no floor.

**State since the sweep, not part of the decision:** the dir now holds 23 rows and 7 `valid:live`; the newest ten still
read 4 of 10 at 150 px, so the verdict and the decision are unchanged by the rows that arrived after it.

## 2026-12-06T21:2xZ — Cleanup: record retirements, and the two PLAN lines that are abandoned but cannot be hand-edited

Docs only this round: one live trainer (pid 3140389) maps `code_pau/train_win.py` (md5 `0447eaf3`), so that file is off
limits however duplicated its checks are. (The premise given to me was two trainers; there is **one** trainer plus its
`stall_watch.py`, pid 3140675, which only compares the file's md5 and does not import it. The conclusion is unchanged.)

Retired in `DECISIONS.md`, each line with its reason and the conclusion that replaced it: the per-episode gate's
"P1 x-range from `/tmp/nid_state_0.txt`" (that file is no longer a position source — 15:1xZ (b), `c487258`); the two
lines that left the floor as an open question (answered by `341f7d7` and `add3086`); the three "not yet measurable"
verdicts of 16:1xZ, 16:3xZ and 18:1xZ (replaced by `addff16` 2/10 and `c53f886` 4/19); and the first-ten floor table of
18:5xZ (replaced by `add3086` on 19 rows, which also carries the `no_match` correction). Line count `DECISIONS.md`:
4871 → see the commit message.

**`PLAN.md` is rendered from `state/plan.json` by `tools/plan.py` and says "Do not edit by hand", so I did not touch
it.** It contains no floor line — nothing in it is abandoned by the floor conclusions. Two of its lines are stale for
another reason and need `tools/plan.py` on the farm, by the engineer:
- **step 01's reason** ("no route reaches a live CPU match — TRAINING+ARCADE crash on entry, -net* frozen no-Brain,
  -lt* exhausted") was written for the TRAINING-vs-CPU path this project shed on 2026-11-28; matches now enter through
  multiplayer local versus and rows carry rounds in room 29. Replaced by the entry protocol in `docs/PROTOCOL.md`.
- **step 20's accept** is Mac-only ("App Nap / CVDisplayLink, 24-30 fps vs 120-320 visible"); the rig runs on pippi under
  Xvfb and the rows of 2026-12-06 carry ~2,100 valid samples per 45 s window (~48 Hz), so the premise is gone.

## 2026-12-06T21:29Z — The attribution failure has one signature: right distance, wrong direction. And "no path" is run-state, not a stable code property

Read-only this round: no game, no key press, no new probe — 439 rows that carry a `key_d_delta`, a `drawn_yellow_delta` and a non-zero `predicted_yellow_delta`, read from every run dir matching `2026120*` under `~/nf-p/pau86/results/runs`.

- **Magnitude is never the problem; the sign is.** `|drawn| / |key_d|` median **0.500** on the opposite-sign rows and **0.518** on the same-sign rows; `|drawn| / |predicted|` median **1.011** and **1.048**. So the sprite the reader follows moves the right distance for a `d` press on both sides of the sign test, and `predicted_yellow_delta / key_d_delta` takes the single value 0.487-0.500 (`WORLD_TO_SCREEN` = 0.494) across all 439 rows.
- **The sign splits the population, and the split is the attribution class.** 405 rows agree in sign, **34 disagree**. Of the 33 rows labelled `invalid:actor-attribution`, **28 are opposite-sign** and 5 same. Of the 104 `valid:live` rows, 100 agree, 3 are zero and 1 is opposite. So a row that fails attribution is almost always a row whose drawn-yellow displacement is the exact negative of what the record says our fighter did (e.g. `key_d_delta 18.0`, `drawn_yellow_delta -8.9`, `predicted 8.9`, `consistent=no`).
- **What that does and does not establish.** It establishes that this class is a systematic signature, not flake, and that no floor change touches it. It does **not** say which of the two candidates it is: a sprite that is not ours (the opponent, which the camera's midpoint tracking makes move `-Δ/2` while we move `+Δ/2`, and `-Δ/2 = -9.0` for `Δ = 18` looks the same as `-0.494Δ`) or a mirrored reading of ours. Separating them needs the reverse press stored beside the forward one (`drawn_yellow_delta_2`), which is still the blocking item and still mine to demand and the engineer's to land.
- **Five attribution rows are same-sign**, so sign is the dominant term and not the whole story; those five are where a second cause lives and they are named rather than averaged.

**Second measurement, same rows, no extra probes.** In `20261206-185128-p3140389`, **22 of 32 rows have no `path_px` at all** (68.8%), against 6.2% in the 06:55 dir of the same 32-row size, 0% in both 13:xx dirs, and 100% in the 01:16 dir. Of those 22: **4 are explained by the game leaving room 29** (`round_advance` 29->30 or 29->31, `rounds_unresolved` 1-2, e.g. `g2i1r1`, `g2i1r2`, `g5i1r2`, `g5i1r3`, `g6i1r0`) — no arena, no path, nothing to fix in the reader; **18 are room 29 with no round event and still no path**, which is the acquisition failure proper. So "the empty window" is at least two different things and only the room-29 eighteen belong to the reader.

**Consequences I am willing to act on.** (1) The re-judge of target 2 counts rows whose `READER` line prints `census=0` and excludes the four room-leave rows from the reader's blame. (2) The id-gate refusal class is nearly gone: **1 zero-accept row of the 32** in the newest dir (`g0i0r0`, `accepted=0/13`, `unreadable=13`), so `a90bc41` did clear the 0/622 shape — the remaining blocker is `path_px None`, not admission. (3) The floor stays untouched and stays Ruggero's.

## 2026-12-06T22:30Z — Ruling, pre-registered: what a camera-corrected sweep must show to be legitimate, and why `d7e9593`'s "the camera accounts for all of them" cannot count as evidence

**Read the code, not the summary.** In `code_pau/tools/facing_probe.py:139-141` the camera is *defined* as the gap between the record and the yellow sprite:

```
cam  = record_x - yellow_xc          d_camera = cam - camp
```

so `d_camera = (x - y) - (xp - yp) = dx - dy`, and `dx - d_camera = dy` **identically, for every sample, with zero residual**. The engineer's decisive line — "dy = dx - d_camera accounts for all of them" — is therefore true of every sample that will ever be produced, whatever the cause: a correct sprite, the wrong sprite, a mirror, a camera, or a bug. Quoted sample: `dx +307.0, dy -32.7, camera +339.7`; and `307.0 - 339.7 = -32.7` only because `339.7` *is* `307.0 + 32.7`. Likewise "every inversion had the camera moving 1.3-1.6x the fighter's step" is arithmetic, not observation: if `dy = -0.5 dx` then `d_camera = dx - dy = 1.5 dx`. The camera number carries **no** independent information. Two further defects at the same lines: the difference mixes units (world record x minus screen centroid x), and the proposed correction `kd - camera_delta` drops the 0.494 screen scale that the *passing* half of the rows demonstrably needs.

**The bimodal ratio in `d7e9593` is real and I had missed it.** Re-measured over 466 rows with a `d` press and a drawn delta: `|drawn|/|kd|` is 243 rows in 0.40-0.60 (ratio = the 0.494 scale) and 181 rows in 0.90-1.15 (ratio = 1.0), 24 near zero, 9 above 1.5. My earlier "median 0.518" was a true median of a bimodal population and I withdraw it as a description of the class. The engineer is right about the shape; that does not rescue the mechanism.

**Ruling. A camera correction is legitimate only if all five hold, and I am fixing them before the sweep so the answer cannot be chosen afterwards:**

1. **The camera is measured from something that is not the pair being tested** — a fixed stage landmark tracked on the frame the probe already grabs, or a camera field at an address independent of the 155/244 records. Not a difference of the two quantities under test.
2. **Same instant**: sprite, record and camera read on the same tick, with the sampling interval and the worst-case drift between them stated in the row.
3. **One scale, one gain, fixed in advance** and applied to every row including the 400+ that pass today. No per-class gains (0.5 / 0 / 1.4-1.7): a parameter chosen from the row's own failure is a description of the failure, not a correction.
4. **A permutation control that must fail**: the same correction with the camera series shuffled in time, or taken from another episode, must **not** flip the inversions. If a shuffled camera fixes them too, the camera is doing no work and the mechanism is dead — the sweep's own null.
5. **Bars fixed now**: corrected residual median <= 3 screen px on the same-sign rows; >= 30 of the 34 opposite rows come out with-sign; the 5 same-sign `invalid:actor-attribution` rows must **not** flip to opposite under the correction; and one rule must account for both ratio clusters, or the two scale states must each be measured and named.

**If those five cannot be met, the honest step is not a better correction but a demotion of the check.** Read both fighters' world x from their own records (already in the row: `me_id`, `them_id`, `key_d_delta`), do the press test against the **record's** displacement, and keep the drawn screen only as liveness corroboration with a stated tolerance. That version is falsifiable in the way the current one is not: a row where neither record answers our keys, or where both answer identically, fails — and no camera value can rescue it.

## 2026-12-06T23:29Z — For Ruggero: the registered attribution check measures screen displacement and calls it the fighters. Replace it with the camera-free separation test, or keep it and accept the wrong refusals

**The decision, in one line:** the check that decides `invalid:actor-attribution` compares one sprite's screen movement against `0.494 x` the record's movement, so on rows where the camera scrolls faster than the fighter walks it refuses correct rows. A camera-free test exists (relative displacement) with a falsifier. Adopting it as the criterion is your call, not the team's and not mine.

**Retired 2026-12-07T00:05Z, one line, by supervisor ruling 02:31Z:** the last sentence of that paragraph is withdrawn — a check that measures the camera and reports it as the fighters' movement is a measurement defect, so correcting it is the critic's to rule on, not Ruggero's; his is the floor, and only because removing a floor loosens the pass bar. The replacing conclusion is the ruling of 2026-12-07T00:05Z at the end of this file. The paragraph stays as written because it records what was asked before the correction.

**What the registered check says.** `train_win.py:1334-1350` `ident_consistent(kd, drawn, pred=WORLD_TO_SCREEN*kd, tol=3.0, max_move=60.0)`: consistent only if the drawn yellow centroid moved at least 3 px, its **sign equals** the record's, and its size is within 3 px of `0.494 x kd`. Stored as the row's `consistent`, and `consistent=no` is what makes a row `invalid:actor-attribution`. Committed measurement of it (`75905cf`): 597 durable rows, 99 camera-locked, **435 sign-tested, 405 agree, 30 disagree**; median `|drawn|/|pred|` 1.05 agreeing vs 1.011 opposing, so size is never the problem — the sign is.

**What the camera does to it, and what does not fix it.** A drawn sprite delta is `record delta - camera delta`; when the stage moves 1.3-1.6x the fighter's step the sprite's sign flips and the record's does not. "Just negate the pair" is dead by measurement, not by argument: pair reversal fixes the 30 and breaks 405 of 405 agreeing rows (on a 39-row run it fixed 6 and broke 26, net -375; a vertical flip is the identical operation for an x centroid) — `75905cf`.

**What the replacement says.** `ident_relative` (`d793c39`, `train_win.py:1380-1412`), stored beside the registered verdict and not in place of it: compare the fighters' **separation**. Records: `our_x - their_x`. Screen: `yellow_xc - orange_xc`. The camera cancels exactly in the difference, so there is no camera term, no `0.494` constant and no absolute-displacement assumption; it is also invariant to which colour is ours, since swapping negates both sides and `sign(a)==sign(b)` is unchanged. Its only free number is `tol = 3.0` px, the centroid noise bound already in use, and below it the field says **None, never True**, so a window too quiet to judge is not scored as a pass.

**Why the replacement is not a tautology, and the version it replaced was.** Taking the camera from the row's own numbers — `cam := kd - drawn` — makes `drawn == kd - cam` an identity: **442 of 442 sign-tested rows consistent, unchanged when every drawn value is replaced by noise**, while a random camera gives chance (220/442 and 244/442) — `a1fdf64`. A quantity that noise cannot move is not measuring anything, and that is what killed the camera-from-the-row route. The independent route did not deliver either yet: the two-sprite camera (`camera_split.py`) produced **3 usable pairs in 180 s, 0 of 3 within 3 px**, all at round resets, about 60 s per pair — `a1fdf64`. The relative test reads two quantities produced by different instruments (record x from memory, two centroids from the frame) and keeps them apart; I still owe it the same noise test that killed the other one, and I will run it: replace the screen separation with noise and the verdicts must collapse to chance. If they do not, I will withdraw this entry.

**What adopting it changes about target 2.** On the only rows where both fields exist so far it changes nothing: first five rows of the camera-free field, registered 5/5 and relative 5/5, no disagreement (`c5f1d7a`). What it changes is what a row can be refused **for**: today a row is refused because one sprite's absolute displacement is off by a sign, under the replacement only because the two fighters do not separate the way their records say. If the 30 inversions are the camera, those rows become judgeable and stop being refused for a reason that is an artefact of the view. How many of them then become `valid:live` is not knowable from here: the row does not carry `drawn_orange_delta` or the second record's `dx` (one commit at the boundary, one restart), and the cross-tab that would count them is `tools/rel_vs_registered.py` (`50fecde`). Target 2 therefore stands exactly where the record has it — 4 of the newest ten, `add3086` — and adopting the replacement does not by itself make five; it removes a known-wrong refusal reason from the accounting and makes the count honest.

**The sentence that decides who may move this.** The check is registered in the protocol, and switching a registered criterion after seeing which rows fail is **Ruggero's to authorise, not ours**. The engineer has done the right thing by storing the new field beside the registered verdict instead of in place of it; the swap is yours to give or withhold.

**Retired 2026-12-07T00:05Z, one line, by supervisor ruling 02:31Z:** this is the wrong door and the mistake is mine. What is being corrected is a measurement, not a criterion: the rule says nothing about screen coordinates, it predates the finding, and every row it refuses today it refuses for the wrong reason. Correcting a wrong refusal does not loosen the pass bar; removing Ruggero's floor would, which is why the floor is his and this is not. The replacing conclusion is the ruling of 2026-12-07T00:05Z at the end of this file.

**What I recommend.** Keep the registered verdict as the label; carry `drawn_orange_delta` and the other record's `dx` into the row; run the cross-tab on real rows; then ask you to make the relative separation the registered check, with the old verdict kept in the row for one generation so the change can be measured rather than asserted.

## 2026-12-06T23:30Z — Addendum to the entry above: I ran the noise test I owed the replacement, and it has not passed yet

Three measurements, read-only, no game and no key press, over every `2026120*` run dir on pippi. They do not withdraw the entry; they change what it can ask Ruggero for.

1. **The refusals are not only the sign inversions.** Of the 41 rows labelled `invalid:actor-attribution` that carry a `d` press and a drawn delta, **32 have the opposite sign** (8 same, 1 zero). But classified by `|drawn|/|kd|` they sit in every band: **10 above 1.3** (the inversion signature), **24 in the ordinary 0.15-0.7 band**, 4 at 0.7-1.3, 3 below 0.15. So the registered check refuses rows in bands where nothing looks unusual, and the 30 inversions of `75905cf` are a minority of the refusals, not the whole class. The 22 opposite-sign rows below 1.3 are the part no camera factor explains by itself.
2. **The permutation test on the replacement, as promised.** Seven rows carry the relative field so far (`20261206-225023-p3734182`): **all 7 agree**, ratios 1.02, 1.006, and five at 0.806-0.824. Shuffling the screen separations and asking how often a shuffle does as well: **p = 0.14** (20,000 permutations, seed 7). So at n = 7 the relative check **cannot yet be told apart from a lucky pairing**. It is not refuted and it is not evidence. The camera-from-the-row version failed the same test the other way round (`a1fdf64`: 442 of 442 unchanged when the drawn values were replaced by noise); the replacement has simply not been given enough rows to answer.
3. **What that does to my recommendation.** Unchanged in direction, stricter in timing: carry `drawn_orange_delta` and the second record's `dx`, keep the relative field beside the registered verdict, and raise n. The pre-registered bar for asking Ruggero to swap the criterion is the permutation test, not the agreement count: **shuffling the screen separations must destroy the agreement** (say p < 0.01 on at least 60 judged rows, with the shuffled agreement near chance). Seven of seven with p = 0.14 does not meet it, and I will not take a criterion to him on it.

**So the entry's ask, restated without the overreach:** the registered check is wrong whenever the camera moves faster than the fighter walks, and that is enough to justify carrying a camera-free field now; it is not yet enough to ask Ruggero to replace the criterion, because the replacement has not shown it beats chance.

## 2026-12-06T23:49Z — ENGINEER: the camera-free separation test is pre-registered, with the three numbers (statistic/permutation, alpha, N for 80% power), before another row is read

Written into `state/PREREG-rel-separation.md` and enforced by `code_pau/tools/rel_permutation.py`. The
sequence is worth stating plainly: `d793c39` added the field and I looked at seven rows **before** the design
was fixed. That is a protocol deviation, so those seven rows are declared **consumed and exploratory** and no
p-value on them counts. The confirmatory set is fixed by an epoch, not by a choice of rows - every judged row
with `ep.ts > 1796600983` (2026-12-06T23:49:43Z pippi) in any run dir, first 60 in file order.

1. **Statistic and what is permuted.** T = number of judged rows (`rel_why == "judged"`) where
   `sign(rel_record_delta) == sign(rel_screen_delta)`. Permuted: the screen separations among the judged rows,
   record separations held fixed; one-sided p. Exact enumeration at N <= 8, otherwise 20,000 draws, seed 7.
   Signs are not flipped (that is a different null - "is the rate 50%" rather than "does the pairing carry
   information") and the pairing inside a row is not permuted, because that pairing is the hypothesis.
2. **alpha = 0.01** one-sided, which at N = 60 means T >= 40 of 60.
3. **N for 80% power.** The seven rows suggest theta near 0.85; 80% power against theta = 0.85 arrives at
   **N = 19** (threshold 15 of 19). N = 60 is the conservative choice: it holds 80% power down to
   theta = 0.705 (threshold 40 of 60). Power at 60: 0.762 at theta 0.70, 0.995 at 0.80, 1.000 at 0.85.

**Attainability, stated in advance.** The permutation null is conditional on the sign composition, so the
smallest returnable p is `n+! n-! / N!`: at N = 60 that is 1.0 with one sign only, 0.0167 with 1 of 59 (above
alpha, untestable), 0.00056 with 2 of 58. The test needs at least two judged rows of each sign; if the
composition lands worse than that, **the finding is "untestable in this design"** and it goes in the record
instead of a p-value, with no widening of the window to manufacture signs.

**Timing.** 0.22 rows/min observed, so 60 judged arrive near 04:20Z pippi. The script **refuses to compute
below 60** and exits 2 (verified: "NOT ENOUGH ROWS: 0 of 60 judged", exit 2), so the statistic cannot be read
early by accident. Implementation cross-check on the seven exploratory rows reproduces the critic's figure
exactly: 5040 exact permutations, composition 1/6, T = 7 of 7, **p = 0.143027**, p_min = 0.142857 - which is
also the clean demonstration of why the bar is the permutation test and not the agreement count (a binomial
sign test would call 7 of 7 p = 0.016).

## 2026-12-07T00:23Z — Critic ruling: the registered attribution check measures screen displacement and calls it the fighters. Correcting that is mine; the floor stays Ruggero's

**Supervisor ruling 02:31Z, recorded in one line:** parking this at Ruggero's door was the wrong door and the error is mine. A check that measures the camera and reports it as the fighters' movement is a **measurement defect**, not a policy choice: the rule says nothing about screen coordinates, it predates the finding, and every row it refuses today it refuses for the wrong reason. Correcting a wrong refusal does not loosen the pass bar. Removing a floor does, which is why the floor is his and this is not. The two retirement notes above stand at their places.

**1. What the registered check does.** `train_win.py:1334-1350` `ident_consistent(kd, drawn, pred=WORLD_TO_SCREEN*kd, tol=3.0, max_move=60.0)`: consistent only when the drawn yellow centroid moved at least 3 px, its **sign equals the record's**, and its size is within 3 px of `0.494 x kd`. `consistent=no` is what labels a row `invalid:actor-attribution`. It reads a **screen** centroid and compares it to a **world** record's movement through a fixed `0.494`, so wherever the camera moves it measures the camera and reports the sum as the fighter's own movement.

**2. What it counts on the committed rows** (`75905cf`): 597 durable rows, 99 camera-locked, **435 sign-tested, 405 agree, 30 disagree**; median `|drawn|/|pred|` 1.05 agreeing vs 1.011 opposing, so size is never wrong and the sign is. And the refusals are wider than the inversions: of the 41 `invalid:actor-attribution` rows that carry a press and a drawn delta, **32 are opposite-sign** but by `|drawn|/|kd|` they sit in every band — 10 above 1.3 (the inversion signature), 24 in the ordinary 0.15-0.7 band, 4 at 0.7-1.3, 3 below 0.15 (addendum of 23:30Z). The check refuses rows where nothing looks unusual, and no camera factor explains that by itself.

**3. What the replacement compares** (`d793c39`, `train_win.py:1380-1412`): the fighters' **separation**, records `our_x - their_x` against screen `yellow_xc - orange_xc`. The camera enters both fighters' screen x equally, so it cancels exactly in the difference: no camera term, no `0.494`, no absolute-displacement assumption. It is invariant to which colour is ours (swapping negates both sides, `sign(a)==sign(b)` unchanged). Its only free number is `tol = 3.0` px, the centroid noise bound already in use; below it the field returns **None, never True**.

**4. The noise test that killed the camera-from-the-row version** (`a1fdf64`): with `cam := kd - drawn`, the statement `drawn == kd - cam` is an identity — **442 of 442 sign-tested rows consistent, unchanged when every drawn value is replaced by noise**, against chance 220/442 and 244/442 with a random camera. A quantity noise cannot move measures nothing. The independent camera did not deliver either: `camera_split.py` found **3 usable pairs in 180 s, 0 of 3 within 3 px**, all at round resets.

**5. The count under the corrected field, now.** *(Superseded below, 2026-12-07 recount: the file grew to 25 rows; 22/1 and 21/2, see the correction entry at the end of this file.)* Eighteen rows carry it (`20261206-225023-p3734182`): relative **16 agree, 2 disagree**; registered **17/1**. One row disagrees between the two — `g1i0r3`: record `+15.0`, screen separation `-15.0`, drawn yellow `0.1` px — and there the corrected field refuses while the registered one passed, so the correction is one row **stricter**, not one row looser. Validity of those 18: 4 `valid:live`, 13 `invalid:not-live`, 1 `invalid:actor-attribution`, and the corrected field refuses that one too. A permutation count on these 18 gives **p = 0.215** (shuffled screen separations, 40,000 draws, seed 11); under `5db2836` these rows sit inside the confirmatory window, so that number is **descriptive and is not the test**, and I record that I looked rather than pretend the field is untouched.

**6. Both verdicts stay, both dated and side by side.** `consistent` keeps its pre-finding registration; `rel_consistent` (`d793c39`) sits beside it in every row. Neither replaces the other, and no row loses a field it had.

**7. Target 2 is reported both ways, and today the two numbers coincide.** Registered labels: **4 of the newest ten** live (`add3086`). Under the corrected field on the 18 rows that carry it: **4 `valid:live`** and the same single attribution refusal. So the correction does not move target 2 now — it changes what its refusals mean — and the double report stands until the corrected number is one I would defend on its own.

**8. Adoption is not mine to declare on an agreement count.** The bar is pre-registered in `5db2836`: T = 40 of 60 judged rows, alpha 0.01 one-sided, exact enumeration below 8 else 20,000 draws seed 7, `tools/rel_permutation.py` refusing to compute below 60, and "untestable in this design" as the finding if the composition cannot reach alpha. Adoption happens only after that bar is met. **If it fails, this entry says the check stays and the rows it refuses stay refused.** Nothing here touches `P1_X_RANGE_MIN`.

## 2026-12-07T00:50Z — Correction to the ruling's point 5: a fresh read of the same run file gives 22/1 and 21/2, not 17/1 and 16/2

Recounted from `pau86/results/runs/20261206-225023-p3734182/episodes.jsonl` alone, without opening the entry, and the numbers moved because the file grew after I read it: the directory now holds **25 rows, all 25 carrying the relative field, 23 judged** (`rel_why=judged`), 2 `missing-input`. The splits side by side:

| | agree (True) | refuse (False) | unjudged (None) |
|---|---|---|---|
| registered `consistent` | **22** | **1** | 0 |
| camera-free `rel_consistent` | **21** | **2** | 2 |

Pairwise: 21 rows both agree, **1 row disagrees** (`g1i0r3`: record `+15.0`, screen separation `-15.0`, drawn yellow `0.1` px — the camera-free field refuses, the registered one passed), 1 row both refuse. So the **one-disagreement finding reproduces**; the counts around it do not, and the ruling's "18 rows, 17/1, 16/2" is superseded by this table. Validity of the 25: 18 `invalid:not-live`, **5 `valid:live`**, 2 `invalid:actor-attribution` (one of which, `g3i1r3`, is refused by both fields; the other is the `g1i0r3` disagreement).

Two unjudged rows are disclosed rather than dropped: `g3i1r3` (registered refuses, relative `missing-input`, no record delta) and `g4i1r0` (registered agrees, `valid:live`, relative `missing-input`, no drawn delta) — the second record's `dx` and the orange centroid are still missing from some rows, which is exactly the field-carrying work named in point 5 and in the addendum.

**Boundary checked by file mtime, not commit time:** the writer is pid 3734182, started `2026-12-06T22:50:23Z`; the deployed `code_pau/train_win.py` has mtime `22:49:50Z` and md5 `6255b11bd261b5f68434e649b63f3f84`, the same md5 the process recorded in its own `meta.json`, and that file contains the relative field (`rel_consistent` three times). So every one of these 25 rows was written by a process that had the code — 33 seconds of margin, and the margin is stated because it is thin.

**Nothing else in the ruling changes:** the registered rule and its committed count stand, the tautology that killed the camera-from-the-row version stands, the one-disagreement shape stands, the two verdicts stay side by side, target 2 is still reported both ways (registered 4 of the newest ten, `add3086`; corrected field 5 `valid:live` in this run's 25 rows), adoption still waits on `5db2836`'s 60-row bar, and if it fails the check stays and the refused rows stay refused. A number only one reading produces is not a number, so the ruling keeps the corrected table and this note of how it moved.

## 2026-12-07T05:55Z — ENGINEER: the pre-registered test ran once at N=60 and did NOT clear alpha; the registered check stays, and one number in my own pre-registration was derived from the wrong null

Computed once, at the boundary, by `tools/wait_rel_permutation.sh` (05:53Z pippi, first poll after the 60th judged row): 73 rows written since `ep.ts > 1796600983` across three run dirs (29/32/12 written, 25/27/8 judged), 13 excluded as unjudgeable, N = 60 judged.

    sign composition      10 positive / 50 negative record separations
    attainable p floor    0.000000  (reachable, so the test could have passed)
    T                     52 of 60 rows agree (86.7%)
    chance under this composition  0.722 agreement -> 43.3 rows expected by a random permutation
    Monte Carlo            20,000 draws, seed 7
    permutation p         0.012399
    alpha                 0.01 one-sided
    VERDICT               no evidence at alpha

**No re-run, no larger N, no second threshold.** The registered verdict stays in place.

**A mistake of mine, stated rather than used:** the pre-registration also printed "alpha 0.01 one-sided = T >= 40 of 60". That translation came from a binomial(0.5) null, which is not the null of the registered statistic. The permutation null is conditional on the sign composition, and with 10/50 a random shuffle already agrees 72.2% of the time, expecting 43.3 of 60, not 30. So T = 52 meets ">= 40" while the registered decision rule (permutation p <= alpha) fails at 0.0124. The permutation p is the criterion because it is the statistic that was described; the ">= 40" line was computed under the wrong null and is not a second chance.

**What this does and does not say.** It does not refute the field: 52 of 60 against a 43.3 chance baseline is an excess of 8.7 rows, and the shortfall to 0.01 is 0.0024 of p. It says the pre-registered bar was not met on the first 60 confirmatory rows, so there is no criterion change and nothing goes to Ruggero on this evidence. Any further test is a NEW pre-registration with its own N, declared before its rows exist - not this one read again or widened.

## 2026-12-07T06:49Z — HELD 2026-12-07T08:09Z: still open for Ruggero, not withdrawn -- the void ruling that superseded it was itself retracted (d51872f: a sustained hold does walk, 110 px/s). For Ruggero: the liveness floor measures our fighter's travel, not whether a fight happened. Moving it would loosen the pass bar, so it is his to give or withhold

**The criterion, as registered.** `train_win.py:2720`: `id_live = actor_ok and n_valid >= 20 and path >= P1_X_RANGE_MIN`, with `P1_X_RANGE_MIN = 150.0` px (`code_pau/tools/death_detector.py:53`). A row labelled `valid:live` needs that term true; the same number decides target 2, which asks for five of the newest ten.

**What it actually measures.** The travelled x-range of **our** fighter on the drawn frame, over one episode. It is not a statement about whether a fight occurred, who attacked, or whether the opponent was engaged. On the run measured in `bd116a7` (`tools/no_path_rows.py`, read-only), the 17 room-29 rows that fail the liveness term **fail that one term and nothing else**: our fighter's path is **6-164 px, median 26**, while during the same episodes the **opponent sprite crosses a median 1243 px**. Two fighters in an arena, one of them moving 48 times as far as the other, and the label is decided by the one that stayed put.

**The evidence that these episodes contain fighting.** Two measurements, both read from the rows on disk:

- the agent acts: **55.6% of its frames press right, 43% attack**, and a scripted press is **answered in 13 of the 17** episodes — an idle or detached instance does not answer presses;
- the reader is not the problem: the id it reports is **accepted in about 400 of 404** samples, so these rows are not the read-reliability class;
- the missing round boundary is not the disqualifier either: **7 of the 8 rows that do count as fought are also room 29 with no round boundary**, so "no round observed" cannot be what separates them from the live ones.

**What changing it would do to target 2.** It would take the count from **4 of the newest ten to 5**. That is the whole effect and it is the reason this entry exists: the change does not fix a measurement, it lowers the bar a row must clear to be called live.

**Why this one is his and the camera one was mine.** Correcting the camera check replaced a wrong measurement with a right one and left the pass bar exactly where it was. Moving this floor does the opposite: the measurement is not wrong about what it measures, it measures the wrong thing for the question, and the only way to admit those 17 rows is to **loosen the criterion that a row must clear**. Loosening a registered pass bar is **Ruggero's to authorise, not the team's and not mine**.

**His choice, plainly, three ways:**

1. **Leave `150.0` px.** Target 2 stays failed at 4 of 10, the 17 rows stay `invalid:not-live`, and the record keeps a liveness test that undercounts fights where our fighter circles rather than charges.
2. **Replace travel with an engagement test** — whether a press was answered, or the opponent sprite moved — at the same strictness. This admits fights the floor cannot see without admitting idle episodes, but it is a new criterion and would need its own falsifier and its own registration before it counts anything.
3. **Lower the floor now** to admit these rows. Fastest, and it takes target 2 to 5 of 10; the cost is that some genuinely quiet episodes would also pass, and the number 5 would be produced by a bar chosen after seeing which rows fail.

**I am not adopting it and not arguing for it.** The numbers are his to weigh. `P1_X_RANGE_MIN` stands at `150.0` and nothing in the code moves until he rules.

## 2026-12-07T07:49Z — RETRACTED 2026-12-07T08:09Z by d51872f, see the entry at the end: the rows are not void, a sustained hold does walk (110 px/s) and the stall site is not yet named. The floor question is withdrawn: the nineteen rows are void as evidence, because the input mapping under which they were produced does not walk

`d28b785` (read-only, `tools/held_move.py`) changes what the low path means, and it is not a policy and not a floor.

**What it measures.** A held direction does not produce continuous walking: holding `d` for **99% of a 45 s window travels 24 px total, with 2005 of 2028 samples identical** to the sample before. Per held sample that is **0.100 px** when the direction is held for >=90% of the window, against **4.825 px** when it is held for <90% — a factor of 48. A single probe press still moves us **4.9-18.1 px sprite / -17 to -37 px record**, so the emulator accepts a press as an **edge**, not as a state. Pressing right in 55.6% of frames while the press is read as one step per press is why our fighter's path stayed at 6-164 px, median 26.

**So the entry above is withdrawn, and the choice goes back to me, not to Ruggero.** The 17 room-29 rows and the two others collected beside them were produced under an input mapping that could not walk. Their `path` is not a measurement of what the agent did; it is a measurement of the mapping defect, which is why it is small in every one of them regardless of what the agent pressed. **The rows are void as evidence about the policy and about liveness.** What they do remain evidence of: that a press is answered (13 of 17 answered under a mapping that still steps once per press), that the reader was right (id accepted ~400 of 404), and that a missing round boundary does not by itself disqualify a row (7 of 8 fought rows are room 29 with no round).

**My ruling, and the difference matters for what he acts on:** this is **"the rows are void"**, not "the criterion is wrong". The registered floor (`train_win.py:2720`, `P1_X_RANGE_MIN = 150.0` at `death_detector.py:53`) is untouched and unjudged: it was measuring a fighter that the input layer would not let walk, so the question whether travel is the right test for a fight **has not been asked yet**, and it cannot be answered on rows produced before the mapping is fixed.

**What does not survive, stated plainly.** My floor entry reported that the opponent sprite crosses a median 1243 px while ours stayed near 26; `d28b785` reports the opponent's span at **0-37 px** in those same rows. Those cannot both be descriptions of the same quantity. The 1243 px figure is withdrawn until the two are reconciled by someone reading the two tools side by side; it was the load-bearing half of "there was a fight, our fighter just did not join it", and it goes with the rows.

**Consequences, no action for him.**

1. `P1_X_RANGE_MIN` stays at `150.0`. No option is offered him until post-fix rows exist, and target 2 is not re-taken on void rows.
2. The standing 4-of-the-newest-ten stays in the record as measured **under the broken mapping**, labelled as such; it is not a measurement of the policy and must not be compared with a post-fix count.
3. The next count that matters is the first ten rows written after the held-press fix, and it carries the file mtime and last row id (PROTOCOL.md 9b).
4. The mapping defect is now the first blocker ahead of the reader fixes: no liveness, floor or target-2 statement can be made from rows generated while a held direction steps once.

## 2026-12-07T09:05Z — ENGINEER: the action-to-key line is three calls deep and it does NOT explain the freeze; `d28b785` framed it wrong and this corrects it

**The line, read from the code (read-only).** `train_win.py:2643` `neuro.decide()` -> `:2649
hold_decision(mgr, held_code)` -> `:1212 _keysyms_for` -> `:1229 if have != want:` -> `:1231/:1238
_n_keydown(iid, k)` -> `:1305` -> `nidlinux.keydown()` at `nidlinux.py:639`, which is `_focus(i)` then
`xdotool keydown keysym`. One XTEST key press, and **nothing is re-sent while the wanted key set is
unchanged**: the re-send branch at `:1235` only runs when `HOLD_MODE == "pulse"`, and `:1151` reads
`NID_HOLD_MODE` with the default `"hold"`. The four places a hold ends: `:1219` (room read is not an arena),
`:2624` (`release_held` before an Enter accept), `:2654` (the decision went idle), `:2659` (window over).

**Correction to `d28b785`.** I reported "a held direction moves us once, then nothing - the game applies an
edge". That is wrong, and the repository already held the measurement that refutes it (dose arm, run
`20261205-050240-p2264248` row `g0i0r0`, DECISIONS 2026-12-05 06:2xZ):

| actuation, same episode | movement |
|---|---|
| one 2.00 s keydown (a hold) | **219.0 px = 110 px/s** |
| 12 pulses in 2.00 s | 5.0 px |
| one 0.30 s press | 18.0 px |

So the game sustains a held key and answers taps 44x worse. The hold-vs-tap split I measured across rows is
therefore not about the send path: in the rows where `d` is held briefly (1-44% of the window) the policy
holds **attack** for 89-98%, which lunges, and the travel per `d`-held sample looks large because the
denominator is tiny. My "0.100 vs 4.825 px per held sample" is a true ratio of a bad denominator, not
evidence that a hold does not work.

**What that leaves.** The freeze in those five rows (24 px over 2028 samples with `d` down 99%) is not the
send path, which walks 110 px/s when exercised alone. It is one of the four release sites, a focus loss (the
`_focus` cache is 2 s, `nidlinux.py:597`), or an attribution failure - the row's tracked `me_x` may simply not
be the fighter we drive, which the frozen partner (span 0-37 px) also suggests. The rows cannot separate these
and I will not guess between them.

**The one sentence about everything collected so far:** every row in every run directory was trained and
measured under hold mode - one keydown per decision change, nothing re-sent per frame, `hold_mode: "hold"`,
`hold_pulses: 0`, no row under pulse mode - and under that same send path the fighter walks 110 px/s at entry
and 0.5 px/s inside the window.

**Next, and it needs the game:** a `NID_HOLD_TRACE=1` flag on the four release sites, logging reason plus the
record x, so the first frozen window names its own release; then a smoke that a 2 s hold inside the window
still moves continuously, quoted in px per held sample. Pulse mode is not the fix - it is 44x worse by the
same measurement - so the flag spends its one test on the trace, not on pulse.

## 2026-12-07T08:09Z — Retracting the void ruling (d51872f refuted its mechanism), and the one thing about the floor that is already settled

**The retraction, in one line:** the 07:49Z entry declared the nineteen rows void because "a held direction steps once, not walks". `d51872f` refutes that mechanism — the game sustains a hold, measured at **219 px in 2.00 s (110 px/s)** versus 5 px for 12 pulses and 18 px for one 0.30 s press, so `d28b785`'s **0.100 px per held sample** is a bad-denominator ratio computed over rows that were holding attack, not a property of the input mapping. **The rows are therefore not yet void**, and nothing in the 07:49Z entry survives except its refusal to touch `P1_X_RANGE_MIN`. The stalls point at a release site or a focus/attribution failure inside the window, to be named by `NID_HOLD_TRACE=1` rather than guessed. **No further writing about the floor until the trace names the site**, and no option goes to Ruggero before then.

**What does not depend on the mechanism, and is worth writing now.** The criterion (`train_win.py:2720`, `id_live = actor_ok and n_valid >= 20 and path >= 150.0`) counts **our own displacement**. That is a property of the measurement, true whatever stopped the fighter: it **cannot distinguish a fighter that chose not to move from one the harness froze**. A row under either condition produces the same small `path` and the same `invalid:not-live` label, so the floor cannot be read as a statement about the policy — not because it is miscalibrated, and not because 150 is the wrong number, but because it has one output for two different causes.

That is the part that will not change when the trace lands: naming the freeze site adds a third cause of a small path without giving the floor any way to tell them apart. `P1_X_RANGE_MIN` stays at `150.0`; target 2's standing count stays as recorded, labelled for what it was measured under; and the next statement about either waits on the trace.

## 2026-12-07T21:29Z — For Ruggero, with no verdict from us (revised): the liveness criterion has three readings now, and the numbers support a third

Ruggero reads the choice with every number attached and nothing of ours in front of it. **Nothing is adopted and `P1_X_RANGE_MIN` stays `150.0` on all three readings.** This entry was first written with two readings; the trace in `8dce8a5` established three facts that change what each reading is worth, and a third reading is now on the table with numbers behind it.

### What the trace established, before any reading

- **The freeze is not a key release.** The first traced window that contained a stall (`20261207-205750-p923809`, row `g0i0r3`, 34 samples) shows **31 samples (5.6 s) with Right and `d` down, focus held in 31 of 31, our x frozen at 1262.0, the drawn opponent moving 1.9 px**: none of the four release sites fired (non-arena 0, accept 0, idle 0, window-end 0). So the nineteen rows are **sound as records of what the policy decided and what the reader read** — reader line, accepted counts, `act_pct`, press answers — and **not evidence that the policy failed to move the fighter**.
- **The floor certifies our walking, not that anybody fought.** Of the **54 rows it admits tonight, 16** are our fighter covering **231-941 px beside an opponent that never moved** (`opp_span 0.0` with a grabbed, `consistent: true` sprite).
- **The display restarts are a schedule, not a fault.** `run_train_loop.sh` `kill_wine_side` kills `proot`/`Xvfb :88` at the start of **every** cycle and x11vnc exits with it; tonight's cycle ends are 15:47:15, 18:59:01, 20:49:25, 20:57:41. Rows drew in every hour regardless (12Z 5/6, 13Z 9/11, 14Z 6/15, 15Z 7/7, 16Z 13/13, 17Z 8/9, 18Z 17/17), and `nidlinux` refuses a headless launch outright. My two earlier alarms about a dead display were wrong twice over.

### How often the freeze happens, in that order: rate, implication, and the field still missing

**The rate** (`ac7e684`, `tools/freeze_rate.py`, read-only over today's durable rows): of **173 episodes**, **116** carry a measurable x series, **64** hold a direction for at least half the window, and of those **4 (6%) hold keys while travelling under 15 px** — 7-14 px over a whole episode, median travel among the 64 being **258 px** (p25 118, p75 513). Yesterday by the same method: **11 of 129 (9%)**. Inside a window it is commoner than that: **14 stalls in 44 traced windows (32%)**, each a run of 20+ frozen samples. Two different numbers, both true: a stall interrupts a third of windows for part of the window, a whole frozen episode is rare.

**What it implies.** The harness explains **a minority** of the small-path rows, not most of them: a direction held for half a window usually moves us 258 px, so the floor's refusals are **mostly policy after all**, and the **16-of-54 opponent-off-camera** finding stays the stronger argument against the floor as it stands. The bound matters and is stated rather than buried: **57 of the 173 episodes (33%) have no x series at all**, so if every one of those were frozen the rate would be **61 of 121**, and nothing in the records rules that out.

**The field that is still missing.** The signature has three parts — keys held, our x frozen, the drawn side moving — and a durable row carries only two: `drawn_yellow_delta` is the sprite's movement **during the entry probe**, not during the episode, so "the drawn side moved while we were frozen" cannot be counted from rows at all. What would settle it is **a per-window sprite position sampled like `me_x`** — what `NID_HOLD_TRACE=1` already writes as `drawn_xc`/`drawn_orange_xc`, made default or summarised per row instead of only for traced runs.

**This does not soften the sentence about the nineteen rows.** They remain **records of what the policy decided and what the reader read, and not evidence that the policy failed to walk** — the freeze is real, contact or a blocked key, and it is simply rarer than the argument needed it to be.

### Reading A — the criterion is wrong

The criterion is `train_win.py:2720` `id_live = actor_ok and n_valid >= 20 and path >= P1_X_RANGE_MIN`, with `P1_X_RANGE_MIN = 150.0` px (`code_pau/tools/death_detector.py:53`): it counts **our own x travel** over one episode.

- **17 room-29 rows fail that term and nothing else** (`bd116a7`).
- Our travel across them: **6-164 px, median 26**. The opponent: **median 1243 px** (`bd116a7`) against **0-37 px** on the same rows (`d28b785`) — these cannot both describe one quantity and neither is load-bearing until reconciled.
- The agent was doing something: **55.6% of frames press right, 43% attack**, a scripted press **answered in 13 of the 17**, and the reader's id is **accepted in about 400 of 404** samples.
- A missing round boundary does not disqualify a row: **7 of the 8 fought rows are also room 29** with no round.
- Attacks cannot stand in for travel: over the 150 rows since the boundary the attack medians are **135.3** where the floor is met and **135.0** where it is missed (`dd429db`).

**Under this reading** the floor is the wrong test for "did a fight happen". **Effect on target 2: 4 of the newest ten becomes 5.**

### Reading B — the rows are void as evidence about the policy

The same rows read as produced under a condition that makes their `path` uninterpretable. The trace now **names that condition**: a held key with the window focused and the fighter not moving, in 31 consecutive samples. Whether the cause is contact or an ignored hold is still open — that is what `drawn_orange_xc` and the `blocked-contact` label at 40 px are for, and **that trace has not run yet**.

- The numbers then read differently: 6-164 px median 26 measures the actuator, not a policy that stayed put; 43% attack and 13 of 17 answered presses stand as evidence the instance was alive and receiving input; ~400 of 404 id acceptance stands as evidence the reader was right.
- The opponent's 1243 px goes with the reading.

**Under this reading** the criterion is untouched and unjudged. **Effect on target 2: it stays 4 of the newest ten, and that number is replaced rather than amended** — numerator and denominator from rows written after the mechanism is fixed, the current 4 kept as the record of what was measured under the unnamed condition.

### Reading C — require the opponent to be on camera

The criterion would ask that an episode shows **two fighters in the frame**, not one fighter walking: `valid:live` additionally requires the opponent sprite to be drawn and moving within the window, which the harness can already report (`opp_span`, `them_span_range`, and now `drawn_orange_xc` in the trace).

What it does with tonight's numbers:

- **It refuses 16 of the 54 rows the floor admits** — the 231-941 px walks beside a still opponent. Those are `valid:live` today.
- **It admits short-path rows the floor refuses**: of the **28** rows under 150 px, **16** have an opponent spanning **50 px or more** (up to 984 px, median 73.5 in that group against our 95). Whether those opponents were drawn in the camera window is not on disk yet; `drawn_orange_xc` is the field that answers it.
- One measure disagrees with the other on exactly those rows: the drawn side says **`opp_span` 0.0** with `consistent: true`, the record side says **`them_span_range` 72-1108 px** over ~2000 positions. Which of the two is the opponent is a reader question, of the same class as the attribution defect, and it must be settled before any count under this reading is believed.

**Effect on target 2 under C: not yet countable, and that is a fact rather than a hedge.** The per-row on-camera flag does not exist for the rows already written, so the honest arithmetic tonight is 16 refusals among 54 admissions and up to 16 admissions among 28 refusals, not a target-2 number.

**Why C needs his authorisation and a fresh pre-registration, not an amendment.** Inventing a criterion after seeing which rows fail is exactly what pre-registration exists to prevent: the same data that suggests it also decides whether it works, and a threshold chosen that way will pass. So C is offered as a **new criterion to be registered with its own metric, threshold and falsifier before any row is counted under it** — not as a patch to the floor.

### What all three readings leave alone

`P1_X_RANGE_MIN` is `150.0` today under A, B and C, and no code moves on any of them until Ruggero says which one he is acting on. The camera ruling (`2026-12-07T00:23Z`) is unaffected: that check was replaced by measurement; this one needs a judgement about what its numbers mean, and C additionally needs a registration.

## 2026-12-07T20:20Z — ENGINEER: the "six hours with no display" did not happen, and the inert-opponent finding survives the exclusion

The alarm was that vnc88 was recreated at 19:00:02 with the trainer untouched since 12:37, so up to six hours
of rows might have been written with the emulator drawing nowhere. Measured, it does not hold, on three
independent grounds.

**1. The rows are their own proof of a display.** Every episode grabs `:88` with ffmpeg and reports the sprite
centroid; a dead display cannot produce that number. Rows that drew, by hour (UTC): 12Z 5 of 6, 13Z 9 of 11,
14Z 6 of 15, 15Z 7 of 7, 16Z 13 of 13, 17Z 8 of 9, 18Z 17 of 17. There is no stretch in which rows stopped
drawing - only 14Z is majority-no-draw, and those rows are room 31 with `samples 0` (the enter loop, no episode)
or `invalid:reader-id-mismatch`. 16 of 164 rows carry no sprite measurement at all, listed below.

**2. The vnc88 restart is a cycle boundary, not a headless trainer.** `run_train_loop.sh kill_wine_side` kills
the `proot`/`Xvfb :88` pair at every cycle start and `nidlinux` creates a fresh Xvfb per instance; x11vnc dies
with the display it was attached to, so the watchdog recreated vnc88 at 19:00:02, 41 s after the 18:59 cycle.
The current Xvfb :88 is 10 minutes old (`Mon Dec 7 18:59:21`), which is the cycle, not a recovery from a
six-hour outage. x11vnc is a viewer: the game draws into `:88`, not into x11vnc.

**3. The harness refuses a headless launch** (`nidlinux.py:407 assert_display(pid, display)`, "refuse to
continue on a headless launch"), so a row that exists passed a display check at launch.

**Affected rows, marked: 16 without any sprite measurement** - `g4i1r0` (00:38), `g5i1r0` (04:10, samples 0),
`g5i1r2` (04:13), `g0i1r2` (12:58, samples 0), `g1i1r1` (13:22, samples 0), `g1i1r2` (13:24), `g3i1r0` (14:09),
`g3i1r1` (14:11, samples 0), `g3i1r2` (14:14, samples 0), `g4i0r0` (14:16, samples 0), `g4i0r1` (14:18,
samples 0), `g4i0r2` (14:20, samples 0), `g4i1r0` (14:22, samples 0), `g4i1r1` (14:24, samples 0), `g4i1r2`
(14:26, samples 0), `g3i1r2` (17:04). Ten of the sixteen have `samples 0`, so they enter no statistic anyway.

**Recomputed with them excluded:**

| set | rows | floor-admitted | inert opponent among them | floor-miss |
|---|---|---|---|---|
| all since boundary | 164 | 54 | **16 (30%)** | 29 |
| excluding no-sprite rows | 148 | 50 | **16 (32%)** | 29 |
| excluding also `samples <= 100` | 143 | 50 | **16 (32%)** | 29 |

The four floor-admitted rows removed by the exclusion were none of them inert, so the percentage goes up, not
down. **Every one of the 16 inert-opponent rows the floor admits has a real sprite measurement** (grabbed
centroid and `consistent: true`): `g6i1r3 -8.8`, `g7i0r0 -16.2`, `g7i1r0 -9.4`, `g1i1r3 -8.6`, `g3i0r1 -8.8`,
`g4i0r3 -18.0`, `g7i1r3 -8.9`, `g0i0r1 -16.0`, `g1i0r3 -18.0`, `g1i1r3 -7.7`, `g2i0r1 -7.8`, `g2i1r0 -9.0`,
`g2i1r2 -7.6`, `g6i0r3 -17.0`, `g6i1r3 -9.0`, `g7i0r0 -16.2`. An inert opponent in a row that drew is not a
dead-display artifact; it is a statue, exactly as `inert_opponent: true` says.

Target 2 on the newest ten: 4 of 10 as `valid:live`; **3 of 10** among the rows that drew. Unchanged in
substance.

## 2026-12-10T01:46Z — Judge's audit of PLAN_SELFPLAY's deletion table (d006b5f): five reasons hold, two do not as written, and two things in the plan are not buildable yet

The table below is the project's memory of what not to rebuild, so a reason that is wrong is worse than no reason: it gets re-litigated when someone finds the counter-example. Verdicts are CONFIRMED, CORRECTED (the deletion stands, the reason does not) or UNVERIFIED (no record in the tree).

| Removed | Verdict | Evidence, with pointers |
|---|---|---|
| `_P2_MIRROR` as the opponent | **CORRECTED** | The deletion stands; the stated reason does not. Nothing measured "coin flips": mirror play produced **0 round boundaries in 25 s** of scripted play (`LIMITATIONS.md:55`), and three P1 policies including mirror produced **0 in-play advances in 20 episodes**, all 10 outcomes being the game's own forfeit (`LIMITATIONS.md:59`). A terminal reward from mirror play was not noise, it was absent. The mirror itself is `train_win.py:1132`, and the wrong-direction mapping is recorded as a defect of it at `DIALOGUE.md:59`. |
| Window-based episodes (5-30 s) | **CONFIRMED** | There was no in-play boundary to anchor on: 0 in 25 s of mirror play (`LIMITATIONS.md:55`), 0/20 across three policies (`LIMITATIONS.md:59`). Windows therefore could not respect a reset, and the later liveness rows show the same shape: 7 of the 8 rows that counted as fought were room 29 with no round boundary. |
| Proxy rewards: travel, proximity, press, block | **CORRECTED** | The deletion stands; "each taught its pathology - pacing, hugging, whiff-mashing, turtling" has **no record in this repo**: those four words return zero hits across `DECISIONS.md` and `LIMITATIONS.md`. What is evidenced is different and sufficient: travel was measured through a camera factor defined from the pair it explained, so it was tautological (`a1fdf64`, and the five conditions in `87c57b9`); proximity was recorded at **0.0** in the shipped terms (`DECISIONS.md:1132`); and the reward control was **frozen** (`f6ead71`) because no term had been tied to an event. Delete them for "never validated against an event", not for a pathology nobody wrote down. |
| The 150 px liveness floor | **CONFIRMED, one caveat** | It certifies walking: **16 of the 54** rows it admits sit beside an opponent whose sprite never moved in frame (`d79cca0`), and the freeze is real: **4 of 64 (6%)** direction-held episodes today, **11 of 129 (9%)** yesterday (`ac7e684`). Caveat: on those same 16 rows the drawn measure (`opp_span 0.0`) and the record measure (`them_span_range` 72-1108 px) disagree, so "never on screen" holds for the drawn field only (`3befc79`). In a league the floor is deletable for a stronger reason than its error: the reward is HP-based, so there is no liveness label left for it to gate. |
| `opp_span`, `drawn_*_delta` as measurements | **CONFIRMED** | `opp_span` reads **0.0 or above 1e6 in 39 of 157** rows since the boundary (read 18:2xZ), and `inert_opponent` is computed from it. At the first audit of the drawn fields, **all 14 rows carrying them had exactly two reads and none had three** (`a1e820b`); by the 18:2xZ read 31 rows carried them and 6 had three. A two-point summary cannot show a mid-window freeze, and `tools/drawn_reads_guard.py --require-series` refuses that claim by exiting 1. |
| The in-memory artefact assembly | **UNVERIFIED** | No record of a 39-hour dump or of 18 GB of targets exists anywhere in the tree: `18 GB`, `39 hour` and `teacher` return nothing but this plan. The deletion stands on the architectural point - the three ways of verifying the dump all need the RAM first - but **state that reason and drop the anecdote**, or produce the run log and the commit that measured it. |
| Training inside `train_win.py` | **CONFIRMED** | Measured today: **3,973 lines** (the plan says 3,700; the file grows). Input, FSM, reward and logging are one function chain, and one live trainer maps it, so nothing new may be added to it while a run is up. |

### Two things in the plan that cannot be built yet, named here rather than discovered at S2

1. **The reward has no signal.** `r_t = dHP(opponent) - 0.85 * dHP(self)` needs HP per fighter from the internal log. **There is no HP reader in the tree**: a grep for HP/health across `code_pau` returns no read of a fighter's health, and `LIMITATIONS.md:28` records that the life/death variable (`dead`, `FLAG_P1/FLAG_P2`) never drops because it is a mapping-bounds check. So S0 as written (keys register, log lag) can pass in full while the reward is unbuildable.
2. **S2's gate needs a winner that is not readable unattended.** "Log damage agrees with the visual winner on all 50" - the winner is readable today only as the HUD `YELLOW WINS:`/`ORANGE WINS:` digits **drawn on the READY screen** (`MEMORY.md:653-657`), which needs a human or a variable that is still unmapped (`myroundswon`/`hisroundswon`, `LIMITATIONS.md:28`). "50 unattended rounds" and a human-read winner cannot both hold, so this gate would either be scored by the same log it is meant to check, or not be scored at all.

**Verdict on the plan as a whole:** the deletions are right except for two reasons that would mislead the next person, and the plan needs one added stage before S0 - the **signal gate** - whose job is to prove HP and the round winner are readable, with a dose and a falsifier, before any league code is written. That stage is pre-registered in the entry that follows.

## 2026-12-10T01:47Z — Stage gates and pathology alarms pre-registered before the stages are built: the numbers that pass, the numbers that stop us, and one stage (S-1) added because the reward has no signal yet

Written before any league code exists, so that a gate cannot be chosen after seeing the result. A gate claim arrives as a run directory plus the command that produced the numbers; the verdict names the numbers seen. **Any gate missed stops the next stage** - it is not retried with a looser bar, and it is not "extended by one more batch" without a written reason and a fresh registration.

### S-1 (new): the two signals the whole plan rests on must be readable

This stage exists because S0 as written passes on keys and lag while the reward stays unbuildable.

| what | passes when | fails, and we stop, when |
|---|---|---|
| **HP per fighter** | **10 scripted hits** lower the opponent's HP monotonically, and **10 no-hit intervals** leave both HP values unchanged; a planted fault (HP read from the wrong slot) is caught by the same test | HP moves without a hit, or does not move on a hit, on any of the 10; the signal is then absent and no reward can be computed |
| **Round winner** | **10 rounds with a known outcome** read correctly 10/10 (scripted forfeits plus KOs if obtainable), and **5 undecided rounds return `unknown`** rather than a guess | any known outcome misread, or any undecided round returns a winner; a winner reader that guesses is worse than none |
| **Round end** | the round-end event fires on **10/10** endings the game itself declares (KO, double KO, timer) across at least two ending kinds | it fires only on forfeits, which is the state measured in `LIMITATIONS.md:59` (10/10 outcomes were the game's own forfeit) |

**No league code is written until S-1 passes on both signals.** If neither HP nor the winner can be read, the plan is re-argued, not patched: an off-policy learner needs a reward and a terminal outcome, and inventing either from pixels is what this project has spent two weeks disproving.

### S0 (plumbing) - as written, plus the control that makes it mean something

* Pass: **walk, attack and block each register 20/20**, read from the log (the record step matches the key's sign), and **20 suppressed attempts register 0/20**. The second half is not optional: motion-only liveness read the title attract demo as a live arena once already.
* Pass: log-to-screen lag **median <= 100 ms and p95 <= 200 ms** over 100 timestamped presses.
* Fail: any control detection, or p95 above 200 ms, or a loop rate that is not the rate reported.

### S1 (reset) - fifty resets, five starting states, nobody helping

* Pass: **50/50 resets verified** (both bars full, timer at its start and counting, round 1, character id unchanged), **10 from each of 5 distinct starting states**, **median latency <= 10 s, p90 <= 20 s**, **zero manual interventions**. One manual step fails the gate - "no human recovery" means zero, not few.
* Pass: a **planted fault** - one wrong menu key in the reset sequence - is caught by the verifier in **5/5** attempts. A verifier that cannot fire is not a verifier.
* Fail-stop: **2 consecutive unverified resets** stops the stage and the sequence is reported as the finding.

### S2 (two slots) - fifty unattended rounds, damage against winner

* Pass: **50/50 rounds unattended**, both slots driven (each slot's key stream non-empty and not identical to the other's), **0 false live-round classifications**, and **log damage agrees with the winner on 50/50**.
* The winner labels must be **written blind**: the label is recorded from the READY screen before the log for that round is read, and both are stored. A label read after the log is a copy of the log.
* Control: a **forced forfeit** must classify as an ended round, not as live or undecided; if a forfeit counts as a live round, S2 fails on the control regardless of the other numbers.
* Fail-stop: any false live classification, or **any** disagreement between the damage record and the winner, stops the stage; rounds from that build are not used for learning.

### S3 (the league) - a damage improvement that survives a confidence interval

* Baseline: damage ratio against the CPU anchor, **HP dealt divided by HP taken per round**, over the **last 200 anchor rounds of S2**.
* Pass, within **1,000 rounds**: damage ratio against the anchor **>= 1.20 x baseline**, with a **bootstrap 95% CI over rounds excluding the baseline**, and **no alarm in the first 500 rounds**.
* Fail: at 1,000 rounds the CI includes the baseline. That is "no learning", not "needs more rounds"; extending to 2,000 needs a written reason and a fresh registration.
* Fail: any alarm in the first 500 that is not cleared within 100 rounds.

### S4 (scale) - four instances without leaks

* Pass: **4 instances x 50 rounds**, emulator restart at every 50 rounds succeeding **4/4**, **no leaked processes** after shutdown, **RSS growth under 5% per instance over 200 rounds**, and no round lost to display contention.
* Fail: a restart that loses a round, or RSS growth that does not flatten, or any instance reaching a round the log cannot account for.

### Pathology alarms - threshold, and what each one means when it fires

In a self-play league the likely shape of a real failure is a **win rate that looks fine while the game degenerates**, so these are computed from the log on a trailing **100-round** window and are reported beside the win rate every time. An alarm clears only after **two consecutive windows** below threshold. Alarms are computed from the log, never from the policy's own report.

| Alarm | Threshold | What it means, and what we do |
|---|---|---|
| **Timeouts** | more than **30%** of the trailing 100 rounds end in a timeout | The policy is being paid to stall. Freeze promotion, re-derive the terminal signs (timeout loss -1.2 against a discount that already favours losing late), and check whether HP difference is what the agent is actually optimising. Do not raise the threshold. |
| **Mutual pacifism** | **10%** of timed-out rounds in the window have both fighters under **5% max HP** taken | Both slots have converged on non-engagement, which is a stable equilibrium and not a learning transient. Stop collecting, run anchor rounds only until damage returns; the win rate over that window is not reportable. |
| **Damage collapse while the win rate holds** | win rate at or above baseline **and** HP dealt per round down **more than 30%** against the S2 baseline | The wins are being won without fighting - on timing, on stalling, or on the reset. Treat as a regression even though the headline number is unchanged, and do not report the win rate without the damage figure beside it. |
| **Pool collapse** | one opponent above **60%** of sampled rounds in the window | The league is playing one opponent and the win rate no longer measures the policy. Raise the anchor share to **50%** and re-baseline; win rates either side of that change are not comparable and must not be plotted as one line. |

**What a fire is worth.** Each alarm names a number, a window and a consequence. A fire that is argued away rather than measured - "it is only this batch" - is the failure this table exists to prevent, so a cleared alarm is recorded with the two windows that cleared it, in the same place as the fire.

## 2026-12-10T20:07Z — Stage gates and pathology alarms re-registered for real Nidhogg (`0fb45d9`), superseding the HP and round-timer parts of `0124e1d`

`PLAN_SELFPLAY.md` (`0fb45d9`) drops HP bars and round timers because Nidhogg is one-hit kills, tug-of-war rooms, and match-end by reaching the last room or a runner timeout (draw `-0.2`). This entry pre-registers the matching gates before `nid-engineer`'s S-1 numbers arrive. `0124e1d` (`DECISIONS.md:5275-5333`) is left untouched; the superseded lines are named below, and every other line of `0124e1d` (`:5277`, `:5294-5295`, `:5300-5301`, `:5324` two-window clearing, `:5333`) stays in force.

### Lines of `0124e1d` superseded by this entry

* `DECISIONS.md:5279-5289` (`S-1` HP per fighter, round winner, round end on KO/timer): **superseded in full** by S-1 below (room transitions, death, match end).
* `DECISIONS.md:5293` (`S0` `walk, attack and block`): `block` is **superseded** by `jump` (`walk/attack/jump` 20/20, 20 suppressed 0/20, `PLAN_SELFPLAY.md:135`); lag bounds at `:5294-5295` stay against `online.log`.
* `DECISIONS.md:5299` (`S1` reset verification clause `(both bars full, timer at its start and counting, round 1, character id unchanged)`): **superseded** by the S1 reset verification clause below; the 50/50 count across 5 starting states, latency bounds (`median <= 10 s`, `p90 <= 20 s`), zero manual interventions, planted fault `5/5` (`:5300`), and fail-stop (`:5301`) stay.
* `DECISIONS.md:5303-5308` (`S2` rounds, log damage vs READY-screen winner): **superseded** by S2 below (50/50 unattended matches, blind screen label of the winner vs event record).
* `DECISIONS.md:5310-5315` (`S3` HP damage ratio `>= 1.20x` over 200 anchor rounds): **superseded** by S3 below (win rate and kill ratio with bootstrap 95% CI over matches).
* `DECISIONS.md:5317-5320` (`S4` scale): unit `rounds` updated to `matches` (`4 instances x 50 matches`, restart every 50 matches `4/4`, no leaked processes, RSS growth `< 5%` over 200 matches, no match lost or unaccounted for).
* `DECISIONS.md:5324-5331` (`Pathology alarms` `100-round` window and four table rows): **superseded** by the `100-match` window and four Nidhogg rows below; log-only calculation and the two-window clearing rule (`:5324`, `:5333`) stay.

### S-1: three signals before any league code

Written before S-1 numbers arrive. No league code (`league/agent.py`, `league/league.py`, `league/roll.py`) is written until S-1 passes; passing also locks the slot end-room map, spawn `x` values, runner timeout, and provisional reward weights (`r_room +/-0.5`, `r_kill +/-0.1`, `r_T +1.0/-1.0/-0.2`) in a follow-up entry.

| what | passes when | fails, and we stop, when |
|---|---|---|
| **Room transitions** | `online.log` agrees with the memory room index (`outcome_events.round_boundary`) on **every transition** across menus and arena rooms (0 mismatches); wall-clock flush lag is **median <= 200 ms and p95 <= 500 ms**; `online.log` timestamps are **monotone non-decreasing** across the session; a planted fault (e.g. stale `online_prev.log` / pre-transition line or wrong room map) is caught | any log-vs-index mismatch, p95 flush lag > 500 ms (block-buffered log: `r_room` must then read the room index instead), non-monotone timestamps (e.g. `7f73595` `1:51:45` after `1:57:10` unexplained), or planted fault uncaught |
| **Death** | **10 kills each way** (10 P1-kills-P2 and 10 P2-kills-P1, `20/20` total) change the chosen field (`have154`/`have242` `1 -> 0` or mapped death field); **10 kill-free intervals** (>= 5 s each with movement/whiffs) leave both fields **unchanged (`0/10` false fires)**; a planted fault (wrong slot / inverted attribution) is caught | any of the 20 kills missed, any kill-free false fire, or planted fault uncaught; if no clean death field holds, `r_kill` is dropped (`r = r_room + r_T`, `PLAN_SELFPLAY.md:80`) with a written note rather than training on a proxy |
| **Match end** | **10 matches with a known outcome** (covering both P1 and P2 reaching their end room, not forfeits only) read **10/10** correctly from the event record; **5 undecided / in-progress intervals** return **`unknown`** (`5/5`); a planted fault (swapped end-room-to-slot mapping or inverted winner) is caught | any known outcome misread, any undecided interval returning a winner, or planted fault uncaught |

The S-1 report also records, measured not assumed: (a) which `rCastleLeft*` / `rCastleRight*` / `rMatchStats` rooms belong to each slot's end, (b) spawn `x` per slot in `rCastleCenter` (with tolerance), and (c) measured match durations used to set the runner timeout before S2.

### S0 (plumbing)

* Pass: **walk, attack and jump each register 20/20** from the log/memory step, and **20 suppressed attempts register 0/20** (`PLAN_SELFPLAY.md:135`).
* Pass: `online.log` / event-to-screen lag **median <= 100 ms and p95 <= 200 ms** over 100 timestamped presses (`0124e1d:5294`).
* Fail: any control detection on suppressed attempts, p95 > 200 ms, or an unverified loop rate (`0124e1d:5295`).

### S1 (reset verification)

* Pass: **50/50 resets verified**, **10 from each of 5 distinct starting states** (e.g. `rMatchStats`, mid-match `rCastleCenter`, off-center arena room, pause menu, `rLevelSelect`/`rOnlineLobby`), **median latency <= 10 s, p90 <= 20 s**, **zero manual interventions**.
* Reset verification check (all four must hold): (1) `online.log` writes `rCastleCenter` with a timestamp **after** the reset started; (2) both fighter presence flags read **`1/1`**; (3) both fighters' `x` positions match their S-1 **spawn `x`** values within S-1 tolerance; (4) character IDs are **unchanged** across the reset.
* Planted fault & fail-stop: a wrong menu key (or stale pre-reset `rCastleCenter` line) is caught by the verifier **5/5** (`0124e1d:5300`); **2 consecutive unverified resets** stops S1 (`0124e1d:5301`).

### S2 (two slots)

* Pass: **50/50 unattended matches**, both slots driven (each slot's key stream non-empty and not identical to the other's), **0 false live-match classifications**, and **the event record agrees with a blind screen label of the winner on 50/50**.
* Blind labeling rule: the screen label (recorded from the end-of-match / winner screen grab) is written to disk **before** the event record (`online.log` / room index) for that match is read, and both are stored; a label read after the event record is a copy, not a check.
* Control: a forced forfeit / Escape exit from a live match must classify as an ended/aborted non-win, never as live or as a match win for either slot.
* Fail-stop: any false live-match classification or **any** disagreement between the blind screen label and the event record winner stops S2; matches from that build are not used for learning.

### S3 (the league)

* Baseline: **match win rate** and **kill ratio (`kills_ours / kills_theirs`)** against the anchor (deterministic scripted policy in `league/slots.py` + fixed S2 anchor snapshot) over the S2 anchor matches (at least 50 anchor matches; exact `N_baseline` recorded before S3 starts).
* Pass, within **1,000 matches**: both **match win rate** and **kill ratio** against the anchor beat the S2 baseline, with the **bootstrap 95% CI over matches** (10,000 resamples) for both `(win_rate - baseline_win_rate)` and `(kill_ratio - baseline_kill_ratio)` **strictly above 0** (excluding the S2 baseline), and **no alarm in the first 500 matches**. Raw kills/match and net rooms/match are reported alongside.
* Fail: at 1,000 matches either 95% bootstrap CI still includes the S2 baseline (that is "no learning", not "needs more matches"; extending to 2,000 needs a written reason and a fresh registration), or any alarm fires in the first 500 matches.

### Pathology alarms (Nidhogg terms)

Computed from `online.log` and the memory event log on a trailing **100-match** window and reported beside the win rate every time. An alarm clears only after **two consecutive windows** below threshold, with both clearing windows recorded beside the fire (`0124e1d:5324, 5333`).

| Alarm | Threshold | What it means, and what we do |
|---|---|---|
| **Timeouts** | **> 30%** of the trailing 100 matches end in a runner timeout (draw `-0.5`) | The policy is being paid to stall. Freeze promotion, inspect timeout `-0.5` vs loss `-1.0` under `gamma = 0.999` (`-0.2032` discounted at 60 s / 900 steps) and match lengths against the S-1 timeout bound (`T_max = 90 s`); do not raise the threshold. |
| **Mutual pacifism** | **>= 10%** of timed-out matches in the window have **0 kills and 0 room transitions** | Both slots converged on non-engagement, a stable equilibrium rather than a learning transient. Stop collecting, run anchor matches only until kills and room transitions return; win rate over that window is not reportable. |
| **Kills or rooms collapse while win rate holds** | on trailing **anchor matches (`>= 50` anchor matches)**, win rate at or above S2 anchor baseline **and** **kills per match or room transitions per match** down **> 30%** against the S2 anchor baseline | Wins are coming without active fencing (timeout/forfeit/reset artefacts). Treat as a regression even though headline win rate holds; do not report win rate without kills/match and rooms/match beside it. |
| **Pool collapse** | one opponent **> 60%** of sampled matches in the window | The league is playing one opponent and win rate no longer measures general play. Raise anchor share to **50%** and re-baseline; win rates either side of that change are not comparable and must not be plotted as one line. |

## 2026-12-10T23:25Z — S-1 Verdict: PASS (`5564d21`, `e5b0d2f`, checklist `2903709`) — S-1 baselines locked and `2f3b3a3` amendments applied; S0 cleared

Independent critic audit of `5564d21` (`code_pau/league/{fsm,fsm_test,sampler,s1_signals,s1_analyze}.py`, `code_pau/tools/s1_measure.py`) and run artifacts at `pippi:~/nf-p/pau86/results/s1/full/` (sha256 verified identical between Mac and `pippi`). Every requirement of `e5b0d2f` and `2903709` §§1–6 passes; `nid-engineer` is cleared to begin **S0 (plumbing)**.

### Verified S-1 results (`5564d21`, re-run by critic on `pippi`)

* **Hygiene & reader fixes (`2903709` §§1–2):** `league/{agent,league,roll}.py` do not exist; `cpu_probe.py` and `fixtures/screens/` removed from git (one untracked copy remains on `pippi:~/nf-p/code_pau/tools/cpu_probe.py` — delete before S0). `fsm_test.py` passes `2/2` (`0.001 s`), verifying `online_prev.log` rotation, `Nidhogg ... started` 12h/24h headers, midnight rollover, backward-jump detection, transient `0` (`__Setup`) filtering, `ID_MIN..ID_MAX = 90000..200000`, `sane()` enforcement, pid-scoped `/tmp/` paths, `n.memory_many` + `+0xB4/+0xB8` pinning, and `read_spy_state` `seq` checks. `.npz` trials carry explicit `valid` masks (`all_valid_reads: true`, `0` dropped reads).
* **Signal 1 — Room transitions:** **`74/74`** logged transitions (`4 -> 17 -> 26..32 -> 20`) matched `online.log` vs `round_boundary` (`0` mismatches, `0` zero-flickers; 1 pre-lobby `50 -> 2` transition is unlogged by the game as expected). Flush lag vs `nid_watch_<pid>`: `median = -17.33 ms`, `p95 = -15.35 ms`, `max = -14.78 ms` (`<= 200 / 500 ms`). `online_snapshot.log` (`250` rows) and all **`45/45`** `online*.log` files scanned under `~/nf-p` (`1,296` lines, `33` PM-header 24h logs) are strictly monotone (`0` backward jumps; the `7f73595` `1:51:45` anomaly was `online_prev.log` sorting after `online.log`). Planted Fault #1 (`stale_log`, `room_map_mismatch`, `missing_log_transition`): **`3/3` caught, each `rc=2`**.
* **Signal 2 — Death (`+0xB4` `idchange`):** **`10/10`** P1->P2 + **`10/10`** P2->P1 = **`20/20` victim-only**, **`0/20` attacker** (independently confirmed across all 20 `.npz` arrays); **`10/10`** kill-free intervals (`5.81..5.85 s`, min `5.81 s >= 5.0 s`, `kill_seen_on_screen == False` on `10/10`) have **`0/10` false fires**; **`0/30` false fires** across all 30 live room transitions in the 10 decided matches (`dw1_destroyed` false-fired `9/30` times on room advances and `present` missed `1/20` on fast heap reuse, so **`+0xB4` `idchange`** is locked). Planted Fault #2 (`wrong_slot`): victim fires drop **`20/20 -> 0/20`**, attacker **`20/20`**, **`rc=2`** (`s1_measure.py death --reuse --fault wrong_slot` and `league.s1_analyze --discover 6 --fault wrong_slot`).
* **Signal 3 — Match end:** **`10/10`** decided real end-room wins (`5/5` P1 + `5/5` P2; `*_blind.json` timestamps confirmed written `0.93..0.96 s` after `mem_ev` `room=20` and before `trace.json`, banner pixel separation `2680` vs `0`) matched per-match `end_room_of[slot]`; **`5/5`** undecided intervals (`4` active fighting in `rCastleCenter` + `1` Escape/pause `FORFEIT` `29 -> 20`) returned **`"unknown"`**. Planted Fault #3 (`swapped_endroom`): agreement drops **`10/10 -> 0/10`**, **`rc=2`**.

### Locked S-1 baselines & `2f3b3a3` parameter amendments (now binding in `PLAN_SELFPLAY.md`)

1. **Dynamic per-match spawn-side & end-room rule:** spawn sides flip across matches (`P1` left in `8` matches, `P1` right in `2`: `m02_p1`, `m05_p2`). `left_spawner (dir=+1) -> 32 rCastleRightEnd -> 20 rMatchStats`; `right_spawner (dir=-1) -> 26 rCastleLeftEnd -> 20 rMatchStats` (`10/10`). S1/S2/league canonicalization binds `dir_of[slot] in {+1, -1}` and `end_room_of[slot]` dynamically at match start (`spawn_x[1] < spawn_x[2]`).
2. **Spawn `x` bands in `rCastleCenter (29)` (`n=11` each side):** left spawn `936.7 px` (`934.0..937.0`), right spawn `1063.0 px` (`1063.0..1063.0`) -> S1 reset check requires `{spawn_x[1], spawn_x[2]}` within **`+-10 px`** of `{936.7, 1063.0}`.
3. **Match durations & runner timeout:** `10` decided matches ran `31.89..35.95 s` (`median = 33.65 s`, `p95 = 35.85 s`) -> locked runner timeout **`T_max = 90 s`**.
4. **Reward, learner, and league parameters (`2f3b3a3`, updating `e5b0d2f` & `PLAN_SELFPLAY.md`):**
   * **Algorithm & discount:** **Double-DQN with 1-step** off-policy TD targets, **`gamma = 0.999`** (half-life `692.8` steps = `46.2 s` at 15 Hz), replacing Discrete SAC + 5-step returns + `gamma = 0.995`.
   * **Reward coefficients:** **`r_room = +-0.15`** (or potential-based `gamma * Phi(room') - Phi(room)`, `Phi(d) = 0.15 * d` for `d in {-3..+3}`, `d = 0` on `33`, **`Phi(terminal) = 0` on `done=True`** so `r_room(T-1) = -Phi(s_{T-1})`), **`r_kill = +-0.05`** on `+0xB4` `idchange`, **`r_T = +1.0` (win) / `-1.0` (loss) / `-0.5` (timeout draw)**.
   * **Observations & replay:** include `t_remaining / T_max in [0, 1]` in `agent.py`; mask `k`-frame stacks across `episode_id` boundaries (clamp to frame `0` of `episode_id[idx]`, zero bootstrap on terminal `done`).
   * **League, anchors & S4:** 50/50 P1/P2 learner slot randomization with dynamic `dir_of[slot]` canonicalization; deterministic scripted baseline in `league/slots.py` (no game CPU); **`25%` anchors** (scripted baseline + fixed S2 anchor snapshot); PFSP floor `>= 0.05`; evaluate `S_new` over `K = 20` matches against nearest predecessor `S_prev` and **keep `S_new` / evict `S_prev`** when `S_new` wins `> 95%` (`>= 19/20`), never evicting anchors; Alarm #3 restricted to trailing **`>= 50` anchor matches** (`e5b0d2f` table updated above); single-process `roll.py` for S0–S3 and single-learner / multi-`iid` async collection (or disk queue) for S4.
## 2026-12-11T17:50Z — S0 Verdict: PASS (`a61bff4`, `e5b0d2f`, `1a030a4`) — `HOLD_MS = 80` (`spy_edge`) locked; S1 cleared (`reset_round` 50-reset gate)

Independent critic audit of `a61bff4` (`code_pau/tools/s0_measure.py`, `708` L, sha256 `2ec28566b2af66a6456a3518582113b2aa2b4d978d4ddfc1b85928d03118ad77`, byte-identical between Mac and `pippi:~/nf-p/code_pau/tools/s0_measure.py`) and live run artifacts at `pippi:~/nf-p/pau86/results/s0_v2/` (`s0_raw.json` `62,613` B sha256 `d45a1779c90aa50d0e15b01042bb510694e12e522e042673f9b93a770fabe42b`, `s0_summary.json` `5,061` B sha256 `0b917f91bf1e79835cba41e009bedc98ce87bfb7e7fccb50d3c15af376f0f28c`, re-run read-only via `--reuse` and all 5 `--fault` flags on `pippi`). Every gate in `DECISIONS.md` (`e5b0d2f`, `0124e1d`) and `1a030a4` passes; `nid-engineer` is cleared to run **S1 (`reset_round()` 50-reset gate)**.

### Verified S0 results (`a61bff4`, re-run by critic on `pippi`)

* **Role/colour binding & locked hold:** `role_type_map = {1: 155, 2: 244}`, `role_colour_map = {1: "yellow", 2: "orange"}`. Hold sweep (`n=6` each): `spy_edge` `6/6` at `20/35/50/80/120 ms` (`send_median = 22.63/39.05/53.39/84.13/123.38 ms`, `80 ms` `p95 = 84.39 ms`); `spy_key` `6/6` (`80 ms` `send_median = 82.14 ms`); `xdotool` `6/6` (`80 ms` `send_median = 108.71 ms`). **Locked:** **`HOLD_MS = 80`**, **`actuation_mode = "spy_edge"`**.
* **Action gate (`120` trials = `20` active + `20` live-arena suppressed per action, `10` P1 + `10` P2 each, `10` silent + `10` opp-active controls):**
  * `walk`: **`20/20`** active (`dx * sign >= 2.0`, balanced `5+5` P1 and `5+5` P2 across `+/-1`), **`0/20`** suppressed, `slot_balance_ok: true`.
  * `attack`: **`20/20`** active (`dx * facing >= 1.5` and `roi_l1 >= 80000`, `roi_l1` `[176265, 255408]` min/med, `body74_bound = 20/20`, `spr_changed = 20/20`), **`0/20`** suppressed (`roi_l1` `[49189, 168422]` med/max, `body74_bound = 20/20`, `spr_changed = 0/20`), `slot_balance_ok: true`.
  * `jump`: **`20/20`** active (`dy >= 15.0`, `min_dy = 38.0`), **`0/20`** suppressed (`max_sup_dy = 0.0`), `slot_balance_ok: true`.
* **100-press latency (`50` P1 + `50` P2, `0` censored misses):** `n_mem_hits = 100/100` (`median = 32.92 ms`, `p95 = 37.29 ms`, `max = 38.14 ms`), `n_scr_hits = 100/100` (`median = 80.36 ms`, `p95 = 96.65 ms`, `max = 97.05 ms`), both within `<= 100 / 200 ms`; paired `scr - mem` `median = 47.89 ms`, `p95 = 63.68 ms` (plus S-1 `online.log` flush lag `median = -17.33 ms`, `p95 = -15.35 ms`).
* **Loop Hz & 60 Hz `TimedFrameStream` (`spy_edge` batched `kd`/`ku`):** `unthrottled` (`10.0 s`, `4140` steps) = **`413.87 Hz`** (`read_drops = 0`, `grab_dt_ms` med/p95/max `16.67/17.11/17.91 ms`, `frame_age_ms` med/p95 `8.29/15.83 ms`, `p1/p2_moved_steps = 154/158`); `paced_15hz` (`60.01 s`, `899` steps) = **`14.98 Hz`** (`step_ms` med/p95 `66.73/66.90 ms`, `ft_read_ms_median = 1.54 ms`, `cmd_ms_median = 1.61 ms`, `grab_dt_ms` med/p95/max `16.67/16.84/18.03 ms`, `frame_age_ms` med/p95 `7.42/15.75 ms`, `read_drops = 0`, `p1/p2_moved_steps = 897/898`).
* **Planted faults (`s0_measure.py run --reuse --fault ...`):** clean `--reuse` exits `0` with byte-identical `s0_summary.json` (`PASS: true`); all `5/5` faults (`wrong_slot`, `wrong_sign`, `suppressed_fake`, `lag_exceeded`, `hz_stalled`) exit `2` (`PLANTED FAULT CAUGHT: ...`). Unit tests: **`42/42 OK`** on `pippi` (`0.860 s`) and Mac (`0.689 s`), plus **`14/14 OK`** (`_claim_entry_health_test.sh`, `0.017 s`).

### Documented partial-observability & S2 carry-forward items (do not block S1)

1. **Sword/armed partial observability:** `sword_probe` (`54` siblings across types `[74, 136, 154, 156, 182, 210]`) showed ROI `white_y_mean` shifting `151.0 -> 143.8 / 151.6 / 157.9` across `neutral/high_w/low_s/attack_f` while the `12` sampled non-fighter sibling records stayed static; `sword_height`/`armed` stays out of S2 `10`-D `obs` as an accepted partial-observability limit.
2. **S2 pre-requisites in `league/` before `roll.py` runs live (`a61bff4` + `cd6d70d`):** (a) `155/244` `+0xD8` facing is frozen at `1.0` in play while `type 74` body record (`id == fighter_id + 1`) flips `-1.0/+1.0`, so bind `type 74` `+0xD8` in `league/fsm.py`/`roll.py` (or drop `me_face`/`them_face` from `canonical_obs`); (b) port `TimedFrameStream` `60 Hz` `320x200` `-fflags nobuffer -flags low_delay` flags to `league/roll.py` / `FrameStream`; (c) resolve the two `cd6d70d` `roll.py` gaps (`_init_fighters` passing verified `{addr, id, type}` from `reset_round()` instead of `max(id)` re-scan, and wiring `AlarmTracker.to_dict/from_dict`, persistent `_ep_counter`, `FrameStream`, and `col_of` in `LeagueRunner`).
## 2026-12-11T18:05Z — Code Audit of `be65ce3` (`league/{fsm,metrics,reset,roll,slots}`): PASS for S1 + pre-S2 notes

Read-only critic audit of `be65ce3` (`10` files, `+383/-170` lines) against `PLAN_SELFPLAY.md` (`d625ba3`), `DECISIONS.md` (`e5b0d2f` / `1a030a4`), and `cd6d70d` / `7a51396` carry-forward items. All 7 `code_pau/league/*.py` modules remain `<= 300` lines (`fsm` 299, `slots` 268, `reset` 297, `league` 223, `metrics` 223, `agent` 279, `roll` 296). Local test suite passes **`48/48` (`0.852 s`)** (`+6` new tests covering `be65ce3` fixes) plus **`14/14` (`0.009 s`)** on `state/_claim_entry_health_test.sh`.

* **Verified resolved in `be65ce3`:**
  1. **`type 74` `+0xD8` facing (`fsm.py:68-158`, `slots.py:341-360`):** `find_body_records` / `Fighters.bind_bodies()` pin `type 74` `id == fighter_id + 1`; `Fighters.read()` batches controller + body reads in one `memory_many` call and enforces `brec["type"] == 74 and brec["id"] == rec["id"] + 1 and brec["facing"] in (-1.0, 1.0)` (setting `0.0, facing_ok=False` on mismatch instead of falling back to frozen `155/244` `+0xD8 = 1.0`); `slots._norm_face` guards `None`/`NaN`/`Inf`/`|f| > 1.0`.
  2. **`cd6d70d` `roll.py` fixes (`roll.py:41-103, 177-293`, `reset.py:107-112`, `metrics.py:213-235`):** `verify_reset` returns `recs`; `LiveMatchEnv._init_fighters` binds directly from `bindings["recs"]` (or nearest `spawn_x`) + `bind_bodies()`, and `repin` re-binds `body_addr` on respawn; `read_arrow_owner` maps `FrameStream.arrow_and_dir()` colour names (`"yellow"`/`"orange"`) via `_slot_by_col`; `LeagueRunner` persists/loads `latest.npz`, `pool.json`, and `runner_state.json` (`_ep_counter` floored from `matches.jsonl` + `eval_matches.jsonl`, `_last_alarm_window`, `AlarmTracker.from_dict()` with `copy.deepcopy`, and historical window catch-up); CLI `main()` wires `--col-of`, `TimedFrameStream` (`60 Hz`, `320x200`, `-fflags nobuffer -flags low_delay`), and `try/finally` cleanup.
  3. **`reset.py` log-flush waits (`reset.py:257-282`):** waits for `last_log_room()` to match `ARENA_ROOMS` / `"rMatchStats"` / `"rLevelSelect"` before pressing `Return`.
* **Non-blocking pre-S2 notes (for live S2 verification on `pippi`):**
  1. `roll.py:151-153`: on the single step a fighter respawns (`rec["id"] != last_ids[sl]`), `last_recs[sl] = rec` keeps the pre-repin `rec` (`facing = 0.0`) for one step before the next read; also measure `find_body_records()` full-region scan latency on `pippi` during mid-match `repin` so respawns do not stall the `15 Hz` step loop.
  2. `roll.py:161-174`: verify on live S2 `rCastleLeftA/B` / `rCastleRightA/B` ledges that jumping fighters do not trigger `a[:55]` (`FrameStream.arrow_and_dir` `>= 150` px) and overwrite `idchange`-derived `arrow_owner`.

Cleared for **S1 (`reset_round` 50-reset gate on `pippi`)**.
## 2026-12-11T20:10Z — Code Audit of `d288814` & `ea6c605` (S1 reset detectors, untouched `spawn_x`, `s1_reset_measure`)

Read-only critic audit of `d288814` (`6` files, `+595/-115` L) and `ea6c605` (`2` files, `+22/-9` L) prior to grading the live S1 `50`-reset run (`--cycles 10`, `pid 1146851`) on `pippi`.

* **Line counts & offline suite:** all `7` core `code_pau/league/*.py` modules stay `<= 300` lines (`fsm` `299`, `slots` `268`, `reset` `298`, `league` `223`, `metrics` `223`, `agent` `279`, `roll` `298`); `tools/s1_reset_measure.py` is `367` L, `tools/s1_reset_measure_test.py` `100` L, `league/reset_test.py` `311` L. Local test run: `cd code_pau && PYTHONPATH=. ../.venv/bin/python -m unittest league/{fsm,slots,reset,league,metrics,agent,roll}_test.py tools/s0_measure_test.py tools/s1_reset_measure_test.py -v` -> **`52/52` OK (`2.491 s`)** (`+4` new tests), plus `bash state/_claim_entry_health_test.sh` -> **`14/14` OK (`0.010 s`)**.
* **Verified changes:**
  1. **Untouched `rCastleCenter` spawn coordinates (`slots.py:20-23`, `reset.py:15,21`, `reset_test.py:375`):** updated `SPAWN_LEFT_X / SPAWN_RIGHT_X` from `{936.7, 1063.0}` to `{897.0, 1023.0}` (`+-10.0 px`; `960.0` midpoint in `bind_match_dirs` remains exact) — to be confirmed against the `50` live `pippi` trials at S1 grading.
  2. **Dark-arena pause, FORFEIT confirm & white-sky `wall_x` (`reset.py:43-103, 253, 322`):** `menu_box` adds a dark-center fallback (`cols 102..218 <= 14`) rejecting side-spanning halls/pillars (`>= 0.35` on `10..70`/`250..310`); `pause_highlight_y` checks neutral grey (`max-min <= 6`, `mean 18..180`) across both left (`85..112`) and right (`205..235`) margins (`>= 4` rows) so reddish bricks (`[35,8,8]`) do not fake `FORFEIT`; `forfeit_confirm_open` detects the `[Esc] NO / [Enter] YES` dialog; `wall_x` rejects white-sky `rLevelSelect` (`frame[:25].min(axis=2) > 235` > `0.30`).
  3. **Side-linked type swap, visual `read_fighters`, `park_on_ready` (`reset.py:151-152, 201-232, 266-300`, `roll.py:448-449`):** `verify_reset` checks `r1["type"] != r2["type"] and {r1["type"], r2["type"]} == set(expected_type_of.values())`; `LiveResetEnv.read_fighters` pins left/right by `fighter_screen_x(..., (135, 175))` when yellow and orange are `>= 20 px` apart (falling back to `by_t[t_map[sl]]`); `press_pair` parks both fighters on READY simultaneously; `roll.py` sets `NIDFARM`/`NID_DISPLAY_BASE` defaults before imports.
  4. **S1 gate runner & banner-spam guard (`s1_reset_measure.py`, `ea6c605`):** stages `10` cycles x `5` states (`match_stats`, `castle_center`, `off_center`, `pause_menu`, `lobby`), exercises `5` live faults + `2`-consecutive `bad_spawn_x` `ResetFailStop`, enforces `50/50`, `median <= 10 s`, `p90 <= 20 s`, `0` manual interventions, and `--reuse --fault` `rc=2`; `ea6c605` adds `escape_sent` and `confirm_t` guards in `_forfeit_to_stats` so the winner banner does not trigger post-confirm `Escape`/`Return` spam.
* **Non-blocking audit observations:** (a) in `reset.py:227-231`, if `fs.frame` is unavailable or `abs(cx_yellow - cx_orange) < 20 px`, `read_fighters` falls back to `t_map[sl]` (safe at untouched `126 px` spawn separation when `fs.frame` is live); (b) in `reset.py:283`, `if fx is None: return self.env.read_room() == 17` exits `park_on_ready` with `False` only if room is not `17` (which the outer loop retries); (c) `s1_reset_measure.py:727,788-789` targets the `pippi` S1 `col_of`/`expected_type_of` (`{155, 244}`), checked directly during S1 grading.
## 2026-12-11T20:28Z — S1 Verdict: PASS (`ea6c605`, `d288814`, `641dcca`, `PLAN_SELFPLAY.md` `0fb45d9`) -> `docs/STATE.md` advanced to S2

Independent critic audit of `ea6c605` / `d288814` (`s1_reset_measure.py` `2668ee6a...`, `reset.py` `8014c8b6...`, `slots.py` `737ebc9a...`, `fsm.py` `ad5a2564...` — all byte-identical between Mac and `pippi:~/nf-p/code_pau/`) and live artifacts at `pippi:~/nf-p/pau86/results/s1_reset/` (`s1_reset_raw.json` `22,777` B sha256 `82caab8c578d8566ac9889d67db40f2960a15d2e911052f48dcfda515842c376`, `s1_reset_summary.json` `1,211` B sha256 `736a2f511624409b97e825624571124e1532bcc4380295f8d129dfd09d1a839b`, `run.log` `6,469` B sha256 `59b6490f204f690629a4e33bd9d7bb1555a357f820a7d3ff76ac8cab0662240d`). Every S1 gate in `PLAN_SELFPLAY.md` (`0fb45d9`) and `DECISIONS.md` (`e5b0d2f`) passes; `nid-engineer` is cleared for **S2 (`roll.py` 50 unattended matches)** subject to the two pre-S2 `roll.py` checks below.

### Verified S1 results (`ea6c605`, re-run by critic on `pippi`)

* **50-reset suite (`10` cycles x `5` starting states, pid `1018708`, `0` manual interventions):**
  * `match_stats` (`start_rm=[20]`, `start_box=False`): **`10/10`**, `median = 5.187 s`, `p90 = 6.906 s`, `max = 10.859 s`.
  * `castle_center` (`start_rm=[29]`, `start_box=False`): **`10/10`**, `median = 10.378 s`, `p90 = 15.585 s`, `max = 18.788 s`.
  * `off_center` (`start_rm=[30]`, `start_box=False`): **`10/10`**, `median = 9.689 s`, `p90 = 11.657 s`, `max = 18.959 s`.
  * `pause_menu` (`start_rm=[29]`, `start_box=True`): **`10/10`**, `median = 9.232 s`, `p90 = 15.981 s`, `max = 20.139 s`.
  * `lobby` (`start_rm=[4]`, `start_box=False`): **`10/10`**, `median = 4.223 s`, `p90 = 6.041 s`, `max = 6.429 s`.
  * **Aggregate latency:** **`50/50`**, **`median = 9.322 s <= 10.0 s`**, **`p90 = 13.860 s <= 20.0 s`**, `max = 20.139 s`; `rCastleCenter_log_t` strictly monotone and unique across all `50/50` resets.
* **Untouched spawn coordinates & side-linked bindings (`slots.py`, `reset.py`):** all `50/50` trials landed at exact `(897.0, 1023.0)` (`18` `P1=897.0/P2=1023.0`, `32` `P1=1023.0/P2=897.0`; `dir_of` consistent `50/50`; `type_of` `{155, 244}` side-linked `50/50`). Updates the S-1 post-walk `{936.7, 1063.0}` spawn band in `e5b0d2f` to untouched `{897.0, 1023.0} +- 10 px`.
* **Planted faults, `--reuse`, & tests:**
  * Live `s1_reset_raw.json` records `5/5` fault catches plus `ResetFailStop` (`consecutive_failures = 2` on `bad_spawn_x`). Note: in the `timeout_s=18.0` batch run, `changed_type_ids` caught `ResetError` via `['timeout']` (18 s lobby transition), while `reset_test.py:423`, `eng`'s `timeout_s=25.0` follow-up (`['type_mismatch']`), and offline `--fault changed_type_ids` (`rc=2`) verify the `type_mismatch` path itself.
  * Critic `--reuse` on `pippi` (`/tmp` output) exited **`0`** with empty `diff -u` vs `s1_reset_summary.json` (`PASS: true`); all **`7/7` `--reuse --fault` runs** (`wrong_menu_key`, `stale_log_line`, `missing_presence`, `bad_spawn_x`, `changed_type_ids`, `latency_exceeded`, `fail_stop_missing`) exited **`2`** (`PLANTED FAULT CAUGHT: ...`).
  * Unit tests: **`52/52` OK** on `pippi` (`2.842 s`) and Mac (`2.457 s`), plus **`14/14` OK** (`state/_claim_entry_health_test.sh`, `0.008 s`).

### Pre-S2 `roll.py` checks (carry-forward into S2)

1. **`roll.py:151-153` (`repin` latency & 1-step respawn `facing`):** measure `find_body_records()` latency during mid-match respawns on `pippi` so `repin` does not stall the `15 Hz` loop, and verify whether assigning `last_recs[sl] = rec` prior to `repin` leaves `facing = 0.0` for 1 step after respawn.
2. **`roll.py:173` (`a[:55]` `FrameStream.arrow_and_dir()` on raised ledges):** verify on `rCastleLeftA/B` and `rCastleRightA/B` that high jumps do not trigger `>= 150` px in `a[:55]` and overwrite `idchange`-derived `arrow_owner`.
## 2026-12-15T15:27Z — Pre-S2 Audit of `2c12eda` + `11ff957` (`league/{fsm,roll}` + `tools/s2_measure`): S2 HOLD (one detector blocker; live run absent; hosts offline)

Read-only critic audit of `2c12eda` (`6` files, `+814/-77` L: `league/fsm.py` `297` L, `league/roll.py` `300` L, `tools/s2_measure.py` `469` L, `tools/s2_measure_test.py` `139` L, tests `fsm_test.py` `160` L, `roll_test.py` `358` L) and `11ff957` (`state/mail/engineer.md`, `state/mail/mission_status.txt`) on top of `dd9e273`. `pippi`/`artemis`/`bastion` are unreachable (ping timed out earlier, SSH port 22 closed at `15:24Z`), so no live S2 run exists yet; **S2 is NOT passed** (`docs/STATE.md` remains at S2).

### Checks run

* **Line counts (`<= 300` on core `code_pau/league/*.py`):** `fsm 297`, `slots 268`, `reset 298`, `league 223`, `metrics 223`, `agent 279`, `roll 300`; `s2_measure.py` `469`, `s2_measure_test.py` `139`. All pass.
* **Offline suite:** `cd code_pau && PYTHONPATH=. ../.venv/bin/python -m unittest league/{fsm,slots,reset,league,metrics,agent,roll}_test.py tools/s0_measure_test.py tools/s1_reset_measure_test.py tools/s2_measure_test.py -v` -> **`62/62` OK (`3.110 s`)**; `bash state/_claim_entry_health_test.sh` -> **`14/14` OK (`0.011 s`)**.
* **S2 runner CLI planted faults (`s2_measure_test.py`):** all `6` required faults (`blind_mismatch`, `slot_not_driven`, `false_live`, `control_counts_live`, `missing_match`, `timeout_as_win`) exit `2` (`PLANTED FAULT CAUGHT`) and clean synthetic run exits `0` (`PASS: true`).

### BLOCKER before S2 live run: `false_live` detector in `s2_measure.py` is structurally unable to fire

* `s2_measure.py:82-95` (`S2Env._audit_live`) computes:
  `live = fsm.is_live(rm, st, paused=paused)` (`fsm.py:287-288` defines `is_live = (not paused) and room_idx in ARENA_ROOMS and ...`), then tests `if live and (paused or rm not in fsm.ARENA_ROOMS): self.checks["false_live"] += 1`.
  That conjunction is impossible: `live=True` already implies `not paused` and `rm in ARENA_ROOMS`, so `false_live` can **never** increment on a live run. Only the synthetic `--fault false_live` in `verify_s2` can set it.
* Independent check (local): calling `S2Env._audit_live` on a paused `rCastleCenter (29)` frame where `reset.menu_box(fr_pause)` is true and both fighters are `alive=True` gives `paused_steps = 1`, `fsm.is_live(29, st, paused=False) = True`, `fsm.is_live(29, st, paused=True) = False`, yet `checks["false_live"] = 0`. The same holds for `rm = 20`: `non_arena_steps = 1`, `false_live = 0`.
* Protocol requires a detector shown able to fire with a silent control (`docs/PROTOCOL.md`, `docs/PROTOCOL_GAPS.md` §7). **Fix required before running S2 live:** compare against the plain/unpaused classifier (e.g. `live_plain = fsm.is_live(rm, st)` and `live_paused = fsm.is_live(rm, st, paused=paused)`; count `false_live` whenever `live_plain and (paused or rm not in ARENA_ROOMS)`) and add a unit test where `_audit_live` increments `false_live` on a paused/end-room frame. Do not pass S2 until this fires in a planted test and reads `false_live = 0` on the live 50-match run.

### Code review of `2c12eda` (pass apart from the blocker above)

* **`fsm.find_body_records()` (`fsm.py:199-232`):** adds ±2 MB 4 KB-aligned window around pinned controller addresses for regions > 4 MB, falls back to full regions, and fixes scratch path to `/tmp/nid_fsm_b74_{pid}.bin`; `bind_bodies(slots=None,...)` filters pinned slots. Logic matches unit test `test_find_body_records_local_window_fast_path_and_slots_filter`.
* **`roll.py:64-86, 112-145`:** `repin()` returns the refreshed record (`facing_ok=True`) and `run_match` updates `last_recs[sl]` after `env.repin(sl, rec) or rec`; `rebind(slot, bindings)` re-censuses by type and re-pins controller + body after missed-read counts `(2, 15, 45)`. Tests cover respawn facing (`obs[1,5] == -1.0`), rebind after two drops (`kills_ours == 1`), and `LiveMatchEnv.rebind` recovery.
* **`fsm.is_live(..., paused=False)` (`fsm.py:287-288`)** and HUD arrow guard (`roll.py:133-135`: HUD overrides only when `arrow_owner == 0` or mutual kill) match the pre-S2 design; tests added for paused `is_live` and no overwrite of `idchange` owner.
* **Minor observations (non-blocking):**
  1. `roll.py:76-85` `rebind()` uses `ident.census(self.pid)` with no y-band filter (unlike `_init_fighters`/`_stage_off_center` which filter `50 <= y <= 250`); `Fighters.read()` later validates `id/type/dw1`, but a stale high-id record could be preferred by `max(id)`.
  2. `s2_measure.py:190-194` appends synthetic `20` to `log_seq` when memory `last_rm == 20` but `online.log` has not emitted `rMatchStats` within `2.0 s`, while the event record is labelled `event_source: "online.log"`; `log_rooms` itself does not include the synthetic `20`. Not fatal but should be noted or labelled.
  3. `s2_measure.py:340-345` `pool_ok` requires `scripted_anchor >= 1`, non-anchor >= 1, and `len(members) >= 3`, but does not explicitly require `s2_anchor >= 1`; rare miss of the fixed anchor snapshot would pass pool config.
  4. `run_s2` / `run_forfeit_control` live paths have no direct unit test (only `verify_s2` and mocked `S2Env._capture_blind`/`finish_match`); good to smoke-test when hosts return.

### Pre-S2 live claims still unverified

* `11ff957` reports Dec-11 live measurements on `pippi` (`repin` full-region `92.24 ms` -> local window `3.46 ms`, `found 2/2`; `rm=30` ledge jumps `min_y=115.0`, `108` samples, `0` false arrow flips). No raw artifact is committed for these in the repo and `pippi` is unreachable, so the critic cannot independently reproduce them now; **re-measure on `pippi` on return**, and `rCastleRightB (31)`, `rCastleLeftA (28)`, `rCastleLeftB (27)` remain unmeasured even per engineer's mail.
* No live `s2_measure.py` 50-match run exists (`~/nf-p/pau86/results/s2/` not produced), so S2 gate (`50/50` valid outcomes, both slots driven, `0` false live, blind/event agreement `50/50`, forfeit control) is **pending**.
## 2026-12-15T16:04Z — Follow-up audit of `fa50f95` + `3cc27e3`: `false_live` blocker CLEARED, S2 still HOLD only on live `pippi` work

* **Fix verified (`fa50f95`, `s2_measure.py:82-101`):** `_audit_live` now computes `live_plain = fsm.is_live(rm, st)` and `live = fsm.is_live(rm, st, paused=paused)`, and increments `checks["false_live"]` when `live_plain and (paused or non_arena)`. This is the correct detector: a paused arena frame or non-arena frame (`rm=20`) that the unpaused classifier calls live now counts; a clean live arena frame stays silent.
* **Independent re-check (local):** paused `rCastleCenter (29)` frame, both fighters alive -> `paused_steps=1, false_live=1`, example `{rm: 29, paused: True, live_plain: True, live: False, fighters: {'1': True, '2': True}}`; clean live arena frame (menu box closed) -> `false_live=0`. Matches engineer report in `3cc27e3`.
* **Test quality (`fa50f95`, `s2_measure_test.py:136-166`):** covers silent control on live arena frame, firing on paused arena frame, silent control on clean `rm=20` with real `is_live`, and firing when `is_live` is patched to return `True` on `rm=20`. Adequate for the protocol's firing + silent-control requirement.
* **Suite:** **`63/63` OK (`3.190 s`)** local (`league/{fsm,slots,reset,league,metrics,agent,roll}_test.py` + `tools/{s0_measure,s1_reset_measure,s2_measure}_test.py`); **`14/14` OK (`0.011 s`)** `state/_claim_entry_health_test.sh`; core `code_pau/league/*.py` all still `<= 300` L (`fsm 297`, `roll 300`).
* **What still blocks S2:** **only live `pippi` work** — (1) `rCastleRightB (31)`, `rCastleLeftA (28)`, `rCastleLeftB (27)` raised-ledge arrow probes (and saving raw evidence for the already-reported `repin` `92.24 -> 3.46 ms` and `rm=30` `0/108` measurements, which have no committed raw artifact); (2) the `50`-match `tools/s2_measure.py run --out ~/nf-p/pau86/results/s2 --matches 50` gate run with artifacts. No code-side audit blocker remains. Minor non-blocking notes remain as logged (`rebind` y-band filter, synthetic `20` `event_source` label, `pool_ok` `s2_anchor >= 1`, live-path smoke of `run_forfeit_control`); none should be raised to a gate without a failing result.
## 2026-12-15T16:24Z — Audit of `1f47ef9` + `8207018`: deferred notes closed, **S2 has no code-side blocker left** (waits only on `pippi` ledge probe rm 27/28/31 + 50-match rollout)

* **Audited `1f47ef9` (`roll.py`, `roll_test.py`, `s2_measure.py`, `s2_measure_test.py`) and `8207018` (`engineer.md`, `mission_status.txt`)** on top of `04aa99d`.
* **`rebind` y-band filter (`roll.py:79`):** now `r["type"] == t and 50 <= r["y"] <= 250`, matching `_init_fighters` (`roll.py:50`) and `_stage_off_center` (`reset.py:177`). `roll_test.py` adds higher-id decoys at `y=260.0` and `y=40.0`; rebind still picks the valid `y=192.0` record (`id 100010`, body `0x7000`). Verified.
* **Honest `synthetic_20` labelling (`s2_measure.py:145-157`):** `synthetic_20 = last_rm == 20 and (not log_seq or log_seq[-1] != 20)`, written to the event as `"synthetic_20": bool` and `event_source = "online.log+synthetic_20"` when appended (otherwise `"online.log"`); `log_rooms` keeps actual `online.log` names. New test `test_env_finish_match_labels_synthetic_20_honestly` builds `last_rm=20`, log ending `rCastleRightEnd`, verifies `synthetic_20=True`, `event_source="online.log+synthetic_20"`, `log_rooms` lacks `rMatchStats`, winner slot `1`; existing test asserts `synthetic_20=False` on normal log. Verified.
* **`pool_ok` requires `s2_anchor` (`s2_measure.py:364-369`):** now requires `opp_counts["s2_anchor"] >= 1` beside `scripted_anchor >= 1`, non-anchor `>= 1`, `len(members) >= 3`, `anchor_share == 0.25`. Test `test_pool_requires_s2_anchor_sample` sets `s2_anchor=0` -> `verify_s2` exits `1`; clean synthetic still passes. Verified.
* **Tests/caps:** **`65/65` OK (`3.085 s`)** local (`league/{fsm,slots,reset,league,metrics,agent,roll}_test.py` + `tools/{s0_measure,s1_reset_measure,s2_measure}_test.py`); **`14/14` OK (`0.012 s`)** `state/_claim_entry_health_test.sh`; core `code_pau/league/*.py` all `<= 300` L (`fsm 297`, `roll 300`); `8207018` mail/mission_status matches observed code/tests.
* **Verdict:** **S2 has no code-side blocker left.** All audit blockers and deferred minor notes are closed. S2 remains **not passed** and waits only on `pippi` (port 22 closed at `16:24Z`):
  1. raised-ledge arrow probe on `rCastleRightB (31)`, `rCastleLeftA (28)`, `rCastleLeftB (27)` plus raw artifacts for `repin` (`92.24 -> 3.46 ms`) and `rm=30` (`0/108`);
  2. detached 50-match gate run: `tools/s2_measure.py run --out ~/nf-p/pau86/results/s2 --matches 50` (includes live smoke of `run_forfeit_control`), then critic grading of `s2_raw.json`/`s2_summary.json`.
* Working tree was clean at audit start (`8207018`); during the final edits `nid-engineer` began an uncommitted `run_forfeit_control` live-path test in `code_pau/tools/s2_measure_test.py`, left untouched by critic.
## 2026-12-15T16:44Z — Audit of `8cf7a36` + `a34439c`: `run_forfeit_control` fake-env live-path test accepted; **`66/66`** tests, S2 still waits only on `pippi`

* **Audited `8cf7a36` (`code_pau/tools/s2_measure_test.py`, `+66` L) and `a34439c` (`engineer.md`, `mission_status.txt`) on top of `d0f0776`.** New test `test_run_forfeit_control_live_path_passes_on_fake_env` drives the real `run_forfeit_control` body (`s2_measure.py:193-282`) with a fake reset session/bindings, fake LiveResetEnv key state machine (`Escape` -> pause at `93.5`, `Down` -> forfeit highlight `113.5`, `Return` -> confirm, second `Return` -> `rm=20` + `rMatchStats` log row), fake `fsm.Fighters` with two alive pinned records, and patched `reset.menu_box`/`pause_highlight_y`/`forfeit_confirm_open` plus mocked sleep/monotonic. Asserts `passed=True`, `outcome="aborted"`, `start_live=True`, `paused=True`, `live_paused_plain=True`, `live_paused=False`, `rm_end=20`, `live_end=False`, both winners `"none"`, `mem_rooms=[29,20]`, `log_rooms=["rCastleCenter","rMatchStats"]`, key sequence starts `Escape` and has `2` `Return` presses, and `control_forfeit.json` equals the returned record. Acceptable offline coverage of the last untested path; live frame/menu behaviour is still verified by the S2 control run.
* **Tests/caps:** **`66/66` OK (`3.079 s`)** local (incl. `s2_measure_test.py` 8 tests); **`14/14` OK (`0.011 s`)** `state/_claim_entry_health_test.sh`; core `code_pau/league/*.py` all `<= 300` L (`roll 300`, `fsm 297`). `a34439c` mail/mission status matches code/tests.
* **Verdict:** accepted; **no code-side blocker remains for S2**, which still waits only on `pippi` (port 22 closed at `16:44Z`): raised-ledge probe `rm 27/28/31` + raw artifacts for `repin`/`rm=30`, then the detached 50-match `tools/s2_measure.py run --out ~/nf-p/pau86/results/s2 --matches 50` and critic grading.
## 2026-12-15T17:24Z — Audit of `08e6309` + `27ab318`: `s2_summary.json` carries every S2 gate number (action streams, anchors, gates, `live_checks_ok`); **`69/69`** tests

* **Audited `08e6309` (`s2_measure.py` `+35`, `s2_measure_test.py` `+42`) and `27ab318` (`engineer.md`, `mission_status.txt`) on top of `9341ae2`.**
* **`s2_summary.json` verified complete for S2 grading:** `total_matches`, `valid_outcomes`, `aborted_matches`; `learner_slot_counts` (`1`, `2`, `both_slots_ok`) + `both_slots_driven`; `action_streams` (`slot1/2_total_actions`, `min_per_match`, `non_empty_matches`, `identical_stream_matches`, `ok`); `anchor_matches` + `anchor_fraction` + `pool` (`anchor_share`, `members`, `opp_counts`) + `pool_ok`; `blind_event_agreement`, `decided_n`, `timeout_n`, `bad_details`; full `live_checks` (`start_live_ok/n`, `end_live_ok/n`, `steps_audited`, `false_live`, `paused_steps`, `non_arena_steps`) + `live_checks_ok`; `control_forfeit_ok` + full `control`; explicit `gates` `{matches_50_of_50, both_slots_dispatched, action_streams_both_non_empty_and_distinct, anchors_25pct_pool, blind_event_agreement_50_of_50, false_live_zero, forfeit_control_aborted}`, `fault_injected`, `PASS`. `PASS = all(gates.values())` is logically identical to the prior compound condition.
* **Raw evidence added:** `finish_match` writes `stream_sequences` (per-slot action IDs) and `stream_digests` (`sha256(bytes(action_ids))`) to `event_mXX.json` and `s2_raw.json["details"]`, so the grader can independently recompute non-empty/distinct streams rather than trusting booleans. Action IDs are `0..8`, so `bytes(...)` is safe.
* **Notes (non-blocking, visible in summary):** `anchors_25pct_pool` enforces configured `anchor_share == 0.25` plus `>=1` observed match per pool member (`scripted_anchor`, `s2_anchor`, non-anchor), not a band on `anchor_fraction` (synthetic test reports `20/50 = 0.4` and passes); `both_slots_dispatched` requires each slot `>=5` (`25/25` synthetic). Both actual counts/fractions are printed so the critic can judge them at live grading. Summary does not repeat `pid`/seeds (present in `s2_raw.json`).
* **Tests/caps:** **`69/69` OK (`3.135 s`)** with the full explicit list (`league/{fsm,slots,reset,league,metrics,agent,roll}_test.py` + `tools/{s0_measure,s1_reset_measure,s2_measure,s2_measure_probe}_test.py`); **`14/14` OK (`0.009 s`)** `state/_claim_entry_health_test.sh`; independent `verify_s2(_synthetic_raw())` prints expected gates/action_streams/anchor counts and `PASS: true`; CLI planted faults remain `6/6` `rc=2`; core `league/*.py` all `<= 300` L (`roll 300`).
* **Verdict:** accepted; summary holds every S2 gate number. No code-side blocker; S2 still waits only on `pippi` (port 22 closed at `17:24Z`): probe `rm=27/28/30/31` + raw `repin`/`rm=30`, then 50-match run and artifact grading.
## 2026-12-15T17:44Z — Audit of `cf45815` + `d2f0f70`: league cleanup (`fsm` dead helpers removed, `which_room` wired) accepted; `69/69` tests

* **Audited `cf45815` (`league/fsm.py` `-15/+1`, `league/reset.py` `1` L, `league/roll.py` `1` L) and `d2f0f70` (`engineer.md`, `mission_status.txt`).**
* **Removals:** `fsm.clock_now` and `fsm.read_spy_state` have zero callers in code/tests (repo-wide grep finds only prose mentions in `DECISIONS.md`/mail); removed along with unused `time` import. `fsm.py` `297 -> 284` L. No recorded claim command references them.
* **`which_room` wiring:** `roll.LiveMatchEnv.read_room` and `reset.LiveResetEnv.read_room` now call `fsm.which_room(self.iid, prev=...)`; `which_room(iid=0, prev=None)` delegates exactly to `room(iid, prev=prev, filter_zero=True)`, identical behaviour. `sampler.py` keeps `filter_zero=False`.
* **Checks/caps:** **`69/69` OK (`3.158 s`)** explicit full suite; **`14/14` OK (`0.011 s`)** `state/_claim_entry_health_test.sh`; core `code_pau/league/*.py` all `<= 300` L (`fsm 284`, `roll 300`, `reset 298`, `slots 268`, `league 223`, `metrics 223`, `agent 279`); `d2f0f70` mail/mission status matches. Working tree clean.
* **Verdict:** accepted; no behaviour change, no code-side blocker for S2. S2 still waits only on `pippi` (port 22 closed at `17:44Z`).
## 2026-12-15T18:24Z — Audit of `7afe353` + `9ab7a6c`: league test cleanup (`testkit.py` helper, dead test code removed) accepted; `69/69` tests

* **Audited `7afe353` (7 test files + new `league/testkit.py` 18 L; `+47/-72` L) and `9ab7a6c` (`engineer.md`, `mission_status.txt`).**
* **`testkit.py`:** `assert_line_cap(tc, module, limit=300)` replaces identical per-test line-cap boilerplate in `agent_test`, `league_test`, `metrics_test`, `reset_test`, `roll_test`, `slots_test`; `make_rec(rid, typ, spr=100, face=1.0, x=937.0, y=192.0)` replaces four local record-blob builders (same `fsm.REC` layout, `LIVE_DW1`, `0xB4` id/type/spr, `0xD8` facing, `0xEC` x/y; `fsm_test` spr=659 and face=-1.0 cases preserved). Test-only helper; no production file imports it.
* **Dead test code removed:** unused `math`/`struct` in `fsm_test.py`, unused local `struct` imports in `roll_test.py`, unused `os` in `reset_test.py`/`slots_test.py`, unused `a`/`d` unpacked values in `roll_test.py`. No test names, assertions, or fixtures changed.
* **Checks:** **`69/69` OK (`3.224 s`)** explicit full suite; **`14/14` OK (`0.009 s`)** `state/_claim_entry_health_test.sh`; `league/testkit.py` 18 L, core `fsm` 284 L, `roll` 300 L; `9ab7a6c` mail/mission status matches. Working tree clean.
* **Verdict:** accepted, cleanup only; no code-side blocker for S2. S2 still waits only on `pippi` (port 22 closed at `18:24Z`), with the S2 grading procedure now filed in `state/mail/critic.md` (`2026-12-15T18:04Z`).
## 2026-12-15T18:44Z — Audit of `bbff2a9` + `3e81f64`: stale docs sweep accepted; `69/69` tests

* **Audited `bbff2a9` (`README.md`, `docs/README.md`, `code_pau/tools/archive/README.md`) and `3e81f64` (`engineer.md`, `mission_status.txt`).**
* **Accuracy verified:** `README.md` plan row (`S-1/S0/S1 passed; S2 live pending pippi`), league module list (`fsm, slots, reset, agent, league, metrics, roll` + tests + `testkit.py`, plus S-1 `sampler/s1_*`), and current tools list (`s0_measure.py`, `s1_measure.py`, `s1_reset_measure.py`, `s2_measure.py`, `s2_measure_probe.py`, `identity.py`) match the tree. `docs/README.md` date `2026-12-15`, active stage `S2`, six S2 planted fault names (`blind_mismatch`, `slot_not_driven`, `false_live`, `control_counts_live`, `missing_match`, `timeout_as_win`) and detached-run runbook pointer match `s2_measure.py`/engineer runbook. Removed `clock_now`/`read_spy_state` have zero references in active docs/tools (only dated history/mail/DECISIONS prose). `3e81f64` mail/status matches.
* **Minor precision note (non-blocking):** `archive/README.md` says kept `60` at move / `66` now; those counts exclude the two `fixtures/*.jsonl` files (tracked totals are `62` at `044ea3e` and `68` at `bbff2a9`, of which `60`/`66` are code+shell files). The "six stage tools added afterwards" statement is correct (`62 -> 68`). Clarify wording later if desired; no gate effect.
* **Checks:** **`69/69` OK (`3.073 s`)** explicit full suite; **`14/14` OK (`0.009 s`)** `state/_claim_entry_health_test.sh`; working tree clean.
* **Verdict:** accepted, docs only; no code-side blocker for S2. S2 waits only on `pippi` (port 22 closed at `18:44Z`); 1-pass S2 grading procedure is in `state/mail/critic.md` (`2026-12-15T18:04Z`).
## 2026-12-15T19:04Z — S3 training-driver design review (`4f30851`, design only): aligned core; six pre-code rulings/gaps

Reviewed `state/mail/engineer.md` 2026-12-15T18:44Z (`4f30851`, no code) against `PLAN_SELFPLAY.md` and `e5b0d2f`/`2f3b3a3`. Core parameters match the locked spec (15 Hz, `T_max=90`, `gamma=0.999`, 10-D obs + `k=4`, 9 actions, unchanged rewards, 50/50 slots, 25% anchors/PFSP floor 0.05, snapshot every 250 valid matches, K=20 eval, target sync 500 steps, valid-only replay, streaming logs, no `train_win.py`). **S3 code remains blocked on written DECISIONS rulings for:**

1. **Baseline conflict:** `e5b0d2f` requires `>=50` anchor matches for the S2 baseline, but the 50-match S2 gate at 25% anchors gives ~12-13. Rule the pre-S3 anchor-only baseline block (`N_baseline >= 50`, same scripted+S2 anchor pool, `eps=0`, no training pushes) and the frozen learner; design does not state whether S3 starts from a fresh seed or the S2 trained checkpoint; baseline and S3 start must use the same declared weights/hashes.
2. **Gate/metric window:** rule whether 1,000/500 count valid training matches only (design proposal) and whether the S3 bootstrap CI uses the last 100 anchor matches (PLAN primary metric) or all anchor matches in the 1,000 (~250); define `kills_theirs == 0` handling (current `bootstrap_s3_ci` raises); put explicit PASS gates in `s3_summary.json`.
3. **Alarm #3 disabled:** `league/roll.py:205` creates `AlarmTracker()` with `baseline=None`; `metrics.evaluate_alarms` cannot trigger `kills_or_rooms_collapse` without baseline stats and `>=50` anchors. Design must wire baseline into `AlarmTracker`/`runner_state`, add firing test, and state consequences per DECISIONS (kills/rooms collapse = regression + report kills/rooms beside win rate; timeouts = freeze promotion + inspect timeout/loss + lengths; pool collapse = 0.50 anchors + re-baseline, pre/post win rates not comparable) as the explicit exception to "no mid-run tuning".
4. **Resume non-atomicity:** `latest.npz`/`pool.json` are written before `runner_state.json`; a crash between them creates mismatched state and fail-fast exits unrecoverable. Require versioned commit files referenced by atomic `runner_state.json` (or previous-version recovery), include `alarms.jsonl`/log offsets in truncation, define `commit_seq` mapping to transition files, and add crash-point tests.
5. **Line/file budget:** `roll.py` is 300 L (`agent 279`, `metrics 223`); show a concrete function/line plan for the S3 driver + transition/resume/config/logging under the ~300 L cap (PLAN says an eighth file must be argued before writing), plus tests for tick deadline, slack skip, epsilon/target resume, alarms, and baseline replay.
6. **Artifact schema:** add `baseline.json` to the logging table with fields (`N_baseline`, win rate, kill ratio, kills/match, net rooms/match, policy/anchor hashes, seed, config hash, row pointer); state where baseline rows live (`eval_matches.jsonl` or separate) and the config/baseline ordering; add provenance fields to `s3_summary.json`; define the measured train-step estimator for slack and test `train_skips`; state epsilon behaviour after 1,000 on extension.

Full critique filed in `state/mail/critic.md` (`2026-12-15T19:04Z`). S2 remains the active stage; S3 implementation waits for S2 PASS and these rulings.
## 2026-12-15T20:11Z — Audit `36ba516` (`s2_measure_probe` metric redefinition): new `false_flips` only partially tests the pre-S2 gate (loosens if sole criterion); S2 run pid 887176 valid to grade, pre-S2 check 2 open

* **Commit:** `36ba516` touches only `code_pau/tools/s2_measure_probe.py` + `s2_measure_probe_test.py`; `69/69` tests OK (`3.131 s`). New `false_flips` counts opposite-colour (`non_px`) top55 pixels `>=150`; old owner-mismatch count moved to `owner_mismatch_n` (rm30 `22`, was `26`).
* **Live 19:56 probe data (`pippi:~/nf-p/pau86/results/s2/probes/`):** all four ledges reached (`samples 62/65/75/60`), `min_y 42/105/103/40`, `max_arrow_top55 885/745/759/885`, `max_non_arrow_top55 0/37/52/0`, `false_flips 0/0/0/0`, `owner_mismatch_n 0/0/22/0`; `repin.json n=1 all_facing_post_ok=true max_repin_ms=7.12` (`fast 3.95`, full `88.45`).
* **Gate judgment:** the new pixel metric tests the non-arrow overlap clause (`max_non_arrow < 150`) but ignores same-colour jump intrusion: rm27/31 `max_arrow_top55=885` = `745` arrow + `140` jump pixels from win-side jumps (y 40/42), and `non_px` stays 0; threshold margin 140 vs 150 is only 10 px. The probe does not track whether `owner` is idchange-derived (it seeds `owner` from HUD `arr_col`), and rm30's 22 owner mismatches occur with unchanged ids at ground `y=136/160` (HUD arrow colour flip, not a jump); `roll.py:133-136` guard already prevents HUD overwrite after idchange. Moving the 22 out of `false_flips` after seeing 26 **loosens the registered check if `false_flips==0` alone is used**.
* **Ruling:** pre-S2 check 2 remains **open** pending either a corrected probe (idchange-owner provenance, same-colour extra-pixel count, non-arrow-side jumps on all 4 ledges, re-run) or a written DECISIONS ruling explicitly narrowing the criterion (post-hoc; must be recorded as such).
* **S2 run validity:** **valid to grade** for the 50-match gate. `36ba516` does not touch `s2_measure.py` or `league/*`; pippi sha256s equal Mac HEAD (`s2_measure.py 0667bafa...`, league core hashes identical; probe `8b8f32a9...` = `36ba516`). Run pid `887176` started `19:58Z`; grade with the 1-pass procedure when 50 matches complete, but carry the pre-S2 check 2 open item into the S2 verdict.
## 2026-12-15T20:48Z — Audit `eb25021` + `77e2dd4`: corrected probe answers `97c9832` (`idchange` provenance, same-colour intrusion, both-side jumps); `70/70` tests; live `probes_v2` pending

* **`eb25021` (probe/test only; `70/70` tests OK `3.515 s`) verified:** `update_owner` tracks owner only from single-slot id changes (`ambiguous`/`unknown` otherwise, no HUD seed), samples add `arrow_owner_src`, `summarize_room` gates owner mismatch to `idchange` provenance and reports `owner_source_n`; same-colour intrusion fields (`arrow_baseline_px=745`, `max_arrow_extra_top55`, `same_colour_intrusion_n`, `same_colour_intrusion_ge150_n`) added; `_drive_side` forces both `wk["jump"]` and `lk["jump"]` every `0.85 s` in target rooms, with `min_y_by_slot`/`jump_samples_by_slot` (`y<150`) reported. `77e2dd4` mail/status matches (70 tests).
* **Ruling:** answers all three `97c9832` asks. Pre-S2 check 2 remains open until `probes_v2` runs live after S2 exits and passes: all 4 ledges reached, `false_flips=0`, `same_colour_intrusion_ge150_n=0`, `owner_mismatch_n=0` (idchange only), `jump_samples_by_slot > 0` for both slots in all 4 rooms, and `repin.json` gate. Hardcoded `arrow_baseline_px=745` matches observed glyph in `36ba516` data; keep as note.
* **S2 run valid:** `eb25021` is probe-only; pid `887176` run unaffected (`s2_measure.py`/league unchanged; probe on pippi stays `36ba516` until rerun). Grade 50-match artifacts when complete and record the `owner_mismatch_n=22` caveat + open pre-S2 check 2 in the S2 verdict.
## 2026-12-15T21:30Z — S2 Verdict: FAIL (live 50-match run rc=1; all timeouts, false_live=37, pre-S2 check 2 fails on corrected probe `probes2`)

Independent critic grading of the S2 artifacts (`pippi:~/nf-p/pau86/results/s2/`, Mac mirror `~/nf-p/pau86/results/s2/`; `s2_raw.json` `1,137,263` B sha256 `e6208beddc66c2c20de078920558d69a5e6f2005e6a4825a56f8b3c97672bb74` identical on both; `50` `blind_m*.json`/`.png` and `50` `event_m*.json`; `exit.log` `rc=1`, run `19:58:04Z -> 21:22:07Z`, pid `887176`) and corrected probe run (`probes2/`, `21:25:15Z -> 21:28:07Z`, `rc=0`). Re-ran `verify_s2(s2_raw.json)` locally: `PASS: false`. **S2 FAILS; S3 is NOT cleared and `docs/STATE.md` remains at S2.**

### S2 50-match gate numbers (`s2_raw.json`)

* **Matches:** `total_matches=50`, `valid_outcomes=50`, `aborted_matches=0`, **`outcome=timeout` 50/50**, `decided_n=0`, `timeout_n=50`; durations `90.092..91.610 s` (median `90.152 s`); kills ours `0..15`, theirs `0..6`; room sequences max `[29]` (30 matches), `2` rooms (15), `3` (3), `4` (2); rooms reached only `29/30/31/28/27`, never end rooms `32/26` or `20`. `learner_slot_counts`: slot 1 `17`, slot 2 `33`; both slots driven `50/50`; `action_streams`: slot1/slot2 totals `40,865` each, min per match `495`, non-empty `50/50`, `identical_stream_matches=0`; `anchor_matches=13` (`fraction 0.26`), pool `s2_frozen 37`, `s2_anchor 8`, `scripted_anchor 5`. `opp_counts` sums 50.
* **Blind/event:** `blind_event_agreement="50/50"` counts `none/none` agreement only (`bad_details=[]`), but **`gates.blind_event_agreement_50_of_50=false`** because `decided_n=0 < 1`; no winner screen was ever captured. No match reached `rMatchStats`; blind/event timeouts are `none/none`.
* **Live checks:** `start_live_ok=50/50`, `end_live_ok=0`, `end_live_n=0`, `steps_audited=40,915`, **`false_live=37`**, `paused_steps=71`, `non_arena_steps=0`; false-live examples (first 20 capped) are matches `2` (3 frames), `34` (1), `40` (1), `41` (11), `42` (4), all `rm=29`, `paused=True`, `live_plain=True`, `live=False`, both fighters `alive=True`. `control_forfeit_ok=true` (`control.outcome="aborted"`, `passed=true`; `control_forfeit.json` present).
* **Gates:** `matches_50_of_50=true`, `both_slots_dispatched=true`, `action_streams_both_non_empty_and_distinct=true`, `anchors_25pct_pool=true`, `forfeit_control_aborted=true`, **`blind_event_agreement_50_of_50=false`**, **`false_live_zero=false`**, `PASS=false`.
* **Artifact gap:** `s2_summary.json` was not written because `verify_s2` calls `sys.exit(1)` before `run_s2` writes the summary; grading had to call `verify_s2` from `s2_raw.json` directly.

### Pre-S2 checks

1. **Check 1 (`repin`) passes:** `probes2/repin.json`: `n=1`, `all_facing_post_ok=true`, `max_repin_ms=7.39` (`dt_find_body_fast_ms=3.29`, full `68.76`).
2. **Check 2 (raised-ledge `a[:55]` arrow crop) FAILS under corrected probe `probes2`:** all 4 rooms reached (`samples 75/64/45/530`), `same_colour_intrusion_ge150_n=0` everywhere, but:
   * `rm27`: `false_flips=2`, `max_non_arrow_top55=151` (non-arrow `150/151 px` while yellow `868/869`, jump `y` slot1 `41/56`, slot2 `160`), `max_arrow_extra_top55=149` (just under 150), `owner_mismatch_n=7` (idchange source; `owner_known_n=10`, `owner_source_n {idchange:11, ambiguous:41, unknown:23}`), `jump_samples_by_slot {1:62, 2:45}`.
   * `rm28`: `false_flips=0`, `max_non_arrow_top55=81`, `max_arrow_extra_top55=19`, **`jump_samples_by_slot {1:13, 2:0}`** (`min_y_by_slot {1:105, 2:160}`), so loser-side jump was never exercised.
   * `rm30`: `false_flips=0`, `max_non_arrow_top55=49`, `max_arrow_extra_top55=16`, jumps `{1:7, 2:13}`, `owner_mismatch_n=0`.
   * `rm31`: `false_flips=3`, `max_non_arrow_top55=165` (non-arrow yellow `150/165` while orange `848/855/858`, jump `y` slot2 `40/53/40`, slot1 `160`), `max_arrow_extra_top55=136`, `jump_samples_by_slot {1:511, 2:17}`, `owner_source_n {idchange:0, ambiguous:511, unknown:19}`.
   * Prior `36ba516` `probes/` check 2 remains superseded/incomplete (`owner_mismatch_n=22` rm30 caveat); the corrected probe confirms the `>=150 px` failure on `rm27/rm31`.

### What must be fixed before a rerun

1. **Fix `false_live` false positives (paused detection).** `paused_steps=71` / `false_live=37` on live `rm29` frames with both fighters alive and no Escape pressed; `reset.menu_box` accepts a dark band with `bar=None` (`reset.py:41-48`), likely matching dark in-match/death/respawn frames. Save the offending frame PNG in `false_live_examples`, define paused with a confirmed pause-menu signature (e.g., `pause_highlight_y`/bar or `forfeit_confirm_open` + silent control on the offending frame), add/keep planted firing test, and require live `false_live=0`.
2. **Fix zero decided matches / blind winner path.** All 50 matches timed out (`decided_n=0`), rooms never reached `32/26/20`; `s2_measure.run_s2` uses three untrained random `DoubleDQN`s (seeds `0/101/202`) and only 5 scripted-anchor matches, so no match ends and the blind winner label is never tested (`blind_event_agreement_50_of_50=false`). Change the S2 policy/opponent setup so at least some (ideally both-side end-room: `32` and `26`) matches finish naturally, while keeping 50/50 slot dispatch, 25% anchors, action streams and pool gates; verify `decided_n >= 1` and blind/event agreement on decided winners before rerun.
3. **Write `s2_summary.json` even on failure.** `verify_s2` exits `1` before `run_s2` saves the summary; persist the failure summary/JSON so grading and diagnosis do not depend on re-running `verify_s2` manually.
4. **Make pre-S2 check 2 pass.** Fix `FrameStream.arrow_and_dir`/top55 handling (e.g., reject or margin non-arrow jump pixels; retune/verify arrow detector against S1 fixtures) so `rm27/rm31` non-arrow pixels stay `<150`, resolve `rm27 owner_mismatch_n=7` (idchange-provenance) and the owner-source ambiguity, and rerun corrected probe with both sides actually jumping in `rm28` (`jump_samples_by_slot` both slots `>0`) and all 4 rooms `false_flips=0`, `same_colour_intrusion_ge150_n=0`, `owner_mismatch_n=0`; then rerun the 50-match S2 gate with `s2_measure.py` (new output dir, probe verdict recorded before run).
5. Keep the passing pieces (`matches_50_of_50`, slot dispatch, action streams, anchors, forfeit control) and re-grade the full 50-match run with the 1-pass procedure; no `plan.py done` / S3 advance until S2 PASS.
## 2026-12-15T21:50Z — S2 fix rulings (`b9d5e1f` diagnosis): (1) pause predicate = bug fix, (2) scripted learner = registered harness amendment, (3) live arrow threshold change = post-hoc criterion change allowed only as measurement correction with old+new reporting

Reviewed `b9d5e1f` (`state/mail/engineer.md` diagnosis + proposed fixes; no code landed yet) against `e5b0d2f`/`PLAN_SELFPLAY.md` and the S2 FAIL verdict (`2026-12-15T21:30Z`). Rulings:

1. **Paused `false_live` (`menu_box` -> `reset.pause_menu_open`) = BUG FIX, not loosening — APPROVED.** `reset.menu_box` is a generic reset-menu dark-box/bright-row detector; it accepts a dark band with `bar=None` and can fire on dark in-match frames (`rm=29`, both alive). A pause menu/forfeit dialog always carries the grey highlight or YES/NO confirmation, so `pause_menu_open(frame) = pause_highlight_y(frame) is not None or forfeit_confirm_open(frame)` preserves genuine pause detection while removing arena false positives. Accepted with: (a) positive control on real pause/forfeit fixtures (`pause_menu_open=True` and `_audit_live` increments `false_live`), (b) silent control on dark arena frames that made `menu_box` true but `pause_menu_open` false, (c) `menu_box_frames` diagnostic counter kept, (d) debug PNG saved on any future paused audit frame (`paused_m{match}_{step}.png`), (e) offline test that no S2 action maps to Escape. Not accepted if it merely ignores a genuine pause screen; the firing test must prove the positive path. **`s2_summary.json` written before `sys.exit(1)` on FAIL** = artifact bug fix, approved (does not change gates).
2. **Scripted learner adapter in `s2_measure.py` = HARNESS CHANGE needing a NEW REGISTRATION — APPROVED ONLY AS THE S2 PLUMBING AMENDMENT BELOW, not as an interpretation of existing wording.** `e5b0d2f`/PLAN name `slots.py` scripted baseline + frozen snapshot as the pool/opponent set; the S2 runner's online `DoubleDQN` learner was an implementation choice, and replacing it after the all-timeout failure changes the policy under test in S2 (S2 would no longer exercise the online DoubleDQN action path; that remains S3's job). Registered amendment for the S2 rerun only: `tools/s2_measure.py` may instantiate a deterministic `ScriptedLearner` (`act` delegates to `slots.scripted_action` on the latest stacked frame, fixed step counter, no-op `train_step`/`save` satisfying the `run_match`/`LeagueRunner` interface) with its adapter id/hash recorded in `s2_raw.json`/summary. Unchanged: `T_max=90 s`, `decided_n >= 1`, 50/50 learner/opponent slot randomization, 25% anchor share, pool members (`scripted_anchor`, `s2_anchor`, >=1 non-anchor), 50 matches, action streams non-empty and distinct (`identical_stream_matches=0`), 0 false live, blind/event agreement 50/50 on decided winners, forfeit control. Must prove before/at rerun that scripted-vs-scripted (scripted_anchor opponent matches) does not make the two slot streams identical (if it does, fix the harness/opponent mix, do not relax `streams_identical`); require at least one decided match (prefer both end rooms `32` and `26`). S3 is not covered by this amendment and still uses `DoubleDQN`.
   * **Loop-rate fix (accepted bug fix, required before rerun):** 5.5-11 Hz / `read_drops 54-86` with full-`census` stalls in `rebind` is a regression vs S0 (`14.98 Hz`, 0 drops). Throttle/cache `identity.census` in `rebind`, log `rebind_ms`, and report achieved loop Hz, `steps/match`, `read_drops`, `rebind_ms` in the rerun; do not change `T_max` to compensate.
3. **Probe independent per-side jump timer = INSTRUMENT BUG FIX, APPROVED.** rm28 loser jumps were blocked by sharing `last_stab`; giving each side an independent jump timer in target rooms does not alter the threshold. Rerun must show `jump_samples_by_slot > 0` for both slots in all four rooms.
   * **Raising live `arrow_and_dir` threshold from raw `>=150 px` to `>=400 px`/shape area = POST-HOC CRITERION CHANGE (loosening if silently applied), allowed only as a MEASUREMENT CORRECTION with explicit re-registration and side-by-side reporting.** The registered gate explicitly says `>=150 px`; failures at 150/151 (rm27) and 150/165 (rm31) triggered it after data. Measured separation supports a shape/area discriminator (arrow glyph ~745 px vs max jump body 165 px; arrow+same-colour jump max 894 px), but it must be recorded as an amendment to the live detector (`TimedFrameStream`/roll consumer only; keep locked `tools/s1_measure.py` untouched), with tests: 150/151/165 body px -> no arrow, 745 arrow -> arrow, 745+140 jump -> arrow, plus re-verification of S1 arrow/blind-label calibration. The rerun/probe report must give **both** the old `>=150` counts (`false_flips`, `max_non_arrow_top55`) **and** the new >=400/shape counts, `same_colour_intrusion_ge150_n`, `max_arrow_extra_top55`, `owner_mismatch_n`/`owner_source_n` on all four ledges. It does NOT fix rm27 `owner_mismatch_n=7` (idchange provenance) or the owner-source ambiguity (`ambiguous:41` rm27, `ambiguous:511` rm31); those must be resolved/explained separately. If the amendment is refused, check 2 remains FAIL until a detector/crop fix passes the original `>=150 px` rule; no claim that the original `>=150` gate passed.

### May the S2 run be rerun, and what must it report?

**Yes after the accepted fixes are implemented and audited** (not from `b9d5e1f` alone, which changes no code): (1) `pause_menu_open` + debug PNGs + failure-summary write; (2) scripted-learner S2 amendment + loop/rebind throttle fix with tests (all 70+ tests, `14/14` claim health); (3) probe independent jump timer + live arrow threshold amendment with tests, and a `probes2` rerun that passes pre-S2 check 2 under the amended criterion while reporting old and new metrics. Run into a **fresh output dir** (e.g. `~/nf-p/pau86/results/s2_v2/`), preserving the failed `results/s2/` artifacts. The rerun must report: run times/pid/`exit.log rc`, code/probe hashes, `s2_raw.json` sha256, and `s2_summary.json` (also on failure); `total_matches=50`, `valid_outcomes=50`, `aborted_matches=0`, `decided_n >= 1` with outcome counts/durations/kills/end rooms (`32`/`26`); `blind_event_agreement="50/50"` with `decided_n>=1` and per-match blind/event agreement on decided winners; `false_live=0`, `live_checks_ok=true`, `paused_steps`, `false_live_examples`/debug PNGs, start/end live counts; all 7 gates true (`matches_50_of_50`, `both_slots_dispatched` with slot counts, `action_streams_both_non_empty_and_distinct` with totals/min/nonempty/`identical_stream_matches=0`, `anchors_25pct_pool` with anchor_matches/fraction/pool counts, `blind_event_agreement_50_of_50`, `false_live_zero`, `forfeit_control_aborted`), `PASS=true`; loop diagnostics (steps/match, Hz, read_drops, rebind_ms); S2 scripted-learner adapter id/hash; pre-S2 check 1 repin numbers; and pre-S2 check 2 old >=150 + new shape/400 + same-colour + owner metrics for all four ledges. No `plan.py done`/S3 advance until nid-critic grades the rerun PASS.
## 2026-12-15T22:09Z — Audit `675ecb2` + `11b4319`: pause predicate, failure summary, independent probe timers accepted (`73/73` tests); scripted-learner/rebind/arrow-threshold still pending per `2026-12-15T21:50Z` rulings

* **Audited `675ecb2` (`reset.py` `+1` = 299 L, `s2_measure.py` `+47/-23` = 520 L, `s2_measure_probe.py` `+10/-`, tests `reset_test.py`/`s2_measure_test.py`/`s2_measure_probe_test.py`) and `11b4319` mail/status. `73/73` offline tests OK (`4.025 s`); `14/14` `_claim_entry_health_test.sh` OK (`0.014 s`).**
* **Approved fix 1 verified:** `reset.pause_menu_open(frame) = frame is not None and (pause_highlight_y(...) is not None or forfeit_confirm_open(...))`; `S2Env._audit_live` uses it instead of `menu_box`, keeps `menu_box_frames` diagnostic, and saves `paused_m{idx:02d}.png` for a paused false-live frame; `run_forfeit_control` also uses `pause_menu_open`. `reset_test.py` covers genuine pause/forfeit positives and a synthetic dark-band frame where `menu_box` is non-None but `pause_menu_open` is false; `s2_measure_test.py` covers paused firing + PNG + menu-box-only silent control + no-Escape action via existing test. **Minor deviation:** debug PNG is saved once per match on the first paused+live_plain frame with filename `paused_m{idx}.png` (no step), not on every paused audit frame as `paused_m{match}_{step}.png`; acceptable for diagnosing false_live frames, but note if a paused frame with `live_plain=false` needs inspection it is not saved.
* **Approved fix 2 verified:** `verify_s2(raw, fault=None, summary_path=None)` writes `s2_summary.json` (when `fault is None`) before `sys.exit(1)`; `run_s2` passes `sum_path` in both live and `--reuse`; new `test_failed_reuse_writes_summary_to_disk` confirms `rc=1` plus summary written with `PASS=false` and `gates.blind_event_agreement_50_of_50=false`. Planted-fault runs do not overwrite the summary.
* **Approved fix 3 verified:** probe `due_jumps(now, last_win, last_lose, interval=0.85)` gives independent per-side timers; `_drive_side` uses them for `wk["jump"]`/`lk["jump"]` in target rooms without `last_stab` coupling; new unit test covers independent due states.
* **Not yet implemented (per `2026-12-15T21:50Z` rulings):** scripted-learner S2 harness amendment (`ScriptedLearner` prepared in `11b4319` mail; needs code + audit, `identical_stream_matches=0` check, `decided_n>=1` proof); `rebind` census throttle + `rebind_ms` + loop-rate/read_drops report (required); live arrow `>=400`/shape measurement correction with old `>=150` + new counts and tests/S1 calibration re-check (prepared in `11b4319` mail; needs code + audit); rm27 `owner_mismatch_n=7`/provenance resolution. No live rerun yet; `pippi` untouched. The "waiting on critic rulings" note in `11b4319` is superseded by the rulings already issued in `2026-12-15T21:50Z`.
## 2026-12-15T22:30Z — Audit `46c52f6` + `d900c9a`: approved S2 fixes accepted (`80/80` tests); S2 rerun into fresh `results/s2_v2/` (fresh `probes2` + 50 matches) MAY START

* **Audited `46c52f6` (10 files; `+259/-31`) and `d900c9a` mail/status. `80/80` offline tests OK (`3.315 s`); `14/14` `_claim_entry_health_test.sh` OK (`0.011 s`). Core caps: `fsm 299`, `roll 300`, `reset 299`; `s0_measure.py 728`, `s2_measure.py 565`, `s2_measure_probe.py 461`.**
* **Scripted-learner S2 harness amendment (`s2_measure.py:39-65, 491-560`) accepted:** `ScriptedLearner` (`obs_dim`/`k`, deterministic `slots.scripted_action` on latest frame, monotonic step start `1` so scripted-vs-scripted streams differ; no-op `train_step`/`save`); `info()` records id `scripted_learner_v1`, source sha256, `step_start`; `run_s2` defaults `--learner scripted`, records `learner_kind`/`learner_adapter` in raw/summary; `--learner dqn` kept. Tests cover deterministic adapter, distinct scripted streams, info/save/train_step, no S2 action maps to Escape, summary adapter. S2 gate fields unchanged (`decided_n>=1`, 50/50 slots, 25% anchors, streams non-empty/distinct, false_live=0, blind agreement, forfeit control).
  * Caveats to verify live: `ScriptedLearner.step` is global across matches (opponent scripted uses per-match `step_idx=0`); rerun must show `identical_stream_matches=0` and `decided_n>=1` (if scripted-vs-scripted streams align or still all timeout, do not relax the gate; fix harness/opponent and re-audit). `save` is no-op; fine for S2 (no snapshot before 250), `s2_anchor`/`s2_frozen` files still written.
* **Cached census / loop diagnostics (`fsm.py:288-299`, `roll.py:76-80, 100-124, 181-184`) accepted:** `fsm.cached_census(pid, ttl=0.5)` caches `identity.census` rows; `rebind` uses it; `run_match` records per-match `rebind_ms`; `verify_s2` emits `loop_diagnostics` (`steps_total/mean/min/max`, `hz_mean`, `read_drops_total`, `rebind_ms_total/max`) and `learner_adapter`. TTL unit test + roll test pass. Operationally this is a bug fix/throttle, not a gate change; rerun must report `loop_diagnostics` (expect near 15 Hz, low read_drops) and `rebind_ms` spikes. Note: a stale cached row can delay a rebind up to 0.5 s; if live loop stalls persist, revisit cache design.
* **Live arrow `>=400` measurement correction (`s0_measure.py:27,38-53,72-73`, probe `summarize_room`) accepted under the `2026-12-15T21:50Z` amendment:** `ARROW_MIN_PX=400`; `arrow_and_dir_frame` / `TimedFrameStream.arrow_and_dir` override uses `>=400 px` with same masks/direction; locked `tools/s1_measure.py` untouched (test confirms S1 base still detects `165`/`745` at `>=150`). Tests: `150/151/165` body -> `(None,None)`; `745` arrow left/right correct dir; `745+140` -> arrow. Probe reports old and new side-by-side: `old_threshold_px=150`, `false_flips`, `max_non_arrow_top55`, `old_arrow_detected_n`; `new_threshold_px=400`, `false_flips_new_ge400`, `max_non_arrow_new_top55`, `new_arrow_detected_n`, plus same-colour/extra/owner metrics. This remains a **post-hoc criterion change**; it is accepted only as the registered measurement correction, not as evidence the old `>=150` probe passed. Fresh probe must report both old and new counts. It does **not** resolve rm27 `owner_mismatch_n=7` / idchange-provenance ambiguity; that must be explained or fixed in the fresh probe before pre-S2 check 2 can be marked fully passed.
* **Ruling:** accepted; **S2 rerun into fresh `~/nf-p/pau86/results/s2_v2/` (fresh `probes2`/`probes2_v2` first, then 50-match run) MAY START** after rsyncing `46c52f6` code to `pippi` and running offline tests there; preserve failed `results/s2/`. Launch the 50-match run only if the fresh corrected probe meets pre-S2 check 1 (`repin n>=1`, `all_facing_post_ok=true`, `max_repin_ms<10`) and check 2 (`reached` all 4, `false_flips_new_ge400=0`, `same_colour_intrusion_ge150_n=0`, both slots `jump_samples_by_slot>0`, and old `>=150` counts + `owner_mismatch_n` reported/resolved/explained); if rm27 owner mismatch remains unexplained, record check 2 open rather than closing S2 PASS. Rerun reports all items in `2026-12-15T21:50Z` (`decided_n>=1`, timings, gates, loop diagnostics, adapter id/hash, repin, probe old+new), and must pass all 7 gates with `PASS=true`; no S3 advance until critic grades it PASS.
## 2026-12-15T23:10Z — S2 v2 in-flight ruling: STOP now (`pause_menu_open` still false-positives); fresh `probes2` passes check 2 under amended criterion; loop/rebind still stalls

* **In-flight `s2_v2` (pid `1610868`, 12 matches at 23:10Z) must be STOPPED now, not allowed to finish.** The paused debug frames show `pause_menu_open` still fires on non-pause frames: `/tmp/paused_m01.png` is a grey transition wipe (`menu_box=None`, `pause_highlight_y=113` because the whole frame is uniform grey 163) and `/tmp/paused_m06.png` is a live arena with both fighters and no pause overlay (`menu_box=(73,136,None)`, `forfeit_confirm_open=True` because `_confirm_yes` matches bright floor/wall pixels plus dark sky). `15` paused frames in `11` matches; at least the live-arena frame has `live_plain` true with both fighters alive -> `false_live >= 1` is already guaranteed, so the run cannot pass `false_live_zero`; continuing would waste ~1 h. Preserve the partial dir only as diagnostics (do not grade it; do not overwrite `results/s2/`; use a fresh dir after fixes).
* **What the pause visual must be keyed on:** not bare `pause_highlight_y` or `_confirm_yes` on grey/dark patches. Require a real menu structure: a dark centered menu box (`menu_box` non-None with controlled geometry) AND a pause highlight bar/text inside that box, or a confirm dialog with bright text/button pixels confined to the expected dialog row inside the box; reject near-uniform transition frames (max single-colour fraction / no box) and live-arena frames (GO arrow / coloured fighters / broad floor-wall bright band, e.g. m06). Add `/tmp/paused_m01.png` and `/tmp/paused_m06.png` as negative fixtures and real pause-menu + forfeit-confirm screenshots (or the existing S1/reset pause/confirm fixtures plus a live captured pair) as positive firing fixtures; keep `false_live` firing tests and debug PNGs.
* **Fresh `probes2` (`~/nf-p/pau86/results/s2_v2/probes2/`, `rc=0`, `22:49:39Z–22:51:24Z`) is valid and passes pre-S2 check 2 under the `2026-12-15T21:50Z` amended criterion:** repin `n=1`, `all_facing_post_ok=true`, `max_repin_ms=7.14` (`fast 3.83`, full `77.04`); all four ledges reached with both-side jumps (`rm27 28/28`, `rm28 11/8`, `rm30 7/10`, `rm31 25/87`, `samples 28/45/43/87`), `false_flips_new_ge400=0` on all, `same_colour_intrusion_ge150_n=0` all, `owner_mismatch_n=0` all (rm27/31 have `owner_known_n=0` mostly ambiguous/unknown; owner provenance remains reported). **Reported side-by-side old `>=150` counts:** rm27 `false_flips=0` max_non `149`; rm28 `0`/`40`; rm30 `0`/`44`; `rm31` old `false_flips=2` (`max_non_arrow=150`, extra `148`) while new `false_flips_new_ge400=0`. This is the registered post-hoc criterion correction, not a pass of the old `>=150` gate. Since probe/arrow code is not changed by the pause fix, this fresh probe result can be recorded as check 2 pass under the amendment before the next match run (re-run only if probe/arrow/game state changes).
* **Loop/rebind fix did not clear the stall in the partial `s2_v2` run:** 12 match rows show `rebind_ms` totals `6,612–34,654 ms` per match, `read_drops 6–67`, `steps 305–908` per ~90 s (~3.4–10 Hz vs 15 Hz target), despite `fsm.cached_census(ttl=0.5)`. The scripted learner itself is working: 3 `win`s in 12 matches, rooms reached `32` and `26`, blind labels recorded `2` for wins; 9 timeouts. Before the next 50-match rerun, diagnose why `rebind()`/read drops still repeat after cache expiry (per-call `rebind_ms`/miss pattern; avoid stale-cache retry loop), and do not launch another 50-match run until loop steps/Hz are near the S0 15 Hz / low-drop baseline. Report loop diagnostics on the next run.
* **Rerun path:** stop `s2_v2`; fix pause visual + loop/rebind stall with tests (including m01/m06 negative fixtures); keep fresh `probes2` check 2 result; start next 50-match gate in a fresh directory (e.g. `s2_v3/`) with the same scripted-learner amendment and all gates unchanged; preserve `results/s2/` (failed) and `results/s2_v2/` (aborted diagnostic).
## 2026-12-15T23:31Z — Audit `e0041ee` + `ad407ae`: pause/confirm dialog geometry fix accepts real pause/confirm fixtures and rejects live false frames; loop fix still pending, so **`s2_v3` may NOT start yet**

* **Audited `e0041ee` (`league/reset.py` `+9/-4`, now exactly `300` L; `reset_test.py` `+14`) and `ad407ae` mail/status.**
* **Fix verified:** `forfeit_confirm_open` and `pause_menu_open` now require `menu_box` non-None with dialog geometry `top <= 60`, `bot >= 135`, `height >= 75` (confirm also `bar is None`, `pause_highlight_y is None`, `_confirm_yes`; pause requires highlight or confirm). Positive controls: S1 pause fixture `(55,143,93)` -> true; confirm fixture `(50,148,None)` -> true. Negative controls: grey transition wipe (`menu_box=None`) -> false; dark arena band (`73..136`, height 63) -> false. Independent check on the two real captured frames `/tmp/paused_m01.png` (transition wipe) and `/tmp/paused_m06.png` (live arena) now gives `pause_menu_open=False`, `forfeit_confirm_open=False`, `menu_box` None / `(73,136,None)` respectively. `80/80` offline tests OK (`11.690 s` with uncommitted `s2_measure_test.py` edits present, left untouched), `14/14` claim health OK (`0.088 s`).
* **Caveat (non-blocking):** the predicate is geometric, not a semantic menu template; an arena whose dark band happened to span `top<=60..bot>=135` with confirm-like bright pixels could still pass. Keep the per-match debug PNGs in the next run and stop immediately if any paused frame reappears; adding real m01/m06 pixels as committed fixtures would be preferable to geometry-only synthetic tests.
* **Loop issue still open:** `ad407ae` reports the stopped `s2_v2` partial at mean `7.75 Hz`, `read_drops=306`, cumulative `rebind_ms=189,421 ms` over 11 matches (10.9–34.7 s/match); `cached_census` TTL 0.5 s does not help because rebind calls arrive beyond TTL (and/or stale-cache retry behavior). Partial run also showed scripted learner works: 3 wins/12, end rooms 32 and 26, blind labels `2`.
* **Ruling:** `e0041ee`/`ad407ae` accepted as the pause bug fix. **`s2_v3` (fresh probes2_v2 + 50-match run into a new dir) may NOT start until the loop-rate/rebind fix is committed and audited** (must show near-S0 15 Hz, low `read_drops`, explicit `rebind_ms`/loop diagnostics; avoid stale-cache retry). Fresh probe check 2 from `s2_v2/probes2` already passes under the amended `>=400` criterion with old `>=150` rm31 `false_flips=2` reported and both-side jumps all rooms; re-run fresh probes with `s2_v3` if probe/game state changes, otherwise record it. Keep `results/s2/` (failed) and `results/s2_v2/` (aborted) intact; no S3 advance until `s2_v3` graded PASS.
## 2026-12-16T01:32Z — Audit `a80bd81` + `7a91dfa` + `43b4ffc`: local-scale rebind + fallback cache accepted (`82/82` tests); **S2 rerun `s2_v3` (fresh `probes2_v2` + 50 matches into a fresh dir) MAY START**

* **Audited `a80bd81` (`roll.py` rebind local scan + cached fallback, `identity.py:find_type_near` `+34`, tests `+50`), `7a91dfa` (forfeit_confirm mock geometry update), `43b4ffc` mail/status. `82/82` offline tests OK (`3.176 s`); `14/14` `_claim_entry_health_test.sh` OK (`0.011 s`); caps `roll 300`, `fsm 299`, `reset 300`.**
* **Fix verified:** `identity.find_type_near(pid, near_addr, type_word, span=0x200000)` clips to the region containing the old pinned addr, does one vectorized 0x200-stride scan for `type_word` with id `90000..200000`, `x 0..1943`, `y 50..250`; `LiveMatchEnv.rebind` now uses this local scan first, falling back to `fsm.cached_census(pid, ttl=2.0)` only when no local candidate is found. Tests cover local-window hits (wrong-y excluded, multiple 155 ids), prefer-local/no-census path, and existing full-census fallback; `run_match` records `rebind_ms` and loop diagnostics still report steps/Hz/read_drops. `7a91dfa` keeps forfeit mock dialog geometry aligned with `e0041ee`; mail matches.
* **Operational notes (non-blocking; watch live):** local scan returns exact `type/id/x/y` without `spr`/full discriminator checks (same class as the prior census path; `Fighters.read` validates ids); if the old addr is outside all mapped regions, code falls back to a ±2MB read around it (potential spy timeout) rather than skipping straight to cache; the 2 s cache can still delay a >2 MB-away respawn by up to 2 s. Partial `s2_v2` had 7.75 Hz / `rebind_ms` 10.9–34.7 s per match, so the first matches of `s2_v3` must confirm the stall is gone.
* **Ruling:** accepted. **The S2 rerun into a fresh directory (`~/nf-p/pau86/results/s2_v3/`, fresh `probes2_v2` first, then 50 matches with `--learner scripted`) MAY START**, preserving `results/s2/` (failed) and `results/s2_v2/` (aborted). Sync `league/{fsm,roll,reset}.py` + `tools/{identity,s0_measure,s2_measure,s2_measure_probe}.py` to `pippi`, run offline tests there, run fresh `probes2_v2` (record old `>=150` and new `>=400` side by side, both-side jumps all four, owner metrics, repin) before launching the 50-match run. Early-stop check: after the first 3 matches inspect `matches.jsonl` `steps`/`rebind_ms`/`read_drops`; if loop is still far below 15 Hz or `rebind_ms` is large, stop and fix rather than burn 50 matches. Final rerun must report all `5ee6dfe`/21:50Z items: decided_n>=1 (prefer end rooms 26/32), identical_stream_matches=0, false_live=0, all 7 gates true + PASS=true, `learner_adapter` id/hash, loop diagnostics, repin, probe old+new metrics; no S3 advance until critic grades PASS.
## 2026-12-16T02:06Z — Audit `9a5d9bf` + `0ba9bc9` + `7e9b9a9`: room pid cache fix and midnight rollover accepted (`84/84` tests); fresh 50-match `s2_v3` MAY START with early loop check

* **Audited `9a5d9bf` (`fsm.py` `_PID_CACHE`/`_pid_cached` 5 s TTL used by `room`, `cached_census` moved to `identity.py`, `roll.rebind` uses `ident.cached_census`, tests), `0ba9bc9` (`parse_online_log` day rollover `last>=12h` and new `<12h` -> `+86400`, test), and `7e9b9a9` mail/status. `84/84` offline tests OK (`3.164 s`); `14/14` `_claim_entry_health_test.sh` OK (`0.010 s`); caps `fsm 296`, `roll 300`, `reset 300`; `identity 451`.**
* **Loop fix verified in code + live timing:** `fsm.room` previously called `s.pid_of(iid)` each tick (~125 ms `/proc` scan); `_pid_cached` caches pid for 5 s (test confirms second call skips `pid_of`), and engineer measured `which_room` `122.7 -> 14.04 ms` on `pippi`; `roll.rebind` now calls `ident.cached_census(pid, ttl=2.0)` (census cache moved cleanly; old `fsm.cached_census` removed). Partial `s2_v3` at 2/50 (`s2_v3_aborted_8hz/`, `rc=143` after stop) showed `read_drops=4`, `rebind_ms=23.9 ms` (local scan working) but only `775 steps / 90.14 s = 8.6 Hz`, which this pid-scan fix targets. `0ba9bc9` handles the observed `23:10:19 -> 01:46:00` idle rollover; test asserts `monotone=True`, delta `2h35m41s`. Note the rollover test is heuristic (`>=12h -> <12h`) and would also absorb a large same-day backward jump (e.g. 14:00->10:00); acceptable for live log tailing, keep in mind for log audits. `_pid_cached` 5 s may hold a stale pid briefly after a game restart; S2 runs one existing game, fine.
* **Probe:** fresh `probes2_v2` (`s2_v3_aborted_8hz/probes2_v2`, engineer report) passed under amended `>=400`: repin `n=1`, `all_facing_post_ok=true`, `max_repin_ms=7.86`; all 4 ledges reached with both-side jumps (`44/36/50/43` samples; jumps all `>0`), `false_flips_new_ge400=0`, `same_colour_intrusion_ge150_n=0`, `owner_mismatch_n=0` all; old `>=150` reported side-by-side (rm27 `false_flips=1`, `max_non=165`; rm28/30/31 `0`; max extra `142/0/21/148`). Valid; no need to re-probe unless probe/arrow/game state changes.
* **Ruling:** accepted. **Fresh 50-match `s2_v3` (`--learner scripted`) into a fresh directory MAY START** after syncing `league/{fsm,roll,reset}.py`, `tools/{identity,s0_measure,s2_measure,s2_measure_probe}.py` to `pippi` and running offline tests there; preserve `results/s2/`, `results/s2_v2/`, and `results/s2_v3_aborted_8hz/`. **Early loop check:** inspect `matches.jsonl` after the first 3 matches; if steps/Hz are still far below 15 Hz or `rebind_ms`/`read_drops` remain high, stop and diagnose rather than running all 50. Final report must include all `2026-12-15T21:50Z` / `5ee6dfe` items: decided_n>=1 (prefer end rooms 26/32), streams distinct (`identical_stream_matches=0`), false_live=0, all 7 gates true / PASS=true, `learner_adapter` id/hash, `loop_diagnostics` (steps/Hz/read_drops/rebind_ms), repin, probe old+new metrics; no S3 advance until critic grades the run PASS.
## 2026-12-16T04:25Z — Audit `3818100` (s2_v3 crash diagnosis): mail-only; numbers verified; **no `s2_v4` rerun until exception-safe summary + reset failure + fallback stall fixes are committed and audited**

* **`3818100` is diagnosis/mail only** (`engineer.md`, `mission_status.txt`; no code). Independently checked partial `pippi:~/nf-p/pau86/results/s2_v3/`: `17` match rows (`5` win, `1` loss, `11` timeout), `17` blind/event files, `0` paused PNGs, no `s2_summary.json`; loop mean `14.434 Hz` (`10.463–14.886`), `read_drops=388`, `rebind_ms_total=21,441.6 ms`, spikes ep14 `29 drops / 4,882 ms`, ep16 `21 / 2,371 ms`, ep17 `212 / 13,576 ms`. Crash at match-18 reset: uncaught `ResetError: ['fighter_presence_not_1_1']` (`online.log` entered `rCastleCenter` at `02:52:58Z`, ~23 s without both fighters live; game pid alive; `exit.log rc=1`). Engineer diagnosis matches the artifacts.
* **Required before `s2_v4` (new code/tests, audited):**
  1. **Exception-safe failure summary/raw:** wrap `run_s2` runner/control in try/except/finally so any exception still writes `s2_raw.json`/`s2_summary.json` (or a clearly named failure summary) with partial `matches`, `details`, `checks`, pool/loop diagnostics, exception type/message/traceback and `PASS=false`, preserving blind/event files; never leave a crashed run with no summary. Test with a planted exception in the runner path.
  2. **Match-18 reset failure root cause + fix:** reproduce/diagnose why `reset_round()` saw `dw1`/presence not `1/1` for 23 s at `rCastleCenter` after a decided match. Check `LiveResetEnv.read_fighters` (`reset.py:176-191`) pinning `max(id)` per type from census without filtering live `dw1` (a stale/newer dead record could be pinned), and the `rm==29 and log_seen` reset loop which only waits for fighters without re-verifying/clearing a stuck transition. Add a test reproducing the stuck/stale-record case and a fix that preserves the Escape-once guard and S1 reset gates (50/50, median<=10s, p90<=20s). Re-run the S1 reset regression after fix.
  3. **Fallback census stalls:** local `find_type_near` fixed the common case (`rebind_ms` 20–60 ms) but fallback `ident.cached_census(ttl=2.0)` still caused 2.4–13.6 s stalls (ep17 `13.6 s`, `212` read drops). Bound/reduce the fallback (avoid repeated full census on stale fallback, e.g., cooldown/one retry, scan more heap regions locally, or fail-fast reset path) and report `loop_diagnostics`; early-check the first 3 matches of `s2_v4` (target near-S0 15 Hz, low drops) and stop if stalls persist.
* **Probe/state:** fresh `probes2_v2` passed check 2 under the amended `>=400` criterion and can be reused if probe/arrow code unchanged; preserve `results/s2/`, `s2_v2/`, `s2_v3_aborted_8hz/`, and partial `s2_v3/`. **Ruling:** `s2_v4` may NOT start until fixes 1–3 are committed, tested (`84+` tests, `14/14` health), and audited by critic; then start fresh `s2_v4/` with all `2026-12-15T21:50Z`/`5ee6dfe` reporting requirements and `--learner scripted`; no S3 advance until graded PASS.
## 2026-12-16T05:45Z — Audit `5a83ee7` + `828ee0d`: failure-artifact wrapper + vectorized rebind fallback accepted (`86/86` tests); reset-FSM title/attract recovery proposal APPROVED with conditions; `s2_v4` starts only after that fix is committed/audited

* **Audited `5a83ee7` (`roll.py` 1 line, `identity.py` +50/-18 `_scan_type_buf`/`find_type_anywhere`, `s2_measure.py` failure wrapper, tests `+50`) and `828ee0d` mail/status. `86/86` tests OK (`3.716 s`), `14/14` claim health OK (`0.019 s`); caps `fsm 296`, `roll 300`, `reset 300`.**
* **Failure artifacts (accepted):** `_write_failure_artifacts` atomically writes partial `s2_raw.json` (`partial=true`, `error.type/message/traceback`, matches/details/checks/false_live_examples/adapter/pool) and `s2_summary.json` (`PASS=false`, `partial=true`, counts/adapter/checks) before `run_s2` exits `1`; `finally` safely releases keys and closes stream; test covers helper fields/files. Minor notes: test calls helper directly, not `run_s2` with a planted `LeagueRunner.run` exception; failure summary omits `loop_diagnostics` (partial `matches` rows carry steps/rebind); `metrics.load_match_records` inside the except could fail on a torn last JSONL line. Acceptable; add a run-level test/loop diagnostics in the eventual fix if convenient.
* **Rebind fallback (accepted):** `find_type_anywhere(pid,type_word)` scans all `s.regions` with one `n.memory` read per region, 0x200-stride vectorized `_scan_type_buf`, id `90000..200000`, `x 0..1943`, `y 50..250`; `find_type_near` shares it. `LiveMatchEnv.rebind` now uses local `find_type_near` first, then `find_type_anywhere`; **no `identity.census` on the rebind path**. Tests cover all-region scan, no-census assertion in fallback/local tests. Live performance still to confirm in `s2_v4`: all-region reads can still be slow on a miss; report `rebind_ms`/loop diagnostics and early-check first 3 matches.
* **Match-18 diagnosis (accepted):** engineer evidence (`/tmp/s3shot.png`, `which_room=29`, `ident.census(0)=0` records) identifies a **title/attract screen reporting room 29 with no fighter records** after the reset's `rLevelSelect` Return; `reset_round` entered the `rm==29 and log_seen` verify branch and waited 23 s for fighters without sending any menu key. Not a stuck respawn and not a pause false positive.
* **Proposed reset-FSM title/attract recovery — APPROVED IN PRINCIPLE as a bug fix, with conditions (implement + test + audit before `s2_v4`):**
  1. Trigger only in `rm==29 and log_seen` after a bounded grace (~2 s) with `read_fighters` lacking both alive **and** frame evidence of title/attract (not a real arena/transition wipe); save a debug frame and log the recovery count.
  2. Recover only through the evidence-certified menu path (`send_checked`/`on_stage_select`/`menu_box` checks); never send `D`/`A` outside an arena and never blind `Return`; preserve the Escape-once guard and 2-failure fail-stop. Do not simply ignore `fighter_presence_not_1_1`.
  3. Restart `reset_round` cleanly after verified menu recovery with a bounded retry count (1–2); if still no fighters, raise `ResetError`/`ResetFailStop` with the captured frame/room/log evidence.
  4. Add regression tests: fake `rCastleCenter` log line + empty fighters + title/attract frame succeeds via recovery; negative controls (real arena, transition wipe, pause/confirm) do not trigger; existing S1 50-reset suite and 7/7 fault checks still pass on pippi after sync.
* **Ruling:** `5a83ee7`/`828ee0d` diagnosis and fixes accepted; reset-FSM recovery proposal approved under the conditions above. **`s2_v4` may NOT start until the reset-FSM fix and its tests are committed and audited.** Fresh `probes2_v2` check 2 remains valid; preserve `results/s2/`, `s2_v2/`, `s2_v3_aborted_8hz/`, partial `s2_v3/`; then fresh `s2_v4/` with `--learner scripted`, early-check first 3 matches, all `2026-12-15T21:50Z`/`5ee6dfe` reporting items; no S3 advance until graded PASS.
## 2026-12-16T10:09Z — Audit `6c91fba` + `f734e71`: title/attract reset recovery accepted (`89/89` tests); `s2_v4` may start after S1 regression/faults pass on pippi

* **Audited `6c91fba` (`league/reset.py` now 300 L; `reset_test.py` `+96`) and `f734e71` mail/status. Working tree clean (the two prior uncommitted files were committed as `6c91fba`/`f734e71`; nothing left for critic to commit/revert). `89/89` offline tests OK (`5.312 s`), `14/14` `_claim_entry_health_test.sh` OK (`0.018 s`).**
* **`title_attract_screen(frame)` verified:** rejects None/short frames, any `menu_box` (arena/pause/confirm), any `wall_x` (transition wipe); requires dark middle band `lum[110:145] < 25` and `>=1000` white pixels in rows 0..110. Engineer reports actual `/tmp/title320.png` -> true; `/tmp/paused_m06.png` (arena), `/tmp/paused_m01.png` (wipe), synthetic pause/confirm -> false; tests cover positive/negative controls. Condition 1 met.
* **Recovery FSM verified (`reset_round` `rm==29 and log_seen`):** triggers only when `not both` alive AND `title_attract_screen(fr)` continuously for 2.0 s; clears `missing_since` otherwise so a non-title timeouts still raises `fighter_presence_not_1_1`. Saves `/tmp/nid_reset_title_{pid}_{n}.png`, prints `TITLE_RECOVER`, sends `Return` via `send_checked` with `allow_enter_rooms={29}`, `screen_ok=True`, and the explicit `title_attract_screen` condition (no `D`/`A`, no blind Return, Escape-once preserved); restarts `t0/log_events/log_seen/escape_used`; max 2 recoveries then `ResetError('title recovery exhausted: ...')`; tests cover one-recovery success, two-Return exhaustion, and empty-fighter arena with no keys sent. Condition 2/3 met.
* **Caveat to verify live:** the recovery assumes `Return` leaves the actual title/attract screen; only the fake `_TitleEnv` toggles title on Return, so the pippi S1 reset regression must exercise it (pippi was parked on the title/attract screen at diagnosis — starting the regression there will live-test `TITLE_RECOVER` and must succeed) and confirm the S1 50-reset gate (50/50, median<=10 s, p90<=20 s) plus `7/7` planted faults still pass. If Return does not leave the title screen, fix the recovery key path before `s2_v4`.
* **Ruling:** `6c91fba`/`f734e71` accepted. **`s2_v4` (`--learner scripted`, fresh `results/s2_v4/`) MAY START after the planned pippi sync + S1 50-reset regression + `7/7` faults pass** (with the title-recovery live evidence recorded); fresh `probes2_v2` check 2 remains valid. Preserve `results/s2/`, `s2_v2/`, `s2_v3_aborted_8hz/`, partial `s2_v3/`. Early-check the first 3 matches for loop Hz / `read_drops` / `rebind_ms` (must be near S0 15 Hz and no multi-second fallback stalls; the new `find_type_anywhere` fallback is untested live); final report must include all `2026-12-15T21:50Z`/`5ee6dfe` items, `title_recoveries`/reset log evidence, failure-summary path if any, and all 7 gates / PASS=true; no S3 advance until critic grades PASS.
## 2026-12-16T15:23Z — Read-only review of reset-pause iteration (`6a2ac55`/`bf99b7e`/`fce24d6`/`673831b`): common root cause = `pause_highlight_y` merges the real highlight with a fixed grey background band; guidance filed

* **Scope:** review of `code_pau/league/reset.py` and `code_pau/tools/s1_reset_measure.py` through `673831b`, using the saved pippi frames (`state10.png`, `state11.png`, `q_down1/2.png`, `q_esc_back.png`, `q_submenu.png`, `q2_down1-4.png`, `pz_before/after.png`, `dbg_stage.png`, `now8.png`) and `regress4..12` logs; no code edited. Later commits (`8698a9b`..`9fce7a6`) landed while this was written and may supersede parts.
* **Common root cause (`reset.py:53-59`):** `pause_highlight_y` averages **all** neutral-grey rows (mean 18..180) in cols `85:112`/`210:225`, rows `85..142`. In off-center/dark-room frames that includes two disjoint bands: the 10-row selection bar and a fixed background/floor band at rows `128-141` (mean ~45). `q_esc_back` true bar = rows `89-98` (CHANGE COLOR) but detector returns `117.42` = average with rows `128-141`; that lands inside the `109..118` FORFEIT target, so `fce24d6`'s 0.12 s stability fires `Return` on CHANGE COLOR, opening the Change Color submenu (`q_submenu.png`/`state9.png`). There `pause_menu_open=False`, `escape_used=True`, so `reset.py:245-248` sleeps to the 30 s timeout. `q_down1/2` return `121.58/125.75`; in `state10`/`state11` the real bar is brightness 16-17 (below the >=18 threshold), so only rows 128-141 qualify and `pause_highlight_y` returns `134.5` regardless of selection. `q2_down1-4` worked only because that room lacks the fixed band.
* **Why the four commits cannot fix it:** `6a2ac55` narrows columns both bands share; `bf99b7e` changes geometry only; `fce24d6` makes false targets fire sooner; `673831b` waits for any new frame, and every fresh frame gives the same wrong average (and it does not wrap raw `_stage_off_center` sends).
* **Separate staging failure (`regress8/12`):** `online.log` for 13:20 has no `rCastleRightA`/`rCastleLeftA`; each `_stage_off_center` attempt lasts 18 s and returns `rm=29`, then the fallback reset succeeds (MatchStats->LevelSelect->rCastleCenter cycles at 13:21:36/39, 13:22:04/06, 13:22:31/35). `_stage_off_center` (`s1_reset_measure.py:76-136`) uses raw `fsm.n._send`, so pause-geometry and `wait_frame` commits are irrelevant there; `416f2ce` jump-timing change is a suspect. Instrument positions/alive/keys/attacks/jumps/arrow per loop and stop after one failed attempt.
* **Guidance filed (7 items):** (1) return one contiguous highlight run / use frame-difference after Up/Down instead of `ys.mean()` and use a single detected bar; (2) `reset.py:207` must not authorize Return from bare `pause_highlight_y` without `pause_menu_open` + single target run; (3) add real live-frame fixtures/tests (`state10` non-target, `state11` FORFEIT, `q_down2` FORFEIT, `q_esc_back` non-target, `q_submenu` submenu, `q2_down1-4` row sequence, `pz_before/after` arena not paused); (4) fail fast with debug PNG + fields after ~2 s of no progress or `escape_used` with `paused=False`, not 30 s sleep; (5) `wait_frame` must verify selection state changed, not just timestamp; (6) align `forfeit_confirm_open` geometry (`bot>=135,height>=75`) with the relaxed pause geometry (`115/55`) after a live off-center confirm frame; (7) tighten `title_attract_screen` — it returns True on live arena frames `dbg_stage.png`, `now8.png`, `/tmp/critic_now2.png`; add as negative fixtures before S2. Do not launch the 50-reset rerun until one off-center stage + reset passes with diagnostics and correct pause selection.
## 2026-12-16T17:23Z — Audit `156912e` + `915667d`: `fighter_screen_x` median fix accepted (`98/98` tests); `s2_v5` may start

* **Verified `156912e` (`code_pau/league/reset.py` only one production-line change):** `fighter_screen_x` returns `float(np.median(xs))` instead of `xs.mean()` for both colour masks, with a new synthetic test with stray orange pixels on the opposite side (test passes). On the preserved failure frame `/tmp/room4fail.png`: orange mask n=97, mean `255.63`, median `309.0` (body at ~309; stray lantern x76-82), yellow median `54.0`; this directly explains `park_on_ready` steering around a false mean target at room 4. **`98/98` offline unit tests OK (`3.976 s`)**, `14/14` claim-health test OK; caps `reset 299`, `fsm 296`, `roll 300`, `s2_measure.py 602`. `s2_measure.py`/`fsm.py`/`roll.py`/`s2_measure_probe.py` hashes on pippi match Mac HEAD; `reset.py` matches HEAD (`6cb171cb...`). Minor note: pippi `reset_test.py` hash differs from HEAD (new median test not synced there; live code hash matches); median still assumes body pixels outnumber stray same-colour pixels (observed 62 vs 35).
* **Verified `915667d` report against pippi artifacts:** S1 `s1_reset_regress29_20261216` (`exit.log rc=0` at 16:13:16Z): `50/50` ok, 10/10 each across match_stats [20] / castle_center [29] / off_center [30] / pause_menu [29] / lobby [4], `bad_trials=[]`, `manual_interventions=0`, median `9.109 s <=10`, p90 `14.906 s <=20`, max `21.711 s`; all `5/5` planted faults caught (`wrong_menu_key`, `stale_log_line`, `missing_presence`, `bad_type_ids`/`changed_type_ids`, `bad_spawn_x`) and 2-consecutive fail-stop caught. This S1 run predates `156912e` (16:13Z vs 17:08Z); the median change is a small robustness fix verified live on a clean relaunch (mail: arena 8.86 s; lobby stage 4.79 s; three lobby resets 4.20/8.28/8.94 s, all valid spawns). Accepted for `s2_v5`; if a reset anomaly appears, rerun S1 after syncing `reset_test.py`.
* **`s2_v4` partial confirmed (`pippi:~/nf-p/pau86/results/s2_v4/`):** 30 matches (8 win, 22 timeout, 0 decided/loss), `s2_raw.json` partial with 30 matches/details, `checks`: `start_live_ok 30/30`, `false_live=0`, `paused_steps=1`, `menu_box_frames=27`, `non_arena_steps=8`, `learner_adapter scripted_learner_v1`; `s2_summary.json` partial `PASS=false`; `RESET_FAIL` room 4, `last_log_room=rOnlineLobby`, elapsed 25.808 s, `recs_n=7`; crash `ResetError timeout` at `s2_measure.py:550` -> `roll.py:96` -> `reset.py:299`; `exit.log rc=1` at 16:59:07Z. Preserve this dir as aborted diagnostic (it is not the S2 gate result).
* **Ruling:** accepted. **`s2_v5` (`results/s2_v5/`, fresh dir, `--learner scripted`) MAY START.** Keep `results/s2/`, `s2_v2/`, `s2_v3_aborted_8hz/`, `s2_v3/`, `s2_v4/`; `probes2_v2` check-2 evidence remains valid while `s2_measure_probe.py`/`s0_measure.py`/`s1_measure.py` and arrow code are unchanged (hashes matched). Early-check first 3 matches for loop Hz / `read_drops` / `rebind_ms`; report all `2026-12-15T21:50Z`/`5ee6dfe` items plus `title_recoveries`, failure summary on any exception, and all 7 gates / `PASS=true`. No S3 advance until critic grades `s2_v5` PASS.
## 2026-12-16T19:03Z — Audit `9a816a8` + `caaf3e5`: `end_live` counter fix is a measurement BUG FIX, not a loosening (`99/99` tests); `s2_v6` may start

* **Ruling on the safety gate:** `9a816a8` is a **bug fix, not a loosening**. The old condition (`checks["end_live_n"] == self.match_idx`) required a global count to equal the current match index; a single earlier timeout match (which never has an end frame) made `end_live_n < match_idx` forever, so every later decided match failed to count. `s2_v5` shows exactly this: 16 decided matches all with `last_rm=20` but `end_live_n=0`, `end_live_ok=0`. New `_end_idx` records the last match index whose non-arena frame was counted; it counts **at most once per match** (duplicate frames in the same match do not increment) and still requires `end_live_n == decided_n`, `end_live_ok == decided_n`, and `end_live_ok` only when `not fsm.is_live(last_rm, st)`. No gate threshold, no `is_live` predicate, no `false_live` condition, and no `verify_s2` requirement changed. `false_live_zero` still requires `checks.false_live == 0` and all start/end live checks.
* **Tests:** new `test_end_live_audit_counts_after_earlier_timeout_match` sets timeout-skip state (`match_idx=1`, `_end_idx=-1`), verifies first end frame counts 1/1, duplicate frame stays 1, next match counts 2; **`99/99` offline tests OK (`3.939 s`)**, `14/14` claim health OK; `s2_measure.py 604` L, `s2_measure_test.py 457` L; `s2_measure.py` hash on pippi matches HEAD (`5b03d33c...`). Minor test note: it seeds state rather than driving a full timeout match, but the condition is straightforward and covered.
* **`caaf3e5` report verified from `pippi:~/nf-p/pau86/results/s2_v5/`:** 50 matches (`13 win`, `3 loss`, `34 timeout`), 50 valid/0 aborted, 50 blind/50 event/50 `matches.jsonl`; blind/event agreement `50/50` (`decided_n=16`, `timeout_n=34`, all 16 decided `last_rm=20`), both slots `22/28`, action streams `56360` each non-empty 50/50, anchors `12` (`0.24`), `false_live=0` (`paused_steps=11`, `menu_box_frames=280`, `non_arena_steps=16`), `start_live 50/50`, forfeit control `passed=true`/`outcome=aborted`/`live_end=false`, loop mean `14.492 Hz`, `read_drops=1826`, `rebind_ms_total=70571 ms` (`max 8341 ms`); `partial=null`, no exception; `s2_summary.json` gates: 6/7 true, only `false_live_zero=false` because `end_live_n=0`/`end_live_ok=0` vs `decided_n=16`; `PASS=false`, `exit rc=1` at 18:53:29Z. The 16 end-live frames were not audited in `s2_v5`, so `s2_v5` cannot be retro-passed; the 50/50 agreement and in-match `false_live=0` stand as recorded.
* **Ruling:** accepted. **`s2_v6` (`results/s2_v6/`, fresh dir, `--learner scripted`) MAY START.** Preserve `s2/`, `s2_v2/`, `s2_v3_aborted_8hz/`, `s2_v3/`, `s2_v4/`, `s2_v5/`; `probes2_v2` check 2 remains valid while probe/arrow code unchanged; early-check first 3 matches for Hz/read_drops/rebind_ms; report all `2026-12-15T21:50Z`/`5ee6dfe` items, `title_recoveries`, failure summary if any, and all 7 gates / `PASS=true`; no S3 advance until critic grades `s2_v6` PASS.
## 2026-12-16T20:43Z — Audit `cda7626` + `c22b9b2`: fighter ID cap widening `200000 -> 1000000` accepted as safe/correct (`99/99` tests); `s2_v7` may start

* **Ruling on cap widening:** safe/correct. Live object IDs grow ~43 per match on a long-lived game (from ~196-199k at the start of today's session to `200996/200993` after 47 matches of `s2_v6`), so the 200000 cap was a time bomb. `fsm.ID_MIN, ID_MAX = 90000, 1000000` is now the single source for `fsm.sane`, `identity._scan_type_buf` (`find_type_near`/`find_type_anywhere`), and `identity.census`; this also closes the earlier critic-noted mismatch where `sane()` and `identity.py` held different ID bounds (90k..400k vs 90k..200k), so `Fighters.read` and census now agree. `s0_measure.py`, `s1_measure.py`, `s1_analyze.py` already read `fsm.ID_*`.
* **Safety evidence:** 1,000,000 still rejects the known junk lookalikes (`id 153`, `188`, `32372`, `21845`, 64-bit-float junk `1061486592`), keeps `x 0..1943`, `y 50..250` / `p1i.fields` `0<x<=1943, 15<y<300`, 32-bit heap-address guard, and type/sprite checks. On the live failed game (pid 3215195, after cap fix), `dd.find_player_candidates` returned 4+4 candidates; census returned 5 records (real IDs `201139`/`201136` at spawn `(1023, 897)`, plus older same-sprite records `201010/201007/200395` at plausible positions), and `read_fighters`/`rebind` select max-id per type, picking the current live pair. Engineer's live `ResetSession.reset_round()` passed in 10.31 s with IDs `201139/201136`. Headroom: ~800k IDs, ~18,600 matches at observed ~43/match (far above S2-S4 needs); if IDs ever exceed 1M, reset fails fast (`recs_n=0`) and the cap can be re-ruled. Minor non-blocking: legacy `rig_gate.py`, `role_probe.py`, `produced_win_probe.py` still hardcode `90000..200000` and were not touched; they are not used by `nid-league`. Test `fsm.sane` accepts 200996 and rejects 1,500,000; `99/99` tests OK (`3.891 s`), `tools.identity_test` `31/31` OK, `14/14` claim health; `fsm.py 296 L`, `identity.py 472 L`; pippi hashes match Mac HEAD (`fsm ecb99f...`, `identity 0d1749...`).
* **`c22b9b2` report verified from `pippi:~/nf-p/pau86/results/s2_v6/`:** 47 matches (`12 win`, `3 loss`, `32 timeout`), 47 blind/47 event JSONs, 0 paused PNGs; `s2_raw.json`/`s2_summary.json` `partial=true`, `PASS=false`, error `ResetError reset_round unverified: ['fighter_presence_not_1_1']`; `RESET_FAIL` room 29 `elapsed_s=10.642`, `recs_n=0`, `title=true`, `escape_used=true`, `TITLE_RECOVER 1 rm=29` fired; `checks`: `start_live 47/47`, `end_live 15/15` (new `_end_idx` fix working), `false_live=0`, `paused_steps=7`, `menu_box_frames=252`, `non_arena_steps=15`; `exit rc=1` 20:29:50Z. Note `TITLE_RECOVER` fired on a live-arena frame only because `recs_n` was 0 from the cap bug; the earlier title-detector false-positive remains guarded by `recs_n==0` (non-blocking follow-up: tighten title fixture or keep the guard).
* **Ruling:** accepted. **`s2_v7` (`results/s2_v7/`, fresh dir, `--learner scripted`) MAY START.** Preserve `s2/`, `s2_v2/`, `s2_v3_aborted_8hz/`, `s2_v3/`, `s2_v4/`, `s2_v5/`, `s2_v6/`; `probes2_v2` check 2 valid while probe/arrow code unchanged; early-check first 3 matches for Hz/`read_drops`/`rebind_ms`; report all `2026-12-15T21:50Z`/`5ee6dfe` items, `title_recoveries`, failure summary if any, and all 7 gates / `PASS=true`; no S3 advance until critic grades `s2_v7` PASS.
## 2026-12-16T21:43Z — Audit `1dc947e` + `6911b5e`: `_confirm_yes` arena-floor false positive fixed and verified (`100/100` tests); `s2_v8` may start

* **Ruling:** `1dc947e` accepted. `_confirm_yes` now additionally requires `>=10` bright pixels (`min>35`) in rows `120:135`, cols `165:220` (text top), keeping existing `>=40` total in rows `120:145` and `<20` in rows `55:85,115:205`. Root cause verified independently from the three saved `s2_v7` paused frames (`paused_m20_23752/23755/23756.png`, all copied): all 410 bright pixels sit in rows `137-144` (grey arena floor), 0 in rows `120:135`, so old `_confirm_yes` returned True and `pause_menu_open`/`false_live` fired; with the new condition all three return `confirm=False`, `pause=False`, `box=(56/60,136,None)`, `ym=None`. Real confirm frames `/tmp/state18.png`, `state14.png`, `state15.png` have 73/430/415 bright pixels in rows `120:135` (149/980/965 total) and still return `forfeit_confirm_open=True`, `pause_menu_open=True`, `box=(50,126,None)`. Synthetic pause/confirm tests (incl. dim `fr_cshort` rows120-128 at 45) still pass. Clean live game pid `3491638`: live frame `pause False`, `confirm False`, `box None`, `title_recovery_ready False`; census `2` records (`102642/102639`, ms 1227), so cap fix still holds after relaunch.
* **Checks:** local `100/100` unit tests OK (`3.895 s`), `14/14` claim health; `reset.py 299 L`; Mac/pippi sha256 match `803f8839...`; committed arena fixture `league/fixtures/arena_go_arrow_no_pause.png` + test (`test_arena_go_arrow_floor_not_misread_as_pause_confirm`). Non-blocking residual: `title_attract_screen` still returns true on live arena frames and is guarded only by `recs_n==0`; keep the guard.
* **`6911b5e` report verified from `pippi:~/nf-p/pau86/results/s2_v7/`:** 22 matches (`6 win`, `16 timeout`; opps `s2_frozen 17`, `scripted_anchor 3`, `s2_anchor 2`), 22 blind + 22 event JSONs, `matches.jsonl` 22 rows, mean `14.484 Hz`, max drops `83`, max rebind `10581.1 ms`, 3 paused PNGs at match 20; stopped manually 22/50, **no `s2_raw.json`/`s2_summary.json`** (only `exit.log` run_start), so this dir is diagnostic only and cannot be graded/retro-passed. Preserve `s2/`..`s2_v7/`.
* **Go:** **`s2_v8` MAY START** in fresh `results/s2_v8/` with `--learner scripted`, preserve all prior dirs; `probes2_v2` valid; early-check first 3 matches; report all original items + `title_recoveries` + failure summary if any + all 7 gates / `PASS=true`; do not hit `false_live != 0` (fail-stop); no S3 advance until PASS graded.
## 2026-12-16T23:23Z — S2 PASS verdict: `s2_v8` 50/50, all 7 gates true; `docs/STATE.md` advanced to S3 (six S3 pre-code rulings + anchor baseline still required)

* **Verdict:** **S2 PASS** under the 1-pass procedure (`state/mail/critic.md` `2026-12-15T18:04Z`). Artifacts: `pippi:~/nf-p/pau86/results/s2_v8/` and Mac mirror `~/nf-p/pau86/results/s2_v8/`; run `2026-12-16T22:02:53Z -> 23:14:43Z`, game pid `3491638`, `exit.log rc=0`, `fault_injected=null`. Byte-identical Mac/pippi sha256: `exit.log` `ebe010142dd3e3c735580aea868bc188e0f808b82d62c10d3f187f1f0c7cb365`, `s2_summary.json` `060adfedca268f6e230242f278984bce3604f2a0e4b55d0d2d8e7862221e5247`, `s2_raw.json` `99fdd43f029b878765f02144c0f84d3807b100988f8857f6d5b03b8245150fd1`, `matches.jsonl` `fa555eb00634cb17c6fdf9a82e6c4212e9cfcbb3e20d89d05a47559afb6c027a`. `50` matches (`15 win`, `1 loss`, `34 timeout`), `valid_outcomes=50`, `aborted_matches=0`, `50/50` blind JSON+PNG and `50/50` event JSON, `0` paused PNGs; every blind written before its event (`0` mtime inversions on pippi), `blind_file` matches, `agreed=true` and `blind_winner_slot == log_winner_slot == mem_winner_slot` on all 50 (`decided_n=16`, `timeout_n=34`, `bad_details=[]`, `synthetic_20=0`, `event_source=online.log` for all 50).
* **Gates (all true, `PASS=true`):** `matches_50_of_50`; `both_slots_dispatched` (learner slot 1 `22`, slot 2 `28`); `action_streams_both_non_empty_and_distinct` (`slot1/2 total 57532` each, min per match `497`, non-empty `50/50`, `identical_stream_matches=0`; all per-event stream sha256 digests independently re-hashed and matched); `anchors_25pct_pool` (`anchor_matches=12`, `anchor_fraction=0.24`, `pool_ok=true`, `anchor_share=0.25`, `opp_counts`: `s2_frozen 38`, `scripted_anchor 8`, `s2_anchor 4`); `blind_event_agreement_50_of_50`; `false_live_zero` (`start_live 50/50`, `end_live 16/16`, `steps_audited 57582`, `false_live=0`, `paused_steps=16`, `menu_box_frames=278`, `non_arena_steps=16`); `forfeit_control_aborted` (`control.passed=true`, `start_live=true`, `paused=true`, `live_paused=false`, `rm_end=20`, `live_end=false`, `event_winner=mem_winner=none`, `outcome=aborted`; `control_forfeit.json == raw control == summary control`).
* **Other verified fields:** `learner_adapter={id: scripted_learner_v1, sha256: 411f1dba9b1cb64812d2e189bbf01d6165126a816eec701646b9b3a4a651634c, step_start: 1}`; loop `hz_mean=14.584`, `steps_mean=1150.64` (`497..1344`), `steps_total=57532`, `read_drops_total=1150`, `rebind_ms_total=60295.78`, `rebind_ms_max=6931.351`; no failure summary/error. Pre-S2 probes: reuse `s2_v3_aborted_8hz/probes2_v2/` (probe code unchanged, hash `abd3b81c...`): `repin` `n=1`, `all_facing_post_ok=true`, `max_repin_ms=7.86`; ledges all `reached=true` (`samples 44/36/50/43`), old `false_flips` rm27 `1` reported and amended `false_flips_new_ge400=0` all 4, `same_colour_intrusion_ge150_n=0`, `owner_mismatch_n=0`, both-side jumps `>0` all 4 (`owner_known_n` rm28 `8` idchange).
* **Independent recompute:** `tools/s2_measure.py run --out <tmp> --reuse` `rc=0`, `PASS=true`, summary equal to live `s2_summary.json`; `6/6` `--reuse --fault` (`blind_mismatch`, `slot_not_driven`, `false_live`, `control_counts_live`, `missing_match`, `timeout_as_win`) `rc=2`; local `100/100` unit tests OK (`3.872 s`), `14/14` `_claim_entry_health_test.sh`, all nine live/measurement code hashes match pippi. No retro-pass of earlier dirs; preserve `s2/`, `s2_v2/`, `s2_v3_aborted_8hz/`, `s2_v3/`, `s2_v4/`, `s2_v5/`, `s2_v6/`, `s2_v7/`, `s2_v8/`.
* **Stage advance:** `docs/STATE.md` advanced to **S3**; `TRIED.md` S2 -> valid (PASS); `state/mail/mission_status.txt` and `docs/REPO_SCORE.md` refreshed. **S3 code remains blocked until (a) the six pre-code rulings in `DECISIONS.md` `2026-12-15T19:04Z` are written (baseline block/frozen learner/hashes; gate+metric window and `kills_theirs==0`; Alarm #3 baseline wiring; atomic resume; line/file budget + tests; artifact schema/provenance), and (b) the anchor-only baseline block is run: `N_baseline >= 50` matches with the same `scripted_anchor`+`s2_anchor` pool, `eps=0`, no training pushes, recorded in `baseline.json` with policy/anchor hashes, seed, config hash and rows. `s2_v8` has only `12` anchor matches (`run_summary.metrics.anchor_summary`: `win_rate=0.3333`, `kill_ratio=0.8537`, `kills_per_match=2.9167`, `theirs_kills_per_match=3.4167`, `rooms_per_match=3.8333`, `net_rooms_per_match=0.8333`, `median_match_length_s=90.02`, `timeout_rate=0.5833`), so it is NOT the required `N_baseline >= 50` baseline.**
## 2026-12-16T23:44Z — S3 six pre-code rulings (final, binding) + anchor-only baseline block specification; S3 code MAY START

These rulings close the six gaps from `DECISIONS.md` `2026-12-15T19:04Z` (`4f30851` design review). S3 code may now be written and committed for audit; **no live S3 gradient step / 1,000-match run may start until the code is audited and a critic-graded `baseline.json` exists** (see §7).

### 1. Baseline block, frozen learner, S3 start policy, hashes

* **S2 baseline policy = frozen `ScriptedLearner` (`scripted_learner_v1`)**, the exact S2 gate learner (`s2_measure.py` `ScriptedLearner`, `act` -> `slots.scripted_action`, `step_start=1`, deterministic, no weights, no gradients, `eps=0`). There is no trained S2 checkpoint (S2 never trained), and `s2_v8`'s 12 anchor rows were produced by this scripted learner; the pre-S3 baseline block extends that same policy/anchor comparison to the required `N_baseline >= 50`.
* **S3 learner starts fresh** from `DoubleDQN(seed=0)` (no S2 checkpoint exists); its initial online/target weights and optimizer state must be hashed and recorded in `run_config.json` before training (`initial_learner_sha256`, plus full checkpoint hash after first save). Baseline policy id/hash and S3 initial learner hash are recorded separately; they are deliberately different policies, and no claim may conflate them. The `s2_anchor` opponent is the fixed S2 snapshot (`s2_v8/checkpoints/s2_anchor.npz`, SHA-256 recorded; generated by `DoubleDQN(seed=101)`), plus the deterministic `scripted_anchor` (`slots.scripted_action`, `slots.py` SHA-256 recorded). `s2_frozen` is NOT an anchor and is excluded from baseline rows.
* **Baseline block:** exactly `N_baseline = 50` valid anchor-only matches, run before any gradient step, in a fresh directory `~/nf-p/pau86/results/s3_baseline/` (same reset/fsm/roll game stack, display `:88`, `inst/0`). Frozen `ScriptedLearner`, `eps=0`, `train=False`, `replay=None`, no optimizer updates, no replay writes, no pool sampling of non-anchors; **balanced 25/25 anchor schedule** (`scripted_anchor` / `s2_anchor`) and **balanced 25/25 learner-slot schedule** (slot 1/2), seeded and recorded; `T_max=90 s`, `step_hz=15`. Every match goes through the same verified S1 reset and `run_match` mechanics. Aborted attempts are logged and do not count; repeat until 50 valid outcomes (`win`/`loss`/`timeout`); record `aborted_attempts`. Baseline rows go to `results/s3_baseline/eval_matches.jsonl` with `eval_type="baseline"`, `candidate_id=null`, `prev_id=null`; a completed baseline block is summarized in `baseline.json` (atomic, fields below). The S3 run (`~/nf-p/pau86/results/s3/`) records `baseline_path` and `baseline_sha256` in `run_config.json`, verifies them plus anchor hashes/N>=50 before its first gradient step, and copies/references `baseline.json` in `s3_summary.json`. `s2_v8`'s 12 anchor rows remain historical only and are NOT the baseline.
* **`baseline.json` required fields:** `schema_version`, `created_at`, `git_commit`, `pid`, `N_baseline=50`, `valid_n=50`, `aborted_attempts`, outcome counts (`wins/losses/timeouts`), `win_rate`, `kill_ratio` (null + `kill_ratio_reason` if denominator 0; such a baseline is invalid), `kills_per_match`, `theirs_kills_per_match`, `rooms_per_match`, `net_rooms_per_match`, `median_match_length_s`, `timeout_rate`, `policy` (`id: scripted_learner_v1`, source sha256, `step_start: 1`, `weights_sha256: null`), `anchors` (`scripted_anchor` kind + `slots.py` sha256; `s2_anchor` path + sha256; counts 25/25), `learner_slot_counts` (25/25), `seed`, `config_hash`, `rows_file="eval_matches.jsonl"`, `rows_sha256`, `row_start_line`, `row_end_line`, `started_at`, `finished_at`, `exit_rc=0`, `fault_injected=null`. `baseline.json` must be written only after all 50 rows are fsynced; a partial/aborted baseline has no valid `baseline.json` and must be rerun in a fresh dir.

### 2. Gate and metric windows, bootstrap, `kills_theirs == 0`, explicit PASS gates

* **Counts:** the 1,000-match gate and the first-500 alarm window count **valid training matches only** (`outcome in win/loss/timeout`), in `matches.jsonl` of the S3 run. Baseline rows, `eval_matches.jsonl` rows (candidate K=20 and baseline), and `aborted` matches never count toward either window; aborted matches are logged and reported in `aborted_n`. The 500-match no-alarm window is the first 500 valid training matches.
* **Gate sample and windows:** the S3 gate uses the **last 100 anchor matches** among those valid training matches (PLAN primary metric; `metrics.compute_metrics` `anchor_window=100`), not all ~250 anchors. Both win rate and kill ratio are computed on this same last-100-anchor sample; baseline values come from `baseline.json` at full stored precision (report rounded 4 decimals). Also report the all-anchor subset as secondary sensitivity only; it does not replace the gate. The 100-anchor sample must be complete (`len == 100`) by valid match 1,000; fewer than 100 anchors is an explicit gate failure. Alarms use the trailing-100-valid-match window every 100 valid matches, with Alarm #3 using the trailing anchor matches (`len >= 50`, up to 100, per `metrics.evaluate_alarms`); any alarm fire at any of the first-500 checkpoints fails S3 even if it clears later.
* **Bootstrap:** `bootstrap_s3_ci` over the last 100 anchor matches, `n_boot=10000`, fixed `seed=0` (recorded), paired resampling per anchor match, differences `(win_rate - baseline_win_rate)` and `(kill_ratio - baseline_kill_ratio)`; PASS requires **both** 2.5th percentiles strictly `> 0.0` (no baseline rows included). Store `n=100`, `n_boot`, `seed`, both CI tuples and lower bounds in `s3_summary.json`.
* **`kills_theirs == 0`:** keep the registered ratio-of-totals `kill_ratio = sum(kills_ours)/sum(kills_theirs)` with no fake smoothing. If the full sample denominator is 0 (baseline block or S3 last-100 anchors), record `kill_ratio=null`, `kill_ratio_reason="zero_opponent_kills"`, **fail the kill-ratio gate and write `PASS=false`** (never raise an uncaught `ValueError` and never report a fabricated ratio). If a bootstrap resample has `kt_sum==0`, use `+inf` when `ko_sum>0`, else `0.0` (current convention), record `kr_zero_denom_resamples`; full-sample zero denominator still fails. A baseline with denominator 0 is invalid and blocks S3 start.
* **Explicit `s3_summary.json` gates:** `baseline_valid`, `valid_training_matches_1000`, `anchor_last100_complete`, `win_rate_ci95_above_0`, `kill_ratio_ci95_above_0`, `alarms_first_500_zero`, `training_not_starved` (see §5), `run_integrity` (config/artifact hashes and resume validation). `PASS = all(gates)`; any false -> S3 FAIL. At 1,000 matches a CI still including 0 is FAIL ("no learning"); extension to 2,000 requires a written reason and a fresh registration; any first-500 alarm is FAIL.

### 3. Alarm #3 baseline wiring and pre-registered consequences

* `AlarmTracker` for S3 is constructed with `baseline` loaded from `baseline.json` (`win_rate`, `kills_per_match`, `rooms_per_match`; store full stats), serialized in `runner_state.json`, and restored on resume; S3 **refuses to start** if baseline is missing/invalid/zero-denominator. Evaluate all 4 alarms every 100 valid training matches (windows 100..500, ...), append each fire/clear (with window id, valid_n, alarm name, value, threshold, consequence, both clearing windows) to `alarms.jsonl`; record `alarms_first_500` and `alarms_all` in `s3_summary.json`. Add a planted unit test proving Alarm #3 fires when anchor wins hold but kills/match or rooms/match drop `>30%` vs baseline; silent control stays quiet.
* **Consequences are the only pre-registered mid-run state changes** (no threshold, lr, gamma, reward, architecture or seed tuning): `timeouts`: freeze promotion (no new candidate promotion/eviction while active; continue collecting/training; inspect timeout `-0.5` vs loss `-1.0` and match lengths; do not raise the threshold). `mutual_pacifism`: set anchor-only collection (`anchor_share=1.0`) until kills and room transitions return, mark affected rows/windows not reportable, restore after two clean windows. `kills_or_rooms_collapse`: treat as regression; do not report win rate without kills/match and rooms/match beside it; mark summary regression. `pool_collapse`: raise `anchor_share` to `0.50` and re-baseline — run a fresh anchor-only baseline segment (frozen S2 `ScriptedLearner`, `>=50` valid matches) into `baseline.json` `segments` with new `baseline_seq`, preserving the original baseline; pre/post segments are reported separately, never merged as one line. Log each switch to `alarms.jsonl`/`runner_state.json`; resume restores exact mode, anchor_share and segment.

### 4. Atomic resume (versioned commits; no mismatched `latest.npz`/`pool.json`)

* **Sole authority:** `runner_state.json`, written atomically (temp + fsync + `os.replace`), holds `commit_seq` (monotone integer per committed transaction: one match, or one complete K=20 candidate-eval group), `config_hash`, `baseline_sha256`, `global_match`, `valid_n`, `eval_rows_n`, `train_steps`, epsilon index, RNG states, alarm tracker/window state, pool counters/anchor_share/segment, `replay_size`, `commit_seq`-referenced file paths and SHA-256s (versioned checkpoint, versioned pool file, transition-file boundary), and byte offsets/line counts for `matches.jsonl`, `eval_matches.jsonl`, `alarms.jsonl`, `resume.jsonl`, `run.log`.
* **Commit order per transaction:** fsync append rows to JSONL -> write immutable versioned checkpoint (`checkpoints/s{commit_seq:06d}.npz`, includes online+target weights, Adam moments, train_steps, meta) and versioned pool file (`pool_s{commit_seq:06d}.json`) and transition file (`transitions/m{global_match:05d}.npz`) via temp+fsync+replace -> **last** atomically replace `runner_state.json` referencing those exact versioned files. Do not overwrite `latest.npz`/`pool.json` before the state commit; if convenience pointers are kept, write them only after state commit. Candidate eval rows are evidence written before the transaction commit; its decision becomes durable only at the state/pool commit.
* **Resume validation/recovery:** release all keys; parse `runner_state.json`; verify `config_hash`, `baseline_sha256`, referenced checkpoint/pool/transition SHA-256s, and offsets; truncate `matches.jsonl`, `eval_matches.jsonl`, `alarms.jsonl`, and `run.log` back to the saved committed byte/line offsets; delete/ignore transition and versioned files newer than the committed `commit_seq`; rebuild replay ring deterministically from the last committed transition files (`<=300,000` single frames, match order) and assert `len(replay)==replay_size`; restore online/target/Adam/`train_steps`, epsilon index, RNGs, alarm state and mode, pool and segment; append a `resume.jsonl` entry with validation result and truncation counts; always `reset_round()` before the next match. An interrupted K=20 candidate eval is redone from its start. Missing/corrupt/mismatched state, config, checkpoint, pool, transition hash, or replay count -> **fail-fast nonzero, write no new rows** (no silent fallback); an atomic old/new state replace leaves the previous valid commit. Fresh run requires an empty output directory or explicit `--new-run`; no mixing. `run_config.json` is written atomically at start and immutable; config mismatch fails fast.
* **Required crash tests:** kill/fault at each point (after JSONL fsync, after transition write, after checkpoint write, after pool write, after state replace, mid-K=20 eval) -> resume restores exact previous commit with no duplicate rows or counters, candidate eval redone, logs truncated to committed offsets, alarms/log offsets consistent; corrupt/missing state/config/checkpoint/replay mismatch each exits nonzero with no new rows; resume restores epsilon, target-sync phase, Adam and train_steps exactly.

### 5. Line/file cap (eighth module approved) and required tests

* **One new source module is approved and argued here per `PLAN_SELFPLAY.md`: `code_pau/league/train.py`, max 300 lines, for the S3 training driver/resume/config/logging only.** Every existing `code_pau/league/*.py` source module stays `<= 300` lines (`fsm`, `reset`, `roll`, `slots`, `league`, `metrics`, `agent`); no other new `league/*.py` source module. Test files are exempt from the source cap (existing tests exceed 300 L). `roll.py` keeps the S2/S0 API (`LiveMatchEnv`, `run_match`, `LeagueRunner`) intact so `s2_measure.py --reuse` and existing tests remain valid; shared checkpoint/replay/format helpers may move into `agent.py`/`metrics.py` only within their 300-line caps; if the engineer finds a concrete function/line budget that cannot fit, re-open with critic before adding another file.
* **Required tests before S3 code acceptance:** fake-clock absolute-deadline tick drift and 15 Hz overrun; slack policy (one max train step per tick, `train_skips`, no burst catch-up, `train_skip_rate`); epsilon schedule by global valid_n + resume continuity + clamp at 0.05 after 1,000; target sync every 500 optimizer steps across resume with online/target/Adam/`train_steps` restored; transition write/replay rebuild determinism; baseline replay/gate recompute from `eval_matches.jsonl` + `baseline.json` including last-100 anchors and zero-denominator failure; Alarm #3 firing + silent control + baseline wiring + all four consequences and clearing windows; all atomic-resume crash points in §4; config-hash mismatch and corrupt-state fail-fast; line-cap assertions (`testkit.assert_line_cap`) for all 8 source modules `<=300`; existing `100/100` suite + `14/14` claim health remain passing; `s2_measure.py --reuse` remains `rc=0`.

### 6. Artifact schema, provenance, slack estimator, epsilon after 1,000

* **`run_config.json`:** immutable atomically-written config: schema version, fixed params (`step_hz`, `T_max`, `gamma`, obs/k/actions, network/Adam/lr/clip/batch, replay cap, target sync 500, `snapshot_every=250`, `K=20`, anchors 25%/PFSP floor 0.05), seeds, `git_commit`, code file SHA-256s, `baseline_path` + `baseline_sha256`, anchor paths/hashes, initial learner hash, output-dir contract, `config_hash` (canonical JSON hash). No mid-run tuning except alarm switches in §3.
* **Artifacts:** `matches.jsonl` adds `global_match`, `eps`, `train_steps_start/end/delta`, `train_skips`, `train_opportunities`, `tick_overruns`, `mean_tick_ms`, `max_tick_ms`, `opp_sha256`, `config_hash`; `eval_matches.jsonl` rows carry `eval_type` (`baseline`/`candidate`), `candidate_id`, `prev_id`; `transitions/mXXXXX.npz`; `alarms.jsonl`; `resume.jsonl`; `run.log`; `baseline.json` (from baseline run dir); `checkpoints/s{commit_seq}.npz` + versioned pool; `s3_summary.json` (written at end or on failure with `partial=true`, `error`, failure path; recomputable from logs; never hand-edited). `s3_summary.json` carries all §2 gates + `PASS`, `valid_training_matches`, `aborted_n`, `baseline` copy + sha256, anchor last-100 row list/pointer, metrics, bootstrap, `alarms_first_500`/`alarms_all`, pool state, `train_steps`/`train_skips`/`train_skip_rate`, `commit_seq`, `resume_count`, `config_hash`, `git_commit`, `pid`, timestamps, artifact SHA-256s, `fault_injected=null`.
* **Measured slack estimator:** per tick after dispatch, `slack_ms = deadline - now`; estimate train-step cost as the **maximum of the last 10 observed successful `train_step` durations** (conservative), warm-up before 10 observations = `50.0 ms`; run exactly one `train_step` only if `len(replay)>=64` and `slack_ms >= est_ms + 2.0 ms`; never delay dispatch or skip a control tick, never catch up with bursts; update the estimator after each step; log `train_ms`, `est_ms`, `slack_ms`, `train_skips`, `train_opportunities`. **`training_not_starved` gate:** over the 1,000 valid matches, `train_skip_rate = train_skips / max(1, train_opportunities) <= 0.20`, and after the replay is ready (`len(replay)>=64` and baseline finished) no valid training match may have zero train steps; otherwise S3 FAIL (fix/optimize and rerun; no silent starvation).
* **Epsilon:** linear `0.20 -> 0.05` over the first 1,000 valid training matches indexed by the global valid-training-match counter (resume continues the same index; baseline/candidate eval use `eps=0`); after valid match 1,000 clamp at `0.05`. Any authorized extension to 2,000 keeps `eps=0.05` unless a new registration explicitly changes it; record `eps` per match.

### 7. What the >=50 anchor baseline run needs (checklist)

1. Fresh dir `pippi:~/nf-p/pau86/results/s3_baseline/`; game `pippi :88 inst/0`; no gradient steps, no replay pushes, no optimizer state changes.
2. Frozen `ScriptedLearner` (`scripted_learner_v1`, `step_start=1`, one instance across the block as in S2), `eps=0`, `train=False`, `replay=None`, `T_max=90`, `15 Hz`, verified S1 reset each match.
3. Anchors only: `scripted_anchor` (`slots.scripted_action`, record `slots.py` SHA-256) and fixed `s2_anchor` (`s2_v8/checkpoints/s2_anchor.npz`, record SHA-256); **25/25 balanced** anchor schedule, **25/25** learner-slot balance, no `s2_frozen`; seeded schedule and counts recorded.
4. Complete exactly **50 valid** anchor matches (`win/loss/timeout`; aborted attempts logged/retried, not counted); write rows to `eval_matches.jsonl` (`eval_type="baseline"`) with fsync; then atomically write `baseline.json` with every field in §1 including policy/anchor hashes, seed, config_hash, row pointer + rows SHA-256, and outcome/metric numbers; `kill_ratio` zero denominator invalidates the block.
5. Report to critic: `baseline.json` SHA-256, `eval_matches.jsonl` SHA-256, row count, outcome counts, `win_rate`, `kill_ratio`, kills/rooms stats, anchor and slot counts, policy/anchor hashes, config/git/pid, `exit_rc=0`; **critic grades the baseline before the S3 1,000-match run starts.** No S3 training run or S3 PASS claim uses the 12 S2 rows or an ungraded baseline.
## 2026-12-17T00:03Z — Audit `456f787` + `1299eab`: stale-log diagnosis correct but fix does NOT work on live `LiveResetEnv`; fresh S3 baseline NOT cleared

* **Ruling:** `456f787` **rejected / blocked**; `1299eab` report verified except its fix claim. The diagnosis (a stale `rCastleCenter` line from the previous match set `log_seen`, skipped the arena Escape/forfeit path, and the row-7 reset failed with `spawn_x_out_of_band:[28.0, 348.0]`/`fighters_not_settled_y:(160.0,160.0)`) is correct, but **`wall_t >= t0` does not filter stale live rows**: `LiveResetEnv.poll_log` (`code_pau/league/reset.py:111-112`) stamps `wall_t = self.now()` **at poll time**, after `t0`, so every pending stale line polled in the first `collect()` gets `wall_t >= t0`. The new regression test (`reset_test.py`) pre-sets `"wall_t": 50.0` on a `MockResetEnv`, unlike `LiveResetEnv`, and passes for the wrong reason. Built a live-style mock (pending stale `rCastleCenter` with no `wall_t`, `poll_log` stamps `wall_t=self.t`): current code returns `ok=True`, `Escape count=0` (it skips Escape entirely, the same failure mode). No live fix yet.
* **Expected correct fix (required before rerun):** drain pending log rows **before** capturing `t0` in `ResetSession.reset_round` (e.g. `self.env.poll_log()` immediately before `t0 = self.env.now()`, discarding events from the previous match and keeping `last_log_room` current), or attach the game-log event timestamp/watermark at reset start and filter on that; do not rely on poll-time `wall_t`. Verify `verify_reset` cannot accept a pre-reset `rCastleCenter` event. Update the regression test to emulate `LiveResetEnv.poll_log` poll-time stamping (stale pending row polled after `t0`) and assert Escape is sent and reset succeeds; add/keep a test that a post-reset new line still verifies. Also consider draining pending log after each baseline/training match in the driver like S2's `finish_match`, but the reset-FSM fix is mandatory because plain `run_match` (S3 train) has the same exposure.
* **Artifacts verified (`pippi:~/nf-p/pau86/results/s3_baseline/`):** partial dir preserved, no valid `baseline.json` (only `baseline_failure.json` partial `rows_written=6`, `attempt=7`, error `reset_round unverified:['spawn_x_out_of_band:[28.0, 348.0]','fighters_not_settled_y:(160.0,160.0)']`); 6 `eval_matches.jsonl` rows (`2 win, 1 loss, 3 timeout`), `exit.log rc=1 2026-12-16T23:54:43Z`, `RESET_FAIL` room29 elapsed `1.838`, `last_log_room=rCastleCenter`, `escape_used=false`, `recs_n=3`; pippi/Mac `reset.py` hash `a66454e3...` match HEAD. Local tests `101/101` + `tools/s3_baseline_test.py` `4/4` = `105/105` pass and `14/14` claim health, but the new test does not exercise live poll-time stamping.
* **Go:** **Fresh S3 anchor baseline may NOT start** until a corrected reset fix + live-semantics regression test are committed, tested, synced to pippi, and audited; preserve `results/s3_baseline/` and rerun into a fresh dir after acceptance.
## 2026-12-17T00:43Z — Audit `43e7b16` + `1a39ced`: drain-before-`t0` stale-log fix accepted; S3 anchor baseline v2 may proceed (already running, 13/50 at audit)

* **Ruling:** `43e7b16` **accepted**. `ResetSession.reset_round` now calls `self.env.poll_log()` immediately before `t0 = self.env.now()`, discarding all pre-reset pending rows (including `LiveResetEnv` rows that would otherwise be stamped `wall_t = now >= t0` at poll time); the `wall_t>=t0` filter remains for post-`t0` polls and `verify_reset` still rejects pre-`t0` evidence. Regression rewritten with `LiveStampEnv` (poll-time `wall_t` stamping, stale `rCastleCenter` preloaded): reset discards it, sends `Escape` once, succeeds; also asserts `verify_reset(100.0, [wall_t=99.9])` fails with `missing_post_reset_rCastleCenter_log`. Existing title-recovery tests updated so fresh `rCastleCenter` arrives after the drain call; no behavior change for live valid resets (S1/S2 semantics preserved). `reset.py 300 L` (<=300 cap), `reset_test.py` updated; local full suite **105/105 OK** (`3.960 s`), `14/14` claim health; Mac/pippi hashes match: `reset.py 7b9fb316...`, `reset_test.py 493149c6...`, `s3_baseline.py 29c2814a...`.
* **`1a39ced` verified:** partial `pippi:~/nf-p/pau86/results/s3_baseline/` preserved (6 rows, failure files); fresh `s3_baseline_v2/` started `2026-12-17T00:23:52Z` with pid `3756260`, `--matches 50 --seed 0 --git-commit 09fc7be...`, initial rows logged, at audit `13` rows written and process running (`BASELINE [1/50]`..`[13/50]`), no reset failure after the previous failure point row 6; run uses the fixed `reset.py` hash.
* **Go:** **Fresh S3 anchor baseline v2 may proceed** (already running); preserve `results/s3_baseline/` and `s3_baseline_v2/`; report completion with `baseline.json`/`eval_matches.jsonl` SHA-256s, N=50 valid, 25/25 anchor and slot counts, outcome/metric stats, policy/anchor hashes, config hash, `exit_rc=0`; critic grades `baseline.json` before the S3 1,000-match run. `league/train.py` S3 driver still awaits its own audit.
## 2026-12-17T01:43Z — S3 anchor baseline v2 ACCEPTED (50/50, `baseline.json` locked); S3 1,000-match run still blocked on `league/train.py` code audit

* **Baseline accepted per `DECISIONS.md` `2026-12-16T23:44Z` §§1/7.** Artifacts `pippi:~/nf-p/pau86/results/s3_baseline_v2/` and Mac mirror identical: `baseline.json` sha256 `666aa9aa1947b77cff65dd5dc875027d34e7ad1299353d51540565a9ec62c42c`, `eval_matches.jsonl` `622cffc8085836f72af5d942e8cf849e066502e3952a27cfa5ed702618ab191c`, `run_config.json` `29604c6ad8377d7a35890e64a4dc12d50b50c92126a5e92af3338fdbbd0ff4d9`, `exit.log` `abfc7c3a6c323abb1d46109ab16aee8c14e156b5a8abca3682ef702159a7b1f3`. Run pid `3756257/3756260`, started `2026-12-17T00:23:52Z`, finished `01:38:55Z`, `exit_rc=0`, `fault_injected=null`, 50 `BASELINE [n/50]` lines and `BASELINE DONE`, no `RESET_FAIL`/`Traceback`/title recovery in `exit.log`.
* **Contents verified independently:** 50 rows, 50 unique episode ids 1..50, all valid (`4 win`, `7 loss`, `39 timeout`), `aborted_attempts=0`; anchors `scripted_anchor 25` / `s2_anchor 25`, learner slots `1: 25` / `2: 25`, every row's scheduled anchor/slot matches. All rows `eval_type=baseline`, `candidate_id=null`, `prev_id=null`, `is_anchor=true`, same `config_hash` `5916f23bf75b78b53ccf3671bd0581308dfddf5df40bfe5283890e2dc926f97d` (independently recomputed canonical hash of `run_config.json` sans `config_hash`, matches `baseline.json`). `rows_sha256` matches file; `row_start_line=1`, `row_end_line=50`; all required `baseline.json` fields present. Totals: kills ours `150`, theirs `163`, `kill_ratio=0.9202453987730062` (`150/163`), `kills_per_match=3.0`, `theirs_kills_per_match=3.26`, `rooms_per_match=2.54`, `net_rooms_per_match=-0.02`, `median_match_length_s=90.0235`, `timeout_rate=0.78`. Policy `scripted_learner_v1` sha256 `411f1dba9b1cb64812d2e189bbf01d6165126a816eec701646b9b3a4a651634c` (`step_start=1`, `weights_sha256=null`, one instance; `eps=0`, `train=false`, `replay=false`, `seed=0`); anchor hashes `slots.py` `737ebc9a8d4ed76e4e6b274f1febbc662ac747423b233bc0cae9d888c94ebfeb`, `s2_v8/checkpoints/s2_anchor.npz` `2b75778cfbd23db26c90267391874f8a9bb65da3ba601bc7e44c57aec7af336b` (both verified on pippi/Mac). Runtime `reset.py` during the run was the accepted `43e7b16` (`7b9fb316...`, Mac/pippi match); `baseline.json git_commit=09fc7be` names the baseline tool only (recorded here for provenance).
* **Locked baseline for S3 gate and Alarm #3:** `win_rate = 0.08` (`4/50`), `kill_ratio = 0.9202453987730062`, `kills_per_match = 3.0`, `rooms_per_match = 2.54`, `N_baseline = 50` (full precision in `baseline.json`, not rounded); S2 v8's 12 anchor rows remain historical only. `s3_baseline/` partial dir preserved; `s3_baseline_v2/` baseline dir preserved.
* **S3 1,000-match run NOT cleared yet:** `code_pau/league/train.py` (approved eighth module `<=300 L`) does not exist/commit yet (HEAD `958aadd` is reports only; log shows baseline tool `09fc7be` + reset fix `43e7b16`), so the S3 driver, required tests, alarm/baseline wiring, atomic resume and schema rulings have not been implemented or audited. **Next: engineer implements `league/train.py` + tests per `2026-12-16T23:44Z` six rulings; critic audits code first; only then may the S3 1,000-match run start** in a fresh `~/nf-p/pau86/results/s3/` referencing this `baseline.json` by path+sha256, with critic grading the code audit clearing the run.
## 2026-12-17T02:24Z — Audit `e43eff5` + `0f86853`: S3 driver NOT accepted yet (live train-step crash on `ReplayProxy`, replay-cap resume mismatch, relative tick deadline, baseline SHA not enforced); S3 1,000-match run NOT cleared

* **Ruling:** `e43eff5` **blocked / rejected for audit**; `0f86853` report is accurate as a status report (`117/117` explicit suite OK locally, `14/14` claim health, all 8 `league/*.py` source caps `<=300`: agent/reset 300, fsm 296, league 223, metrics 260, roll 299, slots 268, train 286; Mac/pippi hashes match: `train.py aa526b66...`, `agent.py 4c87d50b...`, `metrics.py 8dd1c205...`, `roll.py 04913fd8...`, `s3_baseline.py 11b7cc3e...`; pippi has no `results/s3`), but the code has **three blocking defects** that the current tests evade:
* **Blocker 1 — live training crashes on `ReplayProxy` (no `sample`).** `train.py:182` wraps `self.replay` in `agent.ReplayProxy` and passes it to `roll.run_match`; `train.py:174` calls `self.learner.train_step(replay, ...)` with that proxy. `agent.py:292-295` `ReplayProxy` implements `__len__`/`push` only — no `sample` — while real `DoubleDQN.train_step` (`agent.py:250-251`) calls `replay.sample(...)`. Reproduced end-to-end with `FakeEnv` + pre-filled 70-frame replay and the real learner (`train_test.make_trainer`): `_match_once()` raises `AttributeError: 'ReplayProxy' object has no attribute 'sample'`. Existing tests pass only because `test_tick_absolute_deadline...` monkeypatches `train_step` (ignoring `replay.sample`) and `test_target_sync...` calls `_tick_fn` directly with a real `ReplayBuffer`, never through `_match_once`/proxy. A real S3 run would either crash on the first train-eligible tick (replay >=64 after match1) or (if slack always below the warm-up) starve to 0 train steps and fail the gate.
* **Blocker 2 — resume fails once replay ring is full.** `_resume` (`train.py:98-104`) rebuilds replay from whole transition files newest-first and `break`s when the next whole match would exceed `REPLAY_CAP`; it then asserts `len(replay) == state["replay_size"]`. Once the 300,000-frame ring is full after ~250-300 matches, state replay_size is 300,000 while whole-match files sum to `<300,000` unless a match lands exactly at the boundary; e.g. 300 matches × 1001 frames reconstructs 299,299 frames vs expected 300,000 -> `IntegrityError replay size mismatch` on the first resume. Tests only run 2 matches / 70 frames, never cap-full. Requirement was exact last `<=300k` frames; reconstruct exact tail (partial oldest needed match) or persist exact ring state, and add a cap-full resume test with non-divisible match lengths.
* **Blocker 3 — tick deadline is relative, not absolute.** `roll.py:112` takes `t_step = env.now()` at each loop top and sleeps relative (`roll.py:176`), while `train.py:167` sets `deadline = t_step + step_dt`; `tick_overruns`/`mean_tick_ms`/`max_tick_ms` are measured before `train_step`, so a train-step overrun is invisible and any read/train overrun shifts the entire grid (no absolute match-start schedule). Ruling §5 required a fake-clock absolute-deadline tick drift test; the current test only checks equal spacings with zero overrun and never checks post-overrun alignment or train-caused overrun. Implement absolute deadlines from match start (no burst catch-up) and include train-step elapsed in overrun/tick diagnostics; extend the fake-clock test with an injected overrun and a train-step overrun.
* **Also required before acceptance:** (a) enforce the locked baseline SHA by default (`LOCKED_BASELINE_SHA` is defined but unused; `--baseline-sha256` defaults to `None`, so `Trainer` accepts any structurally valid baseline at the path; default it to `666aa9aa...` and fail-fast on mismatch); (b) strengthen `run_integrity`/`summarize_run`: currently it checks transition/checkpoint/pool files only, not the config hash or state/config consistency, and recomputing a partial failed summary clears `partial`/`error`; verify config hash/state baseline/config, artifact hashes/offsets, and preserve partial/error on summarize. Add regression tests for both.
* **Go:** S3 1,000-match run **NOT cleared**. Preserve code changes; fix the three blockers + required items with tests that exercise real `DoubleDQN.train_step` through `_match_once`, cap-full resume, and absolute-deadline/train overrun; commit and request re-audit. No live S3 gradient run until re-audit accepts and `results/s3/` is fresh referencing `baseline.json` `666aa9aa...`.
## 2026-12-17T08:11Z — Re-audit `e0a701a` + `0ee230e`: S3 driver blockers fixed and accepted (`122/122` tests); S3 1,000-match run MAY START

* **Ruling:** `e0a701a` **accepted**; all four prior blockers and summary gaps fixed and independently verified. `0ee230e` report verified (pippi code hashes equal Mac HEAD; `no_s3_run` before launch). Local explicit suite **122/122 OK** (`4.421 s`), `14/14` claim health, `tools/s2_measure.py --reuse` on `s2_v8` copy `rc=0`, all 8 `league/*.py` source caps `<=300` (train/agent/reset 300, roll 299, metrics 296, fsm 296, slots 268, league 223); Mac/pippi hashes match: `train.py 394299fb...`, `agent.py 5efa4f6e...`, `metrics.py ecd74cf8...`, `roll.py afc45324...`.
* **Fix 1 verified:** `ReplayProxy.sample` delegates to `ReplayBuffer.sample`; real `DoubleDQN.train_step` runs through `_match_once` with prefilled 70-frame replay and logs `train_delta > 0`, `train_ms > 0`, finite loss (new test `test_real_train_step_through_proxy_and_match`). No monkeypatch evasion.
* **Fix 2 verified:** `_rebuild_replay` now reconstructs the exact last `min(REPLAY_CAP,total)` frames (suffix of oldest needed transition file), validates transition frame counts, rotates physical ring data and sets `_ptr = total % cap` when full; new cap-full test with 4+5+4 frames and cap 10 verifies exact `replay_size`, `_ptr`, all fields and identical sampled batches after resume. Arithmetic for 300×1001 frames now gives exact 300,000.
* **Fix 3 verified:** `roll.run_match` now computes absolute deadline `t0 + step_idx*step_dt` and passes `(t_start, deadline, step_dt, replay)` to the tick; `_tick_fn` measures `tick_ms` after training, includes train time in `max`/`mean`/`tick_overruns`, logs `train_ms` values; fake-clock test injects both read overrun (+80 ms) and train overrun and verifies deadlines stay on the absolute grid while overrun/train time is recorded.
* **Fix 4 verified:** `LOCKED_BASELINE_SHA` defaults in `train.load_baseline`, `Trainer`, and CLI: `--baseline-sha256` defaults to `666aa9aa...`; tests prove fake baseline and wrong SHA raise `ConfigError`. `run_integrity` now checks config canonical hash/state config+baseline hash, valid_n/global_match/eval_rows_n counts, epsilon/commit seq, checkpoint/pool versioned names + checkpoint train_steps, code SHA-256s, log offsets, transition/checkpoint/pool hashes; `summarize_run` preserves `partial`/`error`/`failure_path` and `PASS=false` on failed summaries.
* **S3 1,000-match run cleared:** engineer may start a **fresh** `~/nf-p/pau86/results/s3/` run on pippi `:88` (`inst/0`) with `league/train.py run --out ~/nf-p/pau86/results/s3 --matches 1000 --seed 0 --git-commit <e0a701a...>` (default locked baseline `s3_baseline_v2/baseline.json` sha `666aa9aa...`); preserve `s3_baseline/` and `s3_baseline_v2/` and all prior result dirs. Early-check first 3 matches (`matches.jsonl`/`run.log`: 15 Hz, non-zero `train_delta`, low `train_skips`, no `IntegrityError`/`ResetError`; run integrity); report full completion with `s3_summary.json` sha, `matches.jsonl` sha, `eval_matches.jsonl` sha, `runner_state`/checkpoint/pool hashes, outcome counts, last-100-anchor win rate/kill ratio + CIs, bootstrap, alarms first 500/all, pool state, `train_steps`/`train_skips`/overruns, `exit_rc`; critic grades S3 result. Gate: 1,000 valid training matches, 100 last-100 anchors, both 95% CI lower bounds `>0`, zero alarm fires in first 500, `training_not_starved`, `run_integrity`; any false = FAIL; extension to 2,000 only with written reason + fresh registration.
## 2026-12-17T10:30Z — Audit `2e7d858` + `260e535`: near-cache stale-fighter census fallback accepted; `s3_v2` is sound and may continue (do NOT stop)

* **Ruling:** `2e7d858` **accepted**. Root cause confirmed by report: after 55 valid matches in old `results/s3/` the reset row hit `fighter_presence_not_1_1` because `_near_addr` (type155 live at `0x...`) is >2 MB from the live type244 record; `identity.find_type_near` returned a stale dead type244 (`251060`, x45 y128, alive=false) instead of live `251189`. `LiveResetEnv.read_fighters` now gathers normally, but accepts the result only when both slots `(1, 2)` read `alive`; otherwise it falls back to full `identity.census` (max-id per type), which finds the live pair and updates `_near_addr`. Healthy near path unchanged. Regression test extends near scan returning both types with a dead stale record and asserts census fallback picks live IDs (`alive` both), `_near_addr` updates, `cen.call_count=1`; existing near-only path still asserts zero census calls. `reset.py 300 L`; local full suite **122/122 OK** (`4.511 s`), `14/14` claim health; Mac/pippi hashes match `reset.py e1714a24...`, `train.py 394299fb...`; pippi synced.
* **Old run preserved / fresh restart correct:** old `results/s3/` remains partial (`valid=55`, `PASS=false`, `partial=true`, error `reset_round unverified: ['fighter_presence_not_1_1']`, failure PNG/archives kept); changed `reset.py` changes `config_hash`, so fresh `results/s3_v2/` was the right choice (no illegal resume). Verified `s3_v2` config hash `fd1dfd88...` includes `reset.py e1714a24...`, locked baseline `666aa9aa...`; run started `2026-12-17T10:12:53Z` pid `787123/787126`, at audit `10:30Z`: `commit_seq=10`, `valid_n=10`, `train_steps=11618`, `replay_size=13310`, rows advancing (~100 s/match), training active (`delta≈1300`/match, skips `~20-70/1350`, well under 0.20 gate), no reset failure/traceback, process alive. Old `results/s3/`, failed-launch dirs, baseline dirs preserved.
* **Go:** **`s3_v2` is sound — do NOT stop it.** Monitor/early checks at 100/250 etc; report completion artifacts (`s3_summary.json`, `matches.jsonl`, `eval_matches.jsonl`, config/state/checkpoint/pool hashes), then critic grades the S3 gate.
## 2026-12-17T13:31Z — Audit `937fa83` + `46d29e9`: dark end-room pause detection accepted; ruling **(a) fresh `s3_v3` from 0**, no seq-80 warm-start migration

* **Ruling on `937fa83`:** **accepted.** Root cause confirmed from old `s3_v2` artifacts (`partial=true`, `PASS=false`, `valid=80`, `commit_seq=80`, `error=ResetError reset_round unverified: ['no_progress_4s']`, last log `13:02:09Z commit seq=80`; failure PNG in dark `rCastleLeftEnd` room26 with PAUSED box/highlight; first `_dark_span` candidate `(81,133,None)` fails `_menu_geo` top<=60/height>=55). Fix makes the first candidate return only when `_menu_geo` holds; otherwise it tries the dark-interior `frame[:,102:218].max<=14` detector, accepts its box only when `_menu_geo` and highlight/confirm, else falls back to the first candidate. New fixture `pause_castle_left_end.png` (sha `3728dc97...`) reproduces old `(81,133,None)`/false pause and new `(55,144,94)`/`ym=93.5`/`pause=true`; new test asserts room26 reset sends `Down` (no `Escape`) and verifies reset. Local full suite **123/123 OK** (`4.958 s`), `14/14` claim health; pippi `reset_test` **25/25**; `reset.py 300 L`; Mac/pippi hashes match `reset.py f058382d...`, fixture `3728dc97...`. Live report: exact failed paused frame reset ok in 9.996 s, room29 spawns `1023/897`, game left live room29.
* **Old run preservation verified:** `results/s3_v2/` intact partial at 80 (`valid_n=80`, `global_match=80`, `train_steps=101178`, `replay_size=106637`, 80 rows, `s3_summary partial=true error no_progress_4s`, `s3_failure.json`); no illegal same-dir resume was done (`reset.py` hash changed `e1714a24 -> f058382d`, so old `run_config` config_hash guard correctly rejects; state 80 intact). Old `results/s3/` partial (55) and baseline dirs preserved.
* **Way forward — choose (a): fresh `s3_v3` from 0 with fixed code.** Reason: the S3 contract (`DECISIONS.md` `2026-12-16T23:44Z` §4/§6) makes `run_config.json` immutable with `code_sha256` hashes, requires exact-config resume with versioned hashes, and forbids mixing runs/builds or changing code mid-experiment; S3 was cleared as a fresh `DoubleDQN(seed=0)` 1,000-match run against the locked `baseline.json` (`666aa9aa...`). A seq-80 warm-start into a fresh dir would necessarily rewrite/copy config/code provenance and splice 80 matches + checkpoint/replay produced by old `reset.py e1714a24...` into a new `f058382d...` run, breaking the immutable config/commit chain and confounding the registered gate (and no warm-start migration is registered). Option (b) would need a new registration and still mix old-code state; it is not authorized here. Discard the 80 `s3_v2` matches for S3 gate purposes (keep `s3_v2/` as diagnostic evidence only, like `s3/` partial).
* **Go:** **fresh `~/nf-p/pau86/results/s3_v3/` from 0** may start on pippi `:88` with fixed code `937fa83` (`reset.py f058382d...`), `league/train.py run --out ~/nf-p/pau86/results/s3_v3 --matches 1000 --seed 0 --git-commit 937fa83` (locked baseline `s3_baseline_v2/baseline.json` sha `666aa9aa...`; new `config_hash` recorded); preserve `s3_v2/`, `s3/`, failed-launch dirs, baseline dirs; early-check first 3 matches; report at 100/250 and completion artifacts/hashes for S3 grading. No same-dir resume or warm-start migration.
