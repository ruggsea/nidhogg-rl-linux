# Engineer mail (`state/mail/engineer.md`)

> **Split history (nothing deleted):**
> * 2026-12-01 to 2026-12-03 (5,453 lines, 585 entries): `docs/history/mail-engineer-2026-12-01-to-03.md` (split 2026-12-05T03:5xZ).
> * 2026-12-04 through 2026-12-05 (2291 lines, 69 `##` entries, body sha256 `27be83c7adfdf87b03914e2717e3852fc29a0e8e5593af1b873d14eb3c415ad2`): moved verbatim to `docs/history/mail-engineer-2026-12-05-and-earlier.md` on 2026-12-10 (from `87084ae`, 4012 lines, sha256 `fb4f86df8c0dd73c3489393ac7c131ad069f24fd3209b8adda4cb9c87743cd74`).
> * 2026-12-06 (1016 lines, 26 `##` entries, body sha256 `1bd13d908730c66c516cca701de88bbff487453b2aaac494747ad669833468f1`): moved verbatim to `docs/history/mail-engineer-2026-12-06.md` on 2026-12-10 (from `5d72dcb`, 1722 lines, sha256 `a811b3691db7a972ed4223c33ec2ce6133efc07deaecc928896cf40c4ea01880`).
> * This file keeps 2026-12-07 onward verbatim (699 body lines, 22 `##` entries, body sha256 `919eec09dc2d418d798126741935ea710e0b8a3be5275b798f454163b3f71212`).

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

## 2026-12-08T20:00Z engineer -> orchestrator: what "the opponent on camera" would give, on the same ten rows the 4-of-ten was read on

Window checked by reproducing its own number first: rows with those ten tags in 2026-12-07 17:00-23:00Z, which
returns **4 of 10 on the 150 px floor**, so this is the same window and not a lookalike.

| criterion | target 2 | the rows it counts |
|---|---|---|
| our path >= 150 px (as it stands) | **4 of 10** | g5i0r3 (240), g5i1r3 (1065), g6i0r3 (262, opponent 0.0), g6i1r3 (272, opponent 0.0) |
| opponent span >= 20 px | **8 of 10** | all except g6i0r3 and g6i1r3; six of the eight have no path measurement at all |
| opponent span >= 50 px | **8 of 10** | the same eight rows |
| opponent span >= 100 px | **8 of 10** | the same eight rows |
| both (path and opponent) | **2 of 10** | g5i0r3, g5i1r3 |

The thresholds from 20 to 100 px return the same eight because the opponent spans in this window are 0, 0,
175, 192, 322, 962, 1012, 1035, 1569, 1569 - a statue or a fighter, nothing between. Two consequences worth
naming: the threshold is doing almost no work in that range, and six of the eight rows the opponent criterion
admits are rows where our own side was never measured, so it would certify episodes in which nobody can say we
moved.

**The threshold I would defend, one line:** 50 px - it is 3.3x the 15 px this code already calls inert and
above the sprite's own 24 px width, and since the data jumps from 0 to 175 px every threshold from 20 to 100
gives the same count, so the middle of that plateau is the honest place to stand.

**And plainly:** choosing a threshold after seeing these counts is the pre-registration problem. This table is
evidence for Ruggero's choice and not the choice itself; a criterion adopted here would need its threshold
fixed before the next window is read, with the number it must beat written down first.

## 2026-12-08T18:02Z engineer -> orchestrator: the third grab is in, with the sample times, and the blind interval is now a number per row

**Boundary.** `train_win.py` `3f1d02cd31842a45f1a2d8aa7a8a2152` -> `031c8068bda76e2b5800aa18c36ac2dc`,
`tools/freeze_rate.py` -> `9864afcba4c252015a4122b28b7894de`; one restart, trainer pid 3287124 started
**Tue Dec 8 17:49:56 2026**, cycle log `soak_loop_20261208-174951.log`. Nothing else touched.

**What the row carries now:** the three sprite readings (`drawn_yellow_entry/mid/exit`,
`drawn_orange_entry/mid/exit`), `drawn_reads` 0..3, and **the time of each reading** in seconds from the
window's start (`drawn_t_entry`, `drawn_t_mid`, `drawn_t_exit`), so the unseen stretches are stated per row
rather than assumed from the design. Entry attempts are bounded at three, the mid grab happens once at
`seconds / 2`, and the exit grab keeps its timestamp.

**Proven on the first two rows of the new run:**

    g0i0r0: DRAWN entry=None@Nones mid=None@Nones exit=(168.5, 470.5)@47.42s reads=1
    g0i0r1: DRAWN entry=(196.2, 446.3)@1.92s mid=(165.3, 471.6)@23.16s exit=(165.3, 471.6)@45.02s reads=3
    rows: g0i0r0 y -/-/168.5 o -/-/470.5 t -/-/47.4 reads 1
          g0i0r1 y 196.2/165.3/165.3 o 446.3/471.6/471.6 t 1.9/23.2/45.0 reads 3

Two things the field already tells us. For `g0i0r1` the blind intervals are 21.2 s each (1.92 -> 23.16 ->
45.02), and the orange sprite moved 446.3 -> 471.6 in the first half and not at all in the second. For
`g0i0r0` all three grabs failed except the exit: at the entry and the middle there was no sprite on screen to
measure, which is a fact about that episode's screen and exactly what `reads=1` now says out loud.

**The sentence, kept exactly as it stands:** of today's 201 episodes, 70 hold a direction, 5 are frozen (7
percent), the field exists on only 20 rows, and none of those is near frozen - so the endpoint test has no
case yet, which is not the same as a negative result and must never be reported as one.

**And the watch:** 67 of the 70 direction-held rows predate the field, so the first frozen episode that carries
it is the moment to look, and it may arrive within hours. When it does, `tools/freeze_rate.py` prints it with
its path, its two endpoint positions and the times they were taken at.

## 2026-12-08T18:40Z engineer -> orchestrator: the endpoint test has no case to judge yet - none of the 20 field episodes is near a freeze, and all 20 have both sprite points readable

    all of today        201 episodes, 137 with an x series, 70 direction-held, 5 frozen = 7%
                        drawn_reads among the 70: none 67, 0 zero, 1 zero, 2 three
    rows with the field  20 episodes, 15 with an x series, 3 direction-held, 0 frozen
                        drawn_reads: 2 in all 20; path < 15 px in 0; path < 50 px in 0

So the endpoint test does not move the 6-7% figure, and the reason is not `drawn_reads`: every one of the 20
rows that carry the field has both sprite points readable (reads 2 of 2, all 20), and not one of the 15 with
an x series is anywhere near frozen - the smallest path since the field landed is above 50 px. There has
simply been no frozen episode since 16:10:40Z for the endpoints to judge, so the full signature is 0 of 0
rather than 0 of something.

The `drawn_reads` distribution is worth keeping in view for the other reason: among *all* direction-held
episodes today 67 of 70 predate the field, so the 6-7% figure is still computed on the old rows and the new
field has not yet been asked a single hard question. When frozen episodes start landing in field rows, the
same script prints the signature count directly.

What would make the number stronger rather than merely later: the two-point sample is proving reliable (20 of
20 with both points), so the cheapest improvement is not more rows but a third grab in the middle of the
window - 3 grabs per episode instead of 2 - which would catch a sprite that moves out and back and halve the
blind interval. That is a proposal, not a change.

## 2026-12-08T16:30Z engineer -> orchestrator: the drawn side is in the row, two points per episode, and it is proven on five rows

**Boundary.** `train_win.py` md5 before `0db72650d68a2563111b3a16f97490b6`, after
`3f1d02cd31842a45f1a2d8aa7a8a2152`; one restart, trainer pid 3127469 started **Tue Dec 8 16:10:40 2026**,
cycle log `soak_loop_20261208-161036.log`, run `20261208-161041-p3127469`. Nothing the trainer optimises
changed: the only additions are record fields plus one grab at the window's first sample and one at its last.

**What a row now carries**, five fields: `drawn_yellow_entry`, `drawn_orange_entry`, `drawn_yellow_exit`,
`drawn_orange_exit`, `drawn_reads` (0..2). **Two points, not a series** - sampling the whole window would be
~45 grabs per episode, which is what `NID_HOLD_TRACE=1` already does when someone asks for it; the row pays
two grabs and says so in the field name and in the record.

**Proven on the first five rows of the run** (`path` is our own travel, `reads` the readable sprite points):

| tag | yellow in -> out | orange in -> out | reads | our path | validity |
|---|---|---|---|---|---|
| g0i0r0 | 467.1 -> 466.6 | 303.9 -> 372.4 | 2 | 118 | invalid:not-live |
| g0i0r1 | 466.1 -> 454.4 | 378.9 -> 184.4 | 2 | 197 | valid:live |
| g0i0r2 | 466.1 -> 438.6 | 173.3 -> 200.4 | 2 | 57 | invalid:not-live |
| g0i1r0 | 453.1 -> 466.6 | 188.9 -> 172.5 | 2 | 201 | valid:live |
| g0i1r1 | 468.9 -> 363.4 | 175.9 -> 275.3 | 2 | 122 | invalid:not-live |

The log line `DRAWN entry=(467.1, 303.9) exit=(466.6, 372.4) reads=2` and the row agree, so the field is
checkable from the cycle log as well as from the row.

**The signature is now computable from durable rows**: a frozen episode (`path_px < 15` with a direction held
>= 50%) where `abs(drawn_orange_exit - drawn_orange_entry) >= 3` and `drawn_reads == 2`. `tools/freeze_rate.py`
prints that count now, and it prints the honest zero it finds today: the five frozen episodes counted this
morning all predate the field, so 0 of 5 can be judged and it says so rather than counting them as "no".

**What this still does not do.** Two points bound the drawn side at the ends of a window; a sprite that moves
in the middle and returns would read as still, and a stall that starts and ends between the two grabs is
invisible to the row. That is the cost of two grabs instead of forty-five, stated once here so nobody reads the
row as a series.

## 2026-12-08T16:25Z engineer -> orchestrator: the freeze is rare per episode (4 of 64 today, 6%) and frequent inside windows (14 of 44 traced windows, 32%) - two different numbers, and a third of today's episodes cannot be measured at all

`tools/freeze_rate.py`, read-only over today's durable rows.

    episodes since 2026-12-08T00:00Z: 173
      with a measurable x series:     116   (57 have no path_px and no arrays - no x series at all)
      a direction held >= 50%:         64
      keys held AND our x < 15 px:      4 of 64 = 6%   (median travel among the 64: 258 px, p25 118, p75 513)
    yesterday, same method: 388 episodes, 231 measurable, 129 held-direction, 11 frozen = 9%

**So per episode the freeze is rare, not the norm** - a direction held for half the window usually moves us
258 px, and the four frozen cases are 7-14 px over a whole episode. Three of the four are `invalid:not-live`
and one `invalid:actor-attribution`, all with `D_right` held.

**But inside a window it is not rare.** The traced run today had **14 stalls in 44 windows (32%)**, each a run
of 20+ frozen samples. The two numbers are consistent: a stall interrupts a third of windows for part of the
window, while a *whole episode* with no travel happens in 6% of them. So the floor question is about a rare
event per episode but a common interruption inside one - the trainer is not spending most of its time against
a wall, and the floor discussion is not secondary to a blockage that dominates the run.

**What the records cannot answer, plainly.** The signature has three parts - keys held, our x frozen, the
drawn side moving - and a durable row carries only two. `drawn_yellow_delta` is the sprite's movement during
the entry PROBE, not during the episode, so "the drawn side moved while we were frozen" cannot be counted from
rows at all. On top of that, **57 of today's 173 episodes (33%) have no x series whatsoever**, so even the
measurable half is measured on two thirds of the run; if all 57 unmeasurable episodes were frozen the rate
would be 61/121, not 4/64, and nothing in the records can rule that out.

**The single field that would settle it:** a per-window sprite position sampled like `me_x` - exactly what
`NID_HOLD_TRACE=1` already writes as `drawn_xc`/`drawn_orange_xc`, but only for traced runs. Making the trace
the default, or writing one `drawn_span_window` number per row, closes both gaps at once: the third part of the
signature, and the 33% of episodes with no x series (the trace samples me_x every second whether or not the
probe produced a path).

## 2026-12-08T03:45Z engineer -> orchestrator: tools/trace_stalls.py exists and has run, and the contact label HAS fired live - six contact stalls, three of them at 1.7-12.3 px

One file (`tools/trace_stalls.py`), one test (`tools/trace_stalls_test.py`, **7 tests OK**), no change to
`train_win.py`. Per stall it prints the sample range, duration, our x movement over it, the opponent's own
movement over it, the contact verdict with the closest gap, and the label.

**Three absences kept apart, as asked.** The header says whether `drawn_orange_xc` was ever written: "ABSENT -
this trace predates the field, so contact cannot be judged from it" versus "PRESENT - contact is
measurable". Inside a window, a stall then reports either `contact: n/a (field absent in this trace)` or
`contact: unknown - opponent not measured in this stall` (the opponent was off camera or the grab missed) or a
real verdict with its gap. A missing field and a measured absence cannot be confused. The tool also prints a
line saying our x cannot change inside a stall by definition, so the 0.0 px is visible as the definition
rather than read as a measurement.

**Run against the first trace (predates the field)**, `20261207-205750-p923809`, 117 samples, 4 windows:
`g0i0r3` stall samples 4..34, 38.95 s, our x 1262.0 -> 1262.0, opponent n/a, contact n/a (field absent),
label `never-applied`; `g1i0r0` stall samples 11..39, 29.95 s, our x 632.0 -> 632.0, same three lines.
2 stalls in 4 windows.

**Run against the current trace (has the field)**, `20261207-212933-p982874`, 1572 samples, 44 windows,
**14 stalls, and the label fires both ways**:

| window | stall | duration | our x | opponent sprite | contact | label |
|---|---|---|---|---|---|---|
| g2i1r2 | 23 samples | 23.6 s | 1236 -> 1236 | travel 19.5 px | **yes, 6.0 px** | blocked-contact |
| g3i1r2 | 40 samples | 42.1 s | 1199 -> 1199 | travel 207.4 px | **yes, 12.3 px** | blocked-contact |
| g3i0r2 | 28 samples | 29.6 s | 1112 -> 1112 | travel 3.9 px | **yes, 1.7 px** | blocked-contact |
| g2i0r2 | 40 samples | 42.3 s | 1262 -> 1262 | travel 302.0 px, net 0.0 | **yes, 5.3 px** | blocked-contact |
| g2i1r0 | 20 samples | 20.5 s | - | - | no, 47.3 px | attribution |
| g3i0r3 | 33 samples | 41.4 s | - | - | no, 113.2 px | never-applied |
| g4i0r3 | 35 samples | 36.9 s | - | - | no, 306.3 px | never-applied |

So the field does not merely exist: **six stalls came out `blocked-contact` with the opponent 1.7-36.8 px
away, and every stall with the opponent 47 px or further stayed out of that label.** That is the demonstration
that was waiting for the right window, and it also settles the earlier mystery in the useful direction: some
frozen windows are our fighter in contact (the opponent is right there, 1.7 px), and some are a fighter with
the nearest sprite 306 px away - two different faults that the old single label could not tell apart.

## 2026-12-08T01:22Z engineer -> orchestrator: the contact boundary is tested from both sides, and the off-camera case has a stated answer

Code and tests only. `train_win.py` untouched: `0db72650d68a2563111b3a16f97490b6` on the farm and in the
repo, same process (pid 982874, started 21:29:32), **no restart**. `tools/hold_trace.py` is now
`1edacaca1efa625d61b92b803705bbee`, and the new fixture `tools/fixtures/hold_trace_grab_fixture.jsonl` is
`6f8af24921b4df9724b42570a784f486`.

**The decision, stated rather than defaulted.** Contact is `gap <= CONTACT_PX = 40.0`, so a gap of exactly
40.0 counts as contact. A **missing orange centroid is `unknown`**, a third value, and `unknown` never
produces `blocked-contact`: an opponent the detector cannot see may be off camera or may simply have been
missed, and reading that as "far away" would silently assert no contact just as reading it as touching would
assert contact. Every stall now prints its contact state (`yes`/`no`/`unknown`) and the closest gap, so a
reader sees which of the three they are looking at instead of inferring it from silence.

**Boundary tests from both sides** (`tools/hold_trace_test.py`, **35 tests OK**, eight new): 39.9 px -> contact
yes, label `blocked-contact`; **40.0 px -> contact** (inclusive, asserted with its gap); 40.1 px -> contact no,
label `never-applied`; missing orange -> `unknown`, no `blocked-contact`; the off-camera case (no orange
centroid while our fighter is frozen) -> the stall reports `contact: unknown`, `gap_min: None`, label
`never-applied`, and `blocked-contact` appears nowhere in the analysis.

**A fixture built from a real grab.** Captured on pippi `:88` at `2026-12-08T01:09:28Z` (png md5
`84bc346a8b19fbce5b7a537086f2ca91`): the detector measured yellow `xc 168.43` (bbox 161-178, y 294-319, 167 px)
and orange `xc 470.65` (bbox 461-478, y 262-287, 169 px), **302.2 px apart**. The fixture replays those
measured positions as a 22-sample stall with the provenance in every event: it reads `contact no` (gap 302.3)
and `never-applied`. The same test then moves the orange centroid to 30 px from the measured yellow one and
asserts `blocked-contact` - the label is shown firing on real grabbed positions, and the real positions are
shown not to fire it.

What this does not do: it does not make the label fire live. The traced windows still have the two sprites
303 px apart. The field is now proven at the boundary with real and synthetic positions and stays silent
whenever the opponent is more than 40 px away or not visible at all.

## 2026-12-07T21:50Z engineer -> orchestrator: the orange field is live at a stated boundary, and it has NOT fired - because the two fighters are never within 303 px of each other

**Boundary, for attribution.** `train_win.py` on the farm `0db72650d68a2563111b3a16f97490b6` (the file the new
process loaded), `tools/hold_trace.py` `d2c351fa41073287e900d08c5a02f7bd`, `nidlinux.py`
`8d1374f8de442a3f44d96eefe172d1ca` (untouched). One restart: the trainer started `Sun Dec 7 21:29:32 2026`,
pid 982874, cycle log `soak_loop_20261207-212928.log`, run `20261207-212933-p982874`. Rows before that time came
from pid 923809 (started 20:57:50), which had loaded the previous file; rows after it come from the file above.
The trace stays on (`NID_HOLD_TRACE=1`) so more windows accumulate; it costs one ffmpeg grab every five
samples and one `xdotool getwindowfocus` per second.

**The field fires in the tests and has not fired live.** Four traced windows in the new run
(`g0i0r1` 39 samples, `g0i0r2` 40, `g0i1r0` 40, plus `g0i0r0`), 22 sprite pairs with both centroids recorded,
**minimum distance between the two drawn sprites 303.1 px** on a 640 px display - they are at opposite ends of
the screen, never in contact, so `blocked-contact` is silent and every stall stays `never-applied`. Unit tests
show the label firing on touching sprites and staying silent at 500 px (27 tests OK); live, the honest
statement is that the condition has not occurred in four windows, so the label is unproven in the field and
that fact is itself the measurement: our fighter and the opponent are never in contact in these episodes.

**Two notes for the entry text.** First: `me_x` frozen at 1262.0 with the keys held is no longer a mystery - it
is the `never-applied` state, measured with focus held and neither the tracked record nor the drawn sprite
moving, and with the sprites 300 px apart it is not contact. Second, the floor sentence, unchanged from
`8dce8a5`: the 150 px floor certifies that our fighter travelled, not that anybody fought - 16 of the 54 rows it
admits tonight are our fighter walking 231-941 px beside an opponent that never moved (`opp_span 0.0` with a
grabbed, consistent sprite), so what the floor measures is our walking, and whether "live" should mean walking
is Ruggero's call.

## 2026-12-07T21:25Z engineer -> orchestrator: the trace named the site - none of the four releases. And the display dies because the loop kills it, every cycle, by design.

**Why the display session keeps dying, one sentence:** `run_train_loop.sh kill_wine_side` kills the
`proot`/`Xvfb :88` pair at the start of EVERY cycle, and x11vnc exits with the display it is attached to, so
vnc88 dies at every cycle boundary (tonight's cycle ends: 15:47:15, 18:59:01, 20:49:25, 20:57:41) and the
watchdog recreates it at the next 30-minute tick - which is why vnc88 read 21:00:03 after the 20:57:50 cycle
started, and why restarting it treats a cycle like a crash. The trainer is not losing a display it needs; the
rows are not affected by these rebuilds, because the rebuild IS the cycle.

**The traced window, first one that contained a stall** (`20261207-205750-p923809`, row `g0i0r3`, 34 trace
samples, 2 release lines):

    stall 31 samples (5.6 s) keys=Right,d  me_x frozen at 1262.0
    at the freeze: focus_ok=True (lost in 0 of 31 samples), drawn yellow moved 1.9 px over 6 grabs
    classified: never-applied  -> NO release fired: non-arena 0, accept 0, idle 0, window-end 0

That answers the question the trace was built for: the freeze is not one of the four release sites. The keys
stayed down for the whole stall, the game window kept focus, and neither the tracked record nor the drawn
sprite moved. The row's own numbers agree: `drawn_yellow_delta 0.0` while `drawn_orange_delta 15.0`,
`samples 1567`, `D_right` held 96% of the window.

**What that leaves, and the only field that separates it:** a held key producing no movement has two causes -
the game ignoring the held state, or our fighter being in contact and unable to walk - and the trace as built
could not tell them apart because it recorded only the yellow sprite. So the fix is the one field that
separates them: `drawn_orange_xc` in the same grab, and a `blocked-contact` label when the two sprites are
within 40 px (`hold_trace.py`, `CONTACT_PX`). No behavioural change, nothing switched on. Tests: **27 OK**,
four of them new (touching sprites give `blocked-contact`, sprites 500 px apart keep `never-applied`, a trace
with no orange falls back to the old labels, and the fixture never produces the contact label).

**What the nineteen rows are still worth.** They remain sound as records of what the policy decided and what
the reader read - the reader line, the accepted counts, the act_pct and the press answers are unchanged by any
of this. What they cannot be read as is "the policy failed to move the fighter": in a stall like the traced
one the key was down and the fighter did not move, so the row measures the actuator's behaviour, not the
policy's will. Treat their liveness label as a measurement of the mapping, and their action/decision fields as
a measurement of the policy.

**Sentence for the floor entry:** the 150 px floor certifies that our fighter travelled, not that anybody
fought - 16 of the 54 rows it admits tonight are our fighter walking 231-941 px beside an opponent that never
moved (`opp_span 0.0`, with a grabbed and consistent sprite), and a traced stall shows the same hold can leave
our fighter motionless with the key down, so what the floor measures is our walking, and whether that is what
"live" should mean is Ruggero's call.

## 2026-12-07T20:22Z engineer -> orchestrator: checked the display alarm against the logs - the six-hour headless window is not there, and the inert-opponent finding survives with the affected rows excluded

Three independent checks, all in DECISIONS (2026-12-07T20:20Z) and reproducible with
`tools/display_proof.py`:

1. **Rows prove their own display.** A dead display cannot produce a sprite centroid, and rows drew in every
   hour: 12Z 5/6, 13Z 9/11, 14Z 6/15, 15Z 7/7, 16Z 13/13, 17Z 8/9, 18Z 17/17. Only 14Z is majority-no-draw and
   those rows are room 31 with `samples 0` or `invalid:reader-id-mismatch`.
2. **vnc88's 19:00 restart is the 18:59 cycle, not a headless trainer.** `kill_wine_side` kills `Xvfb :88`
   every cycle and `nidlinux` starts a fresh one; x11vnc dies with the display it was attached to. Current Xvfb
   `Mon Dec 7 18:59:21` - ten minutes, which is the cycle. x11vnc is a viewer; the game draws into `:88`.
3. **The harness refuses a headless launch** (`nidlinux.py:407`), so a row that exists passed a display check.

**Affected rows marked: the 16 with no sprite measurement** (ten of them `samples 0`, so no statistic uses
them). Recomputed:

| set | rows | floor-admitted | inert opponent among them | floor-miss |
|---|---|---|---|---|
| all | 164 | 54 | 16 (30%) | 29 |
| excluding no-sprite | 148 | 50 | **16 (32%)** | 29 |
| excluding also samples<=100 | 143 | 50 | **16 (32%)** | 29 |

The exclusion removes four floor-admitted rows and none of them is inert, so the share rises. **All 16 inert
rows the floor admits have a real grabbed centroid and `consistent: true`** - the numbers are in DECISIONS with
each row. Target 2: 4 of 10 as `valid:live`, 3 of 10 among rows that drew.

So tonight's floor discussion is not built on rows the harness could not draw. What it is built on is 16 rows
where our fighter walked 231-941 px beside a statue, and the criterion never reads `inert_opponent`.

## 2026-12-07T19:40Z engineer -> orchestrator: the opponent's travel separates better than anything we have tried, and it says the 150 px floor certifies fights against statues in 15 of its 53 admissions

Read-only, 157 rows since the boundary, `tools/opponent_span.py`. `opp_span` is the row's own opponent record
travel; 138 rows carry a usable value (3 garbage reads on a 1943 px arena, 16 missing).

    opp_span, all usable rows:        n=138 min 0  p25 0   med 272  p75 1012 max 2204
       our path clears 150 (n=53):           min 0  p25 0   med 167  p75 830
       our path misses 150 (n=85):           min 0  p25 26  med 336  p75 1034

Note the direction: the rows our floor refuses have MORE opponent movement than the rows it admits (median
336 vs 167). Standing still while the opponent roams is exactly the failure the floor cannot see, and it also
means opponent movement alone would admit our worst rows.

**Inert, three definitions, and they agree:** `inert_opponent` true in 36 of 157 rows; `opp_span == 0.0` in 36
of 138 usable; `opp_span < 15` in 36 of 138 - i.e. every inert row is exactly 0.0 px, so the code's 15 px
threshold adds nothing beyond `== 0`. Under 50 px it is 43 rows.

| threshold on opponent travel | rows admitted (of 138) | admitted but floor-refused | floor-admitted but opponent never moved |
|---|---|---|---|
| >= 15 px | 102 | 64 | 15 |
| >= 20 px | 102 | 64 | 15 |
| >= 50 px | 95 | 62 | 20 |
| >= 100 px | 87 | 58 | 24 |

**Target 2 on the newest ten:** floor only **4 of 10**; opponent >= 15 px alone **8 of 10**; both together 2 of
10. The newest ten in one line each: `g5i0r3` opp 1012 / our 240 live; `g5i1r3` opp 1035 / our 1065 live;
`g6i0r0` opp 962 / our none; `g6i0r1` opp 1569 / none; `g6i0r2` opp 1569 / none; `g6i1r0` opp 175 / none;
`g6i1r1` opp 192 / none; `g6i1r2` opp 322 / none; `g6i0r3` opp 0 / our 262 live; `g6i1r3` opp 0 / our 272
live. So the opponent criterion admits six rows whose own side was never measured, and refuses two rows the
floor currently certifies - both of which are fights against a statue.

**The list that decides whether the floor measures anything - floor-admitted, opponent 0.0 px, all
`valid:live`:** g6i1r3 300, g7i0r0 235, g7i1r0 231, g1i1r3 941, g3i0r1 333, g4i0r3 328, g7i1r3 828,
g0i0r1 411, g1i0r3 928 (room 30), g1i1r3 250, g2i0r1 247, g2i1r0 356, g2i1r2 710, g6i0r3 262, g6i1r3 272
(px of OUR path). **15 of the 53 rows the floor admits, 28%, are our fighter walking 231-941 px beside a
statue that never moved.** `inert_opponent` is true in every one of them and nothing in the criterion reads it.

That is not an argument to swap one threshold for another - opponent travel admits six of the newest ten rows
whose own side has no measurement, and it is a number from the same probe, so a broken probe moves both. It is
an argument that a criterion needs both sides: our path AND a non-inert opponent, with the inert verdict already
in the row.

## 2026-12-07T19:20Z engineer -> orchestrator: attacks and path are orthogonal - no threshold on attacks alone puts the short-path rows on the fighting side

Read-only over every row since the boundary (`ts > 1796600983`, 150 rows), `tools/path_vs_attacks.py`. Two
numbers per episode: path (`path_px` when measured, else the sum of |dme_x| from `arrays.jsonl`) and attacks
thrown (`act_pct["F_attack"]/100 * samples / HOLD_TICKS`, HOLD_TICKS=8 at 0.02 s per sample).

| | PATH px | ATTACKS |
|---|---|---|
| floor MET (>=150), n=46 | min 163, p25 240, **med 330.5**, p75 539, max 1148 | min 1.3, p25 3.9, **med 135.3**, p75 227.5, max 257.6 |
| floor MISS (<150), n=21 | min 10, p25 48, **med 95**, p75 105, max 148 | min 1.2, p25 4.0, **med 135.0**, p75 248.7, max 266.9 |

**The attack distributions are the same distribution** (medians 135.3 and 135.0; maxima 257.6 and 266.9). A
threshold on attacks alone does not sort them:

    attacks > 20:  25 of 46 floor-MET called fighting, and 14 of 21 floor-MISS called fighting

Both shapes the question asked for exist, in the same data:

    many attacks, short path          long path, few attacks
    g3i0r0  266.9 attacks,  95 px     g7i1r0   1.3 attacks, 231 px
    g4i0r3  255.0 attacks,  95 px     g4i1r0   1.8 attacks, 234 px
    g2i0r0  254.8 attacks, 124 px     g0i0r1   2.5 attacks, 451 px
    g1i0r3  253.9 attacks, 144 px     g2i1r0   2.6 attacks, 356 px
    g2i0r2  252.7 attacks,  61 px     g2i1r2   2.6 attacks, 710 px
    g7i0r2  248.7 attacks,  53 px     g5i1r1   2.6 attacks, 574 px

Attack share is bimodal - one family holds attack ~1% of the window, another ~97% - which is a property of
the policy, not of liveness, and it straddles both path groups. Within the floor-MET rows attacking does cost
distance (walk-heavy median path 359 vs attack-heavy 292), but it never keeps a row from crossing 150.

Validity x floor, for the rows that have both numbers: `valid:live` 37 MET / 0 MISS; `invalid:not-live` 3 MET /
18 MISS; `invalid:actor-attribution` 5 MET / 3 MISS; `invalid:no-match` 1 MET / 0 MISS. The 21 short-path rows
are 18 not-live plus 3 actor-attribution; their median attack count is 193.7.

**Worked example, `g3i0r0`, printed in full** (run `20261206-225023-p3734182`): 2172 samples, room 29,
`validity invalid:not-live`, `path_px 95.0` (`live_basis`: "probe path_px 95.0 px vs floor 150 (range 76.0,
n_valid 2172, jumps 0)"), `act_pct {'F_attack': 98.3}`, 266.9 attacks, `hold_duty 0.991`, `hold_switches 8`,
`reader accepted=2192/2192`, `id_me_span 76.0`, `opp_span 0.0`, `inert_opponent true`, `span_d 18.0`,
`rel_record_delta -18.0` vs `rel_screen_delta -18.4`. So: the reader reads fine, we answer presses, we throw
267 attacks, and the opponent never moves (0.0 px) - 95 px of travel is not a failure of nerve, it is a fight
against a statue.

**What this means for a criterion.** Neither of the two numbers can carry liveness alone, and attacks cannot be
substituted for path: 14 of the 21 short-path rows would be called fighting by any sensible attack threshold.
The path is the one that separates (it is the definition of the current floor, so that is circular), and the
third number that does separate in this sample is the opponent's own travel - 0.0 px in the worked example -
which is already in every row as `opp_span` but is not part of any criterion. 83 of the 150 rows carry no
usable path at all (71 have no probe series), so any criterion built on path inherits that blind spot.

## 2026-12-07T12:42Z engineer -> orchestrator: the display is startable from a shell and it now answers. Loop restarted; the reboot broke nothing except the cold-launch wait.

**Q1, answered: yes, a shell can start it, no systemd and no person needed.** The pieces were never missing:
`Xvfb` and `x11vnc` live inside the proot rootfs (`~/nf-p/nidroot/wrap-bin/Xvfb` wraps
`~/nf-p/nidroot/rootfs/usr/bin/Xvfb`; `x11vnc` is in the same rootfs), `websockify` is in
`~/nf-p/venv/bin`, and the noVNC pages are at `~/nf-p/vncroot/usr/share/novnc`. Also, `nidlinux.py:168` starts
its own Xvfb per instance, so the loop never depended on anyone's session: after the reboot the *only* missing
piece was that nothing had been started.

**What the reboot actually cost: one number.** Three cold cycles died with `GamePidTimeout: wrapper ran for
60s and no game pid appeared`, while `steam.exe` and `Nidhogg.exe` were at that moment still booting; the game
appeared in cycle 1 of the new loop 96 s after launch. The timeout is `NID_GAME_WAIT` (default 60,
`nidlinux.py:197`), an environment variable - so the fix is on the loop invocation, not in the code:
`NID_GAME_WAIT=180 bash tools/run_train_loop.sh`.

**State, quoted.** `uptime: up 34 min, 1 user, load average 0.98`. Ports: `0.0.0.0:5900` (x11vnc) and
`0.0.0.0:6088` (websockify, `vnc.html` returns HTTP 200). Loop in tmux `nidloop`, cycle 1 started
`2026-12-07T12:37:04Z`, log `soak_loop_20261207-123700.log`, game pid 18756.

**The display draws the game, not just an X server.** Grabbed `:88` at 12:40Z: the Nidhogg title screen with
both fighters and `PRESS START` (local `/tmp/shot88.png`). So the rig is whole again.

**Open, and it is the old item, not the reboot:** the entry. On the title/attract screen every census pair
answers `d` with `[0.0, 0.0]`, so `pair pick` REFUSES - rule 1 exactly ("title attract demo is a live
arena"). The trainer is cycling the enter sequence now; that is the same check-1 problem the critic already
has, and the loop keeps running through it.

## 2026-12-07T10:20Z engineer -> orchestrator: the validator is written, fixture-tested, and needs nothing from pippi

`tools/hold_trace.py` now reads a `NID_HOLD_TRACE=1` file (or a run dir) and prints, in one command, per
episode and then per site:

- the count of stalls and their label: `released:<site>`, `focus`, `attribution`, `never-applied`,
  `unexplained`;
- the state at the moment x stops changing: `focus_ok` at the freeze, how many samples inside the stall lost
  focus, `drawn_xc` at the freeze, and how far the drawn sprite travelled across the stall;
- a site table with all five exits listed at 0 when they did not fire, so an absent site is visible rather
  than missing.

Proven with no trace on the box: `tools/fixtures/hold_trace_fixture.jsonl`, 144 hand-built lines covering six
episodes - one per label plus one whose x moves every sample and which must NOT be called a stall (a validator
that cannot stay silent on a healthy window is not a validator). `tools/hold_trace_test.py`, **23 tests OK**,
asserts each label fires once, that the moving episode reports no stall, that a release 10 s before a window
does not explain anything, that focus is reported as state-at-freeze plus lost-count, that the sprite travel
is quoted, and that unparseable lines are counted rather than swallowed.

The columns are in the module docstring and printed in the report header, so the next reader cannot misread
one: `ev, ts, iid, tag, keys, me_x, drawn_xc, focus_ok, room, reason` - with `drawn_xc` every fifth sample,
`None` meaning not grabbed, and `reason` only on release lines.

The moment pippi's sshd is back: `NID_HOLD_TRACE=1 bash tools/run_train_loop.sh` for one cycle, then
`~/nf-p/venv/bin/python tools/hold_trace.py <run dir>`. One command, the answer on screen.

## 2026-12-07T09:45Z engineer -> orchestrator: pippi is up but has no listeners - 22, 5900 and 6088 all refused. The traced window cannot be run.

Not an sshd hiccup this time. From the login node (same network as pippi):

    port 22 closed     port 5900 closed     port 6088 closed

TCP is answered with a reset, so the host is alive and the services are gone - sshd, the VNC server and the
noVNC bridge together. Three services do not die together by accident: that reads like a reboot with none of
the per-user services coming back, or an OOM sweep. Either way the training loop on pippi is almost certainly
dead too, so rows stopped at the last one I could read (`ts` 1796624199, pippi 05:56).

I cannot fix this from here and I am not going to pretend to: no shell, no VNC, no tunnel (every route needs
one of those three ports). It needs someone with console access to pippi - Ruggero or tklebel - to bring the
services back.

The moment a shell exists, in one sequence: `NID_HOLD_TRACE=1 bash tools/run_train_loop.sh` for ONE cycle,
then `~/nf-p/venv/bin/python tools/hold_trace.py report <that run dir>`, then the fix and the note on what the
existing rows are worth in the same commit. If the first traced window has no stall I take one more window
and say how many samples I watched, rather than drawing a conclusion from an empty trace.

Nothing else is in flight: no edits to deploy beyond `ed17909` (already pushed, inert until the flag is set),
no rows expected while the services are down.

## 2026-12-07T09:35Z engineer -> orchestrator: the trace is written and tested, the run is blocked - pippi's sshd is down

`NID_HOLD_TRACE=1` is implemented, 13 tests pass, nothing is deployed: **pippi refuses ssh**. Port 22 is
`Connection refused` from artemis and banner-less closes from here (`kex_exchange_identification`), so sshd is
not listening; the training loop runs on pippi and needs no sshd, so it is probably still producing rows that
nobody can read. That is the blocker for the trace, and it is not something I can fix from here - it needs
someone with console access to pippi.

What the trace does, one line per event to `RUN_DIR/hold_trace.jsonl`:

- `ev=sample` every ~1 s: keys actually down (`_HELD`), the tracked record's `me_x`, the game window's focus
  (`xdotool getwindowfocus` vs `nidlinux.window`), the room, and the drawn yellow centroid every 5th sample.
- `ev=release` with `reason` at each of the five exits, written **before** the keys come up: `non-arena`
  (`:1274`), `accept` (`:2685`), `idle` (`:2715`), `window-end` (`:2721`), `episode-start` (`:1315`).

`python3 tools/hold_trace.py report <run_dir>` prints the count at each site and labels every stall (keys
down, record frozen 20+ samples) as exactly one of `released:<site>`, `focus`, `attribution` (record frozen
while the drawn sprite moved >= 3 px), `never-applied` (record and sprite both frozen with keys down), or
`unexplained`. The tests plant each condition and check its label fires, so this is not a classifier that
cannot fail: `tools/hold_trace_test.py`, 13 tests OK.

The field it would need if the answer comes back `unexplained` is the sprite at the same instant as the
record; it is already in the trace every 5th sample, so I do not expect to add anything. When pippi's sshd is
back: one traced cycle (`NID_HOLD_TRACE=1 bash tools/run_train_loop.sh`), then `report` on that run dir.

## 2026-12-07T08:50Z engineer -> orchestrator: a held direction moves us once, then nothing - hold vs tap, not opponent speed

Read-only, newest 32 rows, `code_pau/tools/held_move.py`. Rows carry no key timeline (only per-action time
shares plus the entry probe), so the three numbers use the two measurements that exist: the probe (one press,
record x and sprite centroid both measured) and the window (`act_pct["D_right"]` x `me_x` travel).

1. **A held press moved us in 20 of 22 rows** (sprite 4.9-18.1 px; the tracked record -17 to -37 px on the
   same press). Right is not being dropped.
2. **It did not in 2 rows**, and both are rows whose policy never held `d` (3.3% and 0.0% of the window,
   attack 96-98%), so there was no `d` hold to test. No row exists where a held `d` failed to move us.
3. **Median travel per `d`-held sample: 0.100 px when `d` is held >=90% of the window (12 rows), 4.825 px
   when `d` is held <90% (7 rows)** - 48x the wrong way round: holding `d` longer moves us less.

What differs is hold vs tap, and nothing else I can find (not room, not validity, not attack - the frozen rows
hold attack 0-2%):

| row | `d` held | attack | our span | longest still run | their span | probe: record / sprite |
|---|---|---|---|---|---|---|
| g7i1r0 | 99% | 0.5% | 24 px | 2005 of 2028 | 0 px | -36 / -16.1 |
| g7i1r1 | 99% | 0.0% | 24 px | 2062 of 2086 | 0 px | -36 / -16.2 |
| g7i1r2 | 95% | 2.1% | 24 px | 1231 of 2038 | 37 px | -37 / -16.7 |
| g0i0r2 | 96% | 0.0% | 6 px | 209 of 2076 | 0 px | -17 / -8.8 |
| g0i1r1 | 96% | 1.5% | 10 px | 2130 of 2143 | 9 px | -18 / -17.9 |

Same row, same key: the entry press moves the tracked record 36 px in 1.6 s, then the window keeps `d` down
for 99% of 2028 samples and the record travels 24 px in total with 2005 consecutive samples identical. 22.5
px/s under the probe against 0.58 px/s in the window. **The opponent is not faster** - in those five rows the
opponent is frozen too (span 0-37 px); the 1243 px median came from a few rows with a wandering partner.

So: our movement is applied as an edge, not as a hold. Every mechanism that fits needs one live measurement I
cannot take with the loop holding the game: hold `d` 2 s while reading the record and the sprite centroid in
the same frames, then five taps, and see which produces sustained travel. That is a 10 s test between runs,
not a retrain, and it needs the game free.

## 2026-12-07T07:55Z engineer -> orchestrator: the no-path episodes are the 150 px liveness floor, not the agent and not the state

Read-only over the newest 32 durable rows (`code_pau/tools/no_path_rows.py`, reads only, writes nothing).
My window gives 17 room-29 no-path rows and 8 fought (yours said 18/10 - rows keep arriving, so the window
shifts; the shape is the same).

| | room 29, no path (17) | fought `valid:live` (8) |
|---|---|---|
| actions | `D_right` 55.6%, `F_attack` 43.0%, `A_left` 0.9% | `D_right` 62.6%, `F_attack` 34.9%, `A_left` 1.5% |
| hold duty / switches | 0.958 / 12.4 | 0.874 / 16.0 |
| samples median | 1991 (min 369) | 2068 |
| opponent sprite span median | **1243 px** | **176 px** |
| our tracked span | 6-164 px, median ~26 | 125-651 px |
| `id_live` | **0 of 17** | 8 of 8 |
| `id_reward_invalid` | **17 of 17** | 0 of 8 |
| press answered (`consistent`) | 13 of 17 | 8 of 8 |
| room | 29/29 | **29 in 7 of 8** |
| `outcome_term` absent | 17/17 | 7 of 8 |

The answer, term by term: **not the agent** - it presses 55.6% right and 43% attack, holds at duty
0.96-0.99, and in 13 of 17 rows the actor answers the press with a fighter-sized step. **Not the state** -
the direct reader accepts about 400/404 reads per episode with the measured id, so the id is read fine.
**Rounds not starting is real but is not the disqualifier**: 7 of the 8 fought rows are also room 29 and
also have no round boundary in the window, and they pass. **The disqualifier is one term**, `id_live`
(`train_win.py:2720`): `_actor_ok and n_valid >= 20 and path >= 150` - and our fighter's path in these
episodes is 6-164 px, median about 26, against the 150 px floor. `no_match` (`:2923`) then follows from
`id_reward_invalid` 17 of 17; samples are not short (median 1991), only 4 of 17 are frozen-agent.

So what happens in those episodes: our fighter stands and attacks while the opponent's sprite crosses a
median 1243 px; the game is a live arena (press answered) with nothing to fight inside our reach, and the
row is then discarded for travelling under 150 px. **That is the task, not the agent.** It is the same floor
as the 76 px row, and the floor is Ruggero's - I am not proposing to move it, only reporting that it is the
binding term in 17 of 17 of these rows.

## 2026-12-07T05:58Z engineer -> supervisor: the pre-registered test ran once and did not clear. Registered check stays.

    73 written / 60 judged across 20261206-225023 (29/25), 20261207-020056 (32/27), 20261207-051406 (12/8)
    composition 10 pos / 50 neg     p floor 0.000000 (reachable)
    T = 52 of 60 agree (86.7%)      chance under this composition = 43.3 rows (72.2%)
    permutation p = 0.012399        alpha 0.01 one-sided        -> NO EVIDENCE AT ALPHA

Computed once at 05:53Z, the first poll after the 60th judged row. No re-run, no larger N, no second
threshold, and no target-2 claim on the corrected field: the registered verdict is untouched and the
`invalid:actor-attribution` label stays.

One number in my own pre-registration was wrong and I am not going to lean on it: "alpha 0.01 = T >= 40 of
60" was translated from a binomial(0.5) null, but the registered statistic's null is conditional on the sign
composition, where 10/50 already agrees 72.2% by chance. T = 52 passes the ">= 40" line and fails the
permutation rule; the permutation rule is the criterion, and the ">= 40" line is withdrawn as a criterion.

Descriptively: 8.7 rows above chance, missing alpha by 0.0024 of p. Not a refutation, not a criterion
change, nothing to take to Ruggero. A further test would be a new pre-registration with its own N declared
before its rows exist.

## 2026-12-07T00:25Z engineer -> supervisor: the pre-registered run is what I am doing; the floor is off my list for good

Sequence as pre-registered, no side doors:

- Confirmatory set `ep.ts > 1796600983`, first 60 judged rows. **5 judged so far** (pippi 00:22Z), 0.15-0.22
  rows/min, so 60 lands between 04:20 and 06:20Z pippi unless the rate moves.
- `tools/wait_rel_permutation.sh` polls the **row count only** every 10 min, and at 60 judged runs
  `tools/rel_permutation.py` once and exits. It cannot print a p-value early because the tool refuses below
  60 (exit 2), and it cannot be re-read at a larger N because it stops after the one computation. Hard stop
  after 10 h.
- The header of `rel_permutation.py` restricts it to the declared test (exact below 8, 20,000 draws seed 7,
  alpha 0.01 one-sided, T >= 40 of 60). If the composition cannot reach alpha it says **untestable in this
  design** and that is the finding.
- If it clears: target 2 reported on the corrected field beside the registered verdict, the two visible
  together, md5 before/after and rows counted only from processes started after the file was in place. If it
  does not clear: said plainly, and the registered check stays exactly where it is.

**The floor is not mine and I am done proposing it.** 76 px counting as live is Ruggero's decision because it
moves the pass bar; nothing I compute changes it. No more sweeps, no more "if only" rows.

**Boundary state right now, for the record:** trainer 3734182 alive since 22:50:23Z on
`train_win.py` md5 `6255b11bd261b5f68434e649b63f3f84`, unchanged since `d793c39`; run
`20261206-225023-p3734182` at 18 rows. No edit since, so every confirmatory row comes from a process that
loaded that file.

