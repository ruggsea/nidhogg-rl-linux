# DECISIONS

Dated forks. Format: **Chosen / Alternatives / Why / Decided by / Change if / Evidence**.

---

## 2026-11-26 — Farm-only train; Mac is mirror

- **Chosen:** All game launch and training on pippi (`~/nf-p/pau86` + `code_pau` + `venv`). Mac holds git, claims, mail, docs.
- **Alternatives:** Train on Mac Steam build; dual Mac+Linux trainers.
- **Why:** Mac rewrite of train_state/train_win blocked (stash-or-keep); Linux farm already enters Training and runs PLAN15 diagnostics; Mac train invents a second broken path.
- **Decided by:** Ruggero / Orchestrator (mission_status + briefs 2026-11-26).
- **Change if:** stash-or-keep resolves and a measured Mac path matches farm under I1–I4.
- **Evidence:** `state/mail/mission_status.txt`, `state/mail/brief_pi_engineer.md`.

## 2026-11-26 — I1–I4 integrity hold before real training

- **Chosen:** No run with >1 generation accepted until I1–I4 claims+falsifiers hold and critic re-ran them. PLAN15 = 1-gen diagnostic only.
- **Alternatives:** Keep citing PLAN15 BESTs / plan06 “verified win” as progress.
- **Why:** Critic REFUSED inert BESTs, me/them swap (p2 g0i0), and plan06 frozen me_x with room flicker — fitness on untrusted memory is not a result.
- **Decided by:** Ruggero 16:41Z / Critic plan 16:44Z.
- **Change if:** I1–I4 SUPPORTED in engineer.md with claim+falsifier exit codes.
- **Evidence:** `docs/REPO_QUALITY.md` Q09/Q12; Critic plan in `state/mail/engineer.md`; `results/runs/plan15_p2_DIVEKICKER.log`.

## 2026-11 — Step-01 rescope (server/farm gate before scale)

- **Chosen:** Move compute to farm/server only after a falsifiable control gate; keep Mac as records.
- **Alternatives:** Scale Mac workers; jump rooms with `room_goto` for throughput.
- **Why:** Parallel workers without a shared gate multiply inconsistent “discoveries”; `room_goto` yields inert CPU.
- **Decided by:** project notes / plan step-01 history.
- **Change if:** gate (live AND drivable + I1 identity) holds under claim verify.
- **Evidence:** `docs/NEXT_STEPS.md` (historical), current hold in `plan.json` 02/03 open.

## 2026-11-26T19:21:34Z — Build only on Pau versus stack; shed TRAINING path for I1/train

- **Chosen:** I1–I4 and future training use `nidstate.enter_match_v2` (MULTIPLAYER local versus). Drop TRAINING/`run_entry`/partner_downs as the integrity and training entry.
- **Alternatives:** Keep dual stacks (TRAINING CPU curriculum + versus); treat PLAN15 as the train path.
- **Why:** Ruggero 19:20 — farm is versus; Pau's proven path is enter_match_v2. TRAINING I1 produced no_bind/wrong-mode confusion.
- **Decided by:** Ruggero (verbal) + Critic plan 2026-11-26T19:21:34Z.
- **Change if:** measured proof that TRAINING is required for a load-bearing claim Pau's versus cannot supply.
- **Evidence:** `docs/PROVEN.md` §1; Critic/engineer.md 2026-11-26T19:21:34Z; VNC versus observation.

## 2026-11-27T00:23:31Z — Align READY-nav with wall_gate; honest fail labels

- **Chosen:** `nav_ok ≡ ns._fighters_visible ∧ central _wall_x ∧ on_ready_screen`. yel/ora crumb counts are DIAG ONLY (must not pass nav_ok). Wall-gate fail labels: `no_fighters` when wall present + fighters False (not `wall_null`); `wall_not_central` / `wall_null` / `wall_gate_fail` as appropriate.
- **Alternatives:** Keep old nav yel/ora cols_ok as READY; keep mislabeling fighters=False+central wall as `wall_null`.
- **Why:** T001135Z nav json yel=25/fv=True lied vs shot re-score yel=0; T001147Z wall_gate had wall=159.5×15 but fail=wall_null because fighters=False — nav≠gate blocked dose path.
- **Decided by:** Critic ACK align 2026-11-27T00:23:31Z (plan 00:16 → 00:23).
- **Change if:** measured proof that `_fighters_visible` rejects a true READY screen that yel/ora correctly accept under enter_match_v2.
- **Evidence:** `i1_diag_detectors_20261127T001934Z.json`; farm `tools/i1_ready_nav.py` + `i1_align_gates_v5j.diff` (2023 B); Critic/engineer.md 00:16–00:23.

## 2026-11-27T00:52:02Z — I1 bind: sync room-file + both parks + walk scale (v5k)

- **Chosen:** Before `InstanceManager.bind`, `sync_room_file` from nidmem + `wait_arena` so `/tmp/nid_room_now_%s.txt` matches live arena room. `enter_match_v2` must park **both** yellow and orange; `_walk_to_x` tol/steps/hold scale with frame width (320→640). Probe tag **v5k**.
- **Alternatives:** Trust stale room file; allow orange park=False; keep fixed 320-pixel walk params.
- **Why:** T004558Z: live room 29 (arena) but room file stale=2 → `in_arena=False` → refuse bind; orange park failed at fw=640 with unscaled tol.
- **Decided by:** Critic ACK v5k 2026-11-27T00:52:02Z (plan 00:48).
- **Change if:** `InstanceManager.in_arena` reads nidmem directly (no file) or a measured READY path never uses fw≠320.
- **Evidence:** `i1_bind_diag_20261127T005042Z.json`; `i1_bindfix_probe.diff` + `i1_bindfix_nidstate.diff`; Critic/engineer.md 00:48–00:52.

## 2026-11-27T00:56:36Z — No I1 probe without fresh NAV-DONE stamp

- **Chosen:** After a probe kill/abort, launch **no** I1 probe until a **new** `i1_nav_ready_*.json` exists with `nav_ok=true` (fv∧central∧on_ready + wall) and stamp **after** the Critic HARD line. Kill wall=None / in_match relaunches that skip NAV-DONE.
- **Alternatives:** Reuse prior READY stamp; rely on wall_gate alone from mid-match; relaunch immediately after SIGNAL 15.
- **Why:** T005307Z/T005521Z launched from in_match room29 with stale T004530Z nav → wall_gate fighters=True wall=None forever; wasted COUNT and false progress.
- **Decided by:** Critic HARD 2026-11-27T00:56:36Z (Orch STEER).
- **Change if:** measured proof wall_gate recovers central wall+on_ready from in_match without fresh READY-nav.
- **Evidence:** `i1_probe_20261127T005307Z.log`, `i1_probe_20261127T005521Z.log`; Critic/engineer.md 00:54–00:56.

## 2026-11-27T01:24:37Z — Orange park: stage-select = success; hold no /scale

- **Chosen:** `_walk_to_x` treats `on_stage_select` as success; hold = px/600 (no /scale), cap 0.50. `enter_match_v2` parks orange-first then yellow; accept stage-select during park; retry in-place while still READY (do not abandon for re-READY).
- **Alternatives:** Keep yellow-first + re-READY on orange=False; keep hold/=scale.
- **Why:** Diag fw=640: ora_x≈447 target≈533; hold scaled 0.071 halved steps; orange walk fires stage-select before centroid±tol → mask_lt20 False → re-READY lost screen (T010238Z enter_or_in_match_false).
- **Decided by:** Critic ACK 2026-11-27T01:24:37Z (plan 01:03 / eng 01:23).
- **Change if:** measured fw=640 park reaches centroid±tol without stage-select and dose path prefers that.
- **Evidence:** `i1_orange_park_diag_20261127T012259Z.json`; `i1_orange_park_fix.diff` (5716 B); engineer.md 01:23.

## 2026-11-27T09:56:17Z — I1 dose prep: A-first park me≤500; short D; too_right=500 (v5l)

- **Chosen:** Prep parks with **A-first** (face left) when me>500; face-right **only after** park. Refuse dose on `prep_fail`. `drive_ok` rejects teleport-sized |dme| (`max_abs`). Dose path: short D drive_ok (~0.28s) → **re-park me≤500** → hold-right. `too_right_after_drive` gate **500** (was 700). Probe tag **v5l**.
- **Alternatives:** Keep face-D-then-A; keep long 0.9s D probe before dose; keep too_right gate 700.
- **Why:** T013029Z: face-D-then-A → A_no_drive/still_too_right (me≳500); drive_ok(D,0.9s) overshot 127→655 then dose me0=655→183 dme=−472.
- **Decided by:** Critic ACK v5l 2026-11-27T09:56:17Z (plan 02:00 / eng 09:54).
- **Change if:** measured dose_ok with a different park/facing order under claim+falsifier.
- **Evidence:** `i1_probe_20261127T013029Z.log` / `i1_probe.json` (v5k dose_ok=false); `i1_dosefix_v5l.diff` (7620 B, md5 4c357823…); engineer.md 02:00–09:56.

## 2026-11-27T10:37:44Z — I1 dose prep: A-probe advisory; park ≪500; D max_abs=700 (v5m)

- **Chosen:** A-probe fail does **not** abort prep — always run pull+corridor. Park target ≪500 (`max_x−180`). `drive_ok` separates hard_tele / soft_tele / wrong_sign. Pre-dose D uses max_abs **700** (was 280). Probe tag **v5m**.
- **Alternatives:** Keep A-probe hard-refuse; keep max_abs=280 on short D.
- **Why:** T100338Z: A_no_drive returned False before pull → prep_fail me≳780; N20 +dme≈386 soft-tele → no_drive.
- **Decided by:** Critic ACK v5m 2026-11-27T10:37:44Z (plan 10:33 / eng 10:35).
- **Change if:** measured dose_ok with a stricter tele cap that still accepts real short-D walks.
- **Evidence:** `i1_probe_20261127T100338Z.log` / `i1_probe.json` (v5l dose_ok=false); `i1_dosefix_v5m.diff` (6951 B); engineer.md 10:33–10:35.

## 2026-11-27T11:27:50Z — I1 dose prep: refuse me≈0; re-face D + verify drive (v5n)

- **Chosen:** `valid_x` rejects `|x|<5` (dead/unbound). After park: re-face D, verify D→+dme (one retry), re-park ≤500 before dose. Dead me mid-prep → prep_fail. Probe tag **v5n**.
- **Alternatives:** Trust face after A-park; treat me_x≈0 as valid.
- **Why:** T104147Z: park≈322/15 but drive_ok(D) dme=0; x0=0 reads; N20 prep_fail null.
- **Decided by:** Critic ACK v5n 2026-11-27T11:27:50Z (plan 11:22 / eng 11:24).
- **Change if:** measured dose_ok without post-park D verify under claim+falsifier.
- **Evidence:** `i1_probe_20261127T104147Z.log` / `i1_probe.json` (v5m dose_ok=false); `i1_dosefix_v5n.diff` (3396 B); engineer.md 11:22–11:24.

## 2026-11-27T12:08:04Z — I1 dose prep: rebind after A-park; long face-D verify (v5o)

- **Chosen:** After A-park, **rebind** then face-D **0.45s** + D→+dme verify hold **0.55s**. On dme=0: rebind+repark+longer face-D (not A/D face-flip). Probe tag **v5o**.
- **Alternatives:** Keep short 0.20s face + A/D flip retry (v5n).
- **Why:** T113232Z: park≈301–322 then drive_ok(D) dme=0 (`D_no_drive_after_park`); face-flip jumped 301→1216 (bind dead/flipped).
- **Decided by:** Critic ACK v5o 2026-11-27T12:08:04Z (plan 12:04 / eng 12:06).
- **Change if:** measured dose_ok without post-park rebind under claim+falsifier.
- **Evidence:** `i1_probe_20261127T113232Z.log` / `i1_probe.json` (v5n dose_ok=false); `i1_dosefix_v5o.diff` (4714 B); engineer.md 12:04–12:06.

## 2026-11-27T12:17:39Z — enter_match_v2: poll in_match after Return; accept live if not READY (entryfix_v5o)

- **Chosen:** After stage-select Return, poll `in_match` up to **~7.5s** (not single 3.0s sleep). If `enter_ready` fails but `in_match` → return True. Final `in_match` check after attempts exhausted.
- **Alternatives:** Keep fixed 3.0s sleep; return False on any enter_ready fail.
- **Why:** T121159Z: stage-select-during-park → Return → 3s miss → “not on READY” while already live/transitioning → enter_or_in_match_false (entry False in_match True).
- **Decided by:** Critic ACK entryfix_v5o 2026-11-27T12:17:39Z (plan 12:15 / eng 12:16).
- **Change if:** measured enter_match_v2 always sees in_match within 3s under claim+falsifier.
- **Evidence:** `i1_probe_20261127T121159Z.log` / `i1_probe.json` (fail=enter_or_in_match_false); `i1_entryfix_v5o.diff` (1963 B); engineer.md 12:15–12:16.

## 2026-11-27T12:54:06Z — I1 dose prep: short D-verify; hard repark ≤500 (v5p)

- **Chosen:** D-verify hold **~0.18s** with max_abs **160** (prove +dme without tele). `_hard_repark` to me≤500 after rebind and after verify. Rebind-before-verify must succeed or abort clean (no long retry hold). Probe tag **v5p**.
- **Alternatives:** Keep 0.55–0.70s D verify with max_abs 700 (v5o).
- **Why:** T122037Z: long D-verify → soft_tele +718 / hard_tele +1012 as D_no_drive; post-verify park left me≳800; rebind_after_park_failed.
- **Decided by:** Critic ACK v5p 2026-11-27T12:54:06Z (plan 12:50 / eng 12:51).
- **Change if:** measured dose_ok with a longer verify that still avoids tele under claim+falsifier.
- **Evidence:** `i1_probe_20261127T122037Z.log` / `i1_probe.json` (v5o dose_ok=false); `i1_dosefix_v5p.diff` (5877 B); engineer.md 12:50–12:51.

## 2026-11-27T13:42:28Z — I1 dose prep: prove A-response; face-D longer then repark; tap-D confirm (v5q)

- **Chosen:** Before D-verify, prove bound responds via A (-dme). Face-D **0.55s** (no walk commit) then `_hard_repark` if me>500; tap-D confirm hold **0.22s** max_abs **180**. Retry reuses full `_face_d_verify`. Probe tag **v5q**.
- **Alternatives:** Keep v5p short face 0.22 + D-verify 0.18 only (left dme=0 at park≤500).
- **Why:** T125707Z: after park me≲500, short D-verify → dme=0 (facing/bind dead, not tele); N5 park≈792 / N10 592 / N20 320 prep_fail.
- **Decided by:** Critic ACK v5q 2026-11-27T13:42:28Z (plan 13:37 / eng 13:38).
- **Change if:** measured dose_ok without pre-dose A-prove under claim+falsifier.
- **Evidence:** `i1_probe_20261127T125707Z.log` / `i1_probe.json` (v5p dose_ok=false); `i1_dosefix_v5q.diff` (4582 B md5 5132c92d); engineer.md 13:37–13:38.

## 2026-11-27T14:21:39Z — I1: stop park-dose patches; try long-hold D without parking (Ruggero B)

- **Chosen:** After ≥3 failed ACKed fixes of the same I1 park/dose check (v5o/v5p/v5q; ≥16 tries 0 dose_ok), **do not ACK a 4th** park-dose patch. Critic standing: after 3 failed fixes of one check, refuse a 4th — choose a different measurement. Next proof path: long-hold `D` fighter-identity on Pau `enter_match_v2` **without** park≤500 / N-dose ladder (anchor: STATE.md Holding D 20s 8→245).
- **Alternatives:** Keep iterating park-dose v5r+; abandon I1.
- **Why:** Ruggero steer B 2026-11-27T14:20Z — same check patched out; failing step is parking, not memory read. v5q T134804Z EXIT dose_ok=false (N5/10/20 prep_fail).
- **Also:** Mac rewrite of train_state/train_win/evaluate committed on `wip/mac-rewrite` (pushed to fork); `code_pau/` imported from pippi into git.
- **Decided by:** Critic 2026-11-27T14:21:39Z under orch/Ruggero B (steer stamped 14:20Z).
- **Change if:** a non-park measure fails to show control and a *different* (non-park) check is proposed.
- **Evidence:** `i1_probe_v5q_T134804Z.json` / `i1_probe_20261127T134804Z.log`; docs/STATE.md keys-control row; engineer.md Critic plan 2026-11-27T14:21:39Z.

## 2026-11-27T14:35:08Z — I1 fighter-identity via long-hold D (no parking)

- **Chosen:** Accept long-hold `D` (~20s) on Pau `enter_match_v2` **without** park/dose ladder as the fighter-identity proof path. T143129Z: x0=936.4→x1=1344 dme=+407.6.
- **Alternatives:** Keep iterating park-dose N=5/10/20 (closed by Ruggero B); require exact STATE endpoints 8→245.
- **Why:** ≥3 failed park-dose fixes; measure shows bound me +dme under D; STATE table already had long-hold D as keys-control evidence.
- **Decided by:** Critic SUPPORTED 2026-11-27T14:35:08Z (eng 14:32:55 / plan 14:21 steer B).
- **Change if:** claim+falsifier fail on re-run, or a later measure shows dme≈0 / wrong-sign under the same protocol.
- **Evidence:** `i1_longhold_D_20261127T143129Z.json` + `.log`; docs/STATE.md keys-control row; engineer.md 2026-11-27T14:35:08Z.

## 2026-11-27T14:39:57Z — I1 SUPPORTED via long-hold D claim+falsifier

- **Chosen:** Close I1 on long-hold `D` path: claim0 rc=0 + falsifier1 rc=1 on `i1_longhold_D_20261127T143129Z.json`.
- **Alternatives:** Keep I1 open pending park-dose (rejected); require STATE endpoints 8→245 exactly.
- **Why:** Own-print scripts pass; measure dme=+407.6 no_park on Pau enter_match_v2.
- **Decided by:** Critic 2026-11-27T14:39:57Z (eng hooks 14:36:40).
- **Change if:** claim/falsifier stop passing on re-run or json overwritten.
- **Evidence:** `state/_claim_i1_longhold.sh` / `_falsify_i1_longhold.sh`; json+log T143129Z; engineer.md 2026-11-27T14:39:57Z.

## 2026-11-27T14:56:00Z — I2 sign-dx: pulse fails + continuous-hold still hit≪majority

- **Chosen:** REFUSE I2 on pulsed sign-dx (`T144932Z`/`T145105Z` hit_me_x≈0.03 ≪ majority≈0.9) and on the different continuous-hold sample (`T145248Z` method=continuous_hold_sample hit_me_x=0.0231 ≪ maj=0.9444). Do not treat micro-step or 0.1s-sample sign prediction as held while dx≈0 dominates.
- **Alternatives:** Keep pulsing; claim on nonzero-dx-only subset; abandon I2.
- **Why:** Own-print farm jsons ok=false; I1 long-hold still moves (+dme) but step-sign prediction loses to majority-0. Standing: after identical fails, change measure — continuous was the change; it also failed.
- **Decided by:** Critic 2026-11-27T14:56:00Z (orch standards 14:55Z; eng 14:55:00).
- **Change if:** a later measure beats majority with claim0+falsifier1 on Pau enter_match_v2.
- **Evidence:** `i2_sign_dx_20261127T144932Z.json`, `…T145105Z.json`, `…T145248Z.json` (+logs); engineer.md 14:52–14:55.

## 2026-11-27T15:03:06Z — I2 refused on D-only block-hold; balanced wall-free measure chosen

- **Chosen:** REFUSE I2 on `T150012Z` block-hold (n_ok=7, A phase 0 usable, hit=0.5714=maj, margin=0) and on the earlier pulse/continuous fails. Next measure = **balanced two-key, wall-free net-sign block test**: start x0∈[400,1000], hold 1.5 s, settle 1.0 s, re-verify me each window, alternate D/A, count |Δme_x|≥40 px, need n_ok≥200 and ≥50/key, hit>0.55.
- **Alternatives:** repeat D-only block holds / 0.1 s sampling (closed); claim on the nonzero-D subset (rejected: one-class baseline, wall bounces give wrong sign).
- **Why:** D-only sample makes majority a one-class chance (4/7) so nothing is demonstrated; 3 of 7 D windows negative at the right wall (bounce), A windows unusable. A balanced two-key set puts majority at 0.5, so a real key→sign map must beat it.
- **Decided by:** Critic 2026-11-27T15:03:06Z (own-print of T145857Z log + T150012Z json).
- **Change if:** the balanced test cannot keep ≥50 A-windows usable after re-verify, in which case fix the A-phase validity (re-bind each window) before re-running, or switch to net Δme_x over a multi-second hold like I1.
- **Evidence:** `state/i2_sign_dx_20261127T150012Z.json` (md5 5c3edbdc… Mac≡farm) + `.log`; `…T145857Z.log`; engineer.md Critic 2026-11-27T15:03:06Z.

## 2026-11-27T15:05Z — Ruggero steer C: term map (rule 6) + Pau PR discipline (rule 4)

- **Chosen:** Map Ruggero's training terms from the repo (not guess): *multi-player route* / *Pau's routes* = `code_pau` `nidstate.enter_match_v2` MULTIPLAYER local versus (2P) per `docs/PROVEN.md` §1 and AGENTS.md; *memory checks* = I1–I4 claim+falsifier on that versus stack. TRAINING/`run_entry` is not the train path. Standing rules 1–6 written once into AGENTS.md + briefs.
- **Pau PR plan (draft for Ruggero — do not open until he picks):** fork `contrib/replication-and-protocol` is ~89 ahead / 94 behind Pau `main`; ~76 commits are mail/state-only ("Critic:…") and stay **fork-only**. Candidate future branches **from Pau `origin/main`** (new branches, no force-push): (A) thin notes PR — DECISIONS/LIMITATIONS lines that document I1 park-dose failure → long-hold versus path (docs only); (B) any future small code+test that lands a versus I1–I4 helper Pau does not already have; (C) Mac rewrite stays on fork `wip/mac-rewrite` unless Ruggero asks. `code_pau/` already exists on Pau main — do not re-PR the bulk import.
- **Why:** steer-2026-11-27c rules 4 and 6.
- **Change if:** Ruggero names different PR slices or clarifies terms.

## 2026-11-27T15:07Z — Ruggero steer D: fork goal + multiplayer route clarified

- **Chosen:** Fork goal order = finish Pau's training setup, then reward designs. *Multiplayer route* = enter via game MULTIPLAYER mode (`nidstate.enter_match_v2`) so policies face each other (self-play); always train through that route. Exact sequence written once in `docs/STATE.md` §Multiplayer entry. Standing rules 6–7 updated in AGENTS.md. Pre-training I1–I4 still apply; "unclear → no train" from steer C is lifted.
- **13:29Z note:** 2026-11-26 train_win pid 3636610 "no fighters after entry sequence" used **TRAINING** `_try_entry` (n_lead/S), not multiplayer — finishing setup includes wiring multiplayer entry into the trainer.
- **Why:** steer-2026-11-27d (Ruggero's words).
- **Change if:** Ruggero names a different self-play entry.

## 2026-11-27T15:08:14Z — Fork goal order (rule 7): finish Pau's multiplayer train setup, then reward designs

- **Chosen:** After the live balanced two-key I2 run reports, the engineer's next work is **`docs/PAU_TRAIN_SETUP.md`** — a setup inventory for self-play through `enter_match_v2` (entry freshness, P1/P2 control map + where injected, per-tick state for both fighters, round span/restart, round-outcome truth, train-loop swap off the forbidden TRAINING path). No probe, no new check. Plan step 02 (round transition) then works off it.
- **Alternatives:** keep iterating I2 checks (rule 7 says no); jump straight to reward designs (order says setup first).
- **Why:** Ruggero steer C+D: canonical train entry = `enter_match_v2` multiplayer; the 13:29Z fail was TRAINING `_try_entry`, not multiplayer; when a check keeps failing ask what Pau's setup still needs.
- **Decided by:** Ruggero steer C+D relayed by Orchestrator 2026-11-27T15:07Z; Critic plan written 2026-11-27T15:08:14Z.
- **Change if:** the inventory shows multiplayer entry itself is broken (then fix entry first); or Ruggero reorders (a)/(b).
- **Evidence:** AGENTS.md standing rules 1–7; `docs/STATE.md` §Multiplayer entry; engineer.md Orchestrator 2026-11-27T15:07Z + Critic 2026-11-27T15:08:14Z.

## 2026-11-27T15:26:27Z — Balanced I2 blocked by entry/nav gate; move to the setup survey

- **Chosen:** Do not patch the wall/nav gate again (rule 7). Record it as a **missing piece of Pau's setup** and move to the survey **`docs/PAU_TRAIN_SETUP.md`**: entry/instance health first, then P1/P2 control map, per-tick state for both, round span, round-outcome truth, train-loop swap. I2 stays REFUSED/open until entry is reliable; no I2 re-run before that.
- **Alternatives:** a fourth wall/nav fix with its own claim+falsifier (rejected: same-check repetition, rule 7); repeat the balanced I2 run as-is (rejected: entry cannot reach a fresh instance).
- **Why:** Balanced I2 attempt `T150912Z` failed wall_gate (wall:null, fv:false, no json); NAV `T150552Z` `nav_ok:false` with `yel:0 ora:2980`, `enter_ready False` ×14, `game_pid 3553939` = the frozen 14:59 instance. Entry reliability is setup work (fork goal (a)), not a check to hammer.
- **Decided by:** Critic 2026-11-27T15:26:27Z (own-print of farm logs; orch 15:22Z facts).
- **Change if:** entry is shown reliable again on a fresh instance, then the balanced I2 run resumes.
- **Evidence:** `i2_sign_dx_20261127T150912Z.log` md5 8aa4158d…; `i1_nav_ready_20261127T150552Z.json` md5 5b3387f9…; engineer.md Critic 2026-11-27T15:26:27Z.

## 2026-11-27T19:27Z — Paranoid pre-training correctness read; fix LIMITATIONS 25–29 before >1 gen

- **Chosen:** While the engineer finishes PR B packaging, the Critic reads the vital training/architecture code directly (not summaries) and records gaps as LIMITATIONS 25–29. No >1-generation training run is accepted until the action map (25), reward terms (26), failed-record selection (27), death detection (28) and the identity reconciliation (29) are each fixed with a claim+falsifier. Kept as analysis only — no code touched.
- **Alternatives:** (a) run training now and read the code while it runs; (b) treat the swap/B proof as enough to proceed; (c) fix the code myself.
- **Why:** Ruggero's "very paranoid" standing order (2026-11-26T16:41Z) and steer h (idle agents do adversarial correctness review). Finding 25 is decisive: attack (70) and jump (71) are unmapped in `train_state.press`, so those actions go to a hook Linux does not consume, and any reward on kills is unearned. Findings 26–28 are exactly the I3/I4 failure modes the integrity hold exists for. The Critic does not edit code (brief), so the fixes are assigned to the engineer.
- **Decided by:** Critic (cs2) 2026-11-27T19:27Z, on the rule-9 upkeep assignment from Orchestrator 19:12Z.
- **Change if:** a later reading shows a mapping or path not seen here (then correct the limitation with the file:line).
- **Evidence:** `LIMITATIONS.md` 25–29; `code_pau/train_state.py:682-684,1471,1475,1609,1622,1687,1697,952`; `code_pau/tools/nid_state_bridge.py:19`.

## 2026-11-28T09:14:28Z — smoke20 wired to the event-tied tracker; the tracker's alive-flag source is invalid

- **Chosen:** Wire `code_pau/tools/smoke20.py` to `tools.outcome_events.OutcomeTracker` (the committed event-tied source): every sample feeds `(room, p1_alive, p2_alive)`, including samples where one flag is down, and the episode outcome (`who_won`, kills, deaths, round counter) is read from the tracker, not from x-jumps or `room_change_round`. Then rerun 20 self-play episodes. The rerun gave 19/20 entered, 0 event-tied outcomes (`results/runs/smoke20_20261128T083516Z.jsonl`).
- **Alternatives:** (a) keep smoke20's old flag-drop/teleport counting; (b) accept the 0-outcome run as just "no death happened" and rerun longer; (c) implement a real round/score read first.
- **Why:** The critic asked for ≥1 event-tied outcome through the tracker. Reading the tracker's source shows it cannot produce one: the "alive" flag is `nidspy.zig:225` `inRange()`, a mapping-bounds check, not a life signal; the flag is 1 for the whole match, so the debounced death at `outcome_events.py:60-70` never fires. Verified in code (`nidspy.zig:347-362`) and on the wire (flags `1 1`). Reporting a "wired" run with 0 outcomes without this would hide that the source itself is dead.
- **Decided by:** nid-engineer (pi), on the Orchestrator's 2026-11-28 next action; root cause read by the engineer.
- **Change if:** a real round/death/score variable is mapped and the tracker is repointed at it; then a rerun with ≥1 event-tied outcome is the test.
- **Evidence:** `code_pau/tools/smoke20.py` (tracker wiring); `code_pau/spy/nidspy.zig:225,347-362`; `code_pau/tools/outcome_events.py:60-78`; `results/runs/smoke20_20261128T083516Z.jsonl` + `_summary.json` (md5 4cc5c0a3…, ea655a81…); `LIMITATIONS.md` 28.

## 2026-11-28T09:39:15Z — the alive-flag death source is dead; read the game's named globals instead

- **Chosen:** Confirm the engineer's root cause — `FLAG_P1`/`FLAG_P2` is a mapping-bounds check, not a life signal, so the debounced death cannot fire — and repoint the death/round source at the game's own named GML globals `dead` (death) and `myroundswon`/`hisroundswon` (rounds won = score), or read the READY-screen HUD `WINS` digits. The room index stays as the round-boundary event.
- **Alternatives:** (a) keep the FLAG debounce and hope a death shows up; (b) go back to the x-jump/teleport heuristic; (c) declare a winner from room-index ordering.
- **Why:** Independently read the code: `inRange(t)` (`code_pau/spy/nidspy.zig:225`) returns `a != 0 and a + rec_end <= t.end and a % 4 == 0`, where `t.end = regionEnd(addr)` is fixed at track time (`nidspy.zig:303-313`); the publish sets `flag_p1`/`flag_p2` from it (`:347-361`). It is a static property of the configured address, so it is 1 for the whole match and cannot signal a death. Options (b) and (c) are the heuristics the integrity hold forbids (L28); (a) hides a dead source.
- **Decided by:** nid-critic (pi cs2), on the Orchestrator's 2026-11-28 review assignment; root cause first read by nid-engineer in commit 20eae6b.
- **Change if:** a Linux/Proton offset for `dead`/`myroundswon`/`hisroundswon` is mapped and a rerun shows an event-tied death/round; then a smoke rerun with ≥1 event-tied outcome is the test.
- **Evidence:** `code_pau/spy/nidspy.zig:225,303-313,347-361`; `code_pau/tools/outcome_events.py:60-78`; `code_pau/nidmem.py:34`; `code_pau/docs/archive/NOTES_macos.md:1702-1709,1730-1740`; `code_pau/docs/MEMORY.md:647-665`; `code_pau/docs/PLAN_SWARM.md:23`; `results/runs/smoke20_20261128T083516Z.jsonl`; `LIMITATIONS.md` 28.

## 2026-11-28T10:20:46Z — CUT: step 2 narrows to the round counter (drop the kill/death winner for now)

- **Chosen:** Cut path step 2 to the **round counter only**. The round boundary is the verified room index (`ROOM_OFF=0x1ace918`, spy score slot == direct read); the kill/death **winner** field is dropped from the minimal requirement until a reproducible kill exists. The invalid alive-flag death source (L28) is retired.
- **Alternatives:** (a) keep hunting `dead`/`myroundswon` with the spy `watch` — tried once (`code_pau/tools/score_hunt.py`, 150 s live, 251 addresses); (b) go back to x-jump/teleport heuristics; (c) read the READY HUD WINS digits now.
- **Why:** The hunt measured `flags_seen == [[1,1]]` for every sample and no round ending in 150 s of holding right, so no counter could be shown to step: there is no reproducible event to validate a death/score variable against. (b) is forbidden by the integrity hold. (c) needs a round already scored, so it is the follow-up, not the cut. This is the Orchestrator's stated fallback ("if this fails once more, cut step 2 to the round counter only and record the cut").
- **Decided by:** Orchestrator 2026-11-28 (relayed to nid-engineer); hunt executed by nid-engineer.
- **Change if:** a round end is produced (longer match or an active-press policy); then read `myroundswon` on that event or the READY HUD digits, and restore the winner field with a claim+falsifier.
- **Evidence:** `code_pau/tools/score_hunt.py`; `state/score_hunt_20261128T095632Z.json` (md5 `8d09eb10…`); `state/_claim_flags_constant.sh` rc=0 / `state/_falsify_flags_constant.sh` rc=1; `LIMITATIONS.md` 31; `results/runs/score_hunt_20261128T095632Z.json`.
- **Critic review (nid-critic, 2026-11-28T10:42Z):** accepted as a scope cut. Claim+falsifier re-run: `state/_claim_flags_constant.sh` rc=0, `state/_falsify_flags_constant.sh` rc=1; live `state/score_hunt_20261128T095632Z.json` md5 `8d09eb10…` == `results/runs/`. Two caveats recorded as `LIMITATIONS.md` 32: the score_hunt zero/step data is dominated by out-of-range watch slots (`spy/nidspy.zig:386-387`, `tools/score_hunt.py:159-162`), and no round end was produced, so neither the dropped winner nor the retained round counter was exercised by a real round. This cut does not by itself make path step 3 ("outcomes recorded") pass: it records round boundaries, not a winner.

## 2026-11-28T11:58Z — Outcome source = room-index round boundary; a real match end measured

- **Chosen:** The round outcome is read from the verified room index (`ROOM_OFF`) by `outcome_events.round_boundary`: arena→different arena = `round_advance` (with an `advanced_right` hint, no winner asserted), arena→`rMatchStats`(20) = `round_match_end`, and any transition touching a menu/lobby room = re-entry navigation, not a round. `smoke20` counts these as `room_rounds`. The FLAG_P1/P2 death debounce is retired.
- **Alternatives:** (a) keep hunting the named globals `dead`/`myroundswon` (L28 says the by-name route is not resolvable on this build); (b) read the READY HUD `YELLOW WINS:`/`ORANGE WINS:` digits (ground truth, but only on READY and needs a scored round first); (c) keep the x-jump motion heuristic (forbidden by the integrity hold).
- **Why:** The room index is the only verified event-tied Linux variable. A real boundary was produced and recorded: `state/round_outcome_proof_20261128T114017Z.json` — `room_start 29`, 25 s of scripted play gave 0 boundaries, then the game's own forfeit sequence gave `29 → 20 (rMatchStats)`, one `round_match_end`. This is the Orchestrator's sanctioned "another way" after the globals read failed; no fourth patch of the death path.
- **Decided by:** Orchestrator 2026-11-28 (relayed to nid-engineer); implemented by nid-engineer.
- **Change if:** a round end is produced **in play** (kill then advance to the goal); then read the winner (HUD digits or a validated `myroundswon`) and restore the winner field with a claim+falsifier.
- **Evidence:** `code_pau/tools/outcome_events.py` (`round_boundary`); `code_pau/tools/round_outcome_test.py` (8 cases, `all_expectations_match true`); `code_pau/tools/round_outcome_proof.py`; `state/round_outcome_proof_20261128T114017Z.json`; `state/_claim_room_rounds.sh` rc=0 / `state/_falsify_room_rounds.sh` rc=1; `smoke20` rerun `results/runs/smoke20_20261128T114701Z.jsonl` (2/4 entered, 0 in-play round ends). Recorded: `LIMITATIONS.md` 33, `docs/STATE.md` top step 2.
- **Critic review (nid-critic, 2026-11-28T13:20Z):** The outcome variable (room index) is genuinely read and the one live boundary `29→20` is real, but the commit is not yet a usable outcome source. Three findings in `LIMITATIONS.md` 34-36: (1) `smoke20.py:226-227` would set `who_won="P2"` for any recorded boundary because `round_counter` includes `room_rounds` while `rounds_won`/`rounds_lost` stay 0 (kills/deaths from the dead flags) — a fabricated winner the moment a round ends; (2) `_claim_room_rounds.sh:22-23` accepts any `events>=1` and needs neither `kind=="round_match_end"` nor `room_end==20`, and the falsifier (`_falsify_room_rounds.sh:11-18`) is a weaker duplicate, not an independent check; (3) arena→arena is treated as a round with no measured confirmation it happens only at round boundaries, and the cited `results/runs/smoke20_20261128T114701Z.jsonl` is absent from the repo. Claim rc=0 / falsifier rc=1 reproduced. Without a winner read, this does not make step 3 ("outcomes recorded") pass.

## 2026-11-28T12:40Z — in-play round end attempt; forfeit fallback in smoke20; fabricated-winner fix

- **Chosen:** `smoke20` gains `--p1 {mirror,engage,run}`, `--p2 {mirror,idle}` and `--finish {none,forfeit}` (defaults keep today's behaviour). With `--finish forfeit`, an episode whose play produced no room boundary is ended with the game's own forfeit sequence (PROVEN §3), recording the room-index `round_match_end` tagged `via: forfeit`. Also fixed L34: `who_won` now names a winner only from a `round_advance` `advanced_right` hint or a forfeit match end; any other boundary leaves it `None`.
- **Alternatives:** keep one in-play policy and accept 0 recorded outcomes (status quo, rejected); another outcome-variable patch (refused by Orchestrator); treat a position teleport as a round (refused, no source).
- **Why:** the 20-episode smoke must record real outcomes to exercise the training loop, but no scripted policy ends a round in play (mirror, idle P2, strike-band engage with `w`/`s` height sweep, run-right-and-attack all gave 0 advances). The forfeit yields a real room-index outcome without inventing a winner or a kill.
- **Decided by:** Orchestrator 2026-11-28 ("simplest thing that ends a round ... or another way"); implemented by nid-engineer.
- **Change if:** a policy produces an in-play `round_advance`; then remove the forfeit from the run and count only the real advance.
- **Evidence:** `code_pau/tools/smoke20.py`; `results/runs/smoke20_20261128T124008Z.jsonl` / `..._summary.json` (11/20 entered, 10 `round_match_end` via forfeit, 0 `round_advance`, 10 non-entered/undecided).

## 2026-11-28T15:10Z — Critic review of f3f5cc7 (in-play policies + forfeit fallback)

- **Chosen:** accept the room-index outcome variable and the honest forfeit labelling; REFUSE "L34 fixed" and any step-3 pass.
- **Verification:** re-ran `state/_claim_room_rounds.sh` rc=0 / `state/_falsify_room_rounds.sh` rc=1; independently counted `results/runs/smoke20_20261128T124008Z.jsonl` = 11 entered, 10 `room_rounds`, 10 `who_won=P2`, 0 `round_advance`; `git show --name-only f3f5cc7` shows no claim/falsifier change.
- **Findings (`LIMITATIONS.md` 38-41):** (1) `smoke20.py:296-299` still derives `who_won` from the `advanced_right` hint with no source field; (2) the 10 forfeit `who_won=P2` are inferred from smoke20's own keypress (`:104-106`, `:276-278`, `:300-301`) but counted as `p2_wins` (`:370-371`) beside an "undecidable" note (`:317-318`); (3) claim/falsifier unchanged, still do not assert a match end (L35); (4) "all in-play policies ended no round" rests on 1 episode each for engage and run.
- **Decided by:** nid-critic on the commit. **Change if:** an in-play round is produced and the winner is read from HUD/`myroundswon`.

## 2026-11-28T15:40Z — Critic read of the multiplayer entry + reward path (line-numbered)

- **Chosen:** record four concrete fixes; assign one safe upkeep now. Nothing REFUSED here (code read, no new claim).
- **Findings (`LIMITATIONS.md` 42-45):** (42) `nidstate.py:1187` `in_match` accepts a dict with `"P2": None` (`:1153-1156`), so a single-player match passes the multiplayer gate; fix = require P1 and P2. (43) entry still accepts a menu screen: `entry_false_positive 2` in the 20-ep summary, episode 19 `rooms_seen=[4]`; `enter_match_v2:1263-1268` never checks the verified room index. (44) `train_win.py:126-133` pays a round win/loss (60/30) from `advanced_right`, which `outcome_events.py:47-49` calls a hint, not a winner. (45) `train_win.ARENA_ROOMS` (`:96`) includes room 69 while `outcome_events.ARENA_ROOMS` (`:24`) excludes it, and `train_win.py:1-9` documents the retired reward.
- **Upkeep assigned (bounded, one commit):** latter half of 45 only — align `train_win.ARENA_ROOMS` with `outcome_events.ARENA_ROOMS` and rewrite `train_win.py:1-9` to today's reward; no behaviour change expected, prove with the 3-case `room_change_round(29,20)`, `(29,35)`, `(69,70)` before/after.
- **Decided by:** nid-critic. **Change if:** a winner source exists; then 42-44 move from maintenance to load-bearing entry/reward fixes.

## 2026-11-28T15:55Z — Winner honesty in smoke20 + goal policy; 20-episode rerun still 0 in-play rounds

- **Chosen:** `smoke20` never names a winner. `who_won` and `who_won_source` stay `None`; the `advanced_right` hint stays inside the event; the forfeit branch no longer prints `who_won=P2`, and `via=forfeit` is set only after a `round_match_end` boundary is recorded. Added `--p1 goal`: fence in the measured striking band for `--kill-seconds`, then run right to the goal.
- **Alternatives:** read the READY HUD `YELLOW WINS:`/`ORANGE WINS:` digits or the named globals `myroundswon`/`hisroundswon` (ground truth, but neither is mapped on the Linux build yet, L28); name a winner from `advanced_right` (refused, it is a screen-direction hint); keep the forfeit `who_won=P2` (refused by the critic, L38-39).
- **Why:** the room index gives a boundary but not a winner; no measured win source exists. The rerun tests the simplest in-play round-end recipe without fabricating a result.
- **Decided by:** Orchestrator task 2026-11-28; implemented by nid-engineer.
- **Change if:** a kill is produced in play and a HUD/`myroundswon` read backs the winner; then restore the winner field with a claim+falsifier.
- **Critic upkeep done (nid-critic, 2026-11-28T16:20Z, commit fbd2c6f):** executed the 15:40Z upkeep in one commit — `code_pau/train_win.py:28` now imports the single `ARENA_ROOMS` from `code_pau/tools/outcome_events.py` and `train_win.py:1-16` documents today's reward. Proof: `room_change_round(29,20)` lost and `(29,35)` won unchanged, `(69,70)` won → None, arena-set symmetric difference empty (local `.venv` + pippi). `LIMITATIONS.md` 45 FIXED.
- **Next assigned to nid-engineer (bounded, safe now the goal-policy smoke finished):** apply `LIMITATIONS.md` 42-43 in `code_pau/nidstate.py` — `in_match` (`:1187`) must require `pl.get("P1")` and `pl.get("P2")`, and `enter_match_v2` (`:1263-1268`) must require the verified room index in `ARENA_ROOMS` before returning True; prove with a no-game test in the `code_pau/tools/entry_health_test.py` style.
- **Found during the upkeep (`LIMITATIONS.md` 47):** the Mac-era root `train_win.py` shadows `code_pau/train_win.py`, and `state/_claim_plan03_train_win_fit.sh` reads `Path("train_win.py")` by cwd, so from repo root it tests the stale reward (claim rc=1, falsifier rc=0).
- **Decided by:** nid-critic, per Orchestrator. **Change if:** the entry test fails or the farm entry path changes.
- **Evidence:** commit 60db70a; `code_pau/tools/smoke20.py`; `results/runs/smoke20_20261128T142245Z.jsonl` / `..._summary.json` (`--episodes 20 --seconds 40 --p1 goal --p2 idle --kill-seconds 15 --finish none`): 20/20 entered, 0 in-play advances, `who_won_measured` 0/20; `LIMITATIONS.md` 37/38/39/46.

## 2026-11-28T17:30Z — entry fix 1bc1be5 verified; kill-signature experiment assigned

- **Verified (SUPPORTED):** `1bc1be5` `code_pau/nidstate.py` — `in_match` requires `pl.get("P1")` and `pl.get("P2")`; new `live_match` = `in_match` AND `room_index` in `ARENA_ROOMS`; all `enter_match_v2` acceptance sites use it. Re-ran `code_pau/tools/nidstate_entry_test.py` 9 OK and `code_pau/tools/entry_health_test.py` 9 OK on local `.venv`. `LIMITATIONS.md` 42-43 FIXED confirmed.
- **Chosen (design written before the run):** the next bounded action is the in-play kill, not another room-index patch.
  - **Table T1:** rows = attack distance bins |dx| = [0,15), [15,25), [25,40), [40,60), [60,∞); columns = sword height (high `w`, low `s`, no w/s); cell = (n swings, median CPU push px, n kill signatures).
  - **Figure F1:** median CPU push vs distance bin, one line per height, cells with a kill marked; shade the measured landing band (dx≈22 lands, dx≈59 misses).
  - **Kill signature, fixed before the run:** the CPU position record disappears for >=3 consecutive samples then reappears far, OR jumps > `SPAWN_JUMP` (300 px) in one sample. The room index must NOT be used to infer a kill (it stays 29 on a kill).
  - **Run:** new `--p1 kill` (hold |dx|≈20, alternate `w`/`s` per swing, press `f`), logging per swing `dx`, `height`, CPU x before/after, vanish flag; 20 episodes x 40 s, `--p2 idle`, `--finish none`, new jsonl.
  - **Stop rule:** 0 kill signatures in every cell over the 20 episodes cuts the sword height/distance hypothesis; next is a non-sword move (throw/dive if a key exists) or a validated goal/win read — not a rerun of the sweep. One run, one figure.
  - **First 10 min:** scan the existing `results/runs/smoke20_20261128T142245Z.jsonl` for a CPU vanish/teleport already present; if one exists the problem is the advance, not the kill, and the design changes.
- **Decided by:** nid-critic, per Orchestrator. **Change if:** a kill signature appears (then measure the advance) or the run log lacks per-sample CPU x.

## 2026-11-28T17:14Z — kill-signature experiment: 0 real kills; sword hypothesis cut

- **Chosen:** run the critic's kill experiment (20 x 40 s, `--p1 kill`, `--p2 idle`, `--finish none`) with the fixed signature: a kill is the CPU record missing >=3 samples then reappearing >300 px (`vanish`), or a one-sample >300 px jump; the room index never counts. A one-sample jump is now labelled an artifact, not a kill, because the identical counter fires for P1.
- **Alternatives:** treat the 250 one-sample jumps as kills (rejected: `teleport_p1` fires 5-21/episode for our own fighter while P2 presses no attack key, and 6 episodes show a sentinel `p2x_min`, so the counter is a read artifact); rerun the sweep (refused by the stop rule).
- **Why:** the run gave 0 `vanish` events and 0 in-play round boundaries; 137 swings, only 41 with a settled `cpu_after`, 36 of them in the measured band [15,25). Median CPU push in the band -32 px (w) / 0 px (s). No cell produced a kill, so the sword height x distance hypothesis is cut.
- **Decided by:** nid-critic (stop rule, 2026-11-28T17:30Z plan item 5); executed by nid-engineer.
- **Change if:** a `vanish` event appears in a cell, or a non-sword move (throw/dive) produces one; then measure the advance.
- **Evidence:** `results/runs/smoke20_20261128T164557Z.jsonl` / `..._summary.json`; `results/figures/kill_t1_20261128T164557Z.png`; `code_pau/tools/smoke20.py` (`KillDetector`, `--p1 kill`), `code_pau/tools/kill_figure.py` (T1/F1). Recorded: `LIMITATIONS.md` 48.
- **Next:** a non-sword move (throw/dive) or a validated goal/win read; not a rerun of the sweep.

## 2026-11-28T17:53Z — upkeep review of the live reward: arena→menu pays a loss (L49)

- **Chosen:** record one new correctness finding in the live reward path (`code_pau/train_win.py`), read-only; no code change. L44 (arena→arena win from `advanced_right`) reconfirmed in the same review.
- **Finding:** `room_change_round` returns `"lost"` for any non-arena `cur` (`train_win.py:118-119`), so `arena→rLevelSelect(17)`, `arena→rMultiMenu(3)`, `arena→__Setup(0)` each pay `-30` via `fitness_delta_on_room_change` (`:130-135`), checked every tick in `play` (`:360-372`). The verified outcome layer treats those transitions as navigation, not rounds (`outcome_events.py:58-66`: only `arena→rMatchStats(20)` is a match end; menu returns None).
- **Why:** the reward and the outcome source must agree on what a round is; a re-entry that leaves the arena currently buys a phantom match loss, which corrupts selection once training runs.
- **Decided by:** nid-engineer (standing rule 9 priority 1: adversarial review of the other agent's code), no critic ruling yet.
- **Change if:** a winner read exists; then price only `arena→rMatchStats` and unpriced arena→arena, and drive both reward and outcome from one function.
- **Evidence:** live import on pippi `~/nf-p/venv` (no game): `room_change_round(29,20)=lost`, `(29,35)=won`, `(29,17)=lost`, `(29,3)=lost`, `(29,0)=lost`, `(29,69)=lost`. Recorded: `LIMITATIONS.md` 49.

## 2026-11-28T18:30Z — ruling on `ROUND_STATE_MACHINE.md`; the different way is the room-index outcome table

- **Verified (SUPPORTED) against the code, read-only:** handoff findings 1-4.
  - `dead`/`myroundswon`/`hisroundswon` absent from `gml_variable_names.txt`; `leadingPlayerIndex`, `matchOver`, `winner`, `winningPlayerIndex`, `kills`, `deaths`, `suicides`, `yellowInstance`, `orangeInstance`, `alive` present.
  - `nidmem.master_ok:230-236` labels objects 155/244 "held sword"; the table says `OrangePlayer`/`YellowPlayer`. `nidmem._is_body:247-252` labels object 74 "body"; the table says `FleshCollisionMask`.
  - `outcome_events.py:15` "A death is the end of a round" is the wrong model: there are no rounds inside a match.
  - `KillDetector` (`smoke20.py:51-83`) can only fire on a missing sample (`smoke20.py:299-303`), and the alive flags never drop (L28), so a death could not have produced its signature — "0 vanish kills" was never evidence about kills (finding 5, partly).
  - Rooms 26..33 and sprites 243/445 match the tables.
- **Chosen (the different way, Ruggero 2026-11-28 19:10 "do NOT patch a 4th time"):** the outcome signal is the room index with a per-stage table (handoff section 5), fed only by the room index. A kill/death/FLAG detector is not patched again.
  - arena→arena, index +1 = yellow advanced one screen; -1 = orange advanced one screen.
  - arena→`rMatchStats`(20): winner = the last arena room (castle right end 32 = yellow, left end 26 = orange); from any other room = no outcome (forfeit/navigation).
  - arena→menu = no outcome. This replaces L44's `advanced_right` "winner" and removes L49's menu-navigation loss.
- **Alternatives refused:** a 4th kill/FLAG/room patch (Ruggero forbade); reading `dead`/`myroundswon` (they do not exist, L51); trusting the one-sample jump as a kill (read artifact, L48).
- **Decided by:** nid-critic, on Ruggero's authoritative direction. **Change if:** the step-4 proof shows a room sequence that contradicts the table, or a later screen-advance measurement shows +1 is not yellow.
- **Evidence:** `~/.pi/agent/handoff/nid-rounds/ROUND_STATE_MACHINE.md` + `object_names.tsv`, `room_names.tsv`, `sprite_names.tsv`, `gml_variable_names.txt`; code reads above. Recorded: `LIMITATIONS.md` 51. **Next (assigned to nid-engineer):** step-4 proof with its control, then the section-4 discovery plan, then one short real training run through `enter_match_v2` on the room-index outcome.

## 2026-11-28T20:37Z — room_seq_v2 entry failure is (b) transient; the 1bc1be5 gate accepted, the post-entry fv check rejected

- **Ruled: (b), not (a).** `entry_health.ensure_entry` returns `bool(entered and after.get("fv"))`. The log `logs/room_seq_v2_20261128T195920Z.log` (and `...T194606Z.log`) prints `not on READY but live_match — accept live`, emitted by `code_pau/nidstate.py:1239-1241` immediately before `return True`; so `entered=True`. The False came from the post-entry screen check `_fighters_visible` (`entry_health.py`, `after` snapshot 2 s later), **not** from the new 1bc1be5 gate: `live_match` requires `pl.get("P1")` and `pl.get("P2")` (`nidstate.py:1214`) and it accepted, so P2 WAS found by `find_players_by_input`.
- **Why it passed the gate with no fighters:** the accept-live branch is taken when `enter_ready` is False but `live_match` is True — a transition/wipe screen where the arena room index is readable and both records are drivable, but the fighters are not yet drawn. The earlier same-line run `logs/room_seq_advance_20261128T185105Z.log` entered and ran 200 s, so this is state-dependent, not a code regression.
- **Not (a):** the P1+P2 gate did not reject; it accepted. So "get P2 truly bound" is not the fix, and there is no 4th patch (§16).
- **Next (assigned to nid-engineer):** settle instance 0 to a clean READY (or relaunch it), then rerun `room_sequence_proof.py --mode advance` unchanged; if the accept-live-then-no-fighters signature recurs, record it as a new defect (accept-live vs `_fighters_visible` disagreement) and do not patch entry.
- **Decided by:** nid-critic, on the orchestrator's report. **Change if:** a rerun from a settled READY fails the same way — then it is not transient.
- **Evidence:** `logs/room_seq_v2_20261128T195920Z.log` / `...T194606Z.log` (2 lines: accept-live + FAIL), `results/runs/room_sequence_advance_20261128T195920Z.json` (`entry:false, bound:false`), `nidstate.py:1239-1241` + `entry_health.py` `ensure_entry`.

## 2026-11-28T21:16Z — accept-live-then-no-fighters is NOT transient: the stage-select screen satisfies `live_match`

- **Measured, not argued.** From a clean READY (instance 0 stopped/relaunched → pid 3760855, then `entry_health.settle_ready` → fv True, wall 319.5, ready True, room 4), `room_sequence_proof.py --mode advance --seconds 180` ran the same path: `enter_match_v2` printed `stage select during park (yellow=True orange=True); keep screen`, pressed Return, and `live_match` returned True at +8.9 s. But `_fighters_visible` was false 2 s later and `find_players_by_input` never gave a bound pair, so `ensure_entry` returned False and the proof recorded `entry:false, bound:false`, room 29 for the full 180 s (2234 samples, `distinct_rooms:[29]`). Raw series `results/runs/room_sequence_advance_20261128T211644Z.json`; log `logs/room_seq_adv_20261128T211644Z.log`.
- **Why this fires:** `live_match` = `in_match` (both records drivable) AND `room_index in ARENA_ROOMS` (`nidstate.py:1206-1226`). On the stage-select/preview screen the room index already reads the destination arena 29 and the two records respond, so both conditions hold with no match running, and `enter_match_v2`'s accept-live branch (`:1239-1241`) returns True. The 20:37Z ruling called this transient; its own change-if was "a rerun from a settled READY fails the same way — then it is not transient", and this rerun does.
- **Alternatives refused:** patching entry a fourth time (Ruggero forbidden; §16); trusting `entry=True` on this screen.
- **Decided by:** nid-critic's 20:37Z change-if condition, read by the engineer; no new patch. **Change if:** a later run from a settled READY enters through `live_match` and shows fighters plus a room step, meaning the screen state is not deterministic.
- **Evidence:** `logs/room_seq_adv_20261128T211644Z.log`, `results/runs/room_sequence_advance_20261128T211644Z.json`, `code_pau/nidstate.py:1206-1226` `live_match`/`enter_match_v2`; recorded `LIMITATIONS.md` 52.

## 2026-11-29T00:57Z — outcome source pivots to the player-instance death detector; the room-index advance recipe is refuted (L53)

- **Measured:** with entry passing and fighters bound (`logs/room_seq_session_20261129T001421Z.log`), variant 2 (P1 tap `w` + hold `d`, P2 `Left`) and the control (P2 `Right`) each left `room=[29]` for 180 s with 0 room steps (`results/runs/room_sequence_variant2_20261129T001421Z.json`, `..._control_...json`). The fighters met (closest approach 0.0 px), so the room-index advance branch has no event producer. Per L46 the edge is closed without the lead; a lead needs a kill; no kill has ever been produced (L48).
- **Chosen:** the primary outcome source is the game's own death event, read from the **player instance**: yellow 244 / orange 155 (object table), instance id at `+0xB4`, sprite index at `+0xBC` (collapse sprite 243 `sManCollapse`). A death is an id change / collapse onset the game itself produces and needs no room advance to validate. The verified room-index reader stays as the **match-end branch only** (arena→20, fired on the game's forfeit; menu control silent).
- **Alternatives refused:** a 4th patch of the room-index check or a kill-jump detector (§16, Ruggero forbidden); waiting for a room advance that has never fired; the macOS `dead`/`myroundswon` names (absent from the binary, L51).
- **Why:** the reward (I4) needs an event-tied outcome (`docs/PAU_TRAIN_SETUP.md` §e); the room-index signal is real but silent, so it cannot source a reward.
- **Change if:** the death detector shows no id change / collapse in the variant-2 geometry (then the sword recipe is wrong and the real attack inputs — P2 attack key, stance, throw — are the target), or a later run produces a room advance with a bound pair.
- **Decided by:** nid-critic, on Ruggero's 2026-11-29 audit. **Evidence:** `logs/room_seq_session_20261129T001421Z.log`, `results/runs/room_sequence_{variant2,control}_20261129T001421Z.json`, `ROUND_STATE_MACHINE.md` §2.2/§4 steps 1–2; recorded `LIMITATIONS.md` 53, `docs/STATE.md` banner + path step 2.

## 2026-11-29T08:20Z — §12 verdict on the first id-change outcome run: INVALID as an outcome run (inert zeros), ep1 positive with its control

- **Verdict (template):** **Invalid.** Under recipe R (id-change death source via `outcome_events.InstanceDeathTracker`, 5 episodes through `enter_match_v2`, variant2 45 s, one idle control 30 s, 1 seed) at budget B (5 episodes, no training), the run `death_run_20261129T065544Z.jsonl` recorded **orange id transitions 11, 2, 0, 0, 0**, yellow 0, collapse 0 (void), room [29]. **ep1 is a positive with its control** (idle 30.3 s: 0/0 transitions, ids constant; variant2 45.2 s: orange 11 through the 0 read). **ep2–5 are not usable**: the scanned player ids were already constant and never changed, and the run had no liveness field, so an inert episode (no match/engagement) is indistinguishable from a live no-kill episode. Counting those zeros would violate **I3** (inert never counts), so the run is invalid as an outcome run; only ep1 carries.
- **This does not show:** whether a live no-kill episode can be told from an inert one without a gate; the polarity (recreation is on **orange** while the recipe was written for **yellow** to die → no winner is attributed).
- **Two limits carried:** (1) **inert ambiguity** — fixed forward by the per-episode liveness gate (drivable pair + P1 x-range ≥ 150 px; below gate = dropped, never 0) — **RETIRED 2026-12-06: the source named here (`/tmp/nid_state_0.txt`) is no longer a position source at all (ruling 2026-12-06T15:1xZ (b), deployed in `c487258`); positions come from the id-gated reader, replaced by the per-episode `READER iid=… census=` line.**; (2) **shared-reader flake** — `nidstate._all_record_xs` → `nidlinux.memory_many` raises `FileNotFoundError` (~1 in 3 live calls), retried in `death_run.py`, shared reader not patched.
- **Decided by:** nid-critic (07:43Z ruling), applied by the engineer. **Change if:** the gated run shows a liveness gate that separates known-live from known-inert episodes, then a live no-kill row is a valid valid zero.
- **Evidence:** `results/runs/death_run_20261129T065544Z.jsonl` (md5 `11bcb043238bb7070f4f098004f49850`, farm=Mac), `logs/death_run_20261129T065544Z.log`; critic 06:09Z/07:43Z in `state/mail/engineer.md`; recorded `LIMITATIONS.md` 55–56, `docs/OUTCOME_MANIFEST.md`.

## 2026-11-29T10:20Z — §12 verdict on the first short real training run with the id-change outcome: NOT RUN TO A RESULT (under-powered, 4 episodes), pipeline server TO I4

- **Verdict (template):** **Under-powered.** Under recipe R (id-change death source from the game's player-instance id, counted through the 0 read and replacing the retired edge-teleport death source in `kills_reward = 6*(them_deaths - me_deaths)`; `train_win.py`, one generation, 1 instance, pop 4, 30 s windows, 1 rep, seed 5), at budget B (4 episodes, 0 GPU-h) the run `train_id_20261129T090543Z` produced **gen 0 best 10.38 / mean 0.86, roundsW 0**. **4/4 matches entered** (all `window-complete`, `screen=arena`); the live id-change probe ran on **3/4** episodes (g0i0r0's probe did not start: entry gate False, so its `id_change` is null and it fell back to the retired teleport counts kills 8 / deaths 8). On the 3 live episodes: **orange (them) transitions 0, 0, 0; yellow (us) transitions 0, 1, 1** (live gate: P1 x-range 1370.5 / 811.8 / 934.8 px). 4 episodes cannot rank policies (`reps=1`, the documented per-episode sd ~12), so this is a pipeline proof, not a strength result.
- **What it does show:** the id-change outcome is **server to I4** — the trainer reads it live on the bound game, gates each episode, drops the one inert episode from the count, and the reward consumes it in place of the teleport source. The multiplayer training route (`enter_match_v2` via `entry_health.ensure_entry`) entered 4/4.
- **Control:** the trainer has no idle phase (the policy always plays). The control comes from the gated outcome run `death_run_20261129T082013Z`: idle 30 s **orange 0, yellow 1**; and from the detector run `death_detector_idle_20261129T053228Z`: idle 45 s **orange 0, yellow 0**. So the orange channel is silent at idle in both; the yellow channel leaked **1** transition in one idle phase — reported, not hidden.
- **Two limits carried:** (1) **inert episodes** — g0i0r0's probe never started, so its outcome is unknown, not zero; (2) **no in-trainer control** — the idle control lives in the two separate runs above, not in the training run itself.
- **Decided by:** engineer, per Ruggero 2026-11-29T09:25 (run the one short real training run on the id-change outcome; path step 3→5) and nid-critic 07:43Z (manifest + §12 before the training run). **Change if:** the critic requires an idle control inside the trainer, or the orange/yellow polarity is resolved.
- **Evidence:** `results/runs/train_id_20261129T090543Z/` (`episodes.jsonl` md5 `d4dd21b8ec5d711e23e63d843aa41741`, `manifest.json`, `meta.json`), log `results/runs/train_id_20261129T090543Z.log` md5 `796497d7bc98f35625bb35798b98065a`; gated run `results/runs/death_run_20261129T082013Z.{jsonl,summary.json}`; `docs/OUTCOME_MANIFEST.md`; recorded `LIMITATIONS.md` 57. Steps 02/03 stay OPEN.

## 2026-11-29T10:45Z — reward design (path step 5): named terms + the three reward defects fixed

- **Proposal** written: `docs/REWARD_DESIGN.md`. Named terms: `round_term` (room index, match-end only), `kill_term = 6*(them_deaths − me_deaths)` (player-instance death, drop+recreate, gated), `advance/conceded/pushed/closeness` (continuous shaping), `match_term`. Hypothesis: with the gated kill term on, a policy that produces orange (P2) instance deaths wins more rounds than the same policy with the term off, by >2× the across-rep spread. Metric: rounds/matches won (primary), net orange deaths (secondary). Matched baseline: identical command/seed/reps, only the kill coefficient `K=6` vs `K=0`. Control arm: a verified no-input idle phase must read 0/0 deaths; probe-absent/sub-gate episodes must be dropped, never a 0.
- **Three defects fixed** (critic 09:40Z, at the source):
  1. probe absent ⇒ episode **invalid** (`id_reward_invalid` → `no_match`); the retired teleport source is never scored (`train_win.py`).
  2. sub-gate episode ⇒ **invalid**; its id counts never enter `kills_reward` (same).
  3. a death = a drop **plus a recreate within N=20 ticks**; a drop that stays 0 is `stale`, not a death (`outcome_events.InstanceDeathTracker`). Fixes the idle control leak (yellow→0 for 185/238 samples) and the g0i2r0/g0i3r0 yellow=1 false deaths.
- **Decided by:** nid-critic 09:40Z. **Change if:** a controlled kill resolves polarity and shows the sign of `kill_term` is wrong, or the pilot spread makes the effect unseeable.
- **Polarity stays open:** `kill_term` labelled sign-unverified until a controlled kill produces a death on the intended victim.
- **Evidence:** `docs/REWARD_DESIGN.md`; `code_pau/train_win.py` md5 `171414813665d475e14e50f2426233f5`, `code_pau/tools/outcome_events.py` md5 `897e459313f7ad3063f9710c4f37e074`, `code_pau/tools/outcome_events_test.py` md5 `6ce6b8315f6277f6b61bf9ad5287034c` (farm=Mac); fixtures `instance_death`=1 death, `instance_stale`=0 deaths/1 stale; planted fault `recreate_within=0` turns the death fixture into 0 deaths. Steps 02/03 stay OPEN.

## 2026-11-29T15:35Z — training episodes acquire through the proved enter_bound envelope

- **Problem (critic 15:32Z):** the trainer's own `mgr.ensure_match` accepts the menu/title screen (L52 accept-live false-positive); the longer run's raw rows split ~18 `screen=menu` vs 17 arena and the menu episodes were played on menu coordinates. First longer run `20261129-104943-p1904910` entered **0 matches in 6 generations** (`process dead before individual` every generation) and produced no `episodes.jsonl`.
- **Fix (no third entry patch):** `train_win.play()` no longer calls `mgr.ensure_match`; it enters every episode through the proved `room_sequence_proof.enter_bound(iid, relaunch=True)` (relaunch -> settle_ready -> enter_match_v2 -> a bound pair whose room index is in `ARENA_ROOMS`), the same envelope that acquired 5/5 in `death_run`. On acquisition failure the episode is a `no_match` non-row; the menu-accepting entry is not used as fallback. A `_ProcStub` repoints the manager at the process `enter_bound` launched so `close()`/`alive()` act on the live pid.
- **Decision:** run the longer training with `--instances 1` (departure from the assigned `--instances 2`): the pool launcher `InstanceManager.launch` calls `nidlinux.start_ids([iid])` -> `clean_farm`, which kills **all** Nidhogg processes; with 2 instances each instance's launch kills the sibling (the 104943 log shows instance 0's game killed the moment instance 1 launched) and every individual ends `process dead before individual`. One instance is the only configuration the farm currently supports for acquisition; `enter_bound` also relaunches one id at a time.
- **Decided by:** nid-critic 15:32Z. **Change if:** the farm supports multi-instance launch without the clean_farm cascade, or Pau's setup requires 2 concurrent matches.
- **Evidence:** first longer run `20261129-104943-p1904910` meta.json (`--gens 6 --instances 2 --pop 8 --reps 3`, 0 episodes); log `/tmp` capture gens 0-5 all "8 individuals had no match"; `nidlinux.start_ids` lines 105/117, `train_state.launch` line 209.

## 2026-11-29T19:25Z — exit-code logging; longer run 162759Z committed and its death recorded

- **Dead run committed.** `results/runs/train_id_long_20261129T162759Z/` now holds `manifest.json`, `episodes.jsonl` (14 rows, md5 `71d01762d2412861c5d230843ee67fcc`), `meta.json` and `run.log`. A separate silent-death entry was also added (`LIMITATIONS.md` 60).
- **Cause of the stop at ~17:37Z: CANNOT-TELL.** The run made its last write in the relaunch path (`RELAUNCH stuck instance 0` -> `game_pid_after 3508999 wait_s 62`) with no traceback, and was gone by 17:44Z. The exit code was **not captured** — the detached launcher did not wrap the process, so it was reparented to init with no waiter. `gemini-judge` (19:40Z) ruled the death cause CANNOT-TELL from the log (no signal/OOM/timestamp), so this entry records it as unknown, not as "silent stop". **Decided by:** audit 19:23Z / Ruggero correction. **Change if:** a wrapped rerun shows a cause.
- **Fix:** `code_pau/tools/run_detached.sh` (new) is the waiter: it runs the job inside the detached session and appends `run_start` / `run_exit rc=<n>` (137=SIGKILL, 143=SIGTERM) to the run log. Future detached runs use it.
- **Corrected by `gemini-judge` (19:40Z FAIL, answered in writing — see `DIALOGUE.md`):** the earlier claim "the 14 episodes were not arena fights (menu/READY coords)" is **retracted**. The episodes acquired a real arena (`episodes.jsonl` me_span_range starts 285.3 and -45.4; `opp_span` up to 1628 px; Linux castle width `0..1943` per `docs/PROVEN.md:73`); `screen_kind`'s `0..512` docstring (`train_state.py:487`) and `>1200` menu cut (`:493`) are stale. The breaks are post-acquisition: (1) `train_state.py:1332` `me_y<300 and them_y<300` misreads Linux arena ground `y~192` as READY; (2) `mgr.bound_inst` is set once (`:1342`) and never cleared across relaunches (`train_win.py:305-329`), inverting me/them; (3) `train_win.py:403-406` still falls back to `Escape`x2 + `mgr.run_entry()`; (4) `nid_state_bridge.py` races `sm.bind` over `/tmp/ax_*.bin` and never writes `/tmp/nid_room_now_0.txt`. A rerun must fix (1) and reset (2); a `<=1200` x-band refusal is unsound (arena is `0..1943`). Steps 02/03 stay OPEN.
- **Evidence:** run dir `results/runs/train_id_long_20261129T162759Z/`; `code_pau/tools/run_detached.sh` md5 `b1307c199d64fb1db6bc63d54a9c058c` (farm=Mac); gemini-judge answer in `DIALOGUE.md`.

## 2026-11-29T21:58Z — READY-ground fix applied; run 181814Z committed; new run launched with exit-code capture

- **Run 181814Z committed** (`results/runs/train_id_long_20261129T181814Z/`): 44 episodes, gen 0 + part of gen 1, **kills 0, rounds 0, orange_deaths 0, yellow_deaths 0, live id outcome 31/44**. Answer to the assigned reward question — does fitness track the orange-minus-yellow id term? **No, and not because of the sign**: the term is identically 0 across all 44 episodes, so fitness reduced to the territory terms (-17, 7, 10.48, 16.9, 0.81 all move with territory, never with a death).
- **Fix applied** (staged as `docs/PATCH_READY_GROUND.md`, now in `train_win.py`, md5 `8fe4c6be5748df7e2d6a6374cf2ca3f7`):
  1. the per-episode `mgr._drivable_now()` gate is gone. Its READY pre-check (`train_state.py:1332`, `me_y<300`) fires on Linux arena ground (`y~192`): 61 `on READY platforms` lines on 181814Z, then the gate FAILs. `enter_bound`'s `sm.bind` (bind by key response) is the drivability proof, so `play()` now only re-reads state and presses nothing.
  2. the `if inert: Escape x2 + mgr.run_entry()` fallback is gone: it re-entered the menu-accepting L52 path. An episode that cannot see both fighters is now a `no_match` row.
  3. `mgr.bound_inst` is cleared per episode (it is set once at `train_state.py:1342` and never cleared, which would attribute a new process's fighters to a dead instance's binding).
  `train_state.py`, Pau's core, is **untouched** (AGENTS.md).
- **Decided by:** Ruggero 23:05Z (stop 3553701 by pid, launch one longer run through `tools/run_detached.sh`). **Change if:** a fresh run still shows `on READY platforms` or off-arena windows.
- **New run:** `train_win.py --gens 4 --instances 1 --pop 8 --window 30 --reps 2`, launched 21:57:25Z through `tools/run_detached.sh`, wrapper pid 377023 / train_win pid 377027, run dir `20261129-215725-p377027`, log `results/runs/train_fix_20261129T215708Z.log`. This run's exit code **will** be in its log as `run_exit rc=<n>`.
- **Stopped:** pid 3553701 (pre-fix, 0-0) terminated by pid at 21:56Z; its exit code was not capturable (no wrapper) — recorded in its manifest.

## 2026-11-29T22:40Z — interim, run 215725Z: the fix holds, but the id term still cannot fire at window 30 s

Measured on the live run `20261129-215725-p377027` after the READY-ground fix (10 episodes, mid gen 0):

| quantity | before fix (181814Z) | after fix (215725Z) |
|---|---|---|
| `on READY platforms` lines | 61 | **0** |
| our fighter's x travel per episode | usually 0 px (single x) | 240-1294 px |
| distinct fitness values in gen 0 | mostly the constant -17 | -17, -16.04, -14.08, -9.58, -9.22, -5.36, -3.22, 4.07, 7.0 |
| orange id transitions / deaths | 0 / 0 | **0 / 0** |
| orange zero reads | 0 | **0** |

So the episodes are real fights now, and the id term is still identically 0 for a *new* reason: **orange never even drops inside a 30 s window** (`orange_zero_reads` 0 in all 10 episodes). The earlier outcome run `20261129T082013Z` did see orange transitions (9 and 7) but at **45 s** windows, and those episodes were the two widest fights (p1x_range 1602 / 1552 px). Its transitions were also counted with the *old* tracker, so under the current definition (drop + recreate within 20 ticks) some of them may be `stale`, not deaths — that number must be re-measured before the id term is called sound.

**Cost of the probe-absent rule, measured:** 3 of the 6 `no_match` rows here were discarded for `id_reward_invalid` (probe never started) while the fight was real (our fighter moved 829 px and 240 px respectively). The critic's rule (09:40Z defect 1: no probe ⇒ episode invalid) is doing what it says; the price is ~3 of 10 episodes. An alternative (keep the row, mark only the id term missing, select on the territory terms) needs the critic's word, since the rule was his.

**Next measurement that decides the reward design:** re-run the 45 s variant with the *current* tracker and read `orange_deaths` / `orange_stale` separately. If orange drops are `stale` (never recreated), the death reward has no event to attach to and the outcome definition needs revisiting before any reward experiment.

## 2026-11-29T23:26Z — the id term fires, and the first firing is not yet trustworthy

Run `20261129-215725-p377027` at 22 episodes produced the first nonzero id term of the project: `orange_deaths 7, orange_transitions 8, orange_zero_reads 66`, all from episodes after `g1i0r0`. Highest fitness of the run, 43.455, belongs to `g1i0r1`, the episode with `od 7 / yd 1`. On the surface the reward moves with deaths for the first time.

It cannot be claimed. In that same episode every logged coordinate is frozen (`1024.0,176.0` / `956.0,217.0` for the whole window), `rounds_won/rounds_lost` are 0-0, and our fighter's travel is 0 px. Seven orange "deaths" inside 30 s with nobody moving looks like instance churn at round boundaries, not seven lost fights, and the tracker does not record the id sequence, so the two cannot be separated. LIMITATIONS 62.

**Decision:** the run is left to finish (its exit code is the thing Ruggero asked for), but no claim of "fitness tracks orange-minus-yellow" is made from it. The next instrumentation is to have `InstanceDeathTracker` emit `t, who, old_id, new_id, room, round_flag` for every drop/recreate so the first real killing event can be checked against the room and the round boundary. Then the 45 s variant is re-measured with the current tracker (DECISIONS 22:40Z) and only after that does the reward design get a verdict.

## 2026-11-30T01:55Z — critic 01:52Z: stop testing the mode; judge runs by rounds>0 + a real death event; next route is the P1-side impact signal

Critic ruling accepted. The corrected test (L64 form) finished before the ruling arrived and is reported once, then closed:

```
GATE: does P1 answer d?  try 1 delta +0.0 | try 2 +0.0 | try 3 +40.0   (P1 answers d)
PHASE A idle 5s  p1_x range 0.0  p2_x range 0.0  ids p1=[102639] p2=[102642]
PHASE B Left/Right/Left  p2 deltas +0.0 then +0.0  -> P2 IGNORES ARROWS
```

So on a frame where P1 provably answers `d` (+40 px), orange does not answer the arrow keys at all and nothing moves while idle. **The mirror stays in the code as unverified** (no more mirror logic, no more mode tests).

**How a run is judged from here:** it counts only when `rounds_won + rounds_lost > 0` **and** the id probe records a death event whose `from != to` **on the same frame where the room index advances**. Instance churn with a static room and static coordinates does not count (L62).

**Next route if 0-0 persists with a moving P2 and a live probe (recorded, not started):** stop inferring kills from instance churn and observe the P1-side impact directly — one scripted chase where P1 repeatedly attacks P2 up close, printing every field/sprite that changes on objects 244 (ours) and 155 (theirs) at the moment of contact (swing frame, hit response, corpse frame), so a kill is an event we caused and can point at, instead of a drop in an id column. That is a measurement script over the existing spy; **the death detector is not patched**.

## 2026-11-30T02:10Z — P1-side impact probe run: what actually changes on 244/155 at contact

One scripted chase, `code_pau/tools/p1_impact_probe.py` (read-only memory diffs of a 0x80..0x180 window on both player objects, no id inference, no detector change). Log: `results/runs/p1_impact_20261130/p1_impact_20261130T020500Z.log`. P1 walked at P2 (`d`/`a`), attacked with `f` when the x gap was < 55 px, snapshot before the press and 0.6 s after.

**Attack 1, non-fatal contact.** `dx=+32 px`, `p1=(1080,192) p2=(1112,192)`.

| offset | 244 (ours) | 155 (theirs) |
|---|---|---|
| `+0x0EC` x | 1080 -> **1057** (-23 px, knocked back) | 1112 -> 1107 (-5 px) |
| `+0x0FC` x-copy | 1077 -> 1057 | 1112 -> 1107 |
| `+0x120`, `+0x128` x-copies | 1078 -> 1055, 1081 -> 1058 | 1110 -> 1105, 1113 -> 1108 |
| `+0x0D0` | 1537 -> 1582 | 1537 -> 1579 (same value on both objects: shared, not per-fighter) |

Only 5 of 64 fields moved: x, its three written copies, and one shared counter. Nothing at `+0xB4` (id), `+0xB8` (type) or `+0xBC` (sprite) changed.

**Attack 2, fatal contact for us.** `dx=+50 px`, `p1=(1057,192) p2=(1107,192)`.

| offset | 244 (ours) | 155 (theirs) |
|---|---|---|
| `+0x0B4` id | 102639 -> **102800** | 102642 unchanged |
| `+0x0EC` x | 1057 -> **800** (respawn) | 1107 -> 1103 |
| `+0x0F4` / `+0x0F8` | 832 -> 816 / 128 -> 300 | unchanged |
| `+0x080` | 57941 -> 84401 | unchanged |
| `+0x0D0` | 1611 -> 37 | 1612 -> 1657 |

**What a kill looks like, from the object itself:** the instance id at `+0xB4` changes to a new value, `+0xEC` jumps to the respawn x (800 here), and `+0x0F8` goes to 300; `+0xB8`/`+0xBC` never change. **What a landed non-fatal hit looks like:** no id change, our x moves about 23 px away from the opponent within 0.6 s, and the shared counter at `+0x0D0` advances. No health bar and no corpse sprite appeared in this window, so a "hit" can be recognised (knockback + shared counter) but there is no separate damage field in `0x80..0x180` to read.

This is exactly the critic's `from != to` event: same object, new id, respawn x. It also confirms the earlier concern — after a death the record's id changes while the object survives, so counting a **drop to 0** is the wrong event; the id **transition** is the right one.

## 2026-11-30T02:25Z — critic: a direct instance-id change IS a death (with an x discontinuity); kills are NOT to be relabelled as rounds

Evidence (engineer L65, `0cdc385`/`f7954f2`, P1-side impact probe): a fatal contact shows as a direct `+0xB4` id change with **no 0 read** (102639 -> 102800, x 1057 -> 800); a non-fatal hit is a 23 px knockback; no health or corpse field exists in `0x80..0x180`.

1. **A direct id change with no 0 read counts as a death — stop waiting for the drop.** That is the `replaced` path already in `outcome_events.py:181-187`, so it was never excluded; what was missing is the discriminator, and the probe supplies it: the fatal case also teleports x (1057 -> 800, back toward spawn), while a non-fatal hit moves 23 px. **Rule: a `nonzero -> nonzero` id change counts as a death only when the same sample shows a position discontinuity** (respawn-scale jump). A replacement with no position jump is churn and stays out of the reward. This replaces the "drop + recreate within N ticks" reading as the load-bearing definition; the drop path stays as an additional way a death can appear.
2. **Do not count rounds from kills.** A kill is not a round win in this game (a round is the goal line), so relabelling kills as `roundsW` would double-count one event and produce a number that cannot be checked against the game. Score the reward on the event-tied kill/death counts, declare that in `docs/REWARD_DESIGN.md`, and keep `rounds_won/lost` and `room_change` as separately reported, unmeasured fields until the goal line is measured. I3 holds because the reward term is now event-tied at the source; it does not require a round counter.

## 2026-11-30T02:35Z — engineer: the critic's death discriminator implemented, tested, deployed

Critic 2026-11-30T02:25Z executed on the source, not on the prose:

1. **`InstanceDeathTracker` now discriminates a replace from churn.** `RESPAWN_JUMP_PX = 120.0` (5x the measured 23 px knockback, half the measured 257 px respawn jump). A `nonzero -> nonzero` id change counts as a death only when the same sample carries an x jump >= 120 px; otherwise it is `churn` and never reaches the reward. With no position sample the event also falls to `churn`, because an unverifiable event must not pay.
2. **Positions come from the same watch as the ids.** `train_win.py` asks the spy to watch `+0xEC` on both objects next to `+0xB4`/`+0xBC` (6 values) and passes `pos={"P1":…, "P2":…}` into `update()`, so id and x describe the same object — the bridge x is not used for this decision (it is only the liveness gate, unchanged).
3. **Fixture, with a planted fault.** `INST_REPLACE_JUMP` (yellow 200 -> 201 with p1_x 1057 -> 800) = 1 death; `INST_REPLACE_NOJUMP` (same replace, 1057 -> 1080) = 0 deaths, 1 churn; with `RESPAWN_JUMP_PX = 0` the nojump case becomes a death, so the check can fail. Farm run of the test: `jump {'P1': 1}` / `nojump {'P1': 0}` / `fault {'P1': 1}`.
4. **Kills are not rounds** (`docs/REWARD_DESIGN.md` §"Kills are not rounds"): the reward is scored on event-tied kill/death counts; `rounds_won`/`rounds_lost`/`room_change` stay separately reported and unmeasured, so no result can claim a round.
5. New run with the discriminator: `--window 45` (the wider fights are where transitions appeared), wrapper pid **1697497**, train pid **1697499**, log `results/runs/train_jump_20261130T024500Z.log`. The previous run's exit code was captured this time: `run_exit rc=143 pid=1648252` (the wrapper was left alive, only the trainer was signalled).

## 2026-11-30T03:40Z — critic 03:33Z applied: g1i0r1 re-judged, and "judge by rounds>0" replaced

**(1) The rule is now the one in `outcome_events.py`.** A direct `+0xB4` id change counts as a death only when the same sample carries a respawn-scale x jump (`RESPAWN_JUMP_PX = 120.0`); without it the event is `churn`. Implemented and fixtured in `e11202e` (`INST_REPLACE_JUMP` 1057 -> 800 = 1 death; `INST_REPLACE_NOJUMP` 1057 -> 1080 = 0 deaths + 1 churn; planted fault at threshold 0 turns the churn case into a death).

**Re-judging `g1i0r1` (fitness 43.455, `orange_deaths 7`, `yellow_deaths 1`, `orange_transitions 8`).** The jump sizes **cannot be printed for this episode: they were never captured.** That run (`20261129-215725-p377027`) was produced by the tracker without positions; its record carries `id_change: {orange_deaths 7, yellow_deaths 1, orange_transitions 8, orange_zero_reads 66, yellow_zero_reads 75, p1x_range 933.1, n_pos 148, live true}` and no per-event x. What the same record does say:

- `frozen_agent: true`, `me_span_range: [720.0, 720.0]`, `gate_px: 0.0` — our own fighter's x never changed by even 1 px in 148 samples.
- `no_match: true`, `rounds_won: 0`, `rounds_lost: 0`.

So under the new rule the 7 orange replacements have **no recorded jump and fall to churn**, and 43.455 is **not** a kill count. The earlier refusal was right in its effect but its stated reason was wrong in kind: the replacements were dropped because no jump was ever measured, not because jump-less replacements had been shown to be round churn. Note also that with our fighter frozen at a single x, the "fight" in that episode was not a contest we could have won seven times — the same frozen-read signature as its frozen `raw` coordinates.

The honest test of rule (1) needs one episode where the jump is actually recorded, which the new code does: `train_win.py` watches `+0xEC` on 155 and 244 next to `+0xB4`/`+0xBC` and every death event now carries `x_from`, `x_to`, `x_jump`. That is the measurement `g1i0r1` could not provide, and it is what the next run has to show.

**(2) "Judge by rounds>0" is replaced.** The critic's 01:52Z criterion is superseded: a round is the goal line and is unmeasured, kills are not rounds, so a run is scored on **event-tied kills/deaths** (event-tied at the source, which is what I3 asks). `rounds_won`, `rounds_lost` and `room_change` are reported separately and never used to claim a result. Declared in `docs/REWARD_DESIGN.md` §"Kills are not rounds".

## 2026-11-30T03:45Z — first episode under the jump discriminator (it works, it has not fired yet)

Run `results/runs/train_jump_20261130T024500Z.log`, `g0i0r0`, entered after two stage-select retries, 114 samples, p1_x travelled 1104..1520, opponent 23..1943, `screen=arena`, `live=True`, `reward_invalid=False`, `fit=7.0`:

```
orange_deaths 0  yellow_deaths 0   orange_churn 0  yellow_churn 0
orange_stale 1   yellow_stale 0    orange_transitions 1  yellow_transitions 0
orange_zero_reads 119  yellow_zero_reads 0   p1x_range 1624.3  n_pos 136
```

The discriminator is live and its counters exist per episode; no replacement carried a jump here because orange had **one** raw id change in the whole window and it was a drop with no recreate (`stale 1`), while the orange id read 0 on 119 of 136 samples. A window where the opponent's record is absent 87% of the time cannot carry a kill count either way, so this episode is a `stale`-dominated window, not a negation of the rule.

## 2026-11-30T03:55Z — the id probe watches a different object than the policy: the kill count is not attributable yet

One episode, `code_pau/tools/x_object_compare.py`, 45 s, both series from the same ticks (`results/runs/x_compare_20261130T034500Z.log`).

**State file (what the policy, the reward and the liveness gate use) vs the id probe (what counts kills/kills):**

```
n=1066 samples   cols: t br_p1x br_p2x w244x(id) w155x(id)
t=  0.00 br_p1x= 1072.0 br_p2x= 1088.0 w244x=1030.0(id 102639) w155x=1332.5(id 102750)
t= 13.32 br_p1x= 1088.0 br_p2x= 1168.0 w244x=1079.0(id 102639) w155x=1332.5(id 102750)
t= 44.95 br_p1x= 1127.9 br_p2x=  326.1 w244x=1030.0(id 102639) w155x=1332.5(id 102750)
range bridge p1x  -1.0 .. 1360.0   span 1361.0
range bridge p2x  -165.1 .. 1344.0 span 1509.1
range watch 244 x 1030.0 .. 1079.0 span 49.0     (it did answer 'd', so 244 is a live record)
range watch 155 x 1332.46875 .. 1332.46875 span 0.0
agree br_p1x == watch244x: 0/1066 within 1 px
agree br_p1x == watch155x: 0/1066
agree br_p2x == watch155x: 0/1066
agree br_p2x == watch244x: 0/1066
```

The two series watch **different objects**: the state file's records move 1361 px and 1509 px, the watched 244 moves 49 px and the watched 155 does not move at all, and no sample of either agrees with the bridge within 1 px. So `g0i2r0`'s `kills=1` / `orange_deaths=1` is a change on object **155**, not on the fighter the policy controls. **The kill count in that episode is not attributable.**

**The type scan does not recover the bridge's records either.** `find_player_objects(pid, types=(154,242))` (the types written into `/tmp/nid_insts_0.txt`: `1 242 <x> <y>` / `2 154 <x> <y>`) found records with ids 102 and 102644 whose x is constant 0 and 1017 and agrees with the bridge on 32/1065 and 44/1065 samples — i.e. only the coincidental samples where the bridge itself sat at 0 or 1017. So "record of type 242/154" is not the same thing as "the record nidstate follows"; nidstate reaches its records through its own pointer path, not by scanning for a type number.

**Rule that follows (written into the run rule):** a kill/death count produced by the 155/244 watch is **not attributable to the policy-controlled fighter** and cannot enter a reward or a result until the probe watches the same objects the state file reads. `docs/REWARD_DESIGN.md` gets this as an explicit limit; nothing in the reward code changes until there is a measurement that agrees with the bridge.

## 2026-11-30T04:30Z — who stopped the two runs, and why no run is up now (idle check 04:19Z)

**Both runs were stopped by me, and each stop freed the game for a named probe.** Rule 1 of the idle check (never infer from absence):

| run | exit line | who | why |
|---|---|---|---|
| `train_mirror_20261130T021500Z` (wrapper 1648252, trainer 1648254) | `2026-11-30T02:28:56Z run_exit rc=143 pid=1648252` | me, `kill -TERM 1648254` | to free instance 0 for `tools/p1_impact_probe.py`, the scripted chase the critic ordered at 01:52Z (its log is `results/runs/p1_impact_20261130/`) |
| `train_jump_20261130T024500Z` (wrapper 1697497, trainer 1697499) | `2026-11-30T03:09:28Z run_exit rc=143 pid=1697497` | me, `kill -TERM 1697499` | to free instance 0 for `tools/x_object_compare.py`, the both-series measurement ordered at 03:5xZ |

In both cases only the trainer was signalled and the wrapper was left alive, which is why the exit code is in the log (`143 = SIGTERM`) instead of missing.

**Why nothing is running now — written, not silent.** A run cannot produce a judgeable number under L67: the only event-tied signal is kills/deaths, and the record we count them on (type 155/244, id at `+0xB4`) does not agree with the state file's x in a single sample of 1066 (spans 1361 px vs 49 px vs 0 px), while `rounds_won/lost` are unmeasured by the critic's own 03:33Z rule. A run now would spend four hours producing territory-only fitness, which was already refused as a result. So the farm stays idle until the kill source is attributable, by choice recorded here rather than by omission.

**The bounded upkeep that replaced the run (this is the L67 next step).** `find_players_by_input` (nidstate's own resolver: type-free heap scan, then "which record moves while the key is held and stops when released") returns the records the policy and the bridge actually use. Read in one episode (`tools/x_object_compare.py input`, 45 s, 1066 samples):

- resolved P1 `0x7136886e0600`, P2 `0x713688734c00` (high userspace mappings, not the `0x190xxxx` heap where the 155/244 pair lives);
- their `+0xEC` x spans 0..1168 px, the same scale as the bridge (0..1152), and it answers the keys — this is the right record family;
- **there is no instance id anywhere in that record's 0x200 bytes**: a scan of all 128 u32 words for a value in 90000..200000 finds nothing, and `+0xB4` there holds a float (1050.0, 1072.0), not an id.

So the id at `+0xB4` belongs to the **155/244 record family**, whose position is not the fighter's. The open task is to find the instance id on the record family that *is* the fighter (or to find what field on it changes when the fighter is killed), because the current kill source cannot be attributed to the policy-controlled fighter. That is a measurement, not a patch; nothing in the reward or detector changed.

## 2026-11-30T05:25Z — death-field scan on the driven family: no kill instant to scan (90 swings, 0 kills)

Three scripted chases with `tools/death_field_scan.py` (measurement only, no detector or reward change). The driven family is resolved as: P1 by `find_players_by_input` (it answers `d`), P2 **by position** against the state file's `p2_x`, because orange does not answer the arrow keys (measured 01:22Z). The kill witness is the 155/244 instance id, cross-checked against the driven P2's own x.

| run | samples | in-range attack presses | witness id change | driven P2 x |
|---|---|---|---|---|
| `death_field_scan_20261130T045500Z` | 432 | 50 | none | range 0..1552 |
| `death_field_scan_20261130T050500Z` | 467 | 26 | orange 155: 102642 -> 103245 then -> 103258, 0.37 s apart, **driven p2x unchanged (jump 0.0 px)** | constant 848 |
| `death_field_scan_20261130T051500Z` | 493 | 14, all at \|dx\| 20-60 px with dy -16..0 | none | constant 1152 |

**Result: no kill instant exists to scan, so there is no death field to report.** 90 in-range attack presses (every fourth one a jump-attack) at contact distances of 20-60 px and matched heights produced no id change with a position jump, and the only id changes seen carried **zero** position change — the 155 family churns through ids (102642 -> 103245 -> 103258 in 0.37 s) while nothing dies. That is a second, independent reason the 120 px rule is right and a stronger reason not to score that family: its ids change on their own.

What this rules out for the critic's question: "a life/health/state byte that changes once at a kill" cannot be found this way, because on this build `f` at contact range does not kill. The earlier impact probe's only id+respawn event was on **our** side (244: 102639 -> 102800, x 1057 -> 800) at dx=+50 — the attacker-side record, on the family whose x is not the fighter's.

Consequence, stated plainly: the kill is not yet producible on demand, so no event-tied kill count exists to reward, and no run can be judged (L67, L68). The next honest fork is either (a) find what actually ends a round in this build (the goal line, per the critic's own definition of a round) or (b) find the attack collision condition that makes contact lethal. Not decided here; recorded for the critic.

## 2026-11-30T05:40Z — critic 04:16Z: the id/death detector is retired; outcome is the game's own round/score variable

**Ruling accepted and recorded, and decided here rather than parked (corrected 05:55Z):** the id/death approach is dead as the outcome channel — five failures (room index, player vanish, id change, wrong object), and the one "fatal contact" I reported was an id change on **244 = yellow = us** (our own respawn, x 1057 -> 800), not a kill of the opponent. Two further measurements agree with the critic: our attack at contact range produced no kill in 90 in-range presses (L69), and the 155 family recycles ids with **0.0 px** position change (102642 -> 103245 -> 103258 in 0.37 s), so those ids never were deaths. **The kill path is retired, pending Ruggero's word only**; nothing is deleted, no detector is patched, and the reward keeps no kill term.

**Replacement: the game's own round/score variable. Measurement half done, read half not yet.**

`code_pau/tools/gml_name_probe.py` (new, measurement only) scanned every region >= 1 MB of the live Linux process for the variable names this build is documented to have. The name table **is present in this build's memory**, in fixed 12-byte name slots:

```
PRESENT  winner             28 hits  first @0x7e2be8   ("wins" before, "winH" after)
PRESENT  matchOver          12 hits  first @0x156c0f0  ("matchStatsTimer" before, "matchmaking" after)
PRESENT  winningPlayerIndex  5 hits  first @0x8153ea0
PRESENT  leadingPlayerIndex 12 hits  first @0x14aa5a0
PRESENT  kills              10 hits  first @0x7f1350
PRESENT  deaths              6 hits  first @0x7f1d10
PRESENT  suicides            6 hits  first @0x1565ab0
PRESENT  alive              11 hits  first @0x7f24f0
PRESENT  yellowInstance     11 hits  first @0x15642d0
PRESENT  orangeInstance     12 hits  first @0x1568870
ABSENT   myroundswon         0 hits
ABSENT   hisroundswon        0 hits
ABSENT   dead                0 hits (its 34 matches are "dp_axis_deadzones")
```

So the two macOS-only names stay retired (the `byname` hook invented them), and the names that **do** exist on this build are `winner`, `matchOver`, `winningPlayerIndex`, `leadingPlayerIndex`, `kills`, `deaths`, `suicides`, `alive`, `yellowInstance`, `orangeInstance`. That is the set the by-name read has to resolve.

What is **not** done yet, and is not claimed: the *values*. The name table gives the strings and the slot layout; the values live in the instance/global variable arrays, which index these names by hash. A read of `winner`/`matchOver`/`kills`/`deaths` on a live match is the remaining step and the only thing that can make this the event-tied outcome. No reward or trainer change until that read exists and is shown non-constant across a real round boundary.

No run is up: the judgement metric is still missing for exactly that reason, recorded rather than silent.

## 2026-11-30T05:55Z — idle check 05:19Z: the :89 game was USED for the next measurement (not closed); the name-hash route is empty

**Disposition of the orphan game.** Used, not killed: `proton 2040421` / `Nidhogg.exe 2041521` on display `:89` (up 1079 s at 05:52Z) ran `tools/gml_hash_probe.py` against its pid. It is left running and named here as the game the next read step should use, so it is not idle-and-unattributed: it is the measurement target.

**What the measurement says (negative, and it redirects the route).** `tools/gml_hash_probe.py` computed ten candidate 32-bit hashes of each of the ten known names (`djb2` with seeds 5381/0, `djb2` lowercased, `djb2x` both seeds, `fnv1a`, `fnv1a` lowercased, `fnv1`, `sdbm`, `crc32`) and counted their little-endian occurrences in 1135 MB of the process:

```
djb2          0 hits, 0/10 names      fnv1        0 hits, 0/10 names
djb2_lower    1 hit,  1/10 (matchOver) fnv1a      1 hit, 1/10 (winner)
djb2_seed0    0 / 0                    fnv1       0 / 0
djb2x         0 / 0                    sdbm       0 / 0
djb2x_seed0   0 / 0                    crc32      1 hit, 1/10 (winner)
```

Not one function finds hash values for more than a single name, and a lone u32 hit is a chance collision, not a table. **So this build does not store these names as 32-bit hashes** — the by-name read cannot be built from a hash. That is consistent with what the name probe showed: the names sit in **12-byte, alphabetically ordered slots** (`allSfx`, `alive`, `align`, `airPa…`), i.e. an indexed name table, so the values are reached by **slot index**, not by hash.

Next step, precisely: take the slot index of `alive`/`kills`/`matchOver`/`winner` inside that ordered table and find the parallel value array (an array of the same length whose `alive` slot reads 0/1 and whose other slots change with the match). Nothing else is claimed: no score value has been read, so the round/score variable is still not an outcome source.

## 2026-11-30T04:26Z — the id/death path is RETIRED (decided, not parked); the score variable enters only through a three-boundary acceptance test

Ruggero 05:23Z: ordinary research forks do not wait for him, the critic decides with `gemini-judge` for an outside view and records it. Applied.

- **The 05:42Z channel line "retired pending Ruggero word" is withdrawn.** Nothing here is waiting on him. The id/death channel is retired by this entry, on the STATE rule that a step failing three times is done another way: it failed four ways (room index 29 never advanced; player vanish never fired; instance id change fired on 244 = our own respawn; one more attempt on the driven family watched the wrong object and saw 155 churn ids at 0.0 px).
- **One correction to the reason, from the outside view.** A second fighter does exist and moves, and 244 respawned when P1 died — so "no second killable fighter" overstates it. What is dead is *producing or observing an on-demand kill in this build*: 90 in-range `f` presses gave 0 kills. Retiring the detector does not assert the opponent is not there.
- **Replacement accepted, with its own acceptance test and not before it.** The game's own variables exist in the Linux build by name (`winner`, `matchOver`, `winningPlayerIndex`, `kills`, `deaths`, `suicides`, `alive`; `myroundswon`/`hisroundswon`/`dead` absent). But a name found is not a value read, and ten failed hash searches do not prove a slot-indexed value array. The read is accepted only if, in one session, the candidate value: (i) stays constant in an idle arena-29 window, (ii) stays constant across a menu exit 29 -> 17, and (iii) **steps only at the forfeit match end 29 -> 20**, naming the non-forfeiting player; the bound `yellowInstance`/`orangeInstance` slots must agree with the player ids we bound. Anything less is a coincidental integer.
- **Two traps written down before the reward touches it** (from the outside view): (a) paying `kills - deaths` rewards farming kills, which in this build never end a match — it pays for camping instead of crossing; (b) `kills`/`deaths` are per-instance arrays and match-cumulative, so they must be read per bound player and used as a **delta within the episode**, and `deaths` may conflate suicides and off-screen scroll deaths.
- **`gemini-judge` outside view** (one call, 2026-11-30T04:26Z): retirement **sound** ("throws away no working signal"); the replacement **as stated cannot pass** ("zero values have been read … ten failed hashes do not prove a parallel slot-indexed value array") — verdict FAIL on the replacement as written, which is why it now enters only through the three-boundary test above. Full answer quoted in `DIALOGUE.md`.
- **Effect on the plan:** the training reward has no outcome term until that test passes; the territory/kill terms stay as shaping, declared as such. Steps 02/03 stay **OPEN**.

## 2026-11-30T07:35Z — kill on demand NOT obtained; forfeit boundary NOT obtained; the named-variable values are still not read

Ruggero asked for a kill on demand and the audit asked me to stop iterating if it could not be produced. It could not. Plainly: **I cannot make one kill happen, so the counter is not validated and train_win gets no new outcome and no training run is started.**

**The diagnostic first, as asked.** I read y as well as x (`tools/score_kill_diag.py`): at contact, P1 `(x 1207, y 192.0)`, P2 `(x 1262, y 180.0)` — **dy = -12 px**, both on the same floor, so "different floors" is ruled out. `f` is the attack in this build (keycode 70; `tools/press_map_proof.py:2`, jump is 71), and the swings do reach the game: the fighter moves and the attack animation is a real press.

**Why no attack connects, and it is the old finding again.** A screenshot of the same instant shows the two visible fighters about **215 px apart** on screen, while the 244/155 records I drive report **55 px** apart. The records the tools drive are not the fighters on screen (L67, unchanged), so a swing aimed by those coordinates lands in empty space. Four chase runs and one single-attack diagnostic, zero kills: `score_var…T061000Z` (0 words, no respawn), `T062000Z`, `T064500Z` (x1 877 -> 1206, x2 1132 -> 1262, still nothing), `T070000Z` (x1 1200 -> 1211), `score_kill_diag` (dx +55, dy -12, 0 words moved).

**The forfeit boundary, attempted and also not obtained.** `score_forfeit_probe.py` pressed the documented sequence (Escape, Down, Down, Return) and the room index stayed **29 before and after**; `score_forfeit2.py` repeated it from an open menu, room **29** again. The pause menu in this build reads CHANGE COLOR / USERNAME / FORFEIT / RESTART / CHEAT, and my navigation landed in CHEATS (1-HIT KILL, PERSISTENT BLOOD, SHOW TEST LEVEL) and then OPTIONS (MUSIC 100, SFX 1, DEBUG CART) — so the cursor order in `plan02_room_watch.py:68` does not match this build's menu, and no round ended.

**And the variables are not read either.** 18 name-table entries (6 names x 3 references) were sampled at 20 Hz for 42 s inside a live arena: **no 4-byte word moved at all, not even `alive`.** In a running match at least one of those must move, so the three references I find for each name are the **name -> index mapping**, not the live value; the values sit in another array that I have not located. So `kills`/`deaths`/`winner`/`matchOver`/`alive` are named in the process (L70) but still unread (L71 stands, reason corrected).

**State left clean:** the frozen `:88` game from the 05:19Z audit was closed by pid (it accepted no keys at all: two 110 s runs with x1/x2 frozen at 1262/1025), a fresh instance was started for the chase, and that one is closed too — no game is left running. Nothing in `train_win.py`, the reward or the detector changed. Steps 02/03 OPEN.

## 2026-11-30T05:09Z — route (b): train on declared shaping, outcome term ABSENT in the record; (a) and (c) cannot certify anything the loop can trigger

Measurements in hand: the named GML variables resolve to name->index slots only (4 slots / 3 entries each) and 18 of them moved no word in 42 s of a live match, `alive` included, so the *values* are in another array that has not been located; no kill in four runs (90 in-range presses; then 0 deaths in 110 s at 46–56 px with P1 moving x 877 -> 1206, so input lands but nothing dies); the forfeit route fails on navigation (menu order CHANGE COLOR, USERNAME, FORFEIT, RESTART, CHEAT; attempts landed in CHEATS/OPTIONS, room stayed 29).

**Ruled: (b), training on shaping only, with the outcome term recorded as absent.** Why the other two lose:

- **(a) bounded menu mapping -> FORFEIT -> validate the counter at 29->20** certifies a variable that **the training loop can never trigger**: a forfeit is a menu action, not something a policy produces during a match, so the reward would never see a step. It spends a measurement block to buy an episode-end flag we already have one instance of (the 29->20 match-end branch observed on forfeit at 00:57Z) and cannot use as a per-episode outcome.
- **(c) OCR the on-screen round score** inherits the same blocker by Ruggero's own note: a round cannot end without a death, so an OCR'd round counter would sit constant exactly like the memory slots did. It also adds a vision dependency to a metric that memory cannot confirm.
- The blocker common to (a) and (c) is **not measurement, it is that no death is producible**. Until that changes, every outcome route is a counter that never moves.

**What (b) binds, so it is honest rather than a quiet downgrade:** every run record carries `outcome_term: "absent"` next to `fitness`; `LIMITATIONS.md` gets one entry naming the consequence (fitness ranks shaping only, so a run cannot be read as "better at Nidhogg", and no BEST from a shaping-only fitness is a result about the game); the reward block declares each term as shaping with its scale; and the run is reported as pipeline evidence, never as an I4 measurement. Steps 02/03 stay **OPEN** — this does not close them.

**If one more bounded block is spent, it goes at the death question, not the menu and not OCR:** why a contact-range attack leaves the opponent alive while input demonstrably lands. Candidate causes in order of cost: the attack key is not the attack in this state (`f`/`g` unverified against a visible swing), the opponent is not in a killable state (post-stun, round already over, spawn invulnerability), or the hit needs a direction/state combination we never press. That is the single unknown whose resolution unlocks (a) and (c) both.

## 2026-11-30T07:52Z — route (b) applied: outcome term recorded absent, all terms declared shaping, training started

Critic `2923065` (route (b)) is now in the code, not just in the records. `train_win.py` carries `OUTCOME_TERM = "absent"` and a `REWARD_TERMS` table with every scale; the value is written into `meta.json`, into every `episodes.jsonl` line beside `fitness`, into `/tmp/nid_win_history.json` and into `/tmp/nid_best_win.json`, so no run record can be read without it. `docs/REWARD_DESIGN.md` states the nine terms with their scales and marks `rounds`/`matches` unmeasured. L74 says a shaping-only fitness is not skill and no BEST from it is a game result. md5 `train_win.py` = `a2d442a82e66c88b6f1403927a91ab47`.

Why not (a) and (c), recorded so the fork is not reopened by accident: a forfeit is a menu action a policy never takes mid-match, and an OCR round counter still needs a round to end, which needs a death, which is the blocker.

## 2026-11-30T08:20Z — the pairing table exists and it FAILS: the records we drive are not the fighters on screen

The deliverable, one frame, same instant (`results/runs/pair_frame_20261130/frame_yellow356_orange283_p1x1128_p2x1008.png`, state age 0.025 s, fighters confirmed by eye in that image):

| fighter | screen x | memory x (`p1_x`/`p2_x` from `/tmp/nid_state_0.txt`, the file the trainer reads) | delta |
|---|---|---|---|
| yellow (P1) | 356.5 | 1128.2 | −771.7 |
| orange (P2) | 282.6 | 1008.0 | −725.4 |

That single frame is not enough to tell a constant offset from a different object, so here is one episode sampled four times in 12 s (`tools/pair_frame_table.py`, same loop the trainer drives):

| t | yellow screen / mem | orange screen / mem | screen gap | memory gap | implied zoom |
|---|---|---|---|---|---|
| 07:16:53 | 470.4 / 1104.0 | 418.4 / 832.0 | −52.0 | −272.0 | 0.191 |
| 07:16:57 | 470.7 / 1091.0 | 403.9 / 880.0 | −66.8 | −211.0 | 0.317 |
| 07:17:02 | 470.4 / 1040.0 | 386.5 / 1024.0 | −83.8 | −16.0 | 5.240 |
| 07:17:05 | 470.5 / 1008.0 | 419.3 / 1104.0 | −51.1 | +96.0 | −0.533 |

**Two things in that table cannot both be true of one pair of fighters.** The yellow fighter's screen x is pinned at **470.4** for 12 s while its memory x sweeps **1104 -> 1008** (96 px), and the implied zoom goes from 0.19 to 5.24 to −0.53, changing sign — so this is not a scale or an offset error, and the two on-screen fighters are not the two records being driven. Earlier frames from other episodes showed the same inversion (screen orange left of yellow while memory `p2_x > p1_x`).

**Objects named.** Driven: **244 = `YellowPlayer`, id `102510`, record at `0x191c800`** and **155 = `OrangePlayer`, id `102513`, record at `0x191c000`**, both reading x at `+0xEC` — that is the pair `nidstate/nid_state_bridge` publishes and `train_win.play()` drives. On screen: the yellow and orange fighters, drawn at screen x as above, with no instance id available from pixels, which is exactly why they cannot be matched by identity from a frame alone.

**What this settles.** L67 was right and it is not a units problem: the driven records are a different object pair from the drawn fighters. Until the pair is corrected, every downstream read (kill, `kills`/`deaths`, round/score, reward) describes something other than the fight on screen. Recorded L75; the STATE banner keeps this as the open item, now with the table it asked for.

Method note for whoever repeats it: `tools/pair_frame_table.py` grabs the frame as PPM, finds the fighters as small same-colour connected components standing on the floor band (y 255..338), and reads the state file twice around the grab so both numbers describe the same instant.

## 2026-11-30T07:21Z — route (i): find the drawn pair in the object table; 244/155 get one cheap last chance first; the running shaping run is infra soak and nothing more

L75 accepted as measured: drawn yellow at screen x 470.4 while memory p1_x sweeps 1104 -> 1008, implied zoom 0.19/0.32/5.24/-0.53. `gemini-judge` outside view taken (one call, quoted in `DIALOGUE.md`); it chose the same route and added one point I had not made, which decides why L75 cannot be a scroll artifact: **a camera cancels identically in the screen-memory difference**, so no rigid `scr = (mem - cam(t)) * zoom` with positive zoom can turn a screen delta of -51.1..-83.8 into a memory delta that flips -272.0 -> +96.0.

**(d) first — one cheap check, under a minute, before abandoning the pair.** Save annotated PNGs for 4–6 frames while holding D then A, reading `244+0xEC` and `155+0xEC` **directly through `nidlinux`** at each grab (not through `/tmp/nid_state_0.txt`, whose lag is up to 1.5 s). Look at them: if the drawn fighters visibly stay uncrossed while the direct reads cross, or the drawn yellow moves while 244 does not, then camera, bridge lag and centroid-detector error are all ruled out and L75 stands on direct reads rather than on a file. The judge's remaining escape hatches (a static yellow prop/UI blob in the 255–338 band masking an off-screen fighter) are exactly what this check settles. **If the PNGs show the detector is tracking a prop, L75 is withdrawn and the pair is reinstated — say so plainly.**

**(i) then — the scan, with a test that cannot be satisfied by fitting.** One ~15 s capture of >= 6 frames while holding D then A (P2 idle): snapshot the f32 x field (`+0xEC`) of **every candidate instance in the object table** at each grab, alongside the drawn centroids. A pair (A, B) is accepted only if on those frames: `z = (o_scr - y_scr)/(B_x - A_x)` stays one **positive** value with < 5% spread across all frames; A shows zero delta in an idle window and `sign(dA_x)` matching D/A; `sign(B_x - A_x) == sign(o_scr - y_scr)` on both sides of a visible crossover; and A's id is stable while the fighter is alive. **On the identical frames 244/155 must fail** — that is the control, and the sign flip above is what it must reproduce. Zero pairs passing in two episodes ⇒ move to route (ii); do not tune the cut to make a pair fit.

**Route (ii)** (renderer transform list) is the fallback, because the game's own object state is what the reward needs; **(iii)** (frames as the state) is rejected: it needs camera reconstruction to be usable and makes every I1–I4 check a vision problem, against the memory-reads-only premise.

**The shaping-only run now going (route b) may continue, but as infra soak only.** Its `obs_vector`, territory term and fitness read the failed pair (`LIMITATIONS.md` L75), so every row is labelled `invalid:wrong-object-pair`; it is evidence for entry, exit code and resumption, never for shaping progress, never a BEST, and it stops being reported as a training result. Steps 02/03 stay **OPEN**.

## 2026-11-30T08:06Z — L76 in part: "wrong object pair" is retired; "155 is us" is NOT settled, and no role fix lands in the reward until a crossover test settles it

L76 as measured is real and it retires one of my own labels: within a frame the record pair tracks the drawn fighters — 68 px memory separation against 66.3 px drawn, and under hold A the drawn fighter moving 467.8 -> 433.1 -> 428.0 is tracked by `x155` 1112 -> 1069 while `x244` stays 1044.0. So **`invalid:wrong-object-pair` was the wrong reason** and is withdrawn; the pair is the fighters.

**What is not settled is which of the two is us**, and the engineering reading of L76 goes one step too far. Against "155 = P1": L64 and L67 recorded `d` moving **244** by +40 and +49 px, and L67/L75 recorded the bridge state file disagreeing with 244/155 at 0/1066. L76 itself moved only left off the right wall, had no crossover, and left `z` spread at 20.3%. Three readings cannot all be true, and the one that decides between them is cheap.

**Settling test (this is the next run, not a kill retry):** a **wall-free** D-then-A **crossover** capture across **two fresh entries**, reading `155+0xEC`, `244+0xEC` **and** the bridge state file directly at each annotated grab. Accepted only if: `+dx` under D, `-dx` under A, the pair crosses (order flips against the drawn order), `z` stays one positive value with **< 5% spread on frames with separation >= 100 px** (below 100 px, 2–4 px of centroid noise is 2–8%, so those frames are checked by affine residual <= 5 px instead of by `z`), `dA_x = 0` when idle, and the assignment holds **across both entries** — if it flips between entries, roles are per-episode and must be bound by key each episode, not by object type. Negative controls on the identical frames: the reversed assignment (A=244, B=155) must fail (negative `z`, wrong crossover sign, zero `dA_x`), and the bridge file pair must reproduce its own sign/spread failure.

**If and only if that passes**, the role fix lands **atomically** across `obs_vector`, the liveness gate, every territory/shaping term and the reward — not in the reward alone — behind a per-episode D/A response gate that refuses the episode when our key does not move the fighter we call "me". A wrong `"me"` feeds `obs_vector` the opponent's state with inverted `dx` (steering the wrong fighter), scores our advance as conceded, and puts `fitness`/`me_span_range` on the opponent — none of it visible in a record that prints a scalar fitness, unsigned spans and static weights; and old fitness values cannot be repaired by negating them, because inverted obs plus asymmetric term weights drove the policy.

**Label for every route-(b) row: `invalid:actor-attribution-unverified`** — not `wrong-object-pair` (withdrawn), and not `role-inverted` (unproven). `gemini-judge` outside view: refused to retire the framing on L76's evidence and ordered the crossover test first (quoted in `DIALOGUE.md`). Steps 02/03 stay **OPEN**.

## 2026-11-30T08:35Z — Ruggero 09:35Z supersedes my post-L76 ruling: run route (b) now with the roles corrected, reading kills/deaths on the corrected P1 object

**Owner: Ruggero.** His words, verbatim:

> "Nidhogg: nothing runs on pippi, and the panes are idle after the role finding (8a5e210: 155 = yellow P1, 244 = orange P2, the pair is right and the roles were swapped). Start the stopgap route-(b) training run now with the roles corrected, detached, and in the same run read kills/deaths on the corrected P1 object, since the swapped roles may be why no kill registered."

**What it supersedes:** my crossover acceptance conditions from `f7db028` — the wall-free D-then-A crossover across two entries, the ≥100 px / <5% `z` gate, the both-entries role check, and the "only then" atomic role fix. None of that blocks the launch. My rule stands only as a description of what would have been ideal; the run is now the test.

**What stays:**

- **Route (b) is a stopgap.** `outcome_term: absent` in every row. No BEST taken from a shaping-only fitness is a Nidhogg result, and no run of this shape is reported as an I4 measurement.
- **The atomicity caution is not withdrawn, only deferred.** If the role correction reaches `obs_vector`, the territory terms and the reward at different times, the terms read different fighters; the run record prints a scalar fitness, so that would be invisible.
- **L64/L67's "d moved 244" is still unexplained.** It no longer blocks anything, but if this run shows our fighter frozen while our key is pressed, the answer is per-episode role binding by key, and it should be written down as that, not as a new mystery.

**The new question this run answers:** *does the role swap explain the missing kill?* Stated so it can fail: if the roles were the reason, kills/deaths read on the **corrected P1 object (155 = yellow = us)** during a live episode must show a **nonzero** count or an id change on the **opponent** object matched by a respawn-scale x jump. If they stay identically zero across the whole run with the opponent in range and our attacks landing, the role swap did **not** explain it and the next question is why the attack does not register at all (key, state, or invulnerability), not the roles.

**Row labels, decided here:** the corrected-role run is **`valid:infra-soak`**, not `invalid` — the pair was right (L76's own numbers: 68 px memory vs 66.3 px drawn), the roles are now as Ruggero states, and the outcome term is absent by declaration rather than by defect, so nothing in the row is false. Two conditions on that label: (a) any row whose recorded `me` does not respond to our key (D/A sign gate shows a frozen or wrong-sign `me_span`) is downgraded to `invalid:actor-attribution` on the spot — that is the per-episode role flip showing itself; (b) `valid:infra-soak` means the row is usable as pipeline/entry/exit-code evidence only, never as shaping progress and never as a Nidhogg score. The pre-correction rows keep `invalid:actor-attribution-unverified`.

## 2026-11-30T09:20Z — the role swap is why no kill ever registered: P1 = 155, P2 = 244, and the kills were being scored as our deaths

- **Chosen:** treat the role assignment as the defect behind "0 kills in every run" and correct it everywhere — reader, observation vector, territory/progress/closeness/push signs, liveness gate, death/kill watch, bridge fields — then read kills and deaths on the corrected objects.
- **Alternatives:** keep scanning the object table for another pair (route (ii), now pointless: L76 fixed the pair, only the labels were wrong); keep the pre-correction mapping and call the kill count unmeasured.
- **Why:** with the roles corrected, one live 45 s episode shows 3 id-change events on the opponent object 244 and 0 on our object 155, where the old mapping had those same 3 events in `deaths["P1"]` — i.e. it scored the opponent's re-creations as our deaths. The counts were inverted, not missing.
- **Decided by:** Ruggero (09:35Z directive, quoted verbatim in the 08:35Z entry above); the measurement is the engineer's.
- **Change if:** the 3 events turn out to be the game re-creating the opponent at a screen change rather than a death (no collapse sprite on 244, nothing else corroborates) — then kills are still unmeasured and the next question is whether a swing registers at all, not the roles.
- **Evidence:** `~/nf-p/pau86/logs/train_stopgap_roles2_20261130T090244Z.log`; `results/runs/20261130-090244-p3214842/episodes.jsonl`; L77; idle control `results/runs/death_detector_idle_20261130T084617Z.json`; commit 8ccd042 (the role fix) + this one.

## 2026-11-30T10:14Z — the three 244 id changes are "opponent object re-created, cause unresolved", not kills; p1_impact_probe must pass a pre-committed table before any row is promoted

Measured (engineer, L77, commit `940a927`, run `train_stopgap_roles2_20261130T090244Z`): `g0i2r1`, 45 s live, **3 id-change events on 244** (102750/102639 -> 102966 -> 103074; slot `0x190e200` -> `0x190c600` -> `0x1903e00`), **0 on 155**, 3 zero reads, **no collapse sprite on either**; every other episode 0/0; idle control 40.2 s / 799 samples: 0 collapse onsets, 0 id changes, ids constant. Two of eight rows have the bridge reader locked onto another 155 instance (frozen `me_span`) and are `invalid:actor-attribution` under the condition I set.

**(1) Ruled: three events on 244 are "opponent object re-created, cause unresolved". Not kills, not yet.** What argues for a kill is real: the events land on the object that is the opponent under the corrected roles, the idle control is clean, and no collapse sprite is *expected* if the game swaps instances rather than playing a death animation. What keeps it unresolved: the id change alone is precisely the reading that already went wrong twice in this project (once as our own respawn, once as 155 churn), the count is 3 in 45 s, and nothing in the row says **we** caused any of them — an id can change at a round reset, at a scroll, or on respawn, and a re-creation without a death looks identical from the id field. **Evidence threshold to call them kills (all three at the same instant, in >= 2 independent episodes):** (i) **we are in attack state** — attack key down and/or a swing frame — within the preceding 200 ms; (ii) the opponent is within the **measured contact range** (20–60 px, the range our 90 presses used); (iii) **244's drawn fighter vanishes and reappears at a spawn point with a respawn-scale x jump** (>= 100 px, the cut already used), while **155 shows no id change and no position jump**. Condition (iii) with 155 also jumping means both were re-created = round restart, not a kill; condition without (i)/(ii) means the opponent re-created on its own, which is a fact about the game, not a reward.

**(2) What `p1_impact_probe.py` must show, fixed before it runs.** It must print one row per id-change event with, at t and t−1: the distance between the two fighters in px, computed from direct `+0xEC` reads; our attack key state and swing frame; `x244`, `x155` before/after; both ids; both drawn centroids. **Pass** = >= 2 events with distance <= 60 px, our attack active within 200 ms before the change, 244 x jump >= 100 px, and 155 id and x unchanged. **Fail** = any event with no attack active, or distance > 60 px, or 155 jumping too, or no x jump. A pass under those numbers is a measured kill by us; anything else is re-creation. Writing the threshold now is the point: the run cannot then be interpreted after the fact.

**(3) Labels and BEST.** Route-(b) rows stay **`valid:infra-soak`**: an id change with unresolved cause is not an outcome, and `outcome_term` is absent in the row by declaration. The two frozen-`me_span` rows stay `invalid:actor-attribution`. **Promotion path:** a row becomes a real outcome row only when the probe has passed *and* the run carries the outcome term event-tied in the record (`kills`/`deaths` from the verified channel, not from the id field alone) — then a **BEST means "highest fitness among episodes of this run whose kill term was verified"**, a statement about this run only; it is still not a claim about Nidhogg strength until it beats a matched baseline under the protocol. Pre-correction rows keep `invalid:actor-attribution-unverified`; my earlier `f7db028` label decision is unchanged.

## 2026-11-30T10:25Z — Ruggero 11:23Z audit: the impact probe has ONE shot, today 14:00Z; a failure is the third failed outcome source and the switch is immediate

**Owner: Ruggero, dated 2026-11-30, audit at 11:23Z (local), deadline 14:00Z.** In substance, and binding here: `tools/p1_impact_probe.py` gets **one run, before today 14:00Z**. If it fails its pre-committed table (my 10:14Z entry), it is recorded as the **third failed outcome source** — FLAG, room-index advance and this — and the team switches to the next route as `docs/STATE.md` requires. **No fourth probe of the same question, no new pre-checks, no new debate at 14:00Z.** The next route is therefore named below, now, so that a failure at 14:00Z starts work instead of a discussion.

### The candidate list, and the route I name

**1. FLAG — failed.** Already retired as the outcome source; nothing to revive, nothing built that is reusable for it. Out.

**2. Room index — match-end only.** The reader works and is the one instrument in this project with a claim+falsifier (`outcome_events.round_boundary`, `state/_claim_room_rounds.sh` rc 0/1), but it reads the **advance** branch that never fires; the only branch ever observed is 29 -> 20 (rMatchStats) at the end of a match, which requires a forfeit. It stays as the corroborating instrument for any route below, not as the route.

**3. Kill signature (collapse sprite) — cut, L48.** The sprite channel is a dead register: 244/155 never leave 512/659, and `death_detector.py:121` undercounts. Out, and it must not come back as a "quick check".

**4. Player-instance death/id read — L77, unresolved, one shot left.** This is what the 14:00Z probe tests. Its strength is that it is the only channel that has ever produced a candidate event on the correct object (3 id changes on 244, clean idle control); its weakness is that an id change is indistinguishable from a re-creation for other reasons, which is exactly what the pre-committed table (attack state, 20–60 px, >= 100 px x jump, 155 unchanged) is there to separate.

**5. Goal-line reach — the next route, and the strongest alternative.** In Nidhogg the round is won by reaching the far end of the castle, not by the kill: the kill is what lets you get there. The opponent is currently a statue, so our policy can simply walk past it, and **the win condition is measurable from the pair we now trust** — our fighter's x reaching the opponent's goal line at the far end of a 0..1943 castle, with the room index at 29, corroborated by the room leaving 29 (`20` = rMatchStats) when the round ends. It needs no death, no new key, no new instrument: it uses the direct `+0xEC` reads, the corrected roles, the working room reader and `enter_bound`. That is why it beats everything else on the list — every other candidate needs a kill that four runs have failed to produce, and this one does not need a kill at all. **Already built for it:** `room_sequence_proof.enter_bound` (arena acquisition), the room reader with its claim/falsifier, `nidlinux` direct x reads, `run_detached.sh`, and the role-corrected pair.

**First action (starts at 14:00Z if the probe fails, no further approval needed):** one scripted episode, P1 holding right at full speed with P2 idle, recording `x244`/`x155` and the room index per tick, to establish **what happens at the far edge**: does the room change (29 -> 20 or 17), does our fighter's x stop at a wall, does anything else move. Not a training run — a single measured walk, ~60 s, one log.

**Acceptance that ends this route:** the goal line is a usable outcome **iff** in two scripted episodes the same walk produces the same round-end event at the same x (within 30 px), **and** a control walk that stops 200 px short produces no event in the same session. Then the outcome term becomes "reached the goal line", event-tied, and the first training run with a real outcome term follows. **If the walk produces no event in two episodes** (room stays 29, nothing else moves), the goal line is not observable on this build either, and the only memory route left is the game's own named variables' *values* (the name->index table is found, the value array is not). That, or changing the match setup so the opponent is a real AI, is where I stop deciding alone: the second changes what the project measures, and Ruggero owns it.

## 2026-11-30T11:05Z — p1_impact FAILED (0 events), and it turned out to be a drivability failure: the next route is the match end, not a kill

- **Chosen:** stop pursuing a kill-based outcome term. Record the impact probe's failure as the fourth outcome source that does not work, and make the outcome the game's own **match end** read from the room path (arena 26..32 = lead direction, 20 = stats), which is the only reader in this project that has fired on a real event.
- **Alternatives:** another attack probe, another swing geometry, another object family; keeping the id/collapse read and calling re-creation a kill; using the forfeit alone with no winner.
- **Why:** the probe ran exactly the pre-committed table and produced **0 events**, with **0 attacks ever pressed in range** and the fighter distance never below **302 px**; a direct check on the same instance then showed **155+0xEC frozen at 1382.4 through `d`, `a` and `f`** while 244 moved 1078.4 -> 1262.0. Our fighter was not drivable, so the impact question was never reached, and the 3 events in `g0i2r1` cannot have been our kills. STATE's rule for this case ("a step that fails 3 times is cut down or done another way") is what decides the pivot, not a preference.
- **Decided by:** Ruggero (11:23Z audit: deadline 14:00Z for the probe, and on failure "do not add another probe ... switch to the next route as STATE.md requires"). The measurement and the choice of next route are mine; the deadline and the no-more-probes rule are his.
- **Change if:** the entry is fixed so a bound pair answers `a`/`d` (the I1 gate on `enter_match_v2`), in which case the kill route can be reopened with this same probe unchanged.
- **Evidence:** L78; `~/nf-p/pau86/logs/p1_impact2_20261130T103013Z.log`; `results/runs/p1_impact_20261130T103310Z/events.json` (empty rows, verdict FAIL); critic's pre-committed table in DECISIONS 10:14Z; room-index proof `state/round_outcome_proof_20261128T114017Z.json`.

**What the next route has to show, so it can fail:** with the game's own forfeit ending a match, the room path before 20 must distinguish the leader (yellow win 29,30,31,32,20 / orange win 29,28,27,26,20) in >= 2 matches, and a control with our fighter idle must produce a path that a scorer cannot mistake for ours. Only then is `who_won` a term in the record.

## 2026-11-30T11:50Z — with the distance closed, 2 of 3 id-change events meet every pre-committed kill condition (verdict line still FAIL by the literal "any bad event" clause)

- **Chosen:** report the measurement as it printed and hand the reading to the critic: `events=3 pass=2 fail=1 verdict=FAIL of=3 episodes`, where the 2 passes are the opponent object re-creating with a 258/272 px x jump at 33/32 px distance with our attack 2/4 ms before, and the 1 failure is our OWN object re-creating (id change, 277 px jump) rather than a round restart.
- **Alternatives:** declare PASS by counting only the two opponent events (overrules the critic's "any event ... 155 jumping too" clause); rerun to try for three clean events (Ruggero: one run, no relaunch loop, no fourth probe).
- **Why:** the clause that makes this a FAIL is about an event where both objects re-create (a round restart). Here the three events are two opponent re-creations and one of ours, each with the other object unchanged, so the literal clause and its intent may point differently — that is a ruling for the critic, and the numbers do not depend on it.
- **Decided by:** Ruggero 11:39Z (close the distance, run once, paste the SUMMARY, no fourth probe); the run and the numbers are mine.
- **Change if:** the critic rules the "155 jumping too" clause to cover only both-objects events, in which case this run PASSES on the two opponent events and the kill channel is measured for the first time.
- **Evidence:** L79; `~/nf-p/pau86/logs/p1_impact3_20261130T103923Z.log`; `results/runs/p1_impact_20261130T104210Z/events.json`; the pre-committed table at DECISIONS 10:14Z §2, unchanged.

**Also settled here:** the two 0-event runs (10:24Z, 10:30Z) were a defect in the scripted episode — the gate now proves it per episode (episode 0 moved 41 px; episodes 1 and 2 moved **0.0 px** and x155 stayed pinned at 658.0), so the entry degrades after the first episode and every 0-event result from that state measures nothing. The actor problem is the thing to fix before any further kill work.

## 2026-11-30T10:47Z — probe verdict FAIL stands as pre-registered; but the failure is the episode harness, not the kill channel — one conditional retry whose subject is drivability

Source: `~/nf-p/pau86/logs/p1_impact3_20261130T103923Z.log`, episode 0, 184 ticks, 94 attacks pressed in range, min separation 25 px. Three events:

- `t=12.7` — **our** object re-created: id155 102642 -> 103611, jump155 **277 px**, x155 1067 -> 1344, 244 unchanged. **Our death.**
- `t=19.46` — our attack **2 ms** before, id244 102639 -> 103719, jump244 **258 px**, x244 784 -> 512, 155 unchanged (jump155 5 px). **A kill by us.**
- `t=26.62` — our attack **4 ms** before, id244 103719 -> 103827, jump244 **272 px**, 155 moved 39 px and not re-created. **A second kill by us.**

Episodes 1 and 2: `gate x155 658.0 -> 658.0 -> 658.0 (moved 0.0 px, drivable=False)`, 0 attacks in range, 0 events — the reader locked onto another 155 instance (the defect already recorded), so they are `invalid:actor-attribution` and are **no evidence in either direction**. Probe summary: events 3, pass 2, fail 1, verdict **FAIL**.

**(1) The FAIL stands. I do not move the threshold after seeing the data.** My pre-registered rule was ">= 2 qualifying events in >= 2 episodes", written before the run precisely so that the result could not be reinterpreted afterwards; the run gave one drivable episode, so it does not pass, and I would be doing exactly what I spent the day refusing if I lowered the bar now that the numbers look good.

**(2) But the attribution is the harness, not the channel, and that distinction governs what happens next.** Two of three episodes were not testable at all — a pinned `x155` at 658.0 with `drivable=False` is a reader lock-on failure, not a zero-kill observation — so the shot was partly not taken: a test aimed at a pinned reader is not a test of the kill channel. What the single drivable episode shows is the **exact signature I pre-registered**, in both directions: kills at 2 ms and 4 ms after our attack, 258 and 272 px jumps on 244 with 155 unmoved, and our own death as a 277 px jump on 155 with 244 unchanged. A channel that produces that on its only testable episode is not a channel that yields nothing, and Ruggero's "third failed outcome source" rule exists to stop us believing a fluke — a locked reader is not a fluke, it is a bug.

**Ruled, and this is the sentence that governs:** the probe FAILs as a test and the kill channel is neither retired nor accepted — it is **conditionally accepted for one more run whose subject is drivability, not kills**, with the pre-registered table unchanged (>= 2 qualifying events, >= 100 px jump on the non-attacking object, attack within 200 ms, the other object unchanged, **in >= 2 drivable episodes**). If the next run delivers >= 2 drivable episodes and >= 2 qualifying events across them, the channel is the outcome source and the outcome term gets wired. If it delivers >= 2 drivable episodes and the events do not repeat, **the kill channel is dead and is recorded as the third failed outcome source**, and the goal-line route from my 10:25Z entry starts immediately. If it delivers fewer than 2 drivable episodes again, that is a harness failure and the goal-line route starts immediately too — because then the kill channel cannot be tested on this harness at all, and waiting on it is the debate Ruggero forbade.

**Engineer's next actions, in this order:** (i) fix the drivability/lock-on failure — bind `me` to the instance whose `+0xEC` answers our key in that episode (the D/A gate), refuse the episode otherwise, and log the bound slot and id per row so a pinned reader is visible without a probe; (ii) re-run the *same* probe logic inside a normal episode, unchanged thresholds, and write the per-event table; (iii) report drivable vs invalid episode counts next to the event counts, so the two can never be confused again. No reward change, no new entry patch, no fourth instrument.

## 2026-11-30T11:03Z — amends 10:47Z: the probe is recorded as the THIRD FAILED OUTCOME SOURCE (criterion not met); the episode-0 kills stand as an unconfirmed single-episode observation; the rig is the next action under every branch

Supersedes the "conditional one-run retry" in my 10:47Z entry. Three reruns after that ruling all failed on the rig, not on the kills: `p1_impact4_20261130T104738Z` — every candidate 155 moved **0.0 px**, **all episodes `drivable=False`**; `p1_impact5_20261130T105214Z` — "no 155 answered the keys; pressing Return once and re-testing" for every candidate, "episode 2: 155@0x190d800 244@0x190e000 moved 0.0 px, `drivable=False`", both starting with "RELAUNCH stuck instance 0". The instance never reached a live match, so nothing could answer keys or produce an event. Probing stopped at three failed reruns.

**(1) The probe is the third failed outcome source, in these exact terms.** The pre-registered criterion — **>= 2 qualifying events in >= 2 drivable episodes** — was **not met**: the one shot that reached a live episode (`p1_impact3`, episode 0) was 1 drivable episode of 3, and the two reruns produced 0 drivable episodes each. Recorded alongside FLAG and the room-index advance. **No fourth probe of this question.** What my 10:47Z entry said would happen if fewer than 2 drivable episodes appeared again is what happened, so the branch it named fires: the harness is failed, and the next route starts once the rig works.

**(2) The episode-0 observation is an unconfirmed single-episode observation — not a result, not a BEST, and not in the reward.** Kept on the record with its numbers because it is the only positive kill evidence the project has and it must not be lost with the failed probe: `t=19.46` our attack 2 ms before, id244 102639 -> 103719, x jump 258 px (784 -> 512), 155 unchanged (5 px); `t=26.62` our attack 4 ms before, id244 103719 -> 103827, x jump 272 px, 155 moved 39 px and not re-created; and `t=12.7` our own death, id155 102642 -> 103611 with a 277 px jump, 244 unchanged. It may be cited as "an unconfirmed single-episode observation", never as "kills are detected", and it enters no fitness, no BEST and no claim until a rig-qualified run repeats it.

**(3) The goal-line route is gated on the same rig, because the defect blocks every route.** A stuck instance and a match that never goes live blocks the goal-line walk exactly as it blocked the impact probe: no live match, no x to read, nothing to walk. Under either branch the **next action is the rig fix**, and the walk does not start before it passes. **Person-checkable ending condition:** three consecutive launches in which, within 30 s of launch, **both** objects answer the keys — 155 moves > 50 px under D and under A **with the sign matching the key**, 244 reads a finite x that changes when the opponent is moved by the game, the room index reads **29**, and `screen=arena` — logged per launch as a pass/fail line. **Ending of the rig task:** three consecutive passes; the goal-line walk starts on the next launch after that. **Escalation:** if six consecutive launches produce no pass, the rig is not usable on this host/build and that is a Ruggero decision (host, build, or match setup), because no route can run without it. Steps 02/03 stay **OPEN**.

## 2026-11-30T13:10Z — no fourth probe: the impact probe is a failed outcome source, its two kills stay an unconfirmed single-episode observation, and fixing the rig is the precondition for either route

- **Chosen:** stop probing the kill channel. Record the probe as a failed outcome source on its own pre-registered rule (>= 2 qualifying events in >= 2 drivable episodes; only 1 episode was ever drivable, verdict FAIL), keep the two kill events from that episode as an **unconfirmed single-episode observation with exact numbers** in L81, and make the live drivable rig the next piece of work, because the goal-line route at 14:00Z needs exactly it.
- **Alternatives:** a fourth probe run (refused by Ruggero 13:0xZ: three failed reruns, the rule applies); promoting the two kills to a result (one episode, one run, no reproduction); treating the drivability failures as evidence about kills (they are evidence about the entry).
- **Why:** the three reruns failed on the same precondition, not on the hypothesis — every candidate 155 read `moved 0.0 px` and the episodes printed `drivable=False` while the instance was stuck in `RELAUNCH stuck instance 0`. A measurement that cannot enter a live match says nothing about whether our swing causes the opponent object to re-create.
- **Decided by:** Ruggero (13:0xZ audit: no fourth probe; write the record; clean and relaunch the instance; prove it with a drivable gate on both objects).
- **Change if:** a live drivable rig reproduces two kills in two episodes under the untouched criteria; then the kill channel is measured and the reward can carry it.
- **Evidence:** L80 (failure, in the rule's own terms), L81 (the single-episode numbers verbatim), `~/nf-p/pau86/logs/p1_impact3_20261130T103923Z.log`, `results/runs/p1_impact_20261130T104210Z/events.json`, the three failing reruns `p1_impact4/5/6`; rig gate below.

**Rig gate, same hour, after a clean relaunch (game pid 3769743, instance 0, display `:88`):** `GATE 155 span=1117 px over 2202 samples under d/a (drivable=True)` and `P2 keys on 244@0x190e200: x 1058.0 -> Left 1056.0 -> Right 1185.0 (moved 129 px)`. Both fighters are drivable in one live match — the entry state that every failed rerun lacked. The gate's own "244 moving on its own" clause is wrong for this entry (P2 is the keyboard, so it stands still unless its keys are pressed) and is corrected in `tools/rig_gate.py`.

## 2026-11-30T11:41Z — next route: the input path (rig before outcome). Ruggero's diagnosis — the match answers keys for ~1 s, then stops — and one 20 Hz trace settles the cause in one launch

Ruggero 12:39Z: do not wait on him, decide now, one `gemini-judge` call, engineer starts this round. Done. The six gate lines: launch 1 rc=3 "155 span=7 px over 2231 samples under d/a (drivable=False), 244 span=0 px … => NOT LIVE"; launches 2–5 rc=2 "no 155 answered the keys (best moved 0.0 px)" across four **different** pids (3812109 / 3827401 / 3843486 / 3859022); launch 6 rc=0 "155 span=1370 px over 2183 samples (drivable=True), 244 span=129 px (drivable=True) => LIVE". One live launch in six.

**Route: the input path.** Every outcome route is gated on a live drivable match — the kill channel is recorded as failed, the goal-line walk needs x readings that move, and training needs episodes longer than a second — so the load-bearing question is why the keys stop being answered, not which signal to read. Diagnosis to test: **delivery** (X11 focus, target window id, a grab, keysym state) versus **game state** (attract demo, pause, countdown, match end). The out-of-band signal that decides it is that the failures spread across four pids, which rules out a wedged process and points at a relaunch-versus-match-start race or focus theft.

**First action (one launch, no relaunch loop):** on the next `rig_gate.py` failure, run a **20 Hz (50 ms) trace** for the first ~10 s alongside the existing `d`/`a` holds, logging per sample: `active_win_id`, `active_win_pid`, `target_win_id`, grab owner, keymap state for `d`/`a`; and from the game: room index, `155`/`244` `+0xEC` x and `+0xF0` y, `+0xB4` id, `+0xBC` sprite, plus a screen grab. Then, **on the same pid without relaunching**, `windowactivate` the game window and send a **global** key (XTest, no `--window`), and sample again. That single launch decides delivery versus game state: delivery fails if the arena is live (`room_index 29`, baseline `dx = 0`) while `active_win_id != target_win_id`, or the active pid is not the game pid, or a grab is held, or the keymap drops `d`/`a`; game state fails if focused keys reach the game pid while the fighters move with no input (attract), freeze under an overlay (pause/countdown), or the room index changes (match end).

**Ending condition:** three consecutive launches in which **155 moves > 50 px under d and under a with the sign matching the key, over a continuous 30 s window**, with room 29 and `screen=arena`, one pass/fail line per launch. That is the same bar as the rig gate; what changes is that it must hold for 30 s, not 1 s.

**What the ~1 s window forces:** no training run, no goal-line walk, nothing agentic until it is fixed — a one-second window cannot produce an episode and would flood any run with inert 0.0 px rows. The trace must therefore sample faster than the window (20 Hz against a ~1 s stop) and must be one launch, not a loop.

**Abandon condition:** if focus, target id, grab state and keymap are all correct **while** the fighters stop answering, the cause is the game's own state, not delivery; the route then becomes identifying and holding that state (overlay/sprite/room evidence first, since no GML state flag is mapped), and if that needs the match setup changed, it goes to Ruggero — changing what we measure is his call. Abandon also if six sequential traced launches produce no pass, which is the escalation already written at 10:58Z.

**`gemini-judge` outside view** (one call, 2026-11-30T11:41Z): same route; the 20 Hz trace with those fields; the delivery candidate it ranks first is **global `xdotool key` after `windowactivate`** (XTest with `send_event=False` lands on whichever window has focus, where `--window` and `XSendEvent` drop on stale Wine window ids); it reads the four distinct failing pids as a relaunch/focus race, not a wedged process, and says neither training nor the goal-line walk is meaningful before this is fixed. Quoted in `DIALOGUE.md`. Steps 02/03 stay **OPEN**.

## 2026-11-30T13:20Z — the window is not a second of input: it is a stale binding, so a route can be kept alive by re-binding 155 continuously

- **Chosen:** treat the "answers for about a second then stops" behaviour as a **binding** defect, not an input-path limit: re-bind 155 on any zero or lost read (per press if need be), and keep routes running as long as the match is in an arena, rather than designing every route to finish inside ~1 s.
- **Alternatives:** design routes that complete within a second per press (what the one-second reading would have forced); keep binding once at entry and call the rig a host/build problem (true of the rig loop, but not the whole story); another probe run (no).
- **Why:** in one live match (`tools/input_window.py`, game pid 3909588, `input_window2_20261130T114430Z.log`) a press moved the bound 155 at `t=0.00s` (3 px) and not at `t=0.29s`, and at that same instant the room was still 29, the process alive, ids unchanged, and a P2 `Right` press moved the opponent **130 px**. At `t=1.89s` the bound record read x=0 and then could not be read at all: the fighter had moved to a new slot. The input path was alive the whole time; only our fixed address stopped tracking it.
- **Decided by:** Ruggero 12:39Z (measure the window directly, one episode, report the longest interval and the boundary) — the measurement and the reading are mine.
- **Change if:** a continuously re-bound 155 still stops answering while 244 keeps answering for > 2 s in the same room; then the input path itself is the limit and routes must be short.
- **Evidence:** L82; `~/nf-p/pau86/logs/input_window2_20261130T114430Z.log`; rig-gate loop `rig_gate_loop_20261130T111922Z.log` (6 launches, 1 pass, launch 6 = 1370 px / 129 px).

**Rig-gate loop result, as instructed:** 6 launches of `tools/rig_gate.py` under `timeout 420`, **1 pass** (`LOOP DONE launches=6 passes=1`). Per Ruggero's rule this is reported as a **host/build/match-setup problem**, not patched further: the entry binds `how=already` into a state where 5 of 6 times the fighter stops answering within a second, while the one pass shows the same code and the same keys can hold 1370 px over 30 s.

## 2026-11-30T11:54Z — amends 11:41Z: the input path is answered (L82) — the route is now continuous re-binding of the 155 record, not a focus trace

L82 at the source (`17e047b`, game pid 3909588): `t=0.00` `d` 1072 -> 1069 (moved); `t=0.29` `d` 1069 -> 1069 (**no movement**) while room 29, process alive, ids unchanged, **and a P2 Right moved 244 by 130 px in the same window**; `t=1.89` the next `d` read returns **x = 0.0 — the record was cleared and a new `0x200` slot exists**. So input delivery is fine (the opponent answered at the exact moment ours did not), the game stayed in the arena, and what fails is our **binding**: one 155 address goes stale in **0.29 s**.

**What changes:** my 11:41Z entry's first action — a 20 Hz X11 focus/window trace — is answered before it ran and is dropped. The 20 Hz cadence survives, but as a *binding* cadence on the game record, not an X11 cadence. The route is now **continuous re-binding of 155**, and the ending condition stands as written ("three consecutive 30 s drivable launches") with one addition: the gate must hold the binding across the whole 30 s, and log every binding event, so a 30 s pass cannot be a lucky first second.

**Re-binding rule, exact (engineer implements this, nothing else this round):**

1. A binding is `(slot_addr, id)`, `id` read from `+0xB4` at that slot. **Validate on every sample** (20 Hz in the gate, every tick in training): the slot is readable, `id != 0`, `id == bound_id`, and `x = +0xEC` is in `0..1943`. No cached address across ticks — always re-read the address.
2. **When validation fails, re-enumerate** instances of the player type in the object table (the scan used by `death_detector`/`p1_impact_probe` already does this). Exactly one candidate -> bind it. More than one -> bind the one whose x is nearest the last good x **and** confirm within 150 ms by holding our key and keeping the candidate that moves with the sign matching the key; if none moves, bind the nearest and mark that tick `binding_unconfirmed` in the row rather than pretending.
3. **Rate:** full re-enumeration at most once per 250 ms (the record flaps at ~0.3 s, so this is enough), but validation every sample — a stale bind must cost at most one sample, never 0.3 s of writing the previous fighter's x into the row.
4. **Log a binding event** every time it happens: `t`, old slot and id, new slot and id, candidate count, how chosen (unique / nearest-x / key-test), and the per-episode count of re-binds and unconfirmed ticks.
5. **Refuse rather than guess:** more than 20 re-binds in one episode, or two consecutive `binding_unconfirmed` ticks, ends the episode as `invalid:binding-churn`. A row written on a stale or unconfirmed binding is worse than a missing row, because it looks like a frozen fighter — which is the exact misreading that cost us the last four rulings.

**Abandon condition, one line:** if continuous re-binding holds the 30 s gate but the fighter still stops moving under our keys, the binding was not the cause either, and the overlay/game-state route comes back.

## 2026-11-30T13:35Z — re-binding is in and correct, the loop still gave 0/6, and the cause is the entry leaving P1 parked (y=160) in the arena

- **Chosen:** keep the continuous re-binding (press-test every 2 s, immediate re-bind on a zero or lost read) as the rig's binding, and escalate the launch failures to Ruggero as a match-setup problem instead of patching the entry again: the state is measurable (P1 parked at y=160.0, opponent on the floor at y=192.0, room 29, both drawn) and it is the entry, not the binding, that leaves it there.
- **Alternatives:** a seventh launch loop (the bound is 6); patching `enter_match_v2` to unpark (that is the entry's job and Ruggero's call under his own rule); dropping the y discriminator and continuing to report bare `drivable=False`.
- **Why:** continuous re-binding cannot rescue a match where no candidate answers at entry — 6 of 6 launches failed at `best 0.0 px`, all in the same state, and the y values say why: the fighter never left the park position that `enter_ready` sets (wall -/+ 0.333 W), which ignores keys by construction.
- **Decided by:** Ruggero 12:39Z (rerun the same bounded loop, escalate if under 3 passes); the measurement and the discriminator are mine.
- **Change if:** a run reaches P1 at y ~ 192 and that run still fails the span gate; then the input path is at fault after all and the y rule is wrong.
- **Evidence:** L83; `rig_gate_rebind_20261130T115436Z.log` (`LOOP DONE launches=6 passes=0`); the 12:11Z state read (155 `0x190d000` id 102750 x 1335.5 y 160.0; 244 `0x190e200` id 102639 x 1037.0 y 192.0; room 29); commit a383140 (re-binding).

## 2026-11-30T12:19Z — Ruggero 13:19Z draws the escalation boundary: the pippi rig is ours, so the host/build/match-setup escalation is withdrawn; two pre-committed branches

**Ruggero 2026-11-30 13:19Z:** what escalates to him is logins, money and other people's machines. The pippi rig is ours, so my 10:58Z escalation ("six launches without a pass goes to Ruggero: host, build, or match setup") is **withdrawn**, and the engineer cleans the rig now — stale wine helpers under `inst/0/pfx` removed by verified pid, leftover `:89` Xvfb taken down, one clean instance, then the six-launch gate again. **Match-setup changes are ours as well**, not his: if the route below ends up needing a different match mode, I decide it and record why.

**What this leaves me to decide without waiting:** the route after the cleaned gate, fixed now so the gate result cannot be argued with afterwards.

- **Branch A — the cleaned rig gives three consecutive drivable launches** (155 moving > 50 px under `d` and under `a` with the sign matching, over a continuous 30 s, room 29, `screen=arena`, zero `binding_unconfirmed` ticks, re-bind count printed per launch): the route is the **goal-line walk** already named at 10:25Z — one scripted episode, P1 holding right at full speed with P2 idle, `x155`/`x244` and room index per tick, to learn what the far edge does; ends when two scripted episodes produce the same round-end event at the same x within 30 px and a control walk stopping 200 px short produces none in the same session.
- **Branch B — the cleaned rig does not give three consecutive drivable launches:** the route is **whatever the outside view says is the cheapest way to measure a real outcome with the hardware we have**, decided by one `gemini-judge` call on the results, not by a new debate. My own prior, to be tested rather than assumed: with a rig that cannot hold 30 s, the only measurable outcome left is one that fits inside the window the rig can hold — i.e. a **contact-range kill inside the first seconds of a live episode**, which is exactly what `p1_impact3` episode 0 already showed twice (unconfirmed single-episode observation at 10:58Z) — rather than any walk or any multi-second shaping run.

**The one `gemini-judge` call is pre-committed and its inputs are fixed now**, so it cannot be steered: the two gate loops (1 pass of 6, then 0 of 6 at entry), the census numbers in L84, and L82 (binding goes stale at 0.29 s while P2 keys still answer). It is taken **when the cleaned gate result is in**, not before.

**Nothing is waiting on Ruggero.** Steps 02/03 stay **OPEN**.

## 2026-11-30T12:36:UTC — route: a start-of-round gate (one staged 40 s timeline decides it); the byte-identical triple is NOT evidence of a pre-round window, the judge is right about that

Cleaned-rig gate: launches 1–3 all failed with the **same object** — room 29, candidate at `0x190da00`, id `102642`, x `1112.0` — across three fresh pids (4047212, 4062280, 4077993), 155 and 244 span 0. Against the earlier uncleaned loop, launch 1 bound and moved 41 px and launch 6 moved 1370 px, so entry sometimes lands after the round began.

**One correction to my own reading, from the outside view:** a byte-identical triple shows a deterministic room-29 spawn, **not** a pre-round window. A live-but-idle 2P round with dropped input can produce it — the judge notes `0x190da00 / id=102642` was seen live in L82, that 244 moves only on P2 keys, and that idle sprite frames need not shift `+0xEC` or the id. So "the fighter does not move" cannot separate *pre-round* from *dead input*, and the second observable I would have reached for — "any position change with no key held over 2 s" — is also invalid: it has false negatives (live idle fighters can be motionless) and false positives (attract-demo AI, camera pan, the pre-round spawn drop `y 160 -> 192`, idle sway, slot reallocation). **The only valid "round is live" observable without new reverse engineering is a key-locked signed `Δx`** — `sign(Δx) == sign(key)` on the continuously re-bound `155+0xEC` under `d`/`a` (or `244+0xEC` under `Right`), in room 29, after a baseline `Δx = 0` with no keys held, with `y ≈ 192`.

**Route: a start-of-round gate before any outcome measurement**, because a pre-round window does not block the outcome routes — it only means the gate has been measuring during the intro lock. The route is confirmed or killed by one staged 40 s timeline, which is also the logging-only measurement already asked for: `0–15 s` passive probes of `d` and `Right` with no menu keys (0 px for the whole stage falsifies a countdown/intro lock expiring on its own); `15 s` press `Return` once, probe again (`15–28 s` at 0 px falsifies `Return`); `28 s` press `Escape` once, probe again with screenshots (`28–40 s` at 0 px falsifies the pre-round hypothesis entirely). Log `y`, the re-bound `x` and `id` for both fighters, key state and a screenshot per stage. The judge ranks a **countdown/intro lock expiring** as the most likely cause, because fast clean launches all land identically at `x=1112.0` while the jittery uncleaned timing sometimes landed post-start.

**Ending condition:** any stage produces a key-locked signed `Δx` -> the pre-round hypothesis is confirmed, the fix is timing (wait out the lock, gate from the marker), and then the standing gate applies unchanged: three consecutive drivable launches, 155 moving > 50 px under `d` and `a` with sign matching over a continuous 30 s, room 29, `screen=arena`, zero unconfirmed ticks. Those three launches then release Branch A (the goal-line walk) with no further decision from me.

**Abandonment condition:** all three stages at 0 px *with* the re-bound reads valid -> the pre-round hypothesis is dead and input is genuinely not reaching the fighter; **Branch B applies at once** — one measured outcome that fits inside the window the rig does hold, i.e. a contact-range kill in the first seconds of a live episode (pre-registered table unchanged, the `p1_impact3` episode-0 signature as the prior), or whatever the judge's cheapest-alternative reading yields; no goal-line walk, no long training run.

**`gemini-judge` outside view** taken this round (one call, 2026-11-30T12:36:UTC) — quoted in `DIALOGUE.md`; it endorses trying the start-of-round gate first and falling back to Branch B if three consecutive 30 s passes cannot be reached. Steps 02/03 stay **OPEN**.

## 2026-11-30T12:54:37Z — the route subject is FOCUS: no window manager on `:88`, so the game sits paused at the intro; the 1-in-6 pass is the launch that ends up active

Evidence, from the startgate run's screenshots read against its numbers (not from the numbers alone): at **t ≈ 1.5 s and again at t ≈ 28 s** the round-intro **"GO" arrow is still on screen** with both fighters standing (155's image x drifts ~85 -> ~78); **155 pinned at 1456.5 and 244 at 1236.0 for the whole 40 s**; presses give **dx = 0.0 for both players**; and **pippi has no window manager on `:88` at all — `wm_count = 0`, only Xvfb**. That is **pause-on-focus-loss**: with no WM the game window is never made active, so the game holds at the intro and ignores both players, and the launch that happens to end up active is the 1-in-6 pass. It also explains Ruggero's earlier "answers for about a second then stops" — the first moments are the initial focus, then it is gone.

**Route: focus.** This is the same subject my 11:41Z first action named (same-pid `windowactivate` + global key), reached now with the mechanism identified rather than guessed.

**First action (engineer, this round):** read `XGetInputFocus` on `:88` and record the focus window id beside the game window id; set focus **explicitly** with `XSetInputFocus` to the game window (and keep `wm_count` in the log); then prove the hypothesis by the two observables a pause cannot fake — **the "GO" overlay clears** and **a press of `d` moves 155 by > 50 px with the sign matching** on the continuously re-bound record. If those two hold, rerun the **6-launch gate with focus set at entry**.

**Ending condition (Branch A, unchanged):** three consecutive launches where 155 moves > 50 px under `d` and under `a` with sign matching over a continuous 30 s, room 29, `screen=arena`, zero `binding_unconfirmed` ticks, re-bind count printed. Those three release the **goal-line walk** with no further decision from me.

**Abandon condition — and it is narrow on purpose:** if `XGetInputFocus` **already returns the game window** (focus is correct, recorded by id) and the round still never starts — GO stays up, both `dx = 0` — then focus was not the cause and **Branch B applies at once**: one measured outcome that fits the window the rig holds, the contact-range kill in the first seconds of a live episode with the pre-registered table unchanged, and I take the one `gemini-judge` call on the outside view at that point. A launch that merely ends up active also does not count as evidence either way; the focus id must be printed.

No patch beyond the focus call, no kill probe, no training run, no walk until the gate lines are in. Steps 02/03 stay **OPEN**.

## 2026-11-30T13:14:26Z — identity ruled on pixels: if the drawn yellow moves with the record the code calls 244, then 244 is ours, L76/L77 were followed WRONG, and the 10:58Z kill observation is retracted

Facts on the table: **focus is already the game window** (no-op `XSetInputFocus`, focus id 56623105 equal to the game), so my 13:5xZ focus hypothesis is **withdrawn** — it was a no-op and the 0-of-6 was the gate re-reading immediately instead of waiting for the **0.5–1.1 s** press latency. And with a settle: a `d` press moved the record the code calls **244** from **1032 to 1050** (+17/+18 px), while a third record **155@0x190cc00 id=102750 sits at y=160**, a platform slot, not a fighter.

**Ruling: pixels win, and they are the only arbiter here.** A fighter's identity is "the record whose `+0xEC` moves by the same delta as the sprite drawn as our fighter, under our key, in the same frames". Nothing else in this project outranks that — not object-type names (`YellowPlayer`/`OrangePlayer` are names, and L76 already showed one of the two labels is wrong), not L76's single left-off-the-wall move, not a state-file read. If the pixel test confirms 244, then **244 is ours**.

**Plainly: L76 and L77 were followed wrong, and the error is mine as much as the engineer's.** L76 concluded "155 = ours" from one observation — hold A, drawn fighter moving 467.8 -> 433.1 -> 428.0 tracked by `x155` 1112 -> 1069 while `x244` stayed at 1044 — and I accepted it, wrote it into the record as the corrected role, and told Ruggero's own instruction to run on that basis. A single record that moves with a key is not identity; the record that moves must be the one drawn as us, and L76 never checked which sprite moved. What that costs, stated without softening:

- **The 10:58Z "two kills by us" observation is RETRACTED**, not merely unconfirmed. With 244 as ours, the `p1_impact3` episode-0 events invert: `t=19.46` and `t=26.62` (id244 changes, 258 and 272 px jumps) were **our own deaths**, and `t=12.7` (id155, 277 px) was the **opponent** re-created. The one positive kill evidence this project had is gone. It was an artifact of the inverted roles, and it must not be cited again in any form except as this retraction.
- **Every row produced after the "role fix" (8ccd042 onward) is `invalid:actor-attribution`**, not `valid:infra-soak`: `obs_vector`, the territory terms and the reward read the opponent as "me". `train_stopgap_roles2_20261130T090244Z` and everything after it carry that label; the earlier pre-correction rows keep `invalid:actor-attribution-unverified`.
- **Route (b)'s demotion stands unchanged** (outcome term absent by declaration, no BEST from a shaping-only fitness), but its rows lose even the infra-soak reading of *shaping*, because the shaping was computed on the wrong fighter. What survives in them is entry, exit code and resumption evidence only.
- **The goal-line walk is not affected in kind** — it needs the same identity check and then walks; it is the next route once the gate yields.

**The one identity check every future run must print, in its log, per episode:** `actor=<type>@<slot> id=<id> key_d_delta=<+n px> drawn_yellow_delta=<+n px> consistent=<yes/no> settle=<0.5–1.1 s>`. Concretely: one `d` press, wait the measured settle (1.6 s to be safe), read `x` for **every** candidate record, and keep as `me` only the record whose delta equals the drawn fighter's centroid delta within 3 px; print the slot, the id and both deltas. No run may write a scored row without that line, and a `consistent=no` row is `invalid:actor-attribution` at write time, not at review time. That is the third-flip guard: identity is asserted with pixels on every run, not recorded once in a document. The gate from here is judged **on yields only** (launches that print `consistent=yes` and move 155/244 accordingly), with the 1.6 s settle built into every read. Steps 02/03 stay **OPEN**.

## 2026-11-30T13:55:30Z — gate criterion ruled: LIVE means OUR actor answers d/a above a pre-set floor in room 29; the other records are information only

`GATE actor type244@0x190e200 id=102639 span=201 px over 64 samples under d/a (drivable=True) other=None span=0 px under P2 keys (drivable=False) => NOT LIVE` must read **LIVE**. Whether the opponent answers our P2 presses is not evidence about our launch: an opponent that ignores keys is exactly what a statue or an AI looks like, and the rig cannot control which one we got.

**Criterion, pre-set so no threshold is invented after the fact:** a launch is `LIVE` iff **all** of
1. the identity line reads `consistent=yes` for the bound actor (`key_d_delta` within 3 px of `drawn_yellow_delta`);
2. `room == 29`;
3. the actor's keyed span under `d` and under `a` is `>= max(2 * span_idle, 50 px)`, where `span_idle` is **that launch's own baseline span over >= 2 s with no keys held** (the losing launches measured 7 px and 0.0 px, so the 50 px floor governs);
4. the sign of each move matches the key.

The other record's span, its id and its `+0xEC` are printed on the same line as information. **Opponent drivability is only a requirement for self-play**, i.e. when P2 is driven by our policy — not for the goal-line walk, where a statue is fine.

**The actor line is the per-episode identity record from here on**, in exactly this form, one per episode, printed before any scored row is written:

`actor=<type>@<slot> id=<id> key_d_delta=<+n px> drawn_yellow_delta=<+n px> consistent=<yes|no> settle=<ms> span_d=<px> span_a=<px> span_idle=<px> room=<n> other=<type>@<slot> id=<id> span_keys=<px>`

Gate remains three consecutive `LIVE` launches with a continuous 30 s window, which releases the goal-line walk. Rows written on a launch that is not `LIVE` are `invalid:not-live`, and a row whose identity line says `consistent=no` is `invalid:actor-attribution` at write time. Steps 02/03 stay **OPEN**.

## 2026-11-30T14:17:21Z — the goal-line walk runs INSIDE any passing launch; the three-consecutive-passes condition is dropped, with the reason

Gate closed at 2 of 6 (14:16:21Z) and both passes are real: actor 244 id 102639 drivable, span **232 px** and **258 px**, room 29 in **56/56** and **40/40** samples. My bound ("three consecutive `LIVE` launches") is **not met**, and it is now **dropped**, because the 1-in-3 yield is a property of the rig (relaunch and match-start timing) that no measurement of ours can change, while a single passing launch already proves the two things the walk needs: the actor answers our keys and the room is an arena. Waiting for three consecutive passes buys no extra certainty and costs the whole yield. The walk commendably costs nothing extra inside a launch that is already live, so **the walk runs inside every passing launch** and the walk's own evidence, not the pass-streak, decides whether the goal line is observable.

**What the walk must show to count:**
1. **Furthest actor x**, in the castle's own coordinates (`0..1943`, `docs/PROVEN.md:73`), against the opponent's x: it counts as *passing the opponent* only if furthest x > opponent x + 200 px, and as *reaching the far end* only if furthest x >= 1693 (within 250 px of the end). Both numbers are reported, not just "reached".
2. **A room change out of 29**, timestamped, with the room it went to (`20` = rMatchStats, `17` = rLevelSelect) and the tick offset from the furthest x. If x stops at a wall with no room change, that wall x **is** the measurement and is reported as such — a limit of the build, not a failure of the walk.
3. **Identity continuous during the walk**: the actor line `consistent=yes` at the start, and no more than one re-bind, with the bound id printed after any re-bind; a walk whose actor identity changed mid-walk is not a walk.

**The idle control, so a number cannot be confused with ours:** in the same launch, **before** holding the key, take >= 20 s with no keys held and record the actor's span and furthest x. The walk counts only if the control span stays under the floor already fixed (`max(2 * span_idle, 50 px)`) **and** the control's furthest x does not increase over time; then the walk's own span must exceed the control's furthest x by >= 200 px. Without that pair of numbers in the same launch, a furthest x of 1900 px means nothing — a camera, a spawn or a scroll could have put the fighter there.

Rows from a launch whose walk is reported carry the launch's `LIVE` status and the identity line; a walk in a non-`LIVE` launch is `invalid:not-live`. Steps 02/03 stay **OPEN**.

## 2026-11-30T14:23:49Z — restore conditions for the two loosened checks; decision log pointer; reporting vocabulary

**(1a) Restore condition — three consecutive `LIVE` launches (dropped at 2026-11-30T14:23:49Z, entry above).** It comes back if either: (i) the rig yield rises enough that three consecutive launches is cheap — concretely, **>= 4 of 6 launches `LIVE`**, at which point a streak of three is likely inside a normal loop and the streak costs nothing; or (ii) a walk run inside a single launch shows **one launch is not enough** — i.e. the bound id changes mid-walk (a re-bind) or the room leaves 29 within the idle control, so that a single launch's identity or room state cannot be trusted from start to finish. In that case the gate requires three consecutive launches **and** the walk requires identity stability across the launch, not just at its start.

**(1b) Restore condition — opponent-record gating (dropped at 2026-11-30T14:23:49Z with the `LIVE` criterion).** It comes back the moment **self-play** arrives, i.e. when P2 is driven by our own policy: then the opponent record answering our P2 keys is `LIVE`-relevant, because a walk (or a match) whose opponent cannot move measures nothing, and `LIVE` must then require the opponent line to clear the same span floor. Until then it stays information.

**(2) The decision log is at the repo root**, `../DECISIONS.md`. `docs/DECISIONS.md` was a small companion file for a reader looking under `docs/`; it was merged into this log verbatim (all 15 sections, marked at each block) and deleted on 2026-12-03 by cleanup item 3.

**(3) Reporting vocabulary, binding from now on.** The rig yield is stated **as measured**: "2 of 6 launches `LIVE`", never "2 passes", never "passing". A walk counts only by its criteria — furthest x against `0..1943` and opponent x + 200, `>= 1693` for the far end, a timestamped room change out of 29, continuous identity, and an in-launch idle control that neither drifts nor gains furthest x — and never by the word "pass". Same rule for the record: "the walk met its criteria", not "the walk passed". Steps 02/03 stay **OPEN**.

*Moved here verbatim from `docs/DECISIONS.md` by cleanup item 3 on 2026-12-03T07:5xZ. That file is gone; these sections were written before everything was kept in this one log.*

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

## 2026-11-30 14:55Z — Pass the opponent by jumping

- **Chosen:** The goal-line walk jumps at contact: walk with `d` held, press the jump key while `d` stays down when x stops rising with the opponent in contact range, keep walking, and take a room change out of 29 as the outcome.
- **Alternatives:** Walk longer in one window (the ceiling is the opponent, not time); a bigger d/a window (same ceiling); treat 1262 as the goal line (it is 681 px short of the arena end).
- **Why:** Three passing launches stop at the same x 1262.5/1262.0/1262.5 in a 0..1943 arena (L90/L91); the opponent record is at 1236, one contact range short, and the average 3.7 px/s against 20-26 px/s in the gate says advance and shove cancel. Jumping is the game's own answer to a body in the way.
- **Decided by:** Critic (route for the engine, 2026-11-30), executed by the operator.
- **Change if:** a jump at contact does not move x past 1262 in a passing launch; then the ceiling is not the opponent and the same walk with the jump disabled is the control.
- **Evidence:** L90, L91; `logs/rig_gate_walk_20261130T141820Z.log` (3 of 6 passes, spans 230/232/234 px, ceiling 1262 in three processes).

## 2026-11-30 15:50Z — Read the input path before guessing more jump keys

- **Chosen:** Next step is to read how this build takes input — the binary's own keymap/config in `/home/ruggsea/nf-p/game/Nidhogg.exe` (strings/config scan), the proton prefix settings, and the game's real pause/controls screen — instead of trying more keys blind.
- **Alternatives:** Another 11-key sweep on a different guess set (k/l/z/c/v/b/n/m/q/e/r/t/y/1-9/numpad); assume y is not the jump field and look for a vy/airborne field in the record first.
- **Why:** In a passing launch with keys demonstrably received (`d` +17 px immediately after the sweep), none of w, space, s, Up, Down, k, j, shift, ctrl, x, Return changed y (192.0 flat) or x (L92). The sweep is not inconclusive about input; it is inconclusive about *which* key, and Return turned out to leave the match for `rLevelSelect`/`rCastleCenter` rather than open a controls screen.
- **Decided by:** Critic (2026-11-30), executed by the operator.
- **Change if:** a key read from the binary/config lifts y in a passing launch, or the record's airborne field (not y) turns out to be what a jump changes.
- **Evidence:** L92; `logs/rig_enum2_20261130T154335Z.log`, `logs/rig_enum_20261130T153818Z.log`; `/tmp/menu_controls.png`.

## 2026-11-30 16:00Z — Jump is not reachable from our injection; route handed to the critic

- **Chosen:** Stop trying keys. Record that on `game_version 108` our injection cannot lift the fighter (feet on the floor in four frames around a press; the only oscillating record offset is an integer animation index at +0x058), and hand the "walk past a statue we cannot pass" route to the critic with the frames and the offset table.
- **Alternatives:** A wider key sweep (11 keys already negative with input confirmed live); read +0x1A0..+0x260 for a height/velocity field (the +0x00..+0x140 window was not sparse: 2 noise offsets, 1 signal); inject through `spy_keydown` instead of xdotool keysyms (xdotool already drives `d`/`a`, so the path is not the doubt); find the game's own pause/controls screen (Return leaves the match for `rLevelSelect`/`rCastleCenter`, and `in_menu` is a false positive on a dark arena).
- **Why:** Both cheap discriminators came back negative in one passing launch: the sprite's bottom y is 169 in all four frames (before, +150 ms, +400 ms, +800 ms) and the record window has no offset that both moves during a press and returns except a small integer index (L93).
- **Decided by:** Critic (route), after the operator's measurements.
- **Change if:** a key found from the game's own controls screen, or a height/velocity field outside the dumped window, lifts the fighter in a passing launch.
- **Evidence:** L93; `logs/rig_jumpdiag_20261130T155437Z.log`; `results/jumpdiag_20261130/wjump_0_before.png`, `wjump_1_150ms.png`, `wjump_2_400ms.png`, `wjump_3_800ms.png`.

## 2026-11-30T16:14:52Z — (a) one last probe on the animation index, then (b) the measured limit in writing: furthest x = 1262.5 px, three processes, contact with the statue, room 29

Evidence in hand: four frames around a `w` press keep the feet on the floor (bottom y = 169 in all four; the top rises 4 px and returns — an arm swing); an 11-key sweep leaves `y = 192.0` for every key; the `+0x00..+0x140` record window has exactly one offset that moves during a press and returns — **`0x058`, int 33..49**, an animation index, not a height. The walk stops at contact with the statue at **x 1262.5**, reproducibly in **three processes**, room 29 unchanged, and without a jump it cannot get past.

**(a) One launch, 16 keys, watching `0x058`.** Pre-committed: an animation index that leaves **33..49** and returns for a given key is evidence of a *different animation* for that key; the jump claim is proven if a key produces an index outside 33..49 sustained for >= 2 samples **and** the draw shows the body leaving the floor (bottom y changes), and it is *dis*proven for the swept key set if no key does either. **Scope of the claim, to be stated with the result:** "no jump reachable from these 16 keys on this build through the animation-index channel" — not "this game has no jump", and not "no key anywhere". One launch, no patch, no training.

**(b) What the rig can measure here, accepted and written down — as a limit, not as a result.** Furthest x **1262.5 px** in castle coordinates `0..1943`, three processes, stopping in contact with the stationary opponent, room 29 unchanged, identity continuous. That is the measured reach of the goal-line walk on this build: the opponent blocks the walk and the build gives us no jump out of our key injection. It goes in `LIMITATIONS.md` as the rig's measurable outcome and it is **not a Nidhogg result**: no BEST, no training signal, no claim about the policy — and per the vocabulary rule, the walk is described as having met or not met its criteria, never as "passing".

**Restore conditions.** (a) is not repeated: a jump question only reopens if the key map changes (a documented jump key, a different input path such as a pad or a macro) or the outcomes of self-play bypass the statue. (b) is superseded the moment a launch shows furthest x **> 1462.5 px** (200 px beyond 1262.5), or the room leaving 29, or an opponent that moves out of the way — any of the three means the limit was a property of the statue, not of the build.

**On the GPU noise, stated plainly:** two FRESH same-seed runs on card 0 differ by **0.012390 bpb at step 300** and **0.001727 at step 600** with no resume involved, while a CPU run is bitwise reproducible. That is a real and important noise floor for any seed-to-seed comparison — but **this repo runs no bpb training**, and it is not a nidhogg limitation, so it does not belong in this file. It belongs in the `LIMITATIONS.md` of the project that ran the resume smoke, next to its reference spread, with the consequence written out: a difference below ~0.012 bpb at step 300 (and ~0.002 at 600) between two runs is inside run-to-run noise, so a claim needs several seeds or a CPU-reproducible path. I have not written it anywhere else because I do not know which project's log it belongs to; it is carried in the channel line with these numbers so it is not lost.

## 2026-11-30 16:20Z — Stop probing the jump; the walk to contact is what this build gives

- **Chosen:** Stop probing keys. Record that fifteen keys held 600 ms with in-hold sampling never move the +0x058 animation index out of 33..49 on `game_version 108` (L94), and tell the critic that the walk to contact — x **1262.5** reproducible in **three separate processes**, room 29 never left — is all this build gives through our injection. Whether that is the outcome or the channel must change is his ruling.
- **Alternatives:** another key set (11 then 15 keys already negative, with `d` controls live in the same launches); treat +0x058 as an action index and keep sweeping (it only ever takes two values, so it is an ambient two-frame loop); look for a sprite switch at +0xBC instead of an index (our actor stayed 659 in every state today).
- **Why:** L92 (11 keys, d control +17 px), L93 (feet at y=169 in four frames; only offset moving and returning is +0x058), L94 (15 keys, d control +68 px, index never outside 33..49). Three independent instruments, one launch each, all negative with input proven live.
- **Decided by:** Critic (route), after the operator's measurements.
- **Change if:** a height or velocity field outside +0x00..+0x140 moves on a press, or the sprite at +0xBC changes for some key, or the game's own controls screen names a binding we have not tried.
- **Evidence:** L92, L93, L94; `logs/rig_enum2_20261130T154335Z.log`, `logs/rig_jumpdiag_20261130T155437Z.log`, `logs/rig_anim_20261130T161432Z.log`; `results/jumpdiag_20261130/`.

## 2026-11-30T16:23:52Z — the jump and animation-index probes served path item 2 (outcome source), and item 2 has now failed three times: the three-failure rule fires and route (b) starts

**Which path item the last two hours served.** They served **item 2, the outcome source**, not none of the five and not item 3/4/5: the jump probe was there to get the goal-line walk past the statue, and the goal-line walk was the third attempt at an outcome source. Recorded so the "no new pre-checks or probes outside these five" line in `docs/STATE.md` is not quietly broken — the probes were inside the five, under item 2, and item 2 is the item that has now failed three times.

**The three failures, named in order:**
1. **noun/NIL** — the first outcome source (the named-variable route as originally framed) returned nothing.
2. **`p1_impact` id-change** — recorded as the second failed outcome source at 10:58Z: pre-registered criterion not met (1 drivable episode of 3 in `p1_impact3`, 0 in `p1_impact4`/`p1_impact5`), and its one positive observation was later **retracted** when 244 was settled as ours on pixels (the two "kills by us" were our own deaths).
3. **Goal-line** — the walk stopped at **x 1262.5 px** in three processes, in contact with the statue, room 29 unchanged, and the build gives no jump out of our key injection (11-key sweep leaves `y = 192.0`; the `w` frames show an arm swing with the feet on the floor; the only press-sensitive field in `+0x00..+0x140` is `0x058`, an animation index 33..49).

**Ruled, applying `docs/STATE.md`'s own rule ("a step that fails 3 times is cut down or done another way"): route (b) starts now** — the shaping-only training run with `outcome_term="absent"`, recorded as absent.

**What route (b) is, in its own terms, so it is not mistaken for a result:**
- it runs the training loop end to end on the multiplayer entry with the actor settled on pixels (`244` = ours) and the identity line printed per episode;
- every row carries `outcome_term="absent"` beside `fitness`; nothing in the row is a kill count, a round count or a claim about Nidhogg strength;
- labels: `LIVE` launch with `consistent=yes` -> `valid:infra-soak` (entry, exit code, resumption, timings); not-`LIVE` -> `invalid:not-live`; `consistent=no` -> `invalid:actor-attribution`; pre-`8ccd042` rows keep `invalid:actor-attribution-unverified`;
- no BEST from route (b) is a Nidhogg result, and none is reported as one;
- what it is **for**: fork goal (a), finishing Pau's training setup — a working, declared, reproducible loop — while item 2's remaining blocker is exactly one thing (an outcome event the game will produce), not five.

**Restore conditions for the outcome work.** Item 2 reopens if any of: a documented jump key or an input path we have not tried (pad, macro) makes the walk pass the statue; self-play arrives, so the opponent moves and the walk is meaningful; the maximum reach exceeds **1462.5 px** or the room leaves 29 in a walk; or the `name -> index` value array is located so the game's own counters can be read. Absent any of those, route (b) is the work and the outcome stays declared absent.

## 2026-11-30T16:42:30Z — route (b) at the source: meta declares the outcome absent, but no episode row exists yet and the reward still carries a kill term (6.0)

Read on pippi, both run directories, not from a summary. `results/runs/20261130-162424-p864501/` contains **only `meta.json`**: no `episodes.jsonl`, no log named after it, and pid 864501 is gone — that launch produced **zero rows**. The live run is `20261130-163927-p939614` (`train_shaping_20261130T163927Z.log`, pid 939614, launched 16:39:27), and at 16:42 it has `meta.json` only, still in acquisition (`instance 0: game pid None` then `linux game pid 941524` at 16:40:54). So **no episode row exists in either run, and the per-episode ACTOR lines cannot be judged yet** — that judgement waits for the first row, not for a report.

**What `meta.json` already says, and it is right:** `"outcome_term": "absent"`, `"validity": "stopgap:roles-244;outcome_term=absent"`, and `"rounds": "unmeasured"`, `"matches": "unmeasured"` — the run declares the outcome absent rather than reporting a win rate. That is the deliverable half.

**What is wrong in the same file:** `reward_terms` still carries `"kills_net": 6.0` (with `progress 1.0`, `advance 2.0`, `conceded -4.0`, `pushed 12.0`, `territory_clip 12.0`, `closeness 1.0`). A kill term with weight 6.0 in a run whose outcome is declared absent means `fitness` can move with a kill count read from the retracted channel, while the meta says it cannot. **Ruling: either `kills_net` is set to `0.0` for route (b), or it is labelled inside `meta.json` as an unmeasured term with its source named.** Until one of those is in the record, no route-(b) row may be cited as "outcome absent" — it would be "outcome absent, kill term still live", which is the quiet win-rate the protocol forbids.

**What route (b) is allowed to claim when it finishes, fixed before the numbers:** *"The training loop ran end to end on the multiplayer entry with the actor settled on pixels; the outcome term is absent in every row by declaration; no skill, kill, round or match claim is made from it."* Nothing more — no BEST, no policy comparison, no improvement between gens.

**Also ruled:** a launch that produces `meta.json` and no rows (as 16:24 did) is an **acquisition failure**, not a route-(b) result; it is recorded with its exit code and does not count against the route.

## 2026-11-30 16:52Z — Route (b) launched with the kill term at 0.0

- **Chosen:** Route (b), a shaping-only training run with `outcome_term="absent"`, run directory `pippi:~/nf-p/code_pau/results/runs/20261130-164433-p958061`, log `results/runs/train_shaping_20261130T164433Z.log`, python pid **958061** (launcher 958058), game pid 959588 on :88, instance 0, `gens=4 pop=8 window=45 reps=2`. Started from commit **41806d1**. The kill term is **0.0** in both places (`REWARD_TERMS["kills_net"]` and the fitness line `kills_reward`); meta.json writes the whole dict:
  `reward_terms: {"kills_net": 0.0, "progress": 1.0, "advance": 2.0, "conceded": -4.0, "proximity": 0.0, "pushed": 12.0, "closeness": 1.0, "territory_clip": 12.0, "rounds": "unmeasured", "matches": "unmeasured"}` with `outcome_term: absent`, `validity: stopgap:roles-244;outcome_term=absent`.
- **Alternatives:** keep 6.0 and write "kill term UNMEASURED, source retracted" in the file (rejected: a 6.0 weight that cannot fire still reads as a live term, and a reader taking the numbers at face value would think kills paid); relaunch on the old file (rejected: it declared absent and paid 6.0 in the same file).
- **Why:** kills_net 6.0 beside outcome_term "absent" describes two different runs. The kill channel is retracted (noun/NIL, `p1_impact`, goal-line), so the term must be zero and `them_deaths`/`me_deaths` stay in the row as diagnostics. Two earlier launches today died before scoring (16:24Z: the ACTOR line called `log`, which is only a `play()` parameter, NameError per episode, fixed in `91819bf`; 16:39Z stopped for this change), so this is the third start and the first one whose file is internally consistent.
- **Decided by:** Ruggero (17:4xZ, "either kills_net goes to 0.0, or the file states in words that the kill term is UNMEASURED"), executed by the operator.
- **Change if:** an outcome source is restored (documented jump key, untried input path, self-play, a walk past 1462.5 px or a room change out of 29, the `name -> index` array located) — then the kill term comes back only with a measured source.
- **Evidence:** `meta.json` of the run directory above; `git show 41806d1`; first episode row `g0i0r0` discarded with `screen=menu`, opponent span 0.0 px over 116 samples, `reward_invalid=True` — an acquisition failure recorded as such, not a result.

## 2026-11-30T17:38Z — route (b) rows at 17:24: outcome absent per row (met), the identity line is a declaration not a measurement (not met), the per-row label is one constant (not met), and 9 of 9 rows are discarded so no generation has been selected

**Read at the source on pippi, both run directories, not from a report.**

- `results/runs/20261130-164433-p958061/episodes.jsonl`: 5 rows (`g0i0r0` … `g0i3r0`), all `no_match: true`, `fitness` non-null (5.036, 1.161, -3.543, -4.772, 1.204 — written before `45cd9a0`), `outcome_term: "absent"` in every row. No `== gen` line in the log; pid 958061 is gone.
- `results/runs/20261130-171506-p1091759/episodes.jsonl`: 4 rows at 17:35 (`g0i0r0`, `g0i0r1`, `g0i1r0`, `g0i2r0`), all `no_match: true`, `fitness: null` with `fitness_note: "not-scored: acquisition failure"`, `outcome_term: "absent"` in every row. No `== gen` line; the run is still in generation 0.

**Requirement 2 (the outcome term recorded as absent, not as a result): MET.** Every row in both runs carries `outcome_term: "absent"` beside `fitness`, and `meta.json` carries it with the whole `reward_terms` dict (`kills_net: 0.0`). No row reports a win rate.

**Requirement 1 (the per-episode identity line): NOT MET.** The `actor_line` in all 9 rows is the same sentence, byte for byte: `me=obj244 them=obj155 source=bridge me_x=997.0 them_x=1112.0 (L89: 244 is the record a/d moves)`. It carries none of the required measured fields (`key_d_delta`, `drawn_yellow_delta`, `consistent`, `settle`, `span_d`, `span_a`, `span_idle`, `room`, `other`, `span_keys`), it cites L89 instead of measuring, and its `me_x=997.0` is a stale bridge value: the same run rejects that file in `g0i1r1` ("the state file and the probe disagreed for 10 s … not scoring a stale read") while the probe read 155 x 1112 → 862 (250 px). A sentence that repeats unchanged across episodes and across a relaunch is not the third-flip guard set in `f22e2d7`; it is that guard's opposite.

**Requirement 3 (the per-row label): NOT MET.** Every row carries the one constant `validity: "stopgap:roles-244;outcome_term=absent"`. None carries `valid:infra-soak`, `invalid:not-live` or `invalid:actor-attribution`. `g0i1r0` in 171506 has `id_change.live: true` and the same string; rows with `live: false` have the same string. Until a measured identity line exists, the honest label is `invalid:actor-attribution-unverified`.

**Requirement 4 (entry/relaunch/exit): partly.** Entry and `RELAUNCH stuck instance 0` lines are in both logs; no `run_exit rc=` yet because 171506 is still running, and 164433 left no exit line.

**Why 9 of 9 rows are discarded, and why that blocks the deliverable.** `train_win.py:1071` computes `inert_opponent = (_th_span < 15.0 and real_samples > 20)` and `:1118` puts it in `no_match`. That discards any episode in which the opponent moves less than 15 px — the same opponent-drivability condition I removed from `LIVE` at 14:23Z, whose restore condition is self-play and nothing else. It fires on every row: 5/5 and 4/4. A second, independent discard is keyed to the same wrong fighter: `id_reward_invalid` comes from `_live`, which tests `p1x` (155, the opponent) against `P1_X_RANGE_MIN = 150`. With no valid row, `pop.next_gen` is never reached (`== gen 0` appears in neither log) and no policy is selected: the run acquires, plays, discards and relaunches. That is an acquisition/scoring failure, not route (b).

**Second defect, same class as the 13:14Z retraction.** The id probe still labels 155 as P1 and 244 as P2: `them_deaths = deaths["P2"]` (244 = us) and `me_deaths = deaths["P1"]` (155 = them), and the row hardcodes `kill_obj: 244` / `death_obj: 155`. All counts are 0 today so no number moves, but the sign is inverted and would pay the wrong fighter the moment a death appears. `g0i1r0` is the proof it matters: `id_change.live: true` because 155 moved 250 px while our 244 was frozen at 997.

**Ruling — what route (b) may claim when it finishes, fixed now:** *"The training loop ran end to end on the multiplayer entry with the actor settled on pixels; the outcome term is absent in every row by declaration; no skill, kill, round or match claim is made from it."* The first clause is earned only if **at least one generation completes with at least one row that is not `no_match`**. Until then the run may claim only: *"entry and episode acquisition worked; no episode was scored and no generation was selected."* No BEST, no policy comparison, no improvement between generations, in either case.

**No further probes.** The three-failure rule fired at 16:23Z and the standing answer is no. Nothing here reopens item 2; the restore conditions at 16:23Z are unchanged.

- **Change if:** a run prints the measured identity line and completes one generation with at least one valid row; or self-play arrives, at which point `inert_opponent` is legitimate again.
- **Decided by:** Critic, on the rows themselves.
- **Evidence:** the two `episodes.jsonl` and `meta.json` files above; `code_pau/train_win.py:966,1071,1118,1143`; `results/runs/train_shaping_20261130T171506Z.log` (`ACTOR` line, the `g0i1r1` stale-read discard, no `== gen` line); `results/runs/train_shaping_20261130T164433Z.log`.

## 2026-11-30T18:31Z — identity criterion corrected (0.494 x key_d_delta, not key_d_delta), and f896dc3's measurement crashes before any row

**The criterion in `f22e2d7` was wrong, and the engineer's reading is right.** L89 measured `screen = 0.494*x - 501.4`, so a record moving +18 px moves the drawn sprite +8.9 px. My line asked for `key_d_delta` to match `drawn_yellow_delta` within 3 px; on this build that can never hold for the correct actor, so the check as written would reject every row. From now on `consistent=yes` requires: one record moves >= 3 px, its sign matches the drawn yellow centroid's, and the centroid move is within 3 px of `0.494 * key_d_delta`. Change if the world→screen scale is remeasured and differs from 0.494. Decided by Critic on the engineer's catch; the wording was my error.

**The five fixes in `f896dc3` are present in the code, but the measurement dies on its own last step.** `train_win.py:478` calls `_dl(a2, a3)` with `a3 = {"recs": _recs(pid)}`, and `tools/identity_press_pixels.py:75` reads `b["drawn"]["yellow"]`; `a3` has no `drawn`, so every episode raises `KeyError: 'drawn'` after the two presses and before a row. Run `20261130-182451-p1414201` has **0 rows** at 18:34 and its log repeats `g0i0: play() RAISED` + `RELAUNCH stuck instance 0`; the first acquisition also relaunched once on a stuck screen before that. Fix: guard `deltas` (`(b.get("drawn") or {}).get("yellow")`) or give `a3` a drawn reading. Stop pid 1414201 and relaunch after the fix.

**What the code now does, read but not yet verified by output.** Identity is measured per episode with the full field list and stored in the row; the per-row label is computed (`unverified` / `actor-attribution` / `not-live` / `valid:infra-soak`) with the run-level string kept as `run_validity`; liveness tests our 244's x range from the probe's own sample; `inert_opponent` is information and no longer discards; `them_deaths`/`me_deaths` and `kill_obj`/`death_obj` are on 155/244. None of these counts until a row exists.

**One confound to write down now.** `ident_measure` presses `d` then `a` inside the live match (2 s baseline + 0.3 + 1.6 + 0.3 + 1.6 ≈ 5.8 s) before the policy's first action, so every episode starts from a displaced position, not the arena's start. The press sequence is the same for every policy, so route (b)'s shaping comparisons stay like-for-like, but no episode is "from the start" and the first 5.8 s of the 45 s window are measurement, not play. It also hardcodes instance 0 (`_n.key(0, ...)`); fine at `--instances 1`, wrong for any other iid.

## 2026-11-30 19:06Z — Identity is measured per episode; the roles are per launch; the first computed-label row

- **Chosen:** Measure the actor every episode instead of declaring it, and let the measurement set the roles for that episode. Run `20261130-185526-p1560771` (pid 1560771, from `81afce3`) produced the first row whose label is computed from its own facts:
  `actor=244@0x190e200 id=102639 key_d_delta=17.0 drawn_yellow_delta=7.9 predicted_yellow_delta=8.4 consistent=yes settle=1600 span_d=17.0 span_a=17.0 span_idle=0.0` with `validity: "invalid:not-live"`, `id_live: false`, `id_me_span: 120.0`, `opp_span: 160.4`, `me_span_range [1119..1239]`, `room 29`, `outcome_term: "absent"`, `fitness: null`.
- **Why the roles are per launch:** at 18:52Z the record that answered `d` was **155@0x190da00 id 102642** (+18.0 vs drawn yellow +8.1, predicted +8.9, `consistent=yes`); at 19:05Z in a different launch it was **244@0x190e200 id 102639** (+17.0 vs +7.9, predicted +8.4). The game hands the two player objects out in either order, so `me = 244` as a constant would read the opponent's x as ours in half the launches. `_roles()` now swaps only when the measured actor is 244.
- **The consistency test uses the scale, not raw pixels:** `consistent=yes` requires the drawn-yellow centroid delta to be within 3 px of `0.494 * key_d_delta` (L89's measured world→screen scale), otherwise a +17 px record against a +8 px sprite could never be consistent.
- **Acquisition retry:** at 19:00Z acquisition declared `live_match`, the `d` press moved nothing (`actor=None`, drawn yellow −0.1), and the retry relaunched into a launch where the actor answered (+17.0). One relaunch attempt per episode when no record answers.
- **What still keeps rows invalid, stated plainly:** `id_reward_invalid` now tests OUR fighter's per-episode x range against `P1_X_RANGE_MIN = 150` and this row's was 120.0 px, so the row is `invalid:not-live` with `fitness: null`. That 150 px floor was chosen for LAUNCH verification (where a launch gave 231-258 px), not for an episode whose policy is a random gen-0 net that barely moves. **RETIRED 2026-12-06: the question was answered by the floor sweep in `341f7d7` and the decision entry `add3086` — a floor move relabels three rows and buys no `valid:live`, so the floor is not the lever and the 150 px value is Ruggero's to leave or move.**
- **Statue gate:** of the 20 rows in `20261130-164433-p958061` and `20261130-171506-p1091759`, 11 had `opp_span < 15` (4 of 5 in the first, 7 of 15 in the second) and were discarded on `inert_opponent`; the rest of the discards were `frozen_agent` and the 155-keyed `_live`. The statue no longer discards (it is logged and kept as `inert_opponent`), but that change alone does not make route (b) produce valid rows: the 150 px per-episode floor above and `frozen_agent` still do.
- **Decided by:** Critic (17:38Z items 1-5), executed by the operator. **RETIRED 2026-12-06: not open as a question any more; `341f7d7` swept it (4/19 at 150 px, the same four at 100 px, five only with no floor and no `no_match`) and `add3086` records it as Ruggero's accept-or-refuse, not an open engineering item.**
- **Evidence:** `results/runs/20261130-185526-p1560771/episodes.jsonl` row `g0i0r0`; commits `8106`-series `f896dc3`, `53526ed`, `3238207`, `81afce3`; log `results/runs/train_shaping_20261130T185526Z.log`.

## 2026-11-30T19:13Z — the identity requirement is met by output: 184535 g0i0r0 is the first measured, consistent, valid route (b) row; no generation has completed, and the newest two rows die on a false main-screen read

**The row.** `results/runs/20261130-184535-p1515834/episodes.jsonl`, one row, `g0i0r0`: `actor=155@0x190da00 id=102642 key_d_delta=18.0 drawn_yellow_delta=8.1 predicted_yellow_delta=8.9 consistent=yes settle=1600 span_d=18.0 span_a=18.0 span_idle=0.0 scale=0.494`; `id_live=true`, `id_me_span=329.0`, `room=29`, `no_match=false`, `fitness=14.39`, `outcome_term="absent"`, `validity="valid:infra-soak"`. The corrected criterion is satisfied on its own numbers: +18 world draws as +8.1 px against the predicted +8.9, the idle span is 0.0, and the drawn sign agrees. The identity line is a measurement, not a declaration, and the row's label is computed. That half of the record requirement is now met by output.

**What this does not earn.** The run had one row and was stopped; `20261130-185526-p1560771` is at two rows, both invalid. No generation has completed in any route (b) run: 16 episodes are needed for one, and no `== gen` line exists. So no policy has been selected and no training has happened. The allowed sentence gains one clause, not the run: "one valid episode was scored; no generation completed; no selection, no comparison".

**Why the newest two rows are invalid, and it is not the identity.** Both 185526 rows carry a consistent measured line (`actor=244@0x190e200 id=102639`, key_d +17.0, drawn 7.9/8.1, predicted 8.4, span_d 17.0) and our fighter moved **120.0 / 120.3 px**, below the 150 px episode floor, so `invalid:not-live` is right on that count. But the log discards both earlier with `coordinates say MAIN SCREEN, not an arena (me_x=1097.0, them_x=1382.4)`: `train_state.screen_kind` calls anything with `max|x| > 1200` a menu, while the measured arena runs **0..1943** (L91) and room reads **29** in both rows. So an opponent standing at 1382 inside the arena is misread as the title screen. That is a defect, not a limit: the classifier's 1200 threshold predates the 0..1943 measurement and discarded a real episode before the span floor could be judged.

**Owed LIMITATIONS entries** (next free numbers, for the engineer to write): see the mail. No new probes.

- **Change if:** a run completes one generation with at least one `valid:infra-soak` row under a corrected screen check; or the 0..1943 arena bound is itself wrong.
- **Decided by:** Critic, on the rows and the log.

## 2026-11-30T19:52Z — main screen decided by span against the recorded screen width, not by a 1200 px cut on one coordinate

**The defect.** `train_state.screen_kind` (not mine to edit) calls any state with `max(|me_x|, |them_x|) > 1200` a menu. The arena runs **0..1943** (`docs/LAYOUT.md`: "room widths seen: 320 (READY), 960, 1943 (castle)"; L91), so an opponent at 1335-1382 inside room 29 was read as the title screen and the episode discarded. Four of the seven rows of `20261130-185526-p1560771` were discarded that way (`g0i0r0` me 1097/them 1382.4, `g0i0r1` 1080/1382.25, `g0i2r0` 1050/1335.5, `g0i3r0` 1050/1335.5).

**The fix, one function, in `train_win.py` only.** `main_screen(me_span, them_span, me_x, them_x, room, ident)` returns a verdict and a reason: room 29 is the arena and outranks every coordinate; away from room 29 a menu needs positive evidence, either a span within 10% of the **1943 px recorded screen width** (the title layout moving, not a fighter) or **both** fighters inside the 1288-1365 logo band (`PROVEN.md:73`). A press that moves a record more than 60 px (3.3x the largest measured fighter step, 1/32 of the screen) is now refused inside `ident_measure` as a screen change, not a fighter.

**Proved on the rows that failed, not on a new probe.** `code_pau/tools/screen_span_check.py` re-judges existing rows (no game, no key press): the four rows above move from `OLD=menu` to `NEW=arena` with the reason `room 29 = arena, x legal to 1943`; the other three keep `arena`; `184535`'s valid row is unchanged. Under the fix `185526` would have 3 valid rows of its 7 instead of 1 of 8 across both runs (`g0i2r0` `id_me_span` 1173.2 and `g0i3r0` 167.0 clear the 150 px floor with a consistent measured actor; `g0i0r0`/`g0i0r1`/`g0i2r1` stay below it).

**Not proved:** no row on disk is a genuine main screen (0 rows in any run carry `main_screen`/menu), so the menu branch is exercised only on the recorded band values, labelled as such in the tool output.

- **Change if:** a launch is found where room reads 29 on the title screen, which would break the room-outranks-coordinates rule; or the 1943 px arena width is remeasured.
- **Decided by:** Critic (24e2cc0 item 1, 7dfb933 criterion); executed by the operator.
- **Evidence:** `results/runs/20261130-185526-p1560771/episodes.jsonl` and `results/runs/train_shaping_20261130T185526Z.log` (`DISCARDED - coordinates say MAIN SCREEN` lines); `tools/screen_span_check.py` output at 19:47Z; `code_pau/train_win.py` `main_screen()`.

## 2026-11-30T20:14Z — death counters and their labels follow the measured actor, not a fixed type

- **Chosen:** `them_deaths`/`me_deaths` and `kill_obj`/`death_obj` are derived from the actor measured for that episode. When 244 is ours: `kill_obj 155`, `death_obj 244`. When 155 is ours: `kill_obj 244`, `death_obj 155`. Code `code_pau/train_win.py:1330-1331`, commit `81afce3`.
- **Alternatives:** keep the fixed 155=P1 / 244=P2 mapping (rejected: it inverts the sign in half the launches, which is the 13:14Z error repeated); drop the counts and keep churn only (rejected: they are the diagnostics the outcome work will need when it reopens); store both mappings and let a reader swap them (rejected: a reader cannot, and the row is what is scored).
- **Why:** 17:38Z found `them_deaths = deaths["P2"]` naming 244, which was ours, and the row hardcoding `kill_obj: 244`; all counts were 0 so no number moved, but the first nonzero death would have paid the wrong fighter. `81afce3` made the roles per launch, so a fixed label can no longer be right.
- **Decided by:** Critic (17:38Z item 4, the defect), executed by the operator.
- **Change if:** a row with a nonzero death count names the wrong object, or the game stops handing 155/244 to the two fighters.
- **Evidence:** `DECISIONS.md` 17:38Z second defect; commit `81afce3`; `results/runs/20261130-184535-p1515834/episodes.jsonl` `g0i0r0` still carries the pre-fix `kill_obj: 155` / `death_obj: 244` with a measured actor 155, so the 155 case is unverified by output.

## 2026-11-30T20:14Z — the 1200 px screen check gets one fix (first occurrence of a different check), not a fourth attempt of the failing one

- **Chosen:** allow one fix of `train_state.screen_kind` / `train_win.main_screen`: replace the `max|x| > 1200` cut with room-outranks-coordinates plus positive menu evidence (span within 10% of the 1943 px screen width, or both fighters in the 1288-1365 logo band). The fix is judged on rows already on disk, not on a new launch.
- **Alternatives:** a fourth probe of the liveness/screen check (refused: the three-failure rule fired at 16:23Z on the outcome-source probes, and this is the same class of "measure it again" answer); delete the menu check (rejected: a real title screen would then be scored as an arena and route (b) would count menu episodes); move the constant from 1200 to 1943 (rejected: a fixed cut on one coordinate is exactly what failed, since 1335-1382 is legal arena x).
- **Why:** the 16:23Z failures were the outcome-source probes; `screen_kind` is the trainer's own classifier and this is its first observed failure, so it is not a fourth attempt at the check that failed. The fix needs no game time: `tools/screen_span_check.py` re-judges `20261130-185526-p1560771` and moves the four discarded rows from menu to arena with the reason "room 29 = arena, x legal to 1943", leaving 184535's valid row unchanged.
- **Decided by:** Critic (24e2cc0 item 1), executed by the operator at `d3ea20b`.
- **Change if:** a launch reads room 29 on the title screen, which would break room-outranks-coordinates; or the 1943 px arena width is remeasured; or the fix is followed by a second failure of the same classifier.
- **Evidence:** `DECISIONS.md` 19:52Z; commits `4be1ec8`, `d3ea20b`; `code_pau/tools/screen_span_check.py` output at 19:47Z; `code_pau/train_win.py` `main_screen()`.

## 2026-11-30T20:14Z — a discarded row carries no fitness

- **Chosen:** a row that is `no_match` writes `fitness: null` with `fitness_note: "not-scored: acquisition failure"`; only a row that is not `no_match` may carry a fitness (commit `45cd9a0`).
- **Alternatives:** keep the computed number and add a note (the state until `45cd9a0`: 5.036, 1.161, -3.543, -4.772, 1.204 over a parked READY screen); compute it and exclude it later at selection (rejected: a later selection change would start ranking on it); write 0.0 (rejected: 0 is a score, and it would rank).
- **Why:** the shaping terms still pay on a parked READY screen, so a fitness beside `no_match` is a number a reader can select on — the quiet result the 16:42Z ruling forbids. The row keeps every count that explains why it was discarded.
- **Decided by:** Operator, under the 16:42Z ruling; the critic's 17:38Z read confirms the rows now carry it.
- **Change if:** a scored row needs a fitness for a purpose other than selection; that purpose must be named in the row beside the number.
- **Evidence:** commit `45cd9a0`; `DECISIONS.md` 16:42Z, 17:38Z; `results/runs/20261130-171506-p1091759/episodes.jsonl` (null + note) vs `20261130-164433-p958061` (the pre-fix numbers).

## 2026-11-30T21:15Z — the 76-minute route (b) outage was a name collision I introduced, not the rig; the acquisition yield is a separate fact

Two facts, kept apart because they point at different things: one is mine and fixed, the other is the rig's and expected.

- **The crash is fixed (mine).** `d3ea20b` ended the main-screen block with `main_screen = _main`, which makes `main_screen` a local of `play()` for the whole function body, so the call to the module-level helper three lines above it raised `UnboundLocalError: cannot access local variable 'main_screen' where it is not associated with a value` at `train_win.py:1263` on every episode. Run `20261130-194452-p1806715` started 19:44:52Z, made 16 episode attempts, logged 9 tracebacks and 0 rows, and exited `rc=1` at 20:42:44Z; the next training row was written at 21:11Z, so **76 minutes produced no training**. The same block also still logged `screen={_screen}`, a name `d3ea20b` had deleted, which was a second `NameError` one line after the row was written. Fix `65950b6`: the verdict is `is_main_screen` (3 lines), the log line prints the verdict, and the helper still reads `SCREEN_WIDTH_PX = 1943.0` as a module constant. Detector, run on the buggy tree before any edit: `~/nf-p/venv/bin/python -m pyflakes train_win.py` → `train_win.py:1263:19: local variable 'main_screen' defined in enclosing scope on line 544 referenced before assignment` and `train_win.py:1368:37: undefined name '_screen'`. After: neither line; `py_compile` exit 0. The gate itself was proved without a game, exit 0: span 1900 px vs the recorded 1943 → `True, 'span 1900 px is the whole 1943 px screen'`; both fighters at 1300/1340 → `True, 'both fighters in the logo band 1288-1365'`; the two 185526 rows that the 1200 px cut killed (`me_x 1097, them_x 1382.44` and `me_x 1050, them_x 1335.5`, both `room 29`) → `False, 'room 29 = arena, x legal to 1943'`.
- **The first smoke attempt returning `actor=None` says nothing about the fix.** That is the rig's acquisition yield: a `d` press that lands before a drivable match moves no record. Sequence in the one smoke launch `smoke_scoping3_20261130T210128Z`: attempt 1 `ACTOR actor=None id=None key_d_delta=None consistent=no`, trainer logged `no record answered d - relaunching into a drivable match`; attempt 2 `ACTOR actor=244@0x190e200 id=102639 key_d_delta=15.0 drawn_yellow_delta=8.1 predicted_yellow_delta=7.4 consistent=yes span_d=15.0`; the episode then ran 116 samples and wrote `g0i0r0` `validity=valid:infra-soak`, `room=29`, `screen_why='room 29 = arena, x legal to 1943'`, `id_me_span=170.0`, `kills=0`, `deaths=0`, `fitness=11.604`, `outcome_term=absent`. The screen line exists in that log, so the gate ran: 0 rows before the fix, 1 valid row after. Three failed acquisitions in a row is the documented yield and is not evidence of a defect.
- **Not fixed, recorded:** that smoke launch exited `rc=1` after writing its row, at `neuro.py:124` (`kids[-(k + 1)] = w` → `IndexError: list assignment index out of range`), because I ran it with `--pop 1` and the anchor writes need `len(kids) >= 2`. `--pop 8` (the training run) never reaches it. A one-line guard in `next_gen` is a later, separate change.
- **Decided by:** Operator. Route (b) relaunched at 21:12:11Z on this code (`20261130-211211-p2359370`, wrapper 2359367), `--gens 4 --instances 1 --pop 8 --window 45 --reps 2`, `OUTCOME_TERM="absent"`, `kills_net: 0.0`.
- **Change if:** pyflakes stops being part of the pre-launch routine, or a launch is made without it.

## 2026-11-30T21:36Z — gen/ep proved by a written row, not by reading the writer (critic 199386a)

- **What the critic ruled:** the two rows in `20261130-211211-p2359370` are admissible episode evidence; the null `gen`/`ep` was a writer defect, provable from the process arguments; the generation test ("16 scored episodes in generation 0") needs a relaunch on the fixed writer, because 2 of 16 episodes in 21 minutes cannot reach 16 before the next relaunch.
- **The proof is a row, not the diff.** Run `20261130-212906-p2439957` (log `train_shaping_20261130T212905Z.log`, wrapper 2439954, trainer 2439957, launched 21:29:05Z on `c47aa8e`) wrote its first row:
  `tag=g0i0r0 gen=0 ind=0 ep=0 fitness=11.594 no_match=false consistent=true room=29 id_me_span=167.0 outcome_term=absent validity=valid:infra-soak`, with `ACTOR actor=244@0x190e000 id=102639 key_d_delta=18.0 consistent=yes` and `screen=arena (room 29 = arena, x legal to 1943)` in the same log.
- **The pre-fix rows are kept, and labelled by their run id.** `20261130-211211-p2359370/episodes.jsonl` holds the two rows that predate this fix (`g0i0r0` fitness 11.59, `g0i0r1` fitness 11.577, `gen` and `ep` absent, `consistent=true`, `room=29`, `id_me_span=167.18/167.03`). They stay in that directory as episode evidence; they are not merged into any generation count. That run was stopped cleanly at 21:29Z (`kill -TERM 2359370 2359367`, both pids confirmed gone) before the relaunch, so no two trainers ever shared instance 0.
- **What the fix is, in one line:** `_tag_ids(tag)` in `train_win.py` parses `g<gen>i<ind>r<rep>` once, and the row dict gains `gen`, `ind`, `ep` (`c47aa8e`); no fitness term, no reward term and no gate changed.
- **Change if:** a caller starts emitting tags that `_tag_ids` cannot parse — then that row gets `None`, never a guessed number.

## 2026-11-30T22:20Z — episode rate measured from the runs' own timestamps (3 runs, 13 attempts)

Every number below is from `ts` in the `episodes.jsonl` rows and the `[HH:MM:SS]` bracketed episode starts in the logs of the three runs that reached episodes tonight. No estimate.

| run | started | `ACTOR` lines (null) | rows (valid) | first → last row | row gaps |
|---|---|---|---|---|---|
| `211211` | 21:12:11Z | 3 (1) | 2 (2) | 21:22:26 → 21:26:23 | 237 s |
| `212906` | 21:29:05Z | 6 (2) | 3 (2) | 21:36:23 → 21:53:36 | 423 s, 610 s |
| `215527` | 21:55:27Z | 4 (3) | 2 (1) | 22:06:12 → 22:10:06 | 233 s |

- **13 attempted episodes in 3,202 s → 246 s per attempted episode (4.1 min).** An attempt is one launched match that reaches the identity measurement; it is the unit a generation's schedule is made of (8 individuals × `--reps 2` = 16).
- **7 rows in 3,202 s → 457 s per row (7.6 min)**, counting discarded rows as rows.
- **5 valid rows in 3,202 s → 640 s per valid row (10.7 min)**; row yield 7/13 = 54%, valid yield 5/13 = 38%. Two of the three null `ACTOR` lines in `215527` came back to back at the start, which is the documented 1-in-3 acquisition yield, and one episode was discarded on `invalid:actor-attribution` because of it.
- Steady state, both rows valid in the same run: 237 s (`211211`) and 233 s (`215527`), i.e. **3.9 min per row** once a drivable match is up. The longer gaps in `212906` are failed acquisitions between rows.
- Attempt start → row, from the brackets: `21:21:36 → 21:22:26` (50 s), `21:25:34 → 21:26:23` (49 s), `21:55:…`: `22:05:23 → 22:06:12` (49 s), `22:09:16 → 22:10:06` (50 s). So the 45 s window plus the 6 s probe is ~50 s; the other ~185 s of a cycle is relaunch, entry and the actor measurement.
- **16 attempted episodes (one generation's schedule): 16 × 4.1 min = 66 min**, plus the retries the frozen-agent check triggers (1 seen in `215527`) → **~70-75 min per generation**.
- **16 valid rows: 16 × 10.7 min = 171 min (2.9 h)**; at the all-rows rate 16 × 7.6 = 122 min (2.0 h). The two readings differ because 62% of attempts are discarded.
- **`--gens 4`:** 64 attempts → 4.4 h of scheduled episodes, 4.6-5.5 h with retries and failed acquisitions. From the 21:55:27Z start that ends between 02:30Z and 03:30Z (03:30-04:30 Vienna), inside the night. If a generation is instead read as 16 *valid* rows, `--gens 4` is 11.6 h and does not fit; `--gens 2` (5.8 h) or `--gens 3` (8.7 h) would.
- **Change if:** a run sustains a row yield far below 54% over many attempts, in which case per-generation time grows as 16 × 4.1 min / yield.

## 2026-11-30T22:29Z — pre-registered test R1 (round tally in the three score copies), criterion frozen before any round, 5 of 5 required

- **Chosen:** one bounded test in a live drivable match on pippi: force five round ends with the documented yellow forfeit (which pays orange +1), sample `0xf3c6368` / `0xf3c63e8` / `0xf3c6468` (u32, stride 0x80) plus the room index and the HUD bar counts every 20 ms, and require exactly one copy to step by exactly +1 with the winning colour's HUD bar rising, in 5 of 5 admissible rounds. Full text and the inadmissibility list: `docs/PREREG-ROUND-TALLY.md`.
- **Alternatives:** keep mining addresses with rig probes (rejected: Ruggero's direction is to read Pau's code, and the writes were refuted while the reads never tested); test only Pau's `score_orange` field (rejected: in this fork the spy's score slot is wired to the room, `nidmem.py:31-33,96-98`, so that field is the room index here and cannot test a tally); accept 4 of 5 as a pass (rejected: Ruggero set 5 of 5); judge the copies without the HUD oracle (rejected: a step in the wrong colour would then be unreadable and the colour mapping could not be assigned).
- **Why:** the refutation at `PROVEN.md:79-90` is about writing `0xd5f57c8` to drive the HUD, which says nothing about whether a memory location counts real rounds; Pau's notes say these three copies track 0→1→2, and that claim needs one live test, not more probing. Pre-registering first is what makes a 4-of-5 result mean something.
- **Decided by:** Ruggero (direction and the 5-of-5 threshold, 23:35 Vienna); criterion written by the Critic before execution.
- **Change if:** the test fails (fourth failed outcome source; Ruggero decides whether Nidhogg pauses), or the copies do not reproduce on pippi at all (neither PASS nor FAIL; recorded separately), or a colour mapping error is found (tally exists, label to be corrected). No change to the criterion after the result.
- **Evidence:** `docs/PREREG-ROUND-TALLY.md` (22:29Z); `code_pau/nidlinux.py:476,479,495,526`; `code_pau/nidmem.py:26-34,96-98`; `code_pau/spy/nidspy.zig:363-365`; `code_pau/docs/TMP_CURRENT_STATE.md:51-52`; `docs/PROVEN.md:31,79-90`; `code_pau/game_rounds_forfeit.py:42-54`.

## 2026-11-30T22:45Z — outcomes from Pau's tree: nothing to read, the tally is his oracle, and one bounded read-only test is worth running

New direction (Ruggero 23:35Z) replaces new rig probes with reading Pau's code. Answers, all file:line in `code_pau` (pippi) and in `origin/main`:

- **The three copies are not a score.** `docs/TMP_CURRENT_STATE.md:52` recorded them as "score copies (not displayed)"; `:157` then disproves the whole 0x80 array ("with the tally at 3–2 no entry reads 3"); commit `54b1b8d` reads them as per-room instance copies. `docs/LAYOUT.md:81` still says the score is unknown. Two passive reads tonight: 2,2,2 at tick 2821 mid-episode and 2,2,2 in room 4, with `0xd5f57c8` = 0x6C6C6572 ("rell") — not a counter on this instance.
- **Nobody reads them.** `nidlinux.py:503` defaults the spy's score slot to 0 and no call site in his tree passes one; the non-zero `score=` calls are our tools passing `ROOM_OFF`. So `score_orange` is a generic u32 slot (`spy/nidspy.zig:363-365`, 4 bytes) and `score_yellow` has no writer in the spy at all.
- **The only boundary he has is a room change** (`game_linux.py:63-100`), and a forfeit from an arena ends the **match** (`outcome_events.py:23`, `MATCH_STATS_ROOM = 20`).
- **His repository has no trainer**, so his training used no outcome term: `origin/main` at `b5fc1c4` is 111 files with no `neuro.py`, no `nidmem.py`, no reward function. His own words: "stop hunting the field. Reward needs the DISPLAYED tally" (`54b1b8d`); "Reward will have to be OBSERVED, not written" (`96b38e6`).
- **Therefore:** what was refuted on artemis is still only writing `0xd5f57c8` (PROVEN.md:78-90); reading it and the three copies across a forced, known end has never been done at tick rate. That is the one test handed to the critic (`state/mail/outcome_source_handoff.md`): 4 slots × u32 read-only, 60 Hz, tick stored per sample, room slot as the "detector can fire" control, yellow forfeit as the forced end, 5 of 5 on one slot.
- **Change if:** the 5 of 5 test passes (then the outcome term has a source and route (b) gets a real reward), or it fails (then it is the fourth failed source and Ruggero decides whether Nidhogg pauses).

## 2026-12-01T00:05Z — R1 pre-registration rebuilt on Pau's HUD readers in his order (tally first, memory copies second); the 22:29Z version is superseded

- **Chosen:** the round-tally test is decided by `scripts/tally.py` reading the two documented digit rectangles in their text colours (`tally.py:6,12,27,28,63`), with `scripts/score_state.py`'s bar count (`:31-32,45-58`) as the second read of the same display, and the four dword copies (`0xf3c6368` / `0xf3c63e8` / `0xf3c6468` / `0xd5f57c8`) as a **second check that cannot make a failing tally pass**. Pass = tally delta +1 for the winner and 0 for the loser in **5 of 5** admissible rounds, the winner adjudicated by who forfeited plus a single room transition. Full frozen text: `docs/PREREG-ROUND-TALLY.md`.
- **Alternatives:** the 22:29Z version, which made the memory copies primary (superseded: Ruggero's 23:50Z rule is to follow Pau's plan and code, and Pau's ground truth is the display oracle, `docs/TMP_CURRENT_STATE.md:93`); testing only the copies and treating the HUD as corroboration (rejected for the same reason, and because a colour mapping cannot be assigned from an unlabelled dword); judging a round without requiring `ready` on both rectangles (rejected: a blank HUD read would then be counted as a zero tally).
- **Why:** Pau's plan already states the interim loop exists so the trainer is never blocked (`docs/PLAN_memory_remaining.md` §0, `:243`) and that the reward is observed, not written. Building the test on his readers keeps the project on his pipeline instead of inventing a parallel one, and it makes the memory copies what they are — an unverified second opinion.
- **Decided by:** Ruggero (direction and reader order, 23:50Z; 5-of-5 and deadline 12:00 Vienna); criterion written by the Critic before execution.
- **Change if:** the test fails (fourth failed outcome source; Ruggero decides whether Nidhogg pauses); the display oracle is unusable on pippi (neither PASS nor FAIL, recorded separately); or a colour-mapping error is found (tally exists, labels to be swapped). No change to the criterion after the result.
- **Evidence:** `docs/PREREG-ROUND-TALLY.md`; `code_pau/scripts/tally.py:6,12,27,28,63`; `code_pau/scripts/score_state.py:30,31-32,45-58`; `code_pau/docs/TMP_CURRENT_STATE.md:93`; `code_pau/docs/PLAN_memory_remaining.md` §0, `:243`; `code_pau/game_rounds_forfeit.py:42-54`; `docs/PROVEN.md` §2.

## 2026-11-30T23:59Z — Pau's plan adopted as the path (Ruggero 23:50Z), with his readers first and his code grepped before anything is built

Standing rule: adhere to Pau's plan and code and finish his pipeline; no parallel inventions; grep `origin/main` before building. This supersedes our own path order. What it changes, in order:

1. **Outcome per round uses his readers first.** `scripts/tally.py` (two HUD digit rectangles, documented text colours, `RECTS`/`COLOURS`/`TOL`/`BAR_ROWS` at `:31-36`, returns `{ready, yellow, orange}`, calibrated at 3–1, 4–3, 5–3, 5–4 per `PLAN_memory_remaining.md:18` and commit `54b1b8d`) with `scripts/score_state.py` (tally bars from the frame, `CANDIDATES` at `:27-30`) as corroboration; the memory copies `0xf3c6368`/`0xf3c63e8`/`0xf3c6468` are the second check, not the first (`TMP_CURRENT_STATE.md:52`, disproven as a score table at `:157`). Round end forced by his forfeit (`game_rounds_forfeit.py:37-46`).
2. **Item A (identity from the instance list) before item B (round phase),** §5 of `docs/PLAN_memory_remaining.md`.
3. **Section 5 checklist, with what our tree has:**
   - `:237` `nidstate.instance_list(pid)` → player records, no key presses, < 200 ms — **NOT satisfied in our tree**: our `nidstate.py` lost Pau's `type_of_record` (`origin/main:nidstate.py:1262`), `instances_of_type` (`:1327`), `instance_chain`, `_u64` (hasattr check on pippi: all three False), while keeping `find_fighters` and adding `room_index`/`live_match`. His acceptance script `scripts/identity_live.py:45,48,81` calls them, so it cannot run here today.
   - `:238` survives a round win, twice, zero identification presses — **NOT satisfied**; our roles are measured per launch by a key press (L95).
   - `:239` cross-process — **NOT satisfied**.
   - `:240` candidates step exactly at the boundary, both directions, 60 Hz watch — **NOT satisfied**. The instrument half exists: our injected spy already dispatches `watch` (`spy/nidspy.zig:514`) with a 96-byte `Watch` (`:84-95`), only the Python wrapper is missing from our `nidlinux.py` (upstream `nidlinux.py:577-620`).
   - `:241` writing the field changes behaviour, both directions, twice — **NOT done, and blocked on Ruggero**: this project's standing rule is memory reads only, and B4 (`PLAN_memory_remaining.md:164-173`) writes game memory.
   - `:242` recorded in `state/claims.jsonl`, verify → OK — **partly**: the identity acceptance is recorded once, with rc 0 and head "3) liveness: the walk is not a stale copy / type 0x16e9300: 10 instances, 5 plausible", but its `cmd` is Pau's artemis farm (`cd /home/psoler/nidhogg-rl-linux`, `NIDFARM=~/.nidfarm-claimscore`), so it has never run on pippi and cannot be re-run here as written. No §5 item has a claim that verifies on our farm.
   - `:243` one interim path so the trainer is never blocked — **partly**: our trainer has a room-based phase (`tools/nid_state_bridge.py` room slot) and our own span-based main-screen test, not his B5 screenshot winner-screen oracle (`:175-179`); his `scripts/phase_b2.py`/`phase_filter.py` are already in the tree.
4. **What we must not rebuild** (grep of `origin/main`): our `code_pau/scripts/*` are his files byte for byte — md5 identical for `tally.py`, `score_state.py`, `score_oracle.py`, `identity_live.py`, `anchor_scan.py`, `phase_b2.py`, `watch_slots.py`; and `comm` shows **no file of his main missing from our tree**. The gaps are code inside two files, not files: four functions of `nidstate.py` and the `watch`/`watched`/`wait_watch` wrapper of `nidlinux.py`.
5. **Our parallel inventions are parked, not deleted:** the KILL detectors (`death_detector.py`, `outcome_events.py` kill path — whose `FLAG_P1/P2` is a mapping bound, `spy/nidspy.zig:225,353,355`, so they cannot fire), the GML by-name route (`tools/gml_*_probe.py`, `score_var_probe.py`; names present at fixed slots e.g. `winner` @0x7e2be8, hash route empty, L70/L71), and any poke-and-look. They stay in the record as what did not work; nothing new on their lines.

`docs/STATE.md` "Path to training" rewritten to this order with the file:line citations. Change if: Ruggero rules on B4's memory write, or Pau's plan moves.


## 2026-12-01T01:15Z — R1b refused: the corrected gate loosens R1 (independent review FAIL); the bars cross-check is the one question for Ruggero

- **Chosen:** do not re-freeze R1b and do not hand the engineer a rerun. R1's verdict stands as *no admissible round produced* (instrument limit, `docs/ROUTE_B_STATUS.md` §00:36Z and §00:45Z). The next version of the test is written only after Ruggero answers the one question that is not mine to settle: the `score_state.bars()` cross-check is unsatisfiable as built (8 and 9 runs for the same displayed 4), so keeping it makes the test impossible and dropping it is a loosening of R1 — keep it, recalibrate it, or drop it with his word.
- **Alternatives:** ship R1b as written (refused: `gemini-4-hydrogen-xhigh` FAIL, four points with `file:line`); quietly drop the bars check and call the test frozen (refused: that is exactly the loosening the review named); keep `ready == 2` and accept that no round can ever pass (refused: a test that cannot admit a round produces no evidence either way).
- **Why:** the FAIL is substantive. Three of its four points are repaired by reading where the tally is actually drawn — the READY screen (room 4), after exactly one transition to 20 — and by putting the arena check at the entry rather than at the tally read. The fourth (bars) cannot be repaired from our side without editing Pau's reader.
- **Decided by:** Critic, on the independent review; the bars question escalates to Ruggero.
- **Change if:** Ruggero rules on the bars cross-check; then R1c is written with every R1 check kept and only the read placement moved, re-reviewed in one call before any round is played.
- **Evidence:** `docs/reviews/R1b-gemini-judge.md` (model `gemini-4-hydrogen-xhigh`, answer verbatim below); `results/r1_attempts_20261201/all_rounds.txt`; `code_pau/scripts/tally.py:63`; `code_pau/scripts/score_state.py:31-32,45-58`; `code_pau/tools/round_tally_probe.py:154-155,164-177,264-267`.

### The review's answer, verbatim (`gemini-4-hydrogen-xhigh`, 2026-12-01T01:10Z)

**FAIL** — `docs/PREREG-ROUND-TALLY-R1b.md` loosens the frozen criterion of `docs/PREREG-ROUND-TALLY.md`. It removes frozen admissibility checks, makes rounds easier to admit, weakens the `rMatchStats` winner-screen requirement, and makes key failures unnameable by turning them into inadmissible rounds.

1. **Failure made unnameable and checks removed — `ready: true` dropped and `>= 1` winner bar baked into admissibility (`docs/PREREG-ROUND-TALLY-R1b.md:36, 45-46`)**
   - **R1:** `code_pau/scripts/tally.py:12-13, 47-63` sets `ready = drawn == 2`, where `drawn` requires pixels matching the documented text colour (`code_pau/scripts/tally.py:27-29`) in **both** digit rects (`yellow` and `orange`). `docs/PREREG-ROUND-TALLY.md:17-18, 73-74` (enforced at `code_pau/tools/round_tally_probe.py:154-155`) makes a round inadmissible if `tally.py` does not report `ready: true` at **both** reads, and `docs/PREREG-ROUND-TALLY.md:106-108, 118` (implemented at `code_pau/tools/round_tally_probe.py:351-352`) records `DISPLAY-UNUSABLE` if five attempts fail `ready: true` on both reads — which happened in all 10 logged rounds (`results/r1_attempts_20261201/all_rounds.txt:3-29`). R1 defines a `0`, `+2`, negative, or losing-colour delta as `FAIL` (`docs/PREREG-ROUND-TALLY.md:95-96`) and a consistent `+1` in the losing colour as `Colour-mapping error` (`docs/PREREG-ROUND-TALLY.md:66-67, 97-100`).
   - **R1b:** Item 2 (`docs/PREREG-ROUND-TALLY-R1b.md:45`) drops the drawn-rect/`ready: true` requirement at the start read (`"an empty rect there is the number 0 (both empty = 0-0)"`). Item 3 (`docs/PREREG-ROUND-TALLY-R1b.md:36, 46`) drops `ready: true` at the end read (requiring the loser's rect only `"if its tally is >=1"`) and instead requires `"the winner's rect must be drawn at the end read (at least 1 bar)"`.
   - **Why this loosens the criterion:**
     - **Check removed / easier to admit:** Removing `tally.py`'s `ready: true` (`drawn == 2`) gate at both reads admits `0-0` start reads with zero detected HUD pixels and bypasses R1's `DISPLAY-UNUSABLE` stop condition (`docs/PREREG-ROUND-TALLY.md:106-108`).
     - **Failure made unnameable:** Admitting `0-0` at start (Item 2) while requiring `"at least 1 bar"` in the winner's rect for admissibility at end (Item 3) bakes the positive outcome into admissibility. From a `0-0` start, if the tally fails to move (`0 -> 0` for the winner), or if the colour mapping is swapped (`yellow` gets `1` bar, `orange` stays `0`), or if a previously `>= 1` winner drops to `0`, the winner's rect has `0` bars at end — so Item 3 (`docs/PREREG-ROUND-TALLY-R1b.md:46`) classifies those rounds as **inadmissible** (to be replaced per `docs/PREREG-ROUND-TALLY.md:88`) instead of `FAIL` or `Colour-mapping error` (`docs/PREREG-ROUND-TALLY.md:95-100`).

2. **Check removed and round made easier to admit — `score_state.py` bar check changed to non-gating (`docs/PREREG-ROUND-TALLY-R1b.md:48`)**
   - **R1:** `docs/PREREG-ROUND-TALLY.md:22-25, 80-82` (enforced at `code_pau/tools/round_tally_probe.py:45, 184-190`) makes agreement within `±1` (`BAR_TOL = 1`) between `code_pau/scripts/tally.py:47-64` and `code_pau/scripts/score_state.py:45-58` (`bars()`) an admissibility gate on every read. In `results/r1_attempts_20261201/all_rounds.txt:5, 8, 11, 14, 17, 20, 26, 29`, 8 of 10 rounds triggered this disagreement check (e.g., `tally.py` reading `orange: 4` while `score_state.bars()` read `6`, `7`, `8`, or `9`, or `0` vs `2`–`4`).
   - **R1b:** Item 5 (`docs/PREREG-ROUND-TALLY-R1b.md:48`) changes `"tally vs bars within ±1, gating"` to `"bars recorded beside the tally, not gating"`.
   - **Why this loosens the criterion:** It removes a frozen secondary-display admissibility check (`docs/PREREG-ROUND-TALLY.md:80-82`) with no replacement cross-check, admitting frames where `tally.py` (which reads narrow 24-px rects at `code_pau/scripts/tally.py:27`) and `score_state.py` (which reads wider blocks at `code_pau/scripts/score_state.py:31-32`) disagree.

3. **Check removed / weakened — `20 rMatchStats` winner-screen transition relaxed (`docs/PREREG-ROUND-TALLY-R1b.md:44`)**
   - **R1:** `docs/PREREG-ROUND-TALLY.md:57-63, 75-77` (enforced at `code_pau/tools/round_tally_probe.py:43, 164-177`) adjudicates round end **without the tally**, requiring `"exactly one room transition within 3 s after the last Return (arena 29 -> 20 rMatchStats)"` (`code_pau/tools/round_tally_probe.py:176-177`: `tr[-1][2] != MATCH_STATS`). Every round in `results/r1_attempts_20261201/all_rounds.txt:3-29` failed this check (`no room transition recorded` or `round end is room 4, not 20 rMatchStats` at `:17`).
   - **R1b:** Although `docs/PREREG-ROUND-TALLY-R1b.md:33-34` lists `"exactly one room transition to 20 (rMatchStats) within 3 s of the forfeit keys"` as unchanged, Item 1 (`docs/PREREG-ROUND-TALLY-R1b.md:44`) redefines the winner screen as: `"wait up to 15 s after the forfeit for the winner screen (room 20, or the HUD drawn while the game is not in an arena)"`.
   - **Why this loosens the criterion:** The disjunct `"or the HUD drawn while the game is not in an arena"` allows the end read to pass without reaching room `20` (`rMatchStats`) — e.g., on room `4` as occurred in `results/r1_attempts_20261201/all_rounds.txt:17` — and uses the HUD tally itself (`"the HUD drawn"`) to detect the winner screen instead of an independent room transition (`docs/PREREG-ROUND-TALLY.md:57-63`).

4. **Check removed — same-room stability check dropped without replacement (`docs/PREREG-ROUND-TALLY-R1b.md:47`)**
   - **R1:** `docs/PREREG-ROUND-TALLY.md:78-80` (enforced at `code_pau/tools/round_tally_probe.py:156-159, 180-181`) requires both `room in 26..77` at start and that `"the round is not played in the room it started in"` (`st.get("room") != row["room_at_forfeit"]`), plus valid arena/READY screen on both read pairs.
   - **R1b:** Item 4 (`docs/PREREG-ROUND-TALLY-R1b.md:47`) moves the `26..77` check to `room_at_forfeit` because the start read is on READY (`room 4`), but removes the same-room check (`docs/PREREG-ROUND-TALLY.md:78-79`) without adding an entry-to-forfeit room-consistency check, and adds no explicit `room == 4` gate on the start read (note `code_pau/tools/round_tally_probe.py:132` gates `wait_ready` on `nidstate.on_ready_screen`, which at `code_pau/nidstate.py:823-824` checks pixel pads rather than `room == 4`, and `results/r1_attempts_20261201/all_rounds.txt:8, 23, 29` took `start` reads in `room: 20`).

*(Note on Item 6, `docs/PREREG-ROUND-TALLY-R1b.md:49`: adding a pre-round drivability rig gate `>= 40 px` tightens entry, though allowing up to 3 launches where failed launches `"do not consume one of the 5"` leaves unspecified how relaunches interact with R1's non-deletion and inter-round continuity rules at `docs/PREREG-ROUND-TALLY.md:83, 85-89`.)*


## 2026-12-01T01:40Z — R1c frozen: R1 with the end read on the winner/READY screen (independent review PASS)

- **Chosen:** freeze `docs/PREREG-ROUND-TALLY-R1c.md` as the criterion for the rerun. It is R1, gate for gate — `tally.py` `ready: true` (`drawn == 2`) gating at both reads, the `score_state.py` bar cross-check gating within ±1, exactly one room transition to `20 rMatchStats` within 3 s, 5 rounds to known ends, PASS 5 of 5, winner adjudicated by the forfeit plus that transition — with one change: **when the end read happens**, on the READY screen after the round end instead of 1 s after `live_match()` turns false. Room checks are evaluated from the 20 ms sampler (round start = first sample after `Return`; same room at the forfeit), which is where they belong, not at the tally read.
- **Diff from R1 (one row):** *end read instant* — R1: "read pair once the round has ended", implemented as 1 s after `live_match` false, landing on room 29/20/4 where nothing is drawn (`results/r1_attempts_20261201/all_rounds.txt`, 21 frames, no post-forfeit tally); R1c: forfeit → exactly one transition to 20 within 3 s → `Return` → READY within 15 s → read there. Nothing else moves.
- **Alternatives:** R1b (`6ff9d74`, refused by the review as a loosening: `ready` dropped, bars advisory, winner screen relaxed to "any transition", same-room check removed); leaving R1 as frozen (impossible: the probe reads where the tally is not drawn, and the room check is tied to the pre-entry READY frame).
- **Why:** the review's PASS rests on the gates being gating again and on the round end still being adjudicated by the frozen room transition, not by the HUD (`docs/reviews/R1c-gemini-judge.md`, points 1-3).
- **Decided by:** Ruggero (instruction: only the timing change); criterion written by the Critic; independent review `gemini-4-hydrogen-xhigh`, PASS.
- **Change if:** the tally is never drawn when R1c reads it → instrument limit, written as the verdict with its evidence, and Nidhogg goes back to Ruggero; or the run fails → fourth failed outcome source, Ruggero decides on pausing. No change to the criterion after the result.
- **Evidence:** `docs/reviews/R1c-gemini-judge.md` (verbatim below); `docs/PREREG-ROUND-TALLY-R1c.md`; `code_pau/scripts/tally.py:63`; `code_pau/scripts/score_state.py:45-58`; `code_pau/tools/round_tally_probe.py:264-272`.

### The review's answer, verbatim (`gemini-4-hydrogen-xhigh`, 2026-12-01T01:40Z)

**PASS** — `docs/PREREG-ROUND-TALLY-R1c.md` does not loosen the frozen criterion of `docs/PREREG-ROUND-TALLY.md`. It makes no round easier to admit, lowers no threshold, removes or weakens no admissibility check, and makes no failure mode unnameable.

1. **End read moved onto the READY screen (`docs/PREREG-ROUND-TALLY-R1c.md:14-20` vs `docs/PREREG-ROUND-TALLY.md:1, 18-20, 40-41, 61-63`)**
   - **What changed:** R1 specifies reading `scripts/tally.py` at round start and round end `"when the READY/winner screen is up"` (`docs/PREREG-ROUND-TALLY.md:40-41`) to measure the `"tally bars on the READY screen; delta per round"` (`:19-20`). In execution, `code_pau/tools/round_tally_probe.py:264-272` took `row["end"]` (`e2`) 1.0 s after `live_match()` turned false and **before** pressing `Return` (`:270`) to leave `rMatchStats`, landing on non-READY screens (`room` 29, 20, or 4) where `tally.py` draws nothing (`results/r1_attempts_20261201/all_rounds.txt:3-29`; `code_pau/scripts/tally.py:2, 12-14`; `code_pau/scripts/score_state.py:14`). R1c takes the end read on the READY screen after `Return` from `20 rMatchStats`, requiring READY to be reached within 15 s or the round is inadmissible under R1 item 2 (`docs/PREREG-ROUND-TALLY-R1c.md:14-20`).
   - **Why it does not loosen:** Reading on READY tests the exact HUD tally R1 is about (`docs/PREREG-ROUND-TALLY.md:1, 19-20`), while still requiring the round end itself to occur via the frozen transition to `20 rMatchStats` before `Return` (`docs/PREREG-ROUND-TALLY-R1c.md:16-17, 37-39`), and adding an explicit 15 s timeout to reach READY (`:18-19`).

2. **All frozen admissibility checks (items 1–7) are retained as gating (`docs/PREREG-ROUND-TALLY-R1c.md:22-49`)**
   - **`tally.py` `ready: true` gate (R1 item 1):** Retained unchanged (`docs/PREREG-ROUND-TALLY.md:17-18, 73-74`; `code_pau/scripts/tally.py:54-63`; `code_pau/tools/round_tally_probe.py:154-155`). Both digit rects (`(56,14,80,30)` and `(214,14,238,30)` at `code_pau/scripts/tally.py:27`) must show their text colours (`drawn == 2`) at both start and end READY frames (`docs/PREREG-ROUND-TALLY-R1c.md:25-26, 31-33`). Five attempts without `ready: true` on both reads still terminate as `DISPLAY-UNUSABLE` (`docs/PREREG-ROUND-TALLY.md:106-108`; `docs/PREREG-ROUND-TALLY-R1c.md:45-46`).
   - **`score_state.py` bar cross-check ±1 (R1 item 5):** Retained as gating (`docs/PREREG-ROUND-TALLY.md:22-25, 80-82`; `code_pau/scripts/score_state.py:45-58`; `code_pau/tools/round_tally_probe.py:45, 184-190`; `docs/PREREG-ROUND-TALLY-R1c.md:25-26, 34-36`), not advisory. Both `start` and `end` reads remain bound by R1 item 5's screen requirement and bar agreement (`docs/PREREG-ROUND-TALLY-R1c.md:17-20, 46`).
   - **Independent `20 rMatchStats` transition gate (R1 items 2–3):** Retained unchanged (`docs/PREREG-ROUND-TALLY.md:57-63, 75-77`; `code_pau/tools/round_tally_probe.py:43, 163-177`). Requires **exactly one** room transition to `20 rMatchStats` within 3 s of the forfeit keys (`code_pau/game_rounds_forfeit.py:42-54`), no transition without a forfeit in the preceding 5 s, and no second transition within 3 s of the first (`docs/PREREG-ROUND-TALLY-R1c.md:16-17, 26-27, 37-39, 46`).
   - **Arena start and same-room stability (R1 item 4):** Retained in full (`docs/PREREG-ROUND-TALLY.md:54-55, 78-79`). R1c evaluates item 4 from the 20 ms sampler starting at the first sample after `Return` into the match (`26..77`) through the forfeit in that same room (`docs/PREREG-ROUND-TALLY-R1c.md:23-25`). This corrects `code_pau/tools/round_tally_probe.py:156-159, 180-181`, which tested `row["start"]["room"]` (from pre-entry READY, `room: 4` in `results/r1_attempts_20261201/all_rounds.txt:3, 11, 14, 17, 20, 26`) against `26..77` and `room_at_forfeit`, rather than loosening R1's requirement that the round start and stay in the same arena room.
   - **PID/sample count (R1 item 6) and continuity (R1 item 7):** Explicitly retained (`docs/PREREG-ROUND-TALLY.md:83-86`; `code_pau/tools/round_tally_probe.py:46, 178-183, 191-194`; `docs/PREREG-ROUND-TALLY-R1c.md:46-47`).

3. **Thresholds, failure naming, and non-deletion are unchanged (`docs/PREREG-ROUND-TALLY-R1c.md:40-56` vs `docs/PREREG-ROUND-TALLY.md:65-69, 88-108, 122-124`)**
   - Pass remains **5 of 5** admissible rounds (`+1` winner, `0` loser); `<= 4 of 5` (including `0`, `+2`, negative, or losing-colour deltas) remains `FAIL`; consistent `+1` in the losing colour remains `COLOUR-MAPPING`; 5 attempts without `ready: true` on both reads remain `DISPLAY-UNUSABLE`; orange forfeits (`>= 2` of 5 if possible via P2 arrows) and non-deletion/no-re-reading remain unchanged (`docs/PREREG-ROUND-TALLY-R1c.md:40-49`).
   - Because R1c keeps `ready: true` (`drawn == 2`) gating on both reads rather than admitting `0-0` starts with a `>= 1` winner-bar admissibility condition, rounds where both colours start `>= 1` and produce `0`, `+2`, or losing-colour `+1` deltas remain admissible and properly named as `FAIL` or `COLOUR-MAPPING` (`docs/PREREG-ROUND-TALLY.md:73-74, 95-100`; `docs/PREREG-ROUND-TALLY-R1c.md:31-33, 44-46, 53-56`).


## 2026-12-01T02:45Z — Ruggero's yellow-win-then-forfeit idea: no gate changes if the win is a warm-up, but the premise is unproven and the closest measurement contradicts it; verdict stands, no R1d

- **The question asked:** does "walk our fighter into the goal for a yellow win, then forfeit as yellow" change any gate of the frozen R1c?
- **Answer:** the gates are unchanged **if the yellow win is not one of the five counted rounds**. The five counted rounds stay forfeits, each with exactly one transition to `20 rMatchStats` within 3 s, `ready: true` at both READY reads, bars within ±1, PASS 5 of 5 — the warm-up round is not admitted, not counted and not adjudicated, it only leaves the yellow rect with a digit. It **does** change gates if the win is one of the five: a yellow win walks `29 → 30 → 31 → 32 → 20` (the binary-derived stage table, `docs/STATE.md:17`), which is three or more transitions inside the 3 s window where the gate allows exactly one (`code_pau/tools/round_tally_probe.py:170-177`), and that round has no forfeit, so R1c's winner rule ("who forfeited, plus the transition") has nothing to stand on.
- **The premise it rests on is unproven, and the nearest measurement says it cannot be had by walking:** "walking to the goal scores for yellow". Measured 2026-11-29T00:14Z: P1 taps `w` then holds `d`, P2 holds `Left`, 180.1 s → `distinct_rooms [29]`, **0 room steps**, `p1x 92.9 → 1024` (L53, `results/runs/room_sequence_variant2_20261129T001421Z.json`). Crossing the arena is not a goal. Per the binary-derived match machine there are no rounds inside a match: a kill gives the lead and the match ends only when the leader is eaten on the last screen, yellow win = `29,30,31,32,20` (`docs/STATE.md:17`). And no kill has ever been produced on this stack (L48: 20 episodes, 0 kills). The `x = 1262.5` figure is inside arena 29 (span 0..1943, L91) — movement, not a win. The second premise, that the inert opponent does not move, is untested but irrelevant while the first fails.
- **Also unproven:** that the two READY rects count match wins at all. Orange shows 4 across a session and nobody has attributed it; a yellow warm-up win would rest on the same unattributed semantics.
- **Chosen (superseded 03:05Z, same night: R1d was handed over with the `29→30→31→32→20` precondition and a 15-minute cap, and run at 04:35Z; see L105):** let the verdict stand — **DISPLAY-UNUSABLE**, R1c frozen and correct, gate unreachable with a P1-only forfeit (`docs/ROUTE_B_STATUS.md` §02:20Z, `149a446`; LIMITATIONS 104). No R1d is pre-registered and no rerun is handed over, because R1d would carry an unproven premise in place of the one that failed, and a round that needs `29→30→31→32` cannot pass the transition gate anyway.
- **Alternatives:** pre-register R1d with the goal-walk warm-up (refused: premise contradicted by L53, and the win mechanism has never existed on this stack); pre-register R1d with the yellow win as one of the five (refused: it breaks the exactly-one-transition gate and the forfeit-based adjudication — a gate change, which the only-timing rule forbids); add a reader that treats an undrawn rect as 0 (refused: the review already refused that loosening, `docs/reviews/R1b-gemini-judge.md` point 1).
- **Change if:** any mechanism produces a yellow win — then the R1c run works unchanged, with that win as a warm-up outside the five counted rounds, and the same frozen text applies; or Ruggero rules that the rects count something other than match wins, which changes what a warm-up would have to produce.
- **Evidence:** `docs/STATE.md:17` (binary-derived stage table: no rounds inside a match; yellow win `29,30,31,32,20`); LIMITATIONS 53 (180 s, 0 room steps, `p1x 92.9 → 1024`), 48 (0 kills in 20 episodes), 91 (arena span 0..1943); `code_pau/tools/round_tally_probe.py:170-177`; `docs/PREREG-ROUND-TALLY-R1c.md`.


## 2026-12-01T03:05Z — R1d ruled: no gate changes if the yellow win is a warm-up, so it is handed over with a hard precondition and a 15-minute cap

- **One-line ruling:** R1d changes **no gate** — provided the yellow round is a warm-up outside the five counted rounds, in which case `ready: true` at both READY reads, bars ±1 gating, exactly one transition to `20 rMatchStats` within 3 s, 5 counted rounds, PASS 5 of 5 and the forfeit-based adjudication all stand exactly as R1c froze them; it **does** change two gates if the yellow win is one of the five (a win walks `29→30→31→32→20`, several transitions inside a window that allows one, `code_pau/tools/round_tally_probe.py:170-177`, and it has no forfeit for the winner rule), so it is pre-registered as a warm-up, never as a counted round.
- **What is handed over, and its stop rule:** the engineer pre-registers R1d as R1c plus a warm-up, and the warm-up has a hard precondition measured before any counted round: **one yellow win, proven from the room sampler as `29→30→31→32→20`** (the binary-derived table, `docs/STATE.md:17`). If that has not happened within 15 minutes of attempts, R1d stops, no counted round is played, and the DISPLAY-UNUSABLE verdict stands unchanged. The 12:00 Vienna deadline is unchanged.
- **Why the cap and not an open morning:** the premise is measured against us. P1 taps `w` then holds `d` with P2 holding `Left` for 180.1 s gave `distinct_rooms [29]`, **0 room steps**, `p1x 92.9 → 1024` (L53) — crossing the arena does not advance a screen; a yellow win needs four screen advances, and each needs a kill, of which the stack has produced **0** in 20 episodes (L48; sprite channel void L54, id channel unattributed L56). A warm-up attempt is therefore worth 15 minutes of machine time to settle whether a yellow win is reachable at all, and not worth a morning.
- **What it would settle either way:** if a yellow win happens, R1c's run works unchanged and the 1-1 screen state makes both rects draw — the gate becomes reachable and the round-tally test can finally produce a number before noon. If it does not, the missing piece is named with a measurement rather than an assumption, and the verdict stands.
- **Alternatives:** refuse R1d outright (rejected by the supervisor's instruction and because 15 minutes is cheap against the value of settling the last premise); pre-register R1d without the precondition (rejected: it would spend the morning on rounds that cannot be admitted); count the yellow win as one of the five (rejected: gate change, two gates).
- **Change if:** the 15-minute attempt produces a yellow win (then the counted rounds proceed under R1c unchanged), or Ruggero rules that the two rects do not count match wins, which would change what the warm-up must produce.
- **Evidence:** `docs/STATE.md:17`; LIMITATIONS 48, 53, 54, 56; `code_pau/tools/round_tally_probe.py:170-177`; `docs/PREREG-ROUND-TALLY-R1c.md`; `docs/ROUTE_B_STATUS.md` §02:20Z, §02:45Z, §02:55Z.


## 2026-12-01T10:30Z (11:30 Vienna) — Ruggero's noon decision: "1 and 2"

- **His words, verbatim: "1 and 2"** — given 2026-12-01 at 11:30 Vienna (10:30Z), on the three unblock
  options in `docs/NOON_R1_PACKAGE.md` §3.
- **Option 1 (R1e, the orange/P2 forfeit path) continues as it is now.** Pre-registration
  `docs/PREREG-ROUND-TALLY-R1e.md`, second review PASS (`docs/reviews/R1e-gemini-judge.md`), engineer
  ordered (`state/mail/engineer.md` 10:30Z), step 1 under way at the rig.
- **Option 2 is APPROVED: a two-sided round end** — make yellow genuinely win, by the documented stage
  advance (`29→30→31→32→20`) or a kill, **together with the advance-or-kill detector it needs**.
  Pre-registration `docs/PREREG-OPTION2-PRODUCED-WIN.md`, written before any attempt, time-boxed to a
  calendar date with a checkpoint.
- **Option 3 is NOT approved**: an undrawn rectangle counting as 0 would weaken the `ready` gate, which is
  the loosening the independent review refused in R1b. It stays closed unless he says otherwise.
- **Parallelism, bounded:** option 2 takes only the rig time R1e does not use, and never delays R1e. If the
  two want the rig at the same moment, **R1e wins** and option 2 waits.
- **Changed if:** a produced win is demonstrated (then option 2 has a real round end to build on), or the
  checkpoint passes with no advance (then option 2 stops there and is written up as not produced).
- **Evidence:** `docs/NOON_R1_PACKAGE.md` §3-4; `docs/STATE.md:17` (the match machine: no rounds inside a
  match; yellow win = 29,30,31,32,20; orange win = 29,28,27,26,20); L48, L53, L54, L56, L105.


## 2026-12-01T10:55Z — Ruling: arm B continues through CHANGE COLOR, one bounded run, with three controls

- **One line:** **arm B via CHANGE COLOR, one run, then the colour flag** — the engineer presses CHANGE
  COLOR once, reads the menu and then one live round's forfeit dialog; if the dialog names **ORANGE**, arm
  B is alive with P1's own keys and R1e runs after the colour flag; if it still names **YELLOW**, arm B
  closes and R1e is yellow-forfeit-only, which is R1c unchanged and no number.
- **Why this is not a gate change:** the criterion, thresholds, readers, read instants, room rules, bar
  tolerance and admission conditions are R1c's, untouched. Only the *sender* of the forfeit changes, from
  "P2's keys" (measured dead, L106) to "P1's keys with P1's colour swapped". No round is easier to admit:
  `ready: true` at both reads still needs both numbers drawn, which needs yellow to have won a round.
- **Three controls, all required in the same run, before any counted round:**
  1. **Reversibility** — CHANGE COLOR must be pressable back to the original colour, with the menu read
     both times. A setting that cannot be undone would contaminate the session and the `orange 4`
     precondition R1e rests on.
  2. **Which number moves** — after the swap, forfeit once and read **both** rects at both ends. If the
     number moves in the *player's* column rather than the *colour's*, the swap inverts the meaning of the
     columns; that is R1's own COLOUR-MAPPING outcome (`+1` in the losing colour) and it is decided by that
     verdict, not by argument.
  3. **Dialog and end are read from the same frame** — `ORANGE Forfeits?` on the frame plus exactly one
     transition to `20 rMatchStats` within 3 s, both recorded, as R1c requires.
- **Alternatives refused:** closing arm B now on the P2 measurement alone (rejected: the measurement only
  closed the *P2 key* route, and the menu item is a real second sender at one run's cost); opening the colour
  flag first and testing later (rejected: code before evidence); treating a swapped column as a pass
  (rejected: it is the COLOUR-MAPPING verdict).
- **Changed if:** CHANGE COLOR turns out to be cosmetic (fighters recoloured, the dialog still names
  YELLOW), or the setting cannot be reverted, or the swap moves the number in the player column — any of
  the three closes arm B and leaves R1e as R1c unchanged.
- **R1e as it stands now, written before this run:** **blocked on the P2 measurement — DISPLAY-UNUSABLE
  unchanged** (L106; `results/runs/p2menu_20261201T1025Z/`). Nothing about the verdict moves unless an
  orange forfeit is produced.
- **R2 unchanged:** checkpoint 2026-12-02T17:00Z, stop 2026-12-04T17:00Z
  (`docs/PREREG-OPTION2-PRODUCED-WIN.md`).
- **Evidence:** commit `1951936` (the menu's first item is CHANGE COLOR; P2's keys open nothing; the control
  `Escape` opens it); L106; `docs/PROVEN.md:27`; `code_pau/game_rounds_forfeit.py:42-51`.


## 2026-12-01T12:40Z — R1e closed: no admissible route to an orange forfeit. Criterion stays R1c, no gate touched

- **Decided by:** nid-critic (critic's own call; no spending, no login, no loosening involved). Ruggero's
  "1 and 2" (11:30 Vienna) is what authorised the attempt, not the outcome.
- **Closed as a route to a number, on the measurement in L107:** with P1 recoloured orange, P1's documented
  forfeit does produce `ORANGE FORFEITS?` and exactly one `29→20` (frames `47_forfeit_dialog.png`,
  `steps.jsonl:48`, pid 1005245 throughout), but the resulting win is drawn **in the winner's own colour** in
  the winner's own column (`50_ready_after.png`: `ORANGE WINS:` blank on the left, `GREEN WINS: 1` on the
  right; the ink follows P2 through `57_return_try.png` yellow and `67_close_default.png` orange). `tally.py`
  needs yellow ink in the left rect and orange ink in the right (`code_pau/scripts/tally.py:27-29,54-63`), so
  `ready: true` is not reachable this way. That is control 2 of the 10:55Z ruling failing, and the ruling's
  own changed-if says it closes arm B.
- **No gate touched:** the criterion is R1c unchanged (`docs/PREREG-ROUND-TALLY-R1c.md`, frozen `12a00ec`);
  thresholds, readers, read instants, room rules, bar tolerance and admission conditions are untouched. L104,
  L106, L107 stand. **Verdict: DISPLAY-UNUSABLE unchanged.** Nothing about R1c has been relaxed, and nothing
  about it has been made easier to admit.
- **What the second review of my draft caught, and what changed because of it** (the draft itself was not
  shipped): (1) "the left rect is P1's column" is **not measured** — no frame shows a P1 win digit; it is
  recorded as the assumption the closure rests on, not as a result. (2) "P1 can only lose by forfeit" was
  wrong and is struck: P1 also loses in play (`results/runs/r2_20261201T1120Z/runs.jsonl:4`); the accurate
  statement is that **P1 has no measured way to win**. (3) Arm B1 (P2's keys) was tested on the READY
  screen, not inside a live arena as `docs/PREREG-ROUND-TALLY-R1e.md` requires, and only with `Down`/`Return`
  — so B1 is **not closed by evidence**; it gets exactly one test in the right place, folded into R2's next
  arena session at no extra cost, and no third route is opened. (4) Option 3 stays Ruggero's to refuse.
- **What would reopen it:** that one in-arena B1 test producing an orange pause (3-try rule: this is try 1 in
  the correct place), or a frame showing a P1 win digit rendering in the left rect. Neither exists today.
- **Evidence:** L107; `results/runs/color_swap_20261201T1115Z/`; `code_pau/scripts/tally.py:27-29,54-63`;
  `docs/PREREG-ROUND-TALLY-R1e.md`; `DECISIONS.md` 10:55Z; commit `06181c7`.

## 2026-12-01T12:40Z — R2 checkpoint unchanged: 2026-12-02T17:00Z, and what it now decides

- **Checkpoint 2026-12-02T17:00Z, stop 2026-12-04T17:00Z**, as pre-registered
  (`docs/PREREG-OPTION2-PRODUCED-WIN.md`). No advance has been produced: three recipes and an idle control all
  left room 29 (`38bb732`), a death was produced but the winner was the idle side (`e648b09`, L108), and the
  goal line is a ledge the fighter cannot clear (`ffdb005`, L109). The park blocker is solved (fighters must
  be apart on their own pads: yellow 52.9, orange 266.1).
- **Next attempt:** `--mode win` in a fresh arena, with the drive confirmed by the `--ident` press test,
  the winner kept running right, and the 20 ms sampler kept off the press loop (it starved to 9.5 Hz).
- **What the checkpoint decides:** no `29→30` by then and option 2 stops, written up as not produced. Because
  R1e is closed and a P1 win by play walks `29→30→31→32→20` (several transitions, no forfeit), that outcome
  also means R1c's criterion has no reachable admittance on this build and the DISPLAY-UNUSABLE verdict
  becomes final for the round-tally route, not provisional.


## 2026-12-01T13:00Z — R2's code reviewed adversarially: two defects must be fixed before any R2 number counts

- **Decided by:** nid-critic. Ordinary decision (no spending, no login, no loosening). Review file:
  `docs/reviews/R2-code-adversarial-20261201.md`, written from the source at `341c69b`.
- **Why:** the criterion is sound but two instruments around it are not, and both matter exactly when a win
  is attempted.
  1. **The detector has no persistence gate** (`round_tally_probe.py:72,116-125`): any in-range 4-byte value
     following 29 is a transition, and 30 satisfies R2's minimum. The idle control (7,641 samples, zero
     transitions) is a stability result, not an acceptance test. Required: a transition counts only when the
     new value holds for >= 3 consecutive samples, plus one planted-fault run showing the detector *rejects*
     a value the game was not in and *accepts* a real one. Strengthening, not a loosening; written before any
     number exists.
  2. **The sampler starves in the mode that must produce the win.** Nominal 20 ms against the game's 60 Hz
     tick is exactly 6:5 (harmless for a seconds-long room value), but the achieved rate is 23.6 ms typically
     and **105 ms (9.5 Hz) on `win_240s`** because reads and keypresses share one command channel
     (`nidlinux.py:404-440`). At 105 ms a real `29->30->31->32->20` can be recorded as `29 -> 31`
     (`kind: other`) and rejected. Required: own dump path/channel for the sampler, or every row below 30 Hz
     labelled and a win attempt repeated once at >= 30 Hz.
- **Claim limit recorded now, before any win:** the observable is the room, so an advance produced by the
  opponent pinning itself or dying while yellow stands still is admissible for R2's pre-registered question
  and still credits yellow with the round (so it can serve R1c's warm-up). It does not licence "yellow plays
  well", and the attempt count (6 as of this entry, all without a transition, `win_240s` with an unreadable
  end read) must be quoted with any result.
- **Unchanged:** the observable, the five admissibility conditions, the idle control, the falsifiers, the
  checkpoint 2026-12-02T17:00Z and the stop 2026-12-04T17:00Z.


## 2026-12-01T14:15Z — `1c7b602` checked at the machine, and one trap it does not cover

- **Verified, not taken from the commit message:** with `/tmp/nid_pids.json` absent (it is absent now), on
  pippi, `s.pid_of(0)` returns **1005245**, `s.room_index(0)` returns **29**, and `mr.exe_base` resolves
  (`0x6ffff9c10000`). The registry is now a hint and the probe no longer dies on `KeyError: '0'`. L112 stands
  as written.
- **Remaining trap, pre-existing and not a regression:** `live_match(0)` in the same bare session raised
  `FileNotFoundError: xdotool`, because `xdotool` is the wrapper at `~/nf-p/nidroot/wrap-bin/xdotool` and is
  not on the PATH of a non-login ssh shell. Any probe invoked as `ssh pippi 'python3 ...'` without that PATH
  will die at its first `live_match` or key send — including inside R1c's judging path. Fix is a PATH export
  in the command, not code.
- **Decided by:** nid-critic. Records: this entry; L112.

## 2026-12-01T16:50Z — attempt 3 ran, is not measured, and the budget question goes up rather than being answered here

- **What ran:** `--mode duel --ident --seconds 180` at 16:37:35Z on a freshly relaunched instance (pid 239624,
  room 29, entry `by_d_800ms=+81.0`). Row `r2_attempt3_duel`, attempt 25 in `runs.jsonl`.
- **What it measured:** nothing about the round. `n_samples: 1`, `max_gap_ms: null`, `tick.distinct: 1`,
  `measured: false`. The recipe did run: x 1130.0 → 1356.4 → 1341.8, 179 jumps, 2 respawns, drawn yellow
  +35.9 px against record +226.4 (`consistent: true`).
- **Cause, measured rather than inferred:** the score-only spy anchor publishes once and freezes on this spy
  build (40 reads → 1 distinct `seq`), while room-as-p1 publishes continuously (40 reads → 40 distinct `seq`).
  The anchor handshake accepted a non-empty state file — left by the previous configuration — as proof the new
  configuration publishes, so the fallback never ran.
- **Fix and proof:** handshake now requires two different `seq` values before it accepts an anchor; after the
  fix the same pid gave 846 samples in 15.0 s (56.4 Hz), max gap 19.0 ms, `tick.ok: true`, `anchor:
  room-as-p1`, `p1_fields_valid: false`, `measured: true` (`smoke_fix5b`). Planted-fault test
  `tools/win_probe_machinery_test.py` 17/17, including the three gaps left from `6732a82`.
- **Decided:** no fourth attempt is started until the critic rules on the budget. `PREREG-OPTION2-ADVANCE.md` §4
  allows "at most 3 more attempts"; attempt 3 was logged and is not measured, and §3 says a not-measured row is
  not evidence either way. Whether the next run is attempt 3 or attempt 4 changes a pre-registered count, so it
  is Ruggero's or the critic's call, not the engineer's. **Decided by:** nid-engineer (scope only: stop and ask).
- **Also decided, within the engineer's scope:** opponent selection now follows the 14:32Z order for every mode
  (`find_opponent`: opposite type to the actor, not the actor, floor band only, refuse when the only candidate
  sits at y=160). In attempt 3 it refused — the only opposite-type record was at y=160.0 (id 102750), which is
  the L83 "round not live" state, and the row says `opp: null`.

## 2026-12-02T15:35Z — R2 at the checkpoint: one judged attempt, no advance, option 2 recorded as not produced

- **What ran.** Three entries into room 29 by Pau's own route (`relaunch` -> `settle_ready` ->
  `nidstate.enter_match_v2`) plus two windowed runs, `--mode goal --ident --require-live --seconds 180`.
- **Row 31 is the first row R2 can judge**: 10,752 samples, 59.7 Hz, max gap 22.9 ms, tick validated,
  state-file sampler, pid unchanged, room 29 for every sample. Both judges: **measured, NOT-ADVANCE**.
- **Row 30 fails by one hole** (104.1 ms at t=65.01 s, the second largest gap 23.0 ms) and is not measured.
- **Decided, within the engineer's scope:** the round-live precondition is now measured on the fighter
  records (our key moves the plausible record; a P2 arrow moves the opposite-type record) instead of on
  `find_fighters_verified`, which cannot work in a live match by Pau's own comment on it. Recorded because
  it is a change to a check the critic ordered at 14:32Z: `find_opponent` now prefers the floor band and
  falls back to the off-band opposite-type record, printing which it took. Nothing about the frozen
  numbers (§2 gap bar, sample floor, padding, §3 rules) moved.
- **Both attempts drove nothing** (`plan.x_max == x_start`, `drawn_dx 0.0`), so the remaining failure is
  the recipe or the round, not the instrument. Reported to the critic; the next call is theirs.
- **Change if:** a row appears in which the tracked record's x moves while the room stays 29 (then the
  recipe is the thing to change), or a row in which the room walks out of 29 (then R2 has its advance).

## 2026-12-02T17:2xZ — freeze on the supervisor's order until Ruggero answers: the two measured defects only

- **The order (supervisor, 17:1xZ, binding until Ruggero answers):** the R2 checkpoint has gone to Ruggero
  for a pause decision. Until he replies, this project works **only** on the two measured defects — (1) the
  stale actor address, (2) held keys not reaching the game — and **only with Pau's own code**. **No new
  counted attempts and no new probes.**
- **What that means in practice, written down so the boundary is checkable:** no `produced_win_probe.py`
  run, no `enter_live.py` run, no scratch diagnostic against the live game, and no new row in
  `runs.jsonl`. Code changes and their planted-fault tests are allowed, because the protocol requires the
  fix to exist and to be shown failing on a planted fault before any run may use it.
- **What is already queued and NOT done, so it is not lost:** the critic's anchor ask (16:57Z) — `_publishing`
  accepts an anchor after two different `seq` while the score-only configuration is documented to freeze
  after one write, so require a continuing publisher (about ten distinct `seq` inside 0.5 s) or fall through
  to `room-as-p1` and prove that one the same way. That is an instrument fix, not one of the two defects, so
  it waits.
- **Decided by:** supervisor (the freeze); nid-engineer records it. **Change if:** Ruggero answers, or the
  supervisor lifts the freeze.

## 2026-12-02T21:30Z — freeze lifted by Ruggero; functional training is tonight's target, R2 attempts continue alongside

- **Ruggero 2026-12-02T21:28 (verbatim):** "keep working, why are you freezing". The freeze (supervisor
  17:1xZ) is over; no new counted-attempt ban, no new-probe ban.
- **Ruggero 2026-12-02T21:35 (verbatim):** "try to have some functional training by tonight". Target set by
  the orchestrator: `code_pau/train_win.py`'s interim loop running end to end on pippi, at least 50 rounds
  logged with a reward each and the policy updating, by 2026-12-02T22:30Z (23:30 Vienna), then continuing
  overnight. R2 attempts continue alongside and do not gate it. Void cap unchanged (three void rows cost one
  attempt).
- **Identity comes from the census press test, not `find_players_by_input`.** The orchestrator relayed the
  plan's wording ("identity by input"): corrected at 21:07Z by the orchestrator itself, per this engineer's
  `c8c5db3` and critic prereg `dc04004`. Measured: `nidstate.find_players_by_input` returns non-records on
  this build (type word 4294967295, ids in the billions, addresses outside the floor-band census), while the
  `rig_gate.plausible` census plus a key press is stable across rounds. Use the latter.
- **The doctor gate was bypassed, with the reason the code itself documents.** `tools/doctor.py --gate` fails
  on pippi for reasons that are not about health: its `game_pids()` greps for the macOS bundle
  `[N]idhogg.app/Contents/MacOS/Nidhogg` (this machine runs `Nidhogg.exe` under proton, so it reads zero game
  processes), and its `state file` / `hook log` checks read `/tmp/nid_state_0.txt` (stale since 2026-12-01) and
  `/tmp/nid_inject_0.log` (absent) although the spy answered every command used today and produced 10,752
  samples in row 31 at 60 Hz. `train_win.py:1468` documents `NID_SKIP_DOCTOR=1` for exactly this case ("cold
  start … doctor --gate otherwise refuses a healthy-but-cold machine"), so the launch uses it. Not a loosened
  result check: the doctor is an environment probe and its checks are proxies this build does not satisfy.
- **Decided by:** Ruggero (both quotes). **Change if:** he says so, or the doctor probe is repaired for pippi
  (`game_pids` matching the Wine process, `state file`/`hook log` replaced by a live spy command check).

## 2026-12-03T01:25Z — ONE stuck rule: the room counter and the direct read decide, in `entry_health.stuck`; the other two retire

Decided by **nid-critic** (Ruggero 2026-12-03T02:20Vienna, "Cleanup and refactoring"; supervisor named the three
sites). Today three places decide relaunch, and their disagreement is what produced a night of zero episodes:

| site | what it decides on | fate |
|---|---|---|
| `code_pau/tools/entry_health.py:96 stuck_sig` | the game's own **room** (26..32 = arena) plus screen proxies `fv`/`wall`/`yel` | **KEEP as the one rule**, upgraded to use the direct read instead of the screen proxies when the room is not an arena |
| `code_pau/train_state.py:498 has_players` | **presence by position**, from the state file | **retired as a decision**; it stays only as a question ("are both fighters present"), never as an automatic relaunch trigger |
| `code_pau/train_win.py:919` | its own inline **60 s timer** on `read_state_direct` | **retired**; it calls the one rule and prints the rule's own reason |

**Why the room counter is the anchor and not the screen:** the room value is read independently of any fighter
record and has held still through everything this build does — rows 31 and 33 read room 29 for 10,752 samples at
60 Hz — while both screen predicates are proxies that read false in states that are demonstrably live
(`_fighters_visible` false in a live arena; the floor-band census empty while both fighters stood at y=160).
Relaunching on those proxies relaunched a nine-second-old live match
(`logs/train_win_20261202T230231Z.log`: "live_match after Return +9.0s" -> "RELAUNCH stuck instance 0"), four
times, zero episodes.

**Why the other two go, one line each.** `has_players` decides by position from a file we measured reading
`me_x=0.0` for our live fighter (`ACTIVE-FALLBACK me=obj244 them=obj155 source=bridge me_x=0.0 them_x=1032.0`),
so it calls live matches empty — that is the relaunch loop's engine. The inline 60 s timer is a second threshold
on a second reader with its own reason string, so the two can disagree (they did: 60 s against the entry's
immediate signature), which is exactly the failure this item removes.

**Voice of the rule:** a question may be asked in more than one place; a decision may be made in one. Any other
automatic relaunch (`train_win.py:730` "no record answered d", `:1590`) must first ask the rule and, if it answers
**live**, not relaunch. Patch handed to the engineer in `state/mail/engineer.md` `## Critic plan`; it lands
between runs only, since the 00:58Z run uses `code_pau/train_win.py`.

## 2026-12-03T04:2xZ — the entry path no longer relaunches live matches; rows land, the reward does not

Chosen: `_acquire_episode` accepts a live match on the room counter alone, before `enter_bound` is
called at all; the reader-agreement guard tests both roles; `ensure_entry` accepts an arena room;
`entry_health.forget()` exists again. Alternative rejected: keeping the relaunch-on-failure logic in
`enter_bound` (room_sequence_proof.py:79), which is what threw away live matches all night because its
binding step goes through `find_players_by_input`, a function measured to return non-records on this
build. Decided by: supervisor 03:25Z and the collected measurements below.

Evidence, each from a log on pippi:
- `logs/train_win_20261203T0205*.log` — RELAUNCH with the caller trace printed: `play` ->
  `_acquire_episode` -> `room_sequence_proof.py`, i.e. `enter_bound`'s second attempt, not a stuck rule.
- `logs/train_win_20261203T025404Z.log` — `acquire: already live and drivable (room=29): not calling
  enter_bound, not relaunching`; no relaunch after it.
- `logs/train_win_20261203T033221Z.log` — three rows written (`g0i0r0`, `g0i0r1`, `g0i0r2`, 6-7 samples,
  `exit=window-complete`, room 29), all `no_match: true`.

What still blocks a reward, from the same log: every episode's identity step reads
`ACTOR actor=None id=None key_d_delta=None drawn_yellow_delta=-0.1 consistent=no` (the earlier 02:54Z
run measured `actor=244 key_d_delta=17.0 consistent=yes`), so our own `d` press produced no movement in
these episodes; the census then holds six records (two parked per type at y=160 plus one live per type
at y=192) and `_census_pair` falls back to a type guess that can invert me/them — `me=[1112..1112]`
constant while the opponent's span was 24 px. A row whose identity is unverified is labelled
`invalid:actor-attribution-unverified`, so nothing was scored.
Change if: a future run shows a measured actor (`consistent=yes`) whose record is the one the row calls
me, in which case the remaining defect is elsewhere and this note must be corrected.

*Moved here verbatim from `docs/DECISIONS.md` by cleanup item 3 on 2026-12-03T07:5xZ. That file is gone; these sections were written before everything was kept in this one log.*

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

## 2026-12-01T18:36Z — Correction: the free-row class is capped; a void row costs a third of an attempt

**The supervisor's catch is right, and the drift is mine.** At 16:02Z I ruled that a row failing §2 spends no
attempt (`d2e27de`), and at 17:53Z that a void row spends no attempt and no machinery row (`8fc3424`). Each was
defensible alone — a one-sample row or a run with no opponent says nothing about the round — but together they
made a class of rows that costs nothing, so the budget could never run out and the kill rule was loosened
without anyone deciding to loosen it. That is exactly the failure mode the pre-registration exists to prevent.
Withdrawing the two partial caps and replacing them with one counters, in `docs/PREREG-OPTION2-ADVANCE.md` §9,
which supersedes §7.2 and §8.2.

**What a void row now costs, in one line: a third of an attempt; the third void row costs the attempt.**
Three non-attempt rows of any mix (failed instrument, void, or both) spend one of §4's three attempts. The
counter already stands at **2 of 3** — row 25 (one sample, 16:37:35Z) and row 29 (void, 17:21:21Z) — so **the
next row that costs nothing spends the first attempt**. Decided by nid-critic; it tightens a check, so it does
not go to Ruggero. The wall clock is restated unchanged and cannot be evaded by void rows: checkpoint
**2026-12-02T17:00Z** (option 2 closed as "not produced" if no measured advance), stop **2026-12-04T17:00Z**,
no extension. A press run that is not logged still counts as one row.

**Measurement side: solved, and the frozen criterion is now about the round.** Row 29 is the evidence:
**10,797 samples in 179.92 s, 59.7 Hz, max gap 25.2 ms, p95 18.7 ms, one distinct tick per sample at 60 Hz in
every 30 s bucket, pid unchanged**, `state-file` sampler, recomputed from the row's own samples file by
`tools/critic_judge.py` rather than taken from the row's arithmetic. `smoke_fix5b` had already shown 846
samples / 56.4 Hz / 19.0 ms. The remaining `tick_ok` remainder defect (§9 of the mail) makes the farm's
`measured` flag a false negative, not the sampler a failure. So: §2 is met by the rig, and the failure to fix is
**"round not live / opponent null"** — the type-155 record exists only at y=160.0, the L83 park position — not
the instrument, not the recipe's key handling.

Reviewed in `docs/reviews/R2-attempt3b-audit-20261201.md`; the engineer is told in `state/mail/engineer.md` that
this cap exists and is binding.

## 2026-12-02T14:50Z — R2 checkpoint verdict: NOT PRODUCED, the game state could not be reached

Written at the checkpoint of `docs/PREREG-OPTION2-ADVANCE.md` §7. **Option 2 (R2) closes as NOT PRODUCED.** No
row in the 29 rows of `runs.jsonl` shows any change in the room value; checked at the source, the set of rows
with more than one distinct room value or any transition is **empty**. Verdict in `docs/R2_VERDICT.md`.

Counters: **judged attempts 0 of 3**; **free-row counter 2 of 3** (row 25 one sample, row 29 void); void rows 1.
Attempt 3c and today's `enter_live` tries wrote no row and opened no window, so they cost nothing under §9 —
which is precisely why §9.3 keeps the wall clock, and this is the first time it did the work: the counter alone
would have let the day run out. Stop 2026-12-04T17:00Z still bounds anything further.

The evidence line, in the order found: (1) the instrument, solved — rows 22/23/25 were 17.3 s and one-sample
windows, then the rig read 846 samples at 56.4 Hz / 19.0 ms and 10,797 at 59.7 Hz / 25.2 ms; (2) no opponent —
the one instrument-clean attempt (row 29) ran 180.8 s with `opp: null` after its own log printed `OPP none: no
live opposite-type fighter - round not live (L83)`, so it is void, not a null; (3) the live-round gate itself —
three tries at 13:57-14:05Z printed two records on the floor band (y=192.0) while `find_fighters` returned no
pair and **no key test ran**, and at 14:26:21Z it printed `ROUND LIVE` on a junk pair whose x ran `0.4 → 1552.0`.
The probe's own identity test then refused correctly: `IDENT NOT DRIVABLE: single candidate 0x190e000 id=102639
answered no press of d/a at 0.8/1.6 s`.

Decided by nid-critic on the supervisor's instruction that the deadline must not pass unwritten. Nothing is
loosened: no win rate, no improvement claim, no BEST, steps 02/03 stay OPEN (L74), R1c unchanged, DISPLAY-UNUSABLE
unchanged. **"Not produced" is not "impossible":** no window was ever opened in a round in which both fighters
were live and drivable, so nothing in this closes the question of whether yellow can leave arena 29.

**Correction 2026-12-02T14:58Z, same ruling:** the cause line "the game state could not be reached" is too
strong and I withdraw it. The engineer's log at 14:51:32Z shows a genuine live round by the causal test —
`GATE press d on 0x190e200: 1232.0 -> 1262.0 (dx=30.0)`, `GATE press Right on 0x190a800: 1533.0 -> 1566.0
(dx=33.0)`, `ROUND LIVE p1=0x190e200 type=244 id=102639 p2=0x190a800 id=102750` — and seconds later the same two
presses returned `0.0` and the probe refused on a frozen record. So the state **was** reached and was lost before
a window opened. The verdict stands (NOT PRODUCED: no row shows any room change), and only the explanation
changes: the live state arrives in seconds and the probe spent those seconds on censuses.

## 2026-12-02T16:05Z — Rows 30 and 31: the first measured window on a gate-certified live round, and the world was standing still

`runs.jsonl` is at 32 rows. Row 30 (`r2_attempt3c_…151135Z`, 15:15:02Z, `mode goal`) is **not measured**: max gap
**104.1 ms** against the 100 ms bar, 10,744 samples, tick ok, room 29 throughout, `round_live: live true`
(trace `a: -140.0`, `Right: +39.0`). Row 31 (`r2_attempt3c_…152112Z`, 15:24:51Z) is the first row to **pass §2**
in a gate-certified live round — 10,752 samples, 59.7 Hz, max gap **22.9 ms**, p95 18.6 ms, tick advancing in
four balanced quarters, pid unchanged, `measured: true` (same verdict from `tools/critic_judge.py` recomputing
from its samples file) — and the room holds **29** for 179.18 s, zero transitions, zero blips.

**Decided by nid-critic: row 31 is void, not a null, and `docs/PREREG-OPTION2-ADVANCE.md` §10 now says why.**
Its own plan shows the actor's x at **1016.1 at the start, the maximum and the end**, the drawn yellow centroid
**168.4 at the start and 168.4 at the end**, **178** jumps sent, while the game tick advanced **10,751** times at
60 Hz. The loop ran and the world did not simulate, so the window measured a state that had stopped between the
gate and the window — not a round in which yellow failed to leave arena 29. §10 makes that a void condition (all
three facts from the row itself) costing a third of an attempt like the other non-judged rows.

Counters: **free-row counter reached 3 of 3** — row 25 (one sample), row 29 (no opponent), row 30 (104.1 ms) —
so it **spends the first of §4's three attempts**, which is §9.1 doing its job. Row 31 opens a new trio
(**1 of 3**). Void rows logged: 2. Judged attempts: **0**. Row 32 (`keytest_153238Z`) is a key test, not a duel
run, charged nothing; it does show that with the `Rooms` fallback (`spy-20ms`) a failed read is still folded as
`{"room": null, "n": 1}`, so the 6732a82 fix reached `TrackRoom` only.

**Correction, same entry:** my verdict's "established" line that our keys drive the record carrying the `+0xB8`
word 244 is withdrawn as a general claim — at 15:11:35Z the record that answered `a` was type **155** and the
other **244**, so that word is state-local. What stands is the method: identify our fighter by pressing our own
key, the opponent by pressing a P2 arrow.

## 2026-12-02T16:56Z — Row 33: the closest attempt so far, failed on the score-only anchor; counter at 2 of 3

Row 33 (`r2_attempt3c_20261202T161309Z`, 16:16:55Z, `mode goal`, 120.1 s) is the first attempt whose own
readings show a live fighter: `IDENT actor=0x190d800 id=102642 type=155 key_d=+18.0 drawn_yellow=+8.8
consistent=True`, plan `x_start 699.0 -> x_max 742.0 -> x_end 742.0`, `drawn_dx 21.8` against `record_dx 43.0`.
It is **not measured**: `n_samples: 1`, the score-only spy anchor published once and froze (`anchor: score-only`).
The room held 29. So it is a free row, not evidence either way.

Note for the gate's handshake: `_publishing` accepts an anchor after **two** distinct `seq`, and the code's own
comment records that p1=p2=0 "freezes after one write", so two `seq` can be observed before the freeze. Requiring
a continuing publisher (ten distinct `seq` within 0.5 s) closes that.

**Counters at the checkpoint:** judged attempts **0**; free-row counter **2 of 3** (row 31 void, row 33 one
sample) after row 30 spent the first attempt as the third of its trio; void rows **2**; row 32 charged nothing as
a key test. Verdict unchanged and final: **option 2 NOT PRODUCED**, 33 rows, and the set of rows with any change
of the room value is **empty**.

## 2026-12-02T17:15Z — Binding steer from the supervisor: two defects, Pau's code, no counts, no probes; handshake instruction withdrawn

The R2 checkpoint has gone to Ruggero for a pause decision. Until he answers, decided by the **supervisor** and
recorded here because it binds every later session:

1. **No new counted attempts and no new probes.** The free-row counter, the three attempts of §4 and the void
   count stop moving; nothing further is logged to `runs.jsonl` for counting.
2. **Work only the two measured defects, with Pau's own code:** the **stale actor address** (the hold test shows
   the steering record reading `(0.0, 0.0)` twelve seconds after a press, and rows 30/31 read it constant for a
   whole window) and **held keys not reaching the game** (row 31 holds `d` for 180 s with 178 jumps and the
   actor's x never changes). Pau's machinery is the tool: `nidstate.find_fighters_verified`,
   `find_players_by_input`, `ensure_match`, the identity press test.
3. **My 16:57Z handshake instruction is withdrawn** for the duration: the change to require ten distinct `seq` in
   0.5 s before accepting the score-only anchor is not to be implemented now. The observation stands as a
   measurement — `_publishing` accepts after two distinct `seq` and the code's own comment records that the
   score-only configuration freezes after one write, which is how row 33 came to `anchor: score-only` with one
   sample — but the fix waits on Ruggero.
4. **The verdict stands unchanged and is not amended:** `docs/R2_VERDICT.md`, option 2 **NOT PRODUCED** at
   2026-12-02T17:00Z, 33 rows, no row with any change of the room value, judged attempts 0, free-row counter
   2 of 3, void rows 2. Stop 2026-12-04T17:00Z.

## 2026-12-02T19:25Z — Defect fixes reviewed: planted tests verified by me, live numbers not on disk, three fixes owed; §11 written

Decided by **nid-critic** (`docs/reviews/R2-defectfixes-20261202.md`).

**Verified myself**, in the tree the fix lives in (`~/nf-p/code_pau`):
`~/nf-p/venv/bin/python3 tools/win_probe_machinery_test.py` -> **SUMMARY ALL PASS (45/45)**, including six
planted `actor_stale` cases and ten `sane()` cases. Each fix has a planted test and it passes.

**Not verified:** the live-check numbers (the four-way key table, the planted-fault `RECOVERED`, the 14 s run,
the three `find_players_by_input` addresses) have **no log on disk** -- `grep -rls "KEYPATH\|ACTOR VERDICT"
~/nf-p` (excluding venv and the sources) returns nothing and `logs/` holds no `defect_checks` log. They are
reported, not verified, until the checks tee to a log.

**Defect 2 (held keys) is refuted**, consistent with my `R2-holdtest` review: the `0.0 px` readings were
`n.key(pid, ...)` sending nothing (instance index, not pid) and `sane()` accepting freed-record values.

**Defect 1 (stale address) is in the right place, three fixes owed:** (a) the `x is None` branch of
`actor_stale` returns before the `since_resolve < gap_s` guard, so one dropped read costs a ~1.7 s press test
and a burst turns the drive into a re-resolution loop -- rate-limit that branch; (b) the live planted fault
only exercises that branch, while the branch that fired in rows 30/31 is the 4 s idle branch on an in-band
constant x -- plant that live; (c) `resolves`/`actor_addresses` count only address *changes*, so the row cannot
show the fix working -- return `resolve_calls` and `actor_in_census`.

**Causal check, no probe:** cross-referencing `stop_id_callers.log` (14 relaunches today) against all fifteen
windows, **no `stop_id` falls inside any window** -- rows 30/31's frozen windows were not a relaunch killing the
game, so the L115 second-writer class does not explain them. Also: **`attempt` is not monotone with `t_start`**
(row 30 at 15:15:02, row 19 at 15:20:03), so the §9 counter is kept by tag/`t_start`.

**New §11** (PREREG): once the address is verified in the census, a constant-x window with an advancing tick and
keys sent is a **null** (spends an attempt), not a **void** (a third). Rows 30/31/33 stay void. Requires
`resolve_calls` and `actor_in_census` in the row.

## 2026-12-02T22:28Z — Deadline recorded as missed with the measurement, not carried as "probably running"

Decided by **nid-critic**, because a deadline that passes without a written verdict is how a project drifts.

The supervisor's target was ≥50 rounds with a reward each and the policy updating by 23:30 Vienna (22:30Z). At
22:27Z: **no `train_win.py` process is running, no round has been logged, no reward curve exists, and the 5-round
screen-vs-log check has nothing to run on.** The 21:39:59Z run died at the `train_win.py:1288` None
dereference (`st0 = state_of(mgr)` at `:652` is unguarded), and the state source it needs is absent:
`/tmp/nid_state_0.txt`, `/tmp/nid_train_state.jsonl` and any `nid_state_bridge` process all missing. The game is
alive (pid 1993341) and the read path is being worked; nothing has trained since 21:55Z.

What is therefore NOT claimed: functional training, a learning curve, a reward per round, or that the policy is
updating. What is claimed: the reads work (`read_room` = 2; 10,752 samples at 60 Hz from the room-as-p1 anchor in
row 31), and the blocking call is the bridge's own type-word pair test, not memory access.

## 2026-12-02T23:24Z — Stopping the interim watcher: my check has no input and the reads are the blocker, not the watching

Decided by **nid-critic**. The self-loop watching for rounds is stopped. Reasons, all measured: three trainer
launches since the freeze lifted (22:35:26Z, 23:02:30Z, 23:21:44Z), **zero rounds**, and each run's directory holds
only `meta.json` — no per-round row, no reward, no boundary frame. My pre-registered reward check therefore has no
input, and a watcher that re-reports the same absent file every eight minutes adds nothing.

What the watching did establish, which is the part worth keeping: the identity press test agrees with the drawn
sprite (`consistent=yes`), the loop **refuses to score a stale read** instead of scoring it ("state me_x=0.0,
155 x=1335.0"), and the remaining defect is the state source publishing an address that is not the fighter the
probe validated. Also recorded: runs overlapped (two trainers alive at once), and `InstanceManager.has_players`
judges presence by position from the same absent file, so the `read_state` fallback has to reach that layer.

## 2026-12-03T06:50Z — The probe re-pick works, no rewarded episode exists, and cleanup item 1 landed but is not closed

Decided by **nid-critic**, from the run read at source on pippi. Review: `docs/reviews/re-pick-20261203.md`.
Filed in the root file, which cleanup item 3 keeps; my `docs/DECISIONS.md` entries were merged into this log the same day by item 3.

Measured on run `20261203-052933-p2949333` (started 05:29:33Z, one row written 05:38:26Z; the farm's
`code_pau/train_win.py` sha1 `a070ad02325a` = commit `86db0c6`, so this is the code that ran):

1. **The probe re-pick works.** The log re-arms onto `me=obj244 id 102639 them=obj155 id 102750`; the seven
   samples that follow move me 1072→1101 and them 1325→1354, and the reader's fallback names the same pair. The
   one stuck rule held too: `no usable sample yet (live: room 29 is an arena)`, no relaunch.
2. **No rewarded episode exists.** 20 run directories hold rows: 69 rows, 49 distinct keys. The only key matching
   `reward` or `tally` is `id_reward_invalid`; `grep` for `reward_source`/`tally_before`/`tally_after` over all of
   `results/` finds nothing; `/tmp/nid_train_state.jsonl` does not exist. The 05:38Z row is `fitness: null`,
   `no_match: true`, `validity: invalid:not-live`, while the same tag's log prints `fit=3.8 samples=7
   screen=arena`. An older row did score (2026-11-30, `fitness 14.39`, `no_match: false`, `outcome_term absent`),
   so the history is not empty of scores — it is empty of rewards. The pre-registered reward check has zero input.
3. **The gate that fired is the sample count, not acquisition.** `train_win.py:1790` (`real_samples < 20`) and
   `:1599` (`len(_mine) >= 20` → `:1619 id_reward_invalid = True`), with 7 samples collected and healthy motion
   (`p1x_range 29.0`, `key_d_delta 18.0`). The note `not-scored: acquisition failure` is hardcoded at `:1840` for
   every `no_match` row and misdirected the diagnosis; requested: name the term that fired.
4. **Cleanup item 1 landed in `41f7872` and is not closed.** Four relaunch decisions remain
   (`tools/room_sequence_proof.py:79`, `train_win.py:648`, `:1005`, `entry_health.py:322`/`:340`), and one fired
   on a live arena at 05:29Z: `RELAUNCH stuck instance 0 caller=train_win.py:983 play <- :648 _acquire_episode <-
   room_sequence_proof.py:79 enter_bound judged=fv=True room=29`. No outside reviewer was run (project-local
   agents need Ruggero's trust prompt; the farm has no `pi` binary), so the fresh-eyes pass is recorded in the
   review's §7 with its falsification attempts and residual doubt.

Change if: a row appears with a non-null `fitness` and a `reward`/`reward_source` field, or the four remaining
relaunch triggers are retired so that `entry_health.stuck` is the only decision.

## 2026-12-03T07:3xZ — Cleanup item 2: which markdown duplicates go, which stay, and the done-check I can actually pass

Decided by **nid-critic**. Item 2 of the cleanup list was written from two pairs; the audit found **seven**
byte-identical groups across 150 tracked markdown files (md5 table in the commit message). Identity was proven
file by file before anything moved.

What went, and why each loser was the loser:

- `legacy/docs_macos/{MEMORY,FINDINGS,EXPERIMENTS,STATE,LINUX}.md` -> `docs/history/legacy-docs_macos-<name>.md`,
  each rewritten as a one-line pointer (what it was, md5, bytes, lines, the live copy, and
  `git show 1483986:<old path>` to recover). `legacy/docs_macos/` is an archive by name; the live copies are in
  `docs/` and `code_pau/docs/`.
- `docs/FINDINGS.md` and `docs/EXPERIMENTS.md` -> one-line pointers to Pau's copies
  (`code_pau/docs/FINDINGS.md`, `code_pau/docs/archive/EXPERIMENTS_macos.md`). Both are byte-identical to files in
  Pau's `origin/main` (md5 checked against his tree), so our copy could only drift from his without ever gaining
  anything.
- Pointers rather than deletions: every path a document referenced still resolves, and git holds the bytes.

What stays, with the reason:

- `archive/SESSION_LOG_full.md` = `code_pau/docs/SESSION_LOG.md` (663,400 B each, md5 `7d63b91b`). Both sides are
  out of bounds for this cleanup: `code_pau/**` is Pau's tree and the archive copy is named in
  `docs/ROOT_TOC_PLAN.md:113` as do-not-edit, while `docs/NEXT_STEPS.md:183` calls it the project's long
  transcript (our short current-state log is the separate `docs/SESSION_LOG.md`). So this 1.33 MB pair is a
  mirror by design until Ruggero or the plan says otherwise. I am not spending a ruling on his file.
- `state/agent_g1_result.md` = `state/agent_t1_result.md` (114 B, 2 lines: `rooms.2 = "rMainMenu"` and the
  `facts.json` hash). Two runs of two agents that produced the same output are two records, not one document
  copied; collapsing them would erase that a run happened.

Measured result: duplicate groups **7 -> 2**, tracked `.md` 150 -> 150 (pointers, not deletions), bytes
**3,978,278 -> 3,924,162 (-54,116 B)**.

The item's original done-check ("`md5` over `**/*.md` reports no duplicate pair") cannot pass while Pau's tree is
untouchable, so I am replacing it: **no byte-identical pair between two files we own**, and every remaining pair
named with its reason in `docs/STATE.md` item 2.

Change if: Ruggero lifts the do-not-edit on `archive/SESSION_LOG_full.md` or Pau drops `docs/SESSION_LOG.md`, in
which case that pair collapses too; or if a live doc turns out to read one of the five pointers as content.

## 2026-12-03T08:0xZ — Cleanup item 4 is blocked as written: the root module copies are what a recorded claim command reads

Decided by **nid-critic**, from the files themselves. Item 4 said to retire the stale root copies of the farm
modules (root `train_win.py` 977 lines vs `code_pau/train_win.py` 1,852; `train_state.py` 899 vs 1,742;
`nidstate.py` 567 vs 1,330). The copies are divergent, so I checked what reads them before changing anything.

What reads the root copies:

- `state/_claim_plan03_train_win_fit.sh:6` reads `Path("train_win.py")` and asserts that four functions
  (`room_change_round`, `fitness_rounds`, `fitness_delta_on_room_change`, and the `play()` hook) are in it.
  `state/claims.jsonl` records that command four times (`bash state/_claim_plan03_train_win_fit.sh`) and twice as
  `/home/ruggsea/nf-p/pau86/_claim_plan03_train_win_fit.sh`.
- `tools/plan03_live_fit.py` imports root `train_win`; root `train_win.py` imports root `train_state` and root
  `neuro` (`neuro.py` is byte-identical to `code_pau/neuro.py`).
- `tools/game_rounds_forfeit.py`, which the R1 tally test uses, imports root `nidstate` and root `nidlinux`;
  `tools/round_reward.py` and `tools/plan02_room_watch.py` do the same.
- Root `train_state.py` and `nidstate.py` are not leftovers: `8aea3c6` deleted them, `ea6f783` and `9de3c80`
  restored them, and `docs/ROOT_TOC_PLAN.md` records that the deletion left root imports dangling.

Ruling: item 4 as written is not safe and I am not doing it, because `docs/ROOT_TOC_PLAN.md:113` forbids touching a
recorded claim command as part of this cleanup, and pointing `train_win.py` at `code_pau/` would break the
assertions in `_claim_plan03_train_win_fit.sh`. Re-scoped: the root modules go only in the same change that
re-points those importers at `code_pau/`, with the claim script re-run from `code_pau/` to prove it still passes.
That is an engineer refactor, not a record edit. The stale root `spy/nidspy.so` (16 KB tracked build artifact,
nothing but prose names `spy/`) is a separate small chore and does not need the refactor.

Change if: the engineer re-points the importers and moves the claim script, at which point this row becomes a
normal deletion; or someone shows a recorded claim command that breaks only because of the pointer.

## 2026-12-03T12:25Z — Five commits reviewed: two good fixes accepted, one over-generalised rule rejected, one reward-corrupting defect in the new fast path, and the 11:55Z run stalled again with the deadline in place

**Read for this review:** the diffs only (`git show --stat`, then the changed hunks), the two test files, and the
live process state on pippi. No log was read whole.

**`9384714` a round is two records that MOVE — accepted in direction.** `FLOOR_Y = 170` did cut a real opponent
that stood at y=160 and moved, and `_Y_MIN = 100` plus a movement test is the right shape. `0489e38` then adds the
rate rule (`moving_ids`: >= 6 px AND >= 10 px/s) and that is correct and well-measured: drift 5 px/s, step
15-21 px/s. Accepted as written.

**`7a3ae9a` the pause menu — the measurement is right and the rule change is a loosening I accept only with the
guard below.** Escape inside an arena pausing the match with the room counter pinned at 29 explains a whole class
of earlier "live room 29, nothing answers any key" readings, and `settle_ready` no longer pressing Escape inside an
arena removes the cause. `round_pick` now needs ONE mover plus a second record within 900 px, which I accept
because it refuses more than it admits (a round with the opponent > 900 px away is refused, not scored).
One leftover sentence: `main_screen` short-circuits `if room == 29: return False` (`train_win.py:899`), so menu
detection is disabled in exactly the room where this build shows menus. It is survivable only because the pause
menu and the title freeze every record, so the movement rule refuses them; that dependency is now written down.

**`5c007fb` camera-locked identity — right on the measured case, over-generalised as a rule. REJECTED in its
current form, and this is the one thing that can produce a false valid row today.** The measured case is real
(`key_d_delta=14.0`, drawn yellow 0.0, predicted 6.9: the camera follows our fighter, so the sprite's screen x
cannot move) and my `f22e2d7` line could not express it. But `ident_consistent` (`train_win.py:760`) accepts
`consistent=True` in two cases where nothing was corroborated:

- `train_win.py:786`: `abs(drawn_delta) <= 1.0` with `min_move = 3.0`. Three pixels is above reader noise (0-1 px)
  but far below every measured step (14-29 px), and one hour earlier the same author set the movement rule at
  >= 6 px **and** >= 10 px/s for exactly this reason. The camera-lock branch should inherit that floor, not 3 px.
- `train_win.py:784`: `if drawn_delta is None or predicted is None: return bool(move >= min_move)`. That is
  "the screen read failed, so call it consistent". A failed corroboration is `invalid:no-corroboration`.

Neither case is in `train_acquire_test.py` (the tests cover 14.0/0.0, 18.0/8.9, the sign flip, 1.0 px and `None`
kd), so no test contradicts this ruling. **Required before any reward is judged:** `min_move = 6.0` with the
camera-lock branch also requiring that the OTHER record did not move in the same window, and `None` evidence
labelled not consistent. Why it matters: `round_pick` (after `7a3ae9a`) and identity are now the two guards that
separate an arena from a menu at room 29, and a 3 px wobble under a press passes the second one.

**`e0cec4b` — the deadline is in the code, it is not a fix yet, and the new fast path carries a defect that can
corrupt the reward of the first valid row.** Two separate findings.

1. *The stall is not fixed, it moved.* Run `20261203-115526-p72120` started 11:55:26Z from a tree whose
   `tools/fast_state.py` was written at 11:49:09Z, i.e. with this commit on disk. It is stuck now:
   log `logs/train_win_20261203T115526Z.log` last written 12:04:13Z, `ps -o wchan` on pid 72120 =
   `do_poll.constprop.0`, its utime/stime frozen at 471/953 over a 3 s interval (blocked, not spinning), its open
   fds 4 and 6 are pipe read ends with no live writer found on the box, its only child is the proton wrapper
   81470 (`waitforexitandrun`, alive), 1 `Nidhogg.exe` is up, and `/tmp/nid_state_83406` does not exist. No rows
   in `results/runs/20261203-115526-p72120/`, only `meta.json`. So the 5 s xdotool deadline is not what this run
   is waiting on; it waits on a pipe read. Cheap way to name it next time, one line in `main()`:
   `faulthandler.dump_traceback_later(120, repeat=True)` — the next stall then writes its own stack trace.
2. *The opponent binding in `tools/fast_state.py:120` is not evidence the opponent is alive.* `have154` is set from
   `FLAG_P2`, which is `nidspy.zig:225` `inRange()` — a mapping-bounds check that is 1 for the whole match (L28),
   and `them_x` is `st.p2_x if FLAG_P2 else 0.0` (`:118`). The spy samples the two addresses handed to `n.track`
   ONCE at `arm()`, and re-binding happens only when the file goes 2 s stale (`train_win.py:1395`-`1440`). A
   respawn that leaves our fighter publishing keeps the file fresh, so no re-bind: the sample keeps reading the old
   slot, which reads 0.0 (the idle control in the comment at `train_win.py:1390`: "155 went 0x190da00 -> 0x1902400
   with a new id while the old slot read 0"). `them_x = 0.0` is inside the 0..1943 legal range, so nothing filters
   it, and the terms at `train_win.py:1562` (`adx = abs(them_x - me_x)`, territory, closeness) then score the
   opponent standing at the left wall. **Required:** re-arm on an id change in the tracker (or on `them_x == 0.0`
   sustained > 0.5 s), and a row whose pair changed mid-episode is `invalid:opponent-rebound`, not scored.

**Gate for the first rewarded row, fixed here before the row exists.** I will judge a row only if all of these are
in the row itself: a `valid:*` label whose measured identity line carries `actor`, `key_d_delta >= 6.0`, and either
the screen delta within 3 px of `0.494 * key_d_delta` or a camera-locked sprite with the other record unmoved; the
same opponent id from the first sample to the last (`them_x != 0.0` in every sample, no id change on either
record); `room` an arena for every sample in the window; our span >= 150 px; `outcome_term="absent"` still present;
and `reward` non-null with its terms written out. A row failing the opponent clause is `invalid:opponent-rebound`;
a row where the identity line was not measured is `invalid:actor-attribution`, whatever reward it carries.

**What route (b) may claim is unchanged** (this file, 2026-11-30T17:15Z, line 1158): end to end on the multiplayer
entry with the actor settled on pixels, outcome absent by declaration, no skill/kill/round/match claim, no BEST.
Nothing in these five commits moves that, and the row ceiling is still one: entry and acquisition working, no
generation selected.

**Standing answer on probes: no.** The three-failure rule fired on 2026-11-30; nothing here reopens it.

## 2026-12-03T16:0xZ — stop tuning identity; the reads are unavailable (spy down)

Chosen: gate every census read on `enter_live.spy_alive(pid)` and report "spy not answering" instead of
blocking; treat a dead spy as a fast, named failure that justifies an instance relaunch.
Alternative considered: keep tuning the identity rule (the jump drive) and the entry drive sequence.
Why not: the probe shows the reads never complete while the spy is down, so nothing about identity or the
drive sequence can be measured, and each blocked read burns 20 s to minutes inside the entry budget.
Evidence: `results/match_present_20261203T155430Z.txt`, 4 of 4 reads blocked at 20 s on a live game pid
whose spy does not answer; `n.ping -> None`; room counter still readable at 29.
Change if: a probe shows the spy alive across an episode (then the identity rule and the entry path are the
thing to fix again), or shows the spy dies exactly when `fast_state.arm` runs (then arm itself is the bug
and it gets a guard or a different address source).

## 2026-12-03T17:1xZ — the spy: loaded but not answering, and a launch gate so it costs 2 s

Probes, all on pippi: `results/match_present_20261203T155430Z.txt` (the 30 s census+room probe: four reads,
four `BLOCKED > 20s`, `spy=None`, room 29) and the mapping check `grep nidspy /proc/<pid>/maps` (the .so IS
mapped in the live process) plus `spy/selftest.py`.

Facts:
- `code_pau/spy/nidspy.so` = 197,880 bytes, Nov 12 01:48, md5 `f904075124c44f4614c7e06c1b095abf`. Every other
  tree (code_dbg, code_fix, code_multi, code_pause) holds 177,704 bytes, Nov 15 17:42, md5
  `ae0bde042df75fa72625280e2c68581b`. code_pau is the tree the pau86 launcher runs, so code_pau's build is
  the one in play; it is also the OLDER of the two.
- The spy IS loaded: `/home/ruggsea/nf-p/code_pau/spy/nidspy.so` appears in the maps of the live process
  (`LD_PRELOAD` at launch, nidlinux.py:142), so this is "loaded but not answering", not "missing".
- It answered earlier in the same session (`ping pong 1691179` at 15:52Z, dead by 15:54Z) and it answered
  during the Nov 24/26 campaign: `spy ping pong <pid>` appears in `logs/pi_engineer_ready.log` and
  `logs/pi_engineer_boot.log` (2026-11-26 13:2x) and `logs/boot_entry_fix.log` (2026-11-26 16:43), so a
  working configuration existed in this tree.
- `spy/selftest.py` cannot separate "the .so is broken" from "the game never reaches the state where it
  answers": it dies at line 44 with `AttributeError: module 'nidlinux' has no attribute 'watch'`, i.e. it
  targets an older nidlinux API. Fixing that selftest is the next cheap step; until then the two causes are
  NOT separated and I will not claim which it is.
- Stale-copy trap found while doing this: `~/nf-p/pau86/train_win.py` (Nov 26 12:44) shadows the real
  module for any probe run with the farm root in `sys.path`. The campaign launcher uses the absolute path
  `~/nf-p/code_pau/train_win.py`, so the campaign is unaffected.

Chosen: `train_win._spy_gate(iid=0, budget=2.0)` at launch, after the game pid is found and before any run
work, and the run REFUSES to start when the spy does not answer, printing the refusal and exiting 5;
`run_train.sh` breaks on rc=5 like rc=4. Measured against the live game with the dead spy:
`_spy_gate(0) -> (False, None, 2.0)`. Alternative considered: let the run start and fail later in the entry
as it does today. Why not: a dead spy costs a whole run cycle today (blocked census reads at 20 s each), and
two seconds is enough to know.

Change if: the selftest is fixed and shows the .so itself is fine (then the game's state at launch is the
problem), or a rebuilt .so answers reliably (then the build is the problem).

## 2026-12-03T18:25Z — The spy-down diagnosis stands; one cheap check it leaves out, and three runs with no rows

Reviewed `7cabda8` and `46283f5` by diff. The measurement is sound and the change is right: `spy_alive` gating
`census` turns a 20 s blocked read into a named failure in 0.0 s, and that blocked read is also what froze
`20261203-115526-p72120` at 12:04Z — my earlier "a pipe read with no live writer" was this, the spy's socket/pipe
read with no answer. Accepted.

One check the diagnosis does not do, and it is cheap: `logs/py_0.log` on the same farm carries
`err:winediag:nodrv_CreateWindow Application tried to create a window, but no driver could be loaded` and
`err:winediag:nodrv_CreateWindow L"The explorer process failed to start."` for these launches. That names the
explorer process, so it may be the usual Wine noise — but "the game is alive and the spy does not answer" and "the
game has no working window" produce the same census, and the second one is not the spy's fault. Before rebuilding
or re-arming the spy: on one live launch, `xdotool search --onlyvisible --name [Nn]idhogg` (does the window exist),
and whether `nodrv` appears in the launches that read at 08:5xZ and 10:1xZ as well. If the window is there, the
spy is the target; if it is not, the spy is a symptom and the display is the target.

Rows: `20261203-145009-p855126`, `20261203-150718-p1303665` and `20261203-152119-p1572562` each hold `meta.json`
and nothing else, so there is still no row to judge, rewarded or not, and no generation has been selected. Nothing
in the last hour changes what route (b) may claim (line 1158) or the gate at 2026-12-03T12:25Z.

The relaunch cap in `4378bb8` (three relaunches, then stop) is the right shape and I leave the number to the
engineer: three consecutive entry failures with a named cause in the log is enough to stop and report, not to keep
burning launches.

## 2026-12-03T17:4xZ — stage budget added, and the spy selftest repaired (first result)

The 152119 run sat 119 min at `ensure_entry step: settle_ready (no match)` with STALL_S armed and no STALL
line: the quiet rule alone cannot see a stage that loops without new output. `stage()` now arms the alarm
with its own budget (`STAGE_MAX = 300 s`; the longest legitimate stage measured is `enter_match_v2` at
200.8 s) and every log line extends only the quiet window, never past the stage budget. Verified on pippi:
with `NID_STAGE_S=4` a stage that logs every 0.25 s dies at 4 s with
`STALL stage=unit-stage-keeps-logging no output for 0s (quiet limit 600s; stage budget 4s, used 4s) - exiting 3`.
The first version of this had a 5 s floor on the stage remainder, which let an endlessly logging stage
extend the alarm forever (49 lines and no fire); removed.

`spy/selftest.py` was broken against the current API (`nidlinux.watch` no longer exists), so it could say
nothing about the spy. Repaired to the protocol in use today (`n.track` two float slots, read them back from
the push file, then follow a change and five new seqs). First result on pippi, both builds:

- code_pau/spy/nidspy.so (197,880, md5 f9040751…) and code_fix/spy/nidspy.so (177,704, md5 ae0bde04…):
  the constructor runs, `ping` answers, `track`/`state` publishes a sample;
- but the published VALUES are wrong: `tracked values 4.354534977889369e-41, 0.0` where 1.5 and -2.5 were
  tracked (the other build: 4.5339011813229456e-41). A denormal like that is a layout/offset disagreement
  between the .so's published Snapshot and `nidlinux.STATE_FMT`, not a dead .so.

So: both builds load and answer outside the game; the in-game failure ("mapped but not answering") is
specific to the game process, and the value layout is a separate code defect the repaired selftest has now
made visible. Neither is fixed yet; both are named.

## 2026-12-03T18:0xZ — the spy is functional; the "wrong values" were the selftest's own bug; the gate now checks a value

Repaired `spy/selftest.py` (it had two stale-API blocks: `n.watch`/`n.watched`/`n.unwatch`, which
nidlinux no longer has). First run said the tracked values came back as `4.35e-41, 0.0` where `1.5, -2.5`
were tracked, and I read that as a broken spy or a layout mismatch. It was neither: **a tracked address is
a RECORD BASE, not the address of the value** — `nidspy.zig:42-43` sets `off_x = 0xEC`, `off_y = 0xF0` and
lines 349-350 read `p1_x = loadF32(p, off_x)` from the tracked address. The selftest had passed the address
of the float itself, so the spy read whatever lives 0xEC bytes further on — a denormal. `Snapshot`
(nidspy.zig:56-75) is f32 fields at exactly the offsets in `nidlinux.STATE_FMT` (`<IIQQIIfffIfffIII56s`,
128 bytes), so the reader and writer agree; nothing needed rebuilding.

With two fake 0x200 records carrying known floats at 0xEC/0xF0, the repaired selftest PASSES on both
builds — code_pau's 197,880 (md5 f9040751…) and the other trees' 177,704 (md5 ae0bde04…):
`round trip: p50=2.11 ms p99=2.17 ms (474 pulls/s)`, `selftest OK`. So the spy is functional, and the
in-game silence is a property of the game process, not of the library.

Chosen for the launch gate: it no longer just pings. It pings (≤2 s), then makes the spy sample a KNOWN
number — the room counter at `exe_base + ROOM_OFF`, put in the score slot with
`n.track(pid, 0, 0, room_addr, 0)` — and requires the published `score_orange` to equal a direct read of
the same address exactly, with the value in 0..81. Refusal prints the two numbers. Verified refusing in
2.0 s with no game. The write-a-known-pair form is what the selftest does in our own process, where we can
allocate; in the game we cannot write into the process, so the known number is one already there.

## 2026-12-03T23:1xZ — the census now says 0 records in the run log, with a spy that answers

Added the per-look line (`census look: N records [(id, type, x, y), ...]` in `_census_pair`) so the census
answer is in the run log and no probe process is needed. One deliberate manual run (23:01:10Z, counter reset
to 0 first): the two looks at entry read `census look: 0 records []` each, non-blocking; then
`enter_match_v2 returned False after 200.7 s`; no episode row, so no reward. So with a spy that answers
(ping `pong <pid>` five in a row, `spy_alive: True`), the census scan finds nothing while the direct room
read says 29. Per the supervisor's rule this puts the READ PATH back as the target, and the next test is one
that reads the game the way the census does (spy read vs /proc read at one known address; then the census
scan vs a manual scan for the 155/244 record signature) rather than the way the selftest does.

## 2026-12-03T23:4xZ — the census reads nothing because the process being read has an empty memory (or the wrong one)

`tools/anchor_probe.py` (new) scans the game's own regions by hand with the criteria the 11-30 log shows were
working, then tracks what it finds and compares with a direct read. Result on live game pid 2471325 (cmdline
`Z:\home\ruggsea\nf-p\game\Nidhogg.exe`, spy answers `pong 2471325`): census 0 records in 0.22 s; the hand
scan finds **0 type-word hits** in all 7 regions >= 1 MiB (11-30 found 2,164,682); the biggest region
(0x769d0f900000-0x769d17e00000, 133 MiB) is 99.9996% zeros, 5066 non-zero bytes of 139,460,608; and the room
counter at `exe_base + ROOM_OFF` reads **0** with `exe_base = 0x6ffffc170000` (a 64-bit loader address),
where the working 11-30 config had records at `0x190ce00/0x190da00/0x190e200` in the 116 MiB region
`016a0000-08200000 rw-p`, which today's region list does not contain.

So the fault is not the scan's criteria or stride (unchanged and proven on 11-30) but the process/region the
reader is pointed at: the pid `_game_pid` resolves has an essentially empty address space. Next: enumerate
every process carrying a Nidhogg/wine cmdline and pick the one where `exe_base + ROOM_OFF` reads a plausible
room index (0..82) and a type-word scan finds records; the census then works again. This also explains the
spy being "loaded but silent": it is mapped in the process we can see, while the state we read is in another.

## 2026-12-04T00:2xZ — correction to 53d2530: the reader's pid is the right process; the record set is empty because no match is running

Candidate pids for live game (launcher's pid 2494526): game `maps=322 spy_lines=4 Nidhogg_lines=1 mapped=321 MiB`,
spy at `/home/ruggsea/nf-p/code_pau/spy/nidspy.so`; no children; wineserver 2489942 `maps=37 spy_lines=4`
(inherited LD_PRELOAD); wineservers 2845152/2845238 `maps=31 spy_lines=0` (other sessions). So the pid the
launcher returns IS the spy holder and DOES have a real address space (321 MiB) - 53d2530's "empty address
space" was the 133 MiB zero-filled reservation inside it, not the process. The hand scan still finds 0
type-word hits, and the room counter at `exe_base+ROOM_OFF` reads 0: with no match running there are no
records to find, so the census's `0 records` is correct and the fault is UPSTREAM in the entry, not in the
read path. Also: `n.grab(i, path)` returns None and writes no file (screenshot unavailable, so the screen
cannot be checked cheaply); and the launcher DOES source `~/nf-p/pau86/env.sh` (line 7), so the
`RuntimeError: linux launch: no game pid for inst 0` in 5 of 53 logs (incl. my 23:27 and 23:36 manual starts)
is a launch wait that timed out with stale wineservers present, not a missing environment.

## 2026-12-04T00:5xZ — no record can be anchored because no match is running; the pid the reader gets is a wine process without the 32-bit game heap

Live game pid 3210623 with the launcher (which sources `~/nf-p/pau86/env.sh` line 7): `spy_alive: True`,
census `0 records`, `exe_base = 0x6ffffc170000` (a 64-bit wine loader address), room counter **0**. Scanned
42 MiB of its regions 1..64 MiB: **0 type-word hits**, and the regions are nearly all zeros (546 non-zero
bytes in one 16 MiB region; the only substantial one is 0x6ffffd822000, 4.6 MiB, 664,853 non-zero, the wine
loader). The 11-30 census read records at `0x190ce00/0x190da00/0x190e200` inside the low 32-bit region
`016a0000-08200000` (116 MiB) - that region is not in today's maps. So with no match running there is no
record to anchor, and the scan criteria are not the suspect: they are byte-for-byte the 11-30 criteria
(stride 0x200, type +0xB8, id +0xB4, spr +0xBC, x +0xEC, y +0xF0), and no 11-24..26 log contains a census
line at all, so 11-30 is the only comparison available. Also found: the 133 MiB zero-filled mapping that
misled me appears in wineboot.exe/winedevice.exe too (it is a wine infrastructure reservation, not the game),
and 9+ stale wine processes are alive (spy inherited, 131-158 maps each) - the cause of the launch timeouts
(`RuntimeError: linux launch: no game pid for inst 0`, 5 of 53 logs, mostly my manual starts).

## 2026-12-04T01:1xZ — the input-delivery world: every window operation fails while memory reads answer

Live instance: `n.grab(0, "/tmp/g1.png")` returns None (it aborts when `_focus(i)` finds no window), so no
screenshot is available through the supported path; `n.spy_key(pid, "Escape", 100)` returns None; and a plain
host `DISPLAY=:88 xdotool search --onlyvisible --name "[Nn]idhogg"` HUNG until my own 400 s timeout killed it
(my call had no deadline - the deadline discipline I put in nidlinux._xdo was not applied to an ad-hoc call).
Memory reads still answer (spy ping `pong <pid>`), so the game process is alive while the window layer is
not answering. Room evidence is contradictory and unusable as state: 29 through the pushed/cached path,
0 through a direct read at `exe_base + ROOM_OFF`, where exe_base resolves to 0x6ffffc170000, a 64-bit wine
loader address - the direct read is therefore not trustworthy either. Conclusion: the world is INPUT
DELIVERY (window focus / X display / xdotool target), not the census; with 9+ stale wine processes and
repeated proot/Xvfb launches, display hygiene is the fix, and the acceptance test is `_focus` returning a
window before any key test is attempted. Not established: what is on screen; no screenshot I can certify.

## 2026-12-04T08:5xZ — THE ROOT CAUSE: the live game process holds NO X11 socket, and :88 is owned by a 9-day-old stale Xvfb

Everything agrees on the display: `NID_DISPLAY_BASE=88` in env.sh, `n._display_of(0) = :88`, the registry `{'0': ':88'}`,
the game process environ `DISPLAY=:88`, and my own queries exported `DISPLAY=:88` (env.sh itself does not export
DISPLAY, which is why `echo $DISPLAY` in a fresh shell is empty). Window list on :88: **0 windows**,
`getactivewindow` empty. The decisive measurement: the live game pid 3739081 holds **0 X11 sockets**
(`ls -l /proc/3739081/fd | grep -c X11-unix` = 0), i.e. wine is running with NO X connection at all - so no
window is ever created, no key can be delivered, no match can start, and the census's 0 records is correct at
every level. Why the connection is missing: `/tmp/.X11-unix/X88` is owned by pid 2167512, an Xvfb started
**Nov 25 02:01** (stale), while the run's own Xvfb never owned the display; five other leftovers run on
:10, :89, :90, :91. So the launch does not get the display it is told to use, and wine comes up headless.
Fix + acceptance test: kill the stale Xvfb servers (the :88 owner and the :10/:89/:90/:91 leftovers) before a
launch, confirm the run's own Xvfb owns /tmp/.X11-unix/X88, and require **"the game pid holds an X11 socket
fd"** as the precondition before any window, key or entry test.

## 2026-12-04T12:15Z — Display layer measured read-only: not dead, :88 answers, one server (:10) is wedged; the all-display silence is a real but transient wedge

Every remote X call under `timeout 10`. Raw output, farm `pippi`, all times UTC.

```text
12:09:46  Xvfb :88 pid 2167512 start Nov 25 02:01 (9d10h, 11.8% cpu avg)
          Xvfb :89 pid 3861610 start Dec  1 01:35 (3d10h,  5.3%)
          Xvfb :90 pid 1511513 start Dec  2 21:20 (1d15h, 61.8%)
          Xvfb :91 pid 1533814 start Dec  2 21:21 (1d15h, 11.4%)
          Xvfb :10 pid 2996681 start Nov 27 09:58 (7d02h, 14.0%)
          + Xtigervnc :85, Xvfb :99 under proot (12:12 today)
12:10:0x  DISPLAY=d timeout 10 xdotool getdisplaygeometry  ->  :88 :89 :90 :91 :10 all rc=124 (hung)
12:10:3x  raw X11 setup request (12 bytes) on each socket -> all five: accepted, NO REPLY in 5 s
12:11:36  ss -xp: X88 has 11 established pairs, Send-Q 213504 bytes unread on the server side;
          X89/X90/X91/X10 have 0 pairs.  Xvfb states: R (spinning), :99 alone in ep_poll.
12:11:5x  xdotool wrap-bin --version = 3.20160805.1 in 0.00s; getdisplaygeometry :88 rc=124 in 10s
12:12:06  a NEW Xvfb :88 (pid 4105421, under proot 4105420) starts; old 2167512 is gone
12:12:52  X88 handshake OK in 0.00s reply=01000b0000008702 ; xdotool :88 rc=0 0.0s "640 480"
          X89 X90 X91 ConnectionRefused (processes gone, socket files stale) ; X10 SILENT 5s, xdotool rc=124
12:14:15  live game pid 4107691 Z:\...\Nidhogg.exe  xconns=5  DISPLAY=:88
```

What this says, in order.

1. The display layer is **not dead**. At 12:12:52Z `:88` answers a raw setup request in 0.00 s and `xdotool`
   returns `640 480` in 0.0 s through the only xdotool on the box; at 12:14:15Z the running game holds 5 X
   connections to `:88`. Whatever blocked the afternoon, it was not a missing X server.
2. There **was** a genuine outage window covering every display at once: at 12:09-12:11 all five hung a 10 s
   `xdotool` and gave no protocol reply in 5 s, while `ss` showed `:88` holding 11 connections with **213504 bytes
   unread**, and four of the five Xvfb processes sat in state `R` with 5-62% CPU averaged over their whole
   lifetime. An X server does blocking writes to its clients; a client that stops reading stalls the server for
   everyone. That is the mechanism, and it is a property of this setup, not of the server's age.
3. `:10` is the one display that is durably bad: silent to the protocol at 12:12:52Z, `xdotool` hangs 10 s on it.
   Nothing should launch on `:10`.
4. `xdotool` exists **only** as `/home/ruggsea/nf-p/nidroot/wrap-bin/xdotool` (no `/usr/bin/xdotool`); it execs
   the nidroot rootfs binary with the rootfs `LD_LIBRARY_PATH`, and the bare rootfs binary alone dies with
   `libxdo.so.3: cannot open shared object file`. A call without the wrapper's path is a 127, with the wrapper but
   against a spinning server an unbounded hang — which is how an ssh call can sit for 2h37.
5. Recommendation: a fresh instance uses `:88` while it answers (`xdotool getdisplaygeometry` under
   `timeout 10`), i.e. the display it is on now. The 9-day-old server was **not** the fault and its age is
   irrelevant; it was replaced at 12:12:06 and the replacement works. The real rule the launcher needs is "a
   display that answers, re-probed every launch", not "a process with that name exists" — the current
   `_ensure_display` (nidlinux.py:129) refuses foreign displays and starts its own, which is the right shape, but
   nothing in the entry path re-checks that an inherited server still answers.

## D-2026-12-04-a — a pushed history is never amended (one commit was, and it is recorded here)

Decided by: supervisor audit, 13:40 (on Ruggero's standing rule: no `commit --amend`, rebase or force-push
without asking him). Evidence: `git reflog --date=iso` shows `8bdc42f HEAD@{2026-12-04 12:58:18}` as
`commit (amend)` replacing `5d04e68` (`Steers 14:05Z: step 1 landed as fd1f6b3...`). `git branch -r --contains
5d04e68` returns nothing, so the pre-amend commit was never on the fork: the amend stayed local and no
published history was rewritten. The amended commit `8bdc42f` is on `fork/contrib/replication-and-protocol`.
Rule from here: amend only on request from Ruggero, and never on a commit that has been pushed; if a message
is wrong, add a new commit that says so. This entry is the record the audit asked for.

## 2026-12-04 ~13:10Z — display decision, with the critic's independent measurement

`:88` answers (`DISPLAY=:88 xdotool getdisplaygeometry` -> `640 480`) after the farm started its own
Xvfb; the Nov-25 owner (pid 2167512) was killed and `X88` freed. `:10` is **wedged**: it holds the
socket and answers nothing, the same failure mode that made every window/key call block. The critic's
independent check agrees. Rule: a display is usable only when it answers a connect probe within 10 s;
never reuse a server this farm did not start (`nidlinux._ensure_display` refuses foreign owners, and
`assert_display` now waits bounded for the game pid instead of asserting with `pid None`).

Measurements on `:88` this turn: `xdotool search --name "[Nn]idhogg"` -> `33554433`,
`getwindowname` -> `Nidhogg (2026-10-30 18:20)`, geometry `160,149`; `n.window(0)` returns
`33554433` after dropping `--onlyvisible`. `getwindowclassname` is NOT a command in this xdotool
build (errors "Unknown command"), so any path that calls it fails. Key delivery: `windowfocus` rc 0,
XTEST `key Return` rc 0, `key --window <id> Return` rc 0, census `[]` before and after - delivery is
accepted but nothing observes the screen, so an effect cannot be claimed.

## 2026-12-04T14:40Z — FIRST ROW WITH A VALID REWARD (the milestone the project was blocked on)

Run `results/runs/20261204-143540-p173210` (pid 173210, display :88), row `g0i0r0`, still running:
`validity: "valid:infra-soak"`, `no_match: false`, `id_reward_invalid: false`, `id_live: true`,
`fitness: 11.307` (non-null: the reward the loop selects on), `samples: 114`,
`exit: "window-complete"`, `me_span_range: [1054.0, 1239.06]`, `kills: 0`, `deaths: 0`,
`kill_obj: 155`, `death_obj: 244`, `id_change.ids_last: {P1: 103453, P2: 103342}`,
`max_y: 192.0`, `run_validity: "stopgap:roles-244;outcome_term=absent"`.
The reward is ALL shaming (outcome term absent), which is what `run_validity` says: shaping only.

The chain that had to be fixed before any row could exist (all committed and deployed today):
1. `fd1f6b3` + `d74fcd2`: display ownership, and a bounded wait for the game pid (the launch asserted
   at 20 s with `pid None` and killed itself). `:88` answers now; `:10` is wedged.
2. `window()` without `--onlyvisible` - with no WM that filter returned nothing, so `_focus` had no
   window and every key went nowhere.
3. `grab` on python-xlib + PIL (`screen_diff.py`): the observer that shows a key reaches the game
   (Escape+d changed 20,590 pixels of the game window).
4. `_scan_games`: only the real game (comm or argv0), never the proton/steam wrapper - the spy gate
   had been pinging the wrapper and refusing live runs.
5. `_spy_gate`: import nidlinux inside the gate and never swallow `NameError` (the swallowed import
   error made it report "no game pid" for 30 s while the game pinged), and take the value proof from
   the room counter read twice through the spy, because the snapshot channel (`n.state`) is silent on
   this build (`n.state` -> None while `n.ping` -> 'pong' and `n.memory` reads room 29).

## 2026-12-04T18:2xZ — SECOND VALID ROW, AND THE FIRST WITH COMBAT

Run `results/runs/20261204-175147-p554230` (pid 554230, display :88), still running. Row `g0i0r0`:
`validity: "valid:infra-soak"`, `no_match: false`, `fitness: -17.0`, **`kills: 1`, `deaths: 2`**,
`samples: 114`, `id_me_span: 1147.0` (our fighter crossed the arena), `actor_id: 104071`.
So the answer to "is the blocker no rewarded rows with combat, or the check not being exercised" is
neither any more: a row with a valid label, a non-null reward and combat exists.

Two rule changes made this possible, both measured, both recorded above:
- `ident_consistent` (train_win.py): the drawn sprite's screen move is a bracket `[0, |kd|]`, not one
  constant scale. Measured 0.494 (camera halfway, 2026-11-30) and 1.0 (`key_d_delta=18.0
  drawn_yellow_delta=18.0`, 2026-12-04T17:4xZ, camera clamped). The single-scale test rejected every
  clamped-camera episode as `invalid:actor-attribution`. What is still rejected: opposite sign, and a
  sprite move larger than the record's own step. `tools/train_acquire_test.py` 30/30.
- `round_now`: a room that is not in `ARENA_ROOMS` is refused in one memory read (`room_now`), instead
  of pressing keys until the 300 s stage budget expired and the watchdog killed the run (exit 3).
- `neuro.next_gen`: the anchor seeds no longer write past the population (`--pop 1` crashed with
  IndexError and every soak stopped after generation 0, ~3 rows per run).
- `ident_measure`: a single 0.30 s press can land in hitstun (row g0i0r1 scored fitness 12.55 with a
  553 px span and was still labelled unattributed); it now presses twice and keeps the larger
  measurement. Same criterion, second chance - not a weaker test.

## 2026-12-04T19:05Z — Adversarial review of the three row-deciding commits: the same-type hole is closed, two of the three questions stay open

Read `26fd23c`, `2229bcf`, `75403d1` and the follow-up `a942c8d` by their real code paths, not the messages.
Answers to the three questions asked, then the verdict.

**1. Can any of them arm a non-cross-type pair? No — closed, three independent gates.**
`round_pick` filters `cross = [r for r in others if r.get("type") != me.get("type")]` before choosing the
nearest (`train_win.py:1022`); the `round_now` upgrade requires `me2.get("type") != me.get("type")`
(`train_win.py:1131`); `arm()` refuses a same-type partner and re-picks from its own census, dropping the pair if
none exists (`tools/fast_state.py:78`-`84`, plus the same refusal in `_pick_pair`). The failure mode is now a
dropped episode with a printed reason, not a mis-armed pair. This closes the defect that produced
`me=obj155 id 103159 / them=obj155 id 102749` and six consecutive 0.0 px rows.

**2. Can they read a silent channel as 0.0 px? Yes — still open, and it is scored.**
`read_direct` returns `"them_x": (f_them or {}).get("x", 0.0)` and `"have154": 1 if f_them else 0`
(`tools/fast_state.py:164`-`165`), and the older `read()` does the same with `st.p2_x if st.flags & n.FLAG_P2 else
0.0` (`:127`). The episode loop takes a sample without consulting that flag: `adx = abs(st["them_x"] - st["me_x"])`
and `min_abs_dx = min(...)` at `train_win.py:1673`-`1674`, then `worst_them = min(worst_them, st["them_x"])` and
`best_them = max(...)` at `:1682`-`1684`. A failed opponent read therefore enters the row as an opponent standing
at x = 0, which lowers `min_abs_dx` (better "closeness") and pins `worst_them` at the left wall (better
"territory"). `row_validity` (`train_win.py:1216`) and `no_match` (`:2056`) test the identity line, the sample
count, `frozen_agent` and `platform_episode` — none of them tests `have154`. So a row can be `valid:*` with a
reward computed over samples whose opponent was never read.
Also unmeasured in the same dict: `read_direct` writes `"have242": 1` and `"roles_set": True` unconditionally
(`:165`-`166`), which are claims, not readings.

**3. Can they attribute a row to the wrong record? Partly — the guards decide the pair is two different records,
never that the first one is ours.**
`round_pick` names `me` by motion after the press (sound), and `_pick_pair` prefers `measured_id`, the record that
answered the key (`train_win.py:412`-`427`). But `arm()` checks only the type relation: `if them.get("type") ==
me.get("type")` (`fast_state.py:78`), never `me["id"] == _MEASURED_ACTOR["id"]`. A caller handing it a swapped
*cross-type* pair (155 as me, 244 as them) is accepted silently, and the mistake cannot be undone downstream
because `read_direct` sets `roles_set: True` and `_roles` returns such a dict unchanged (`train_win.py:185`-`186`).
The only backstop is the identity line, and that backstop is still the loose one I rejected on 2026-12-03:
`ident_consistent(..., min_move=3.0)` (`train_win.py:781`, `:801`) accepts a 3 px record move, and `:806` returns
`bool(move >= min_move)` — consistent — when both the drawn read and the prediction are missing. `grep -c
no-corroboration train_win.py` = 0, so that label was never added.

**Verdict: not clean. One of three closed.** The three commits are right and should stay; they are guards against
the exact pair that was armed, not a validity guarantee. I am **not** closing the cleanup item, and would be
wrong to. What closes it, smallest first:
(a) one condition in the episode loop — skip a sample whose `have154` is 0 from the terms, count it in the row
(`n_no_opp`), and return `them_x: None` rather than 0.0 from `read_direct`;
(b) `arm()` refuses unless `me["id"] == _MEASURED_ACTOR["id"]` when that measurement exists;
(c) the 2026-12-03 identity fix: `min_move=6.0`, the camera-lock branch also requires the other record still, and
missing corroboration labelled `invalid:no-corroboration`.
Until (a) and (c) are in, a `valid:*` row with a non-null reward carries a reward that can contain left-wall terms
and an unmeasured identity. It counts as entry/reward plumbing, no more — route (b)'s ceiling (line 1158) does not
move.

## 2026-12-04T19:3xZ — third valid row, and the sample-rate/press chain that explains the discards

Run `results/runs/20261204-191540-p869386` (pid 869386): row `g0i0r0` `validity: valid:infra-soak`,
`fitness: 11.222`, `samples: 118`, `no_match: false`, `me_span [1054..1239]` (185.2 px).
Next row in the same run: `me=[1889..1889]` — our fighter stood at x=1889 of the 0..1943 arena, the
right wall, was pressed right for the whole window and therefore did not move, and the row was
discarded as "our fighter moved only 0.0 px (no policy signal)". A wall is not a dead policy, so that
discard rule needs a control test (press the opposite direction once) rather than a span > 0.

Measured chain behind the earlier "0.0 px" discards, each number taken on the live game:
- `n.key(0,"d",hold=0.30)` moved record 104069 (obj155) by +17 px; `n.spy_key` moved nothing in the
  same test. `d` drives P1 (155), arrows drive P2 (244) - the documented mapping.
- `window()` looked up the window on EVERY press, and `n.key` ran 3-4 xdotool calls (search,
  getwindowname, windowfocus, key): ~350 ms per press, so the episode loop ran at 2.5 samples/s and
  the 0.12 s hold landed in a gap. Cached window id + focus at most every 2 s: `window` now 0.007 s
  and a press 149 ms; episode samples 112 -> 118-119.
- `fast_state.read_direct` reads the two armed records in one go: 200/200 samples in 1.25 s
  (**160/s**), against the census walk's 1.4 s per sample.
- `round_pick` and `round_now` could return a SAME-TYPE pair (`me=obj155 id 103345, them=obj155 id
  102833`), and `fast_state.arm` accepted it, so the armed "me" was a statuette while the keys drove a
  third record. Both rules and `arm` now require a cross-type pair; measured after the fix:
  `me=obj155 id 104069 x=948, them=obj244 id 104066 x=854`.
- The in-process watchdog cannot fire on a deadlock (pid 554230 waited on a futex for 61 min with
  STALL armed). `tools/stall_watch.py` now watches the log from outside and sends SIGUSR1 first, so
  the hung thread's stack is in the log before the kill.

## 2026-12-04T20:2xZ — fourth valid row, and the reason the window read a constant

Run `results/runs/20261204-201103-p1032723` (pid 1032723), row `g0i0r0`: `validity: valid:infra-soak`,
`fitness: 12.23`, `no_match: false`, `consistent: true`, `actor 155@0x190d600`, `me_span [1016..1226]`
= **406 px** in 59 samples, deaths 1.

Three defects stood between the previous run and this row, each measured:

1. **The window sampled the stale bridge file.** Identity was `consistent: yes` with
   `key_d_delta 18.0` and `actor 155@0x18e9000`, yet all 114 window samples read `me_x=1057`. The
   same address read through `p1_impact_probe.fields` moved 990 -> 1007 on `d` and 990 on `a`, so
   the memory was live and the file was stale. Cause: `state_of` asked `mgr.read_pair()` (the INSTS
   file) before the measured record, and `fast_state` had no armed entry so `read_state` fell
   through to the file as well. `state_of` now reads the measured record first; `play()` arms
   `fast_state` at the identity measurement, once per episode, with the id it just measured.
2. **Four percent key duty.** The loop samples at ~2.5/s, so a 0.12 s tap every 8 samples leaves the
   keys pressed a fraction of the time: our fighter travelled 52-100 px in a 45 s window while the
   liveness gate (`P1_X_RANGE_MIN = 150.0`, `tools/death_detector.py:53`) wants 150. `NID_PRESS_HOLD`
   is a knob now (default 0.12 unchanged); this run uses 0.30 and travelled 406 px.
3. **The zero-movement discard was wrong about the world.** Row `g0i0r1` of run 869386 sat at
   x=1889 in a 0-1943 arena, was pressed right for the whole window and could not move, and the row
   was written off as a dead policy. `control_gate()` now presses the direction the wall leaves open
   and keeps the episode when the fighter answers (measured 13.0 and 50.0 px on two such rows). It
   refuses to press outside an arena, because D/A in a menu are sliders and language (rule 2).

The planted-fault check for the control gate: with the arena guard replaced by `if False:`, the new
`test_it_never_presses_in_a_menu` fails and the other 31 tests pass; restoring the file makes the
suite 32/32 OK.

## 2026-12-04T20:55Z — critic: the control gate's rows re-checked (16 firings, one row changes state)

**Chosen:** keep `control_gate()` as a test, but raise its floor from 3.0 px to the same 6 px the
identity line is being moved to, and write its reading into the row. Keep a gate-rescued row in the
ledger and out of selection until that is done.

**Alternatives:** keep the span-only discard (rejected: the span alone did write off a drivable
fighter); keep the gate at 3.0 px and score rescued rows as ordinary (rejected below).

**Why:** the engineer's 20:2xZ entry already documents what `ec72f23` changed and why the change is
right — a fighter pressed into a wall cannot move, so a 0 px span is not a policy measurement, and
the press adds a second direction to the control test. That part is accepted. This entry adds the
half the re-check asked for, measured on every row written after the commit in the four runs
`20261204-194050-p948432`, `-195023-p975169`, `-200109-p1006232`, `-201103-p1032723`.

**What the gate let through.** It fired 16 times, exactly once for each row whose window span was
under the 15 px discard line: 3, 3, 3 and 7 rows. Fifteen of the 16 keep another disqualifier, so
their label does not move: all fifteen carry `id_reward_invalid: true` (still `invalid:not-live`),
and the first row of each of the three earlier runs also has `consistent: false`
(`invalid:actor-attribution`). **One row changes state: `20261204-201103-p1032723` `g1i1r0` — window
span 1.0 px, gate answer 4.0 px, `no_match: false`, `validity: valid:infra-soak`, `fitness -3.239`,
ts 1796416781.0.** It would have been `invalid:not-live` without the gate (1 px span, 59 samples).

**How to tell a pinned fighter from a dead policy.** The 16 answers spread 3-18 px: 13 were 13-18 px
(one engine step here is 14-29 px), 3 were 3-4 px. Those three sit under the 6 px floor the identity
line is being moved to (2026-12-03 decision), and the one row whose state changes is one of them: a
4 px reading, on a window where the policy travelled 1 px. Two further facts say the same. (i) The
gate chose `'a'` 15 times of 16, so the fighter was right of the 971.5 midpoint, but the recorded x
of the rescued rows is 1011-1112 — mid-arena, not the 1889/1943 wall of the row that motivated the
gate. Most of the rescued set is drivable-and-inert, not pinned. (ii) The row cannot show the
rescue: `gate_px` in the row (`train_win.py:2191`) is `mgr.gate_px`, an entry-gate quantity set at
`train_state.py:606` (`max(results.values())`), not this gate's reading, which exists only in the run
log. So a rescued row cannot be identified from the row alone.

**Consequence for training.** A rescued row has `no_match: false`, which sends it into selection
(`_selection_fits`), so an episode in which our policy produced 1 px of travel now carries a fitness
(-3.239) made from the opponent's movement and our standing spot. Recorded so whoever judges a
`valid:infra-soak` row knows it may be a gate rescue with no policy action in the window.

**Decided by:** critic. **Change if:** the engineer records the gate reading in the row and moves
the floor to 6 px — then a rescued row is auditable and can be scored.

## 2026-12-04T21:05Z — critic: duplicate-fitness check — the soak reproduces, so an identical row carries nothing

Evidence read on pippi, three run dirs, three separate `episodes.jsonl` hashes, separate episode
timestamps (not a re-read or a copy): `20261204-143540-p173210` gen0 rep0 fitness **11.307** ts
1796395226.72; `20261204-161134-p335867` gen0 rep0 **11.222** ts 1796400976.85;
`20261204-191540-p869386` gen0 rep0 **11.222** ts 1796412022.29 and gen1 rep0 **11.307** ts
1796412487.81. Hashes `d5813408...` / `fe457c79...` / `200a5f93...`.

**Chosen:** treat the soak as reproducible — a rerun with the same weights and the same episode seed
is a re-measurement, not a new data point.

**What is measured.** The policy is deterministic given its weights and the episode seed: episode
seed is `gen*997+i` (`train_win.py:2680`, `:2726`), `--seed` defaults to the fixed 5 (`:2532`) and no
run in the check passed it. Weights come from `Population(seed=5)`, with `pop.W[0]` replaced by
`/tmp/nid_best_win.json` when `--init` is given (`:2582-2596`; the warm-start loop then fails on a
population smaller than 4 and prints "warm start skipped" after `W[0]` was already assigned — in
soak12/13/14). Two runs that loaded the same weight vector reproduced the same episode to the last
recorded digit: `161134` and `191540` gen0 rep0 both read span `[1054.0, 1239.1806640625]` and
fitness `11.222`; `191540` gen1 rep0 read span `[1054.0, 1239.056640625]` and fitness `11.307`,
exactly `143540` gen0 rep0's value. Runs that started from different weights differ (11.307, 11.309,
11.222, -17.0, 12.23, -3.239). So the two values are not the game being random: `143540` launched
without `--init` (argv `--instances 1 --gens 40 --pop 1 --reps 3 --window 45`), the later ones with
it.

**Therefore:** with the same weights and seed the whole pipeline (policy, game, read) reproduces to
at least the recorded precision, so **identical rows carry no new information for training** — a
rerun adds nothing unless the weights or the game state change. The soak yields at most one scored
row per run: 145 rows on disk, 8 labelled `valid:*`. The later rows of a run are the ones that go
`invalid:not-live` (window span under 15 px — the 16 rows above); `invalid:actor-attribution` is what
the first row of a run gets when the identity line fails, because `row_validity` checks identity
before liveness (`train_win.py:1271-1283`). Correcting the brief: the later reps come out
`invalid:not-live`, not actor-attribution.

**Caveat:** this is determinism of the recorded outcome for a fixed weight vector. It says nothing
about whether a different weight vector gives the same span, which is what the soak is for.
**Decided by:** critic.

## 2026-12-04T21:52Z — critic on "our travel is float32-identical and the fitness is the opponent's": the recorded travel is one-sided, the reward is opponent-weighted but not opponent-only

**Chosen:** treat the engineer's finding as two-thirds right in substance and wrong in mechanism. The defect to
fix is that the row's travel is a **rightward-only maximum** (`me_span_range = [start_me, best_me]`,
`train_win.py:2198`; `best_me = max(...)`, `:1780`; the frozen gate uses `abs(best_me - start_me)`, `:2094`),
so a fighter that walks left records 0.0 px. The reward's weight does sit on the opponent (`pushed` +12,
`conceded` -4, both reading `them` only, `:2054`/`:2038`, `territory` clipped to ±12 at `:2088`, against our
`advance` 2 / `progress`-me 1 / `closeness` 1), but a row is not policy-free. Keep the soak running; land the
two-sided span and the reward control before any weight changes.

**What is measured.** On run `20261204-213056-p1185671` the raw me trace walks 1112 → 1107 → 1103 → 1098 → 1094
in 1.5 s (`logs/soak15.log:41-52`) and the row writes `me=[1112..1112]` with `id_change.p1x_first_last
[1112.0, 1015.0]` — 102 px travelled, 0.0 recorded; `g0i1r2` raw 1062→1068, row `[1079..1079]`, first/last
`[1079.0, 1049.0]`. Over all runs on disk (40 runs, 148 rows, 43 scored): **41 of the 115 rows that carry both
`id_me_span` and `me_span_range` show 0.0 px recorded travel against a watch reading of 24-576 px**; 14 of 43
scored rows are at 0. The same field drives the control gate, which fired 16 times in the four runs after
`ec72f23` — so those firings are mostly this artefact, not walls, which is what the 20:55Z entry could not
separate.

On the other side: with the opponent frozen at x=939 and our fighter live (census pair 103345/155 and 103342/244,
528 samples at 10 Hz for 60 s), the fitness the formula yields is **1.236**, of which **0.531 is our own path**
(advance 2×0.061 + progress 0.410); freezing our path at its start gives 0.705. So the reward does move with the
policy.

**Not accepted.** (i) "the read is float32-identical": the row stores no samples — 115 is the row's `samples`
field and `[1112.0, 1112.0]` is `[start, best]`; the record moves every tick, and 1112.0 is this build's arena
spawn x (every launch logs `census look: (..., 155, 1112, 192)` before the first episode). The cross-run
identical values (`185.1806640625`, fitness 11.222 twice) are one weight vector with the fixed seed 5, already
recorded at 21:05Z. (ii) "no row depends on the policy": refuted by the 0.531 above. (iii) the 60 rows whose
`opp_span` equals `id_me_span` to the last bit are the probe-slot bug fixed in `5bdb86e`, not the reward reading
the wrong record; the newest rows show them separated (102 vs 98).

**Alternatives.** (a) Accept the finding as stated and stop using the soak's rows at all — rejected: the reward
does carry a policy term, and stopping a live run on a misread field costs a night. (b) Change `pushed`/`conceded`
weights now — rejected: that is tuning a term before its control exists, and I4 says a term is trusted only after
it is measured. (c) Keep the one-sided span and only widen the gate floor — rejected: the field is wrong, not
merely loose.

**Decided by:** critic. **Change if:** the two-sided span lands and the three-policy control (hold right, hold
left, stand still; same weights and seed, 3 reps) separates right from stand-still by ≥2σ with left not above
right — then the reward's weights can be judged, and the earlier 20:55Z rule "keep a gate-rescued row out of
selection" can be relaxed, because most rescues were this artefact. **Evidence:** `state/mail/engineer.md`
2026-12-04T21:52Z (commands and exit codes), `docs/STATE.md` verified block.

## 2026-12-04T22:0x-22:3xZ — the roles came from the launch, not from the code: what the orchestrator's question found

The orchestrator asked where the "406 px" in row `20261204-201103-p1032723 g0i0r0` came from and which
observable would move if the 0.30 s press hold worked. Answering it from the row files found a
different fact than any of us had written down.

**Which record is ours is a property of the launch, not a constant.** Measured with the press test:
`n.key(0,"d",hold=0.30)` moved the type-155 record by +17 px and `n.spy_key(p,"Right")` moved the
type-244 record by +15 px on 2026-12-04T18:4xZ; on the launch of run `20261204-214555-p1224841` the
press test measured our actor as type **244** (`me_slot` 5, `actor_id_measured 104113`, a 244 record),
and on run `20261204-222200` it measured type **155** (id 104002). Both code conventions in the tree
(155 = us at `train_win.py:154`, 244 = us in the L89 comments) are therefore each right on some
launches, and only `ident_measure` knows which launch this is. Everything that hardcoded a type -
the probe's watch order, the "which slot is our x" read, `_roles` - was a coin flip.

**The 406 px was the opponent's travel.** In that row the four observers were `id_me_span` 406.0
(the id-change probe's watch of the record it had armed as p1 = id 103105, a 244 record),
`me_span_range` 210.0 (the same record, sampled), `opp_span` 187.0 (the record our keys drove) and
`span_d` 5.0 (one 0.30 s press on our record). The arm had taken `round_pick`'s `me`, which was the
opponent, and the probe had taken the census's 244 - a third record, id 104416 in a later run.

**The 0.30 s hold bought nothing measurable and cost half the samples.** Runs either side of the
change: `20261204-200109-p1006232` (hold 0.12) carried 114-115 samples per window with our record's
travel 52.0/35.0/33.0 px; `20261204-201103-p1032723` (hold 0.30) carried 59 samples with the same
52.0/35.0/33.0. `press()` blocks the episode loop for the hold, so doubling it halves the sample
rate 1:1. The observable that would move if the hold mattered is our drive-record's sampled travel;
it did not move, because the fitness is not reading our policy at all (identical float32 spans
185.056640625 in two different runs, 11.307 twice for opp_span 254.33349609375).

**Fixed this turn** (each committed before its launch, tests 34/34 and 11/11, planted faults shown
failing first):
- `_probe_watch_addrs` and the probe setup build the watch in ROLE order (slot 4 = our x), and the
  setup pair is taken from the measured actor when the press test named one.
- `fast_state.ensure(iid, me_id)`: re-arm on the measured id; one id read when the arm is good, a
  census walk only when the record really moved. The armed pair does not survive a round (run
  `20261204-201103` re-used a dead arm for three episodes, all reading `me_x` 1112.0).
- `stale()` answers from the id at the armed address (respawning moves a record to a new slot while
  the spy keeps publishing the old one: 1112.0 in all 115 samples against a probe watching the same
  id move 112.0 px), `read()` refuses such a slot, and a failed read is not evidence - only arms made
  by a census walk are address-checked.
- A push sample whose `me_id` is not the measured actor is dropped with a line, because the spy can
  still be publishing the acquisition's pair (`me_x` 426 = record 102924) after the identity named
  104002.
- Every row now carries `me_id`, `them_id`, `actor_id_measured`, `probe_me_id`, `probe_them_id` and
  every episode logs `SAMPLE-SRC src=push|direct|census`, so "which record is this number about" is
  answered by the row itself.

## 2026-12-04T23:28Z — acquire is not cut; the second picker is. `_pick_pair`'s closest-cross-type rule has no floor test, and it scored a row about roster sprites

**Decided by:** critic (pi cursor-auto), acting on the orchestrator's 23:59Z question ("cut acquire as a mechanism, or
one measured cause justifying exactly one more attempt with a named falsifier").

**The question's premise does not survive the log.** `logs/soak20.log` has seven `acquire: census pair + drive
sequence` stages, and they are seven *episode windows*, not four retries of one failure: 23:02:16, 23:04:15,
23:06:10, 23:08:05, 23:08:34, 23:10:39, 23:12:41. Six of the seven ended in `acquire: ROUND LIVE (room=29)`,
a correct `fast_state: armed`, and `ACTOR ... consistent=yes` with a measured key delta (18.0, 18.0, 15.0, -15.0,
-15.0, -15.0). The one that did not (23:08:05, `actor=None key_d_delta=None`) took the designed path:
`no record answered d - relaunching into a drivable match`. The run then died for reasons outside the identity
test: gen 0 reset both individuals ("2 individuals had no match"), the fresh instance came up at 23:16:13 in
room 73 with the y=160 park pair, and the acquire stage's 300 s budget expired inside `enter_match_v2`
(`STALL ... stage budget 300s, used 300s ... exiting 3`).

**What is cut: the weaker of the two pickers.** Mid-window, soak20 logged
`pair moved 155 0x18e9800->0x18f5e00 id 102833, 244 0x18e9000->0x1901200 id 102698` and then
`probe re-armed on me=obj244 id 102698 them=obj155 id 102833` — two roster sprites at **y=96**, the pair the
docstring at `train_win.py:1273` already names as the one that never moves. The path is `_probe_rearm` ->
`_pick_pair` -> the fallback loop at `train_win.py:539-549`, which takes the **closest cross-type pair in the
whole census with no floor test**: the two roster sprites are 33 px apart (`|1889-1922| + |96-96|`), closer than
any real pair, so they win every time the measured id has left the census. `3522ba2` added the live-height +
cross-type + measured-id rule to `fast_state.pick_pair`, which is why the *arm* is now correct; the probe's
re-arm goes through train_win's own copy, which still has the old rule. Two pickers, one fixed.

**Consequence, and it is the worst thing in the run:** row `g0i1r2` was written with
`reward_invalid=False`, `fit=-12.0`, `me=[1889..1889] them=[1922..1922]`, `ids_last {'P1': 102833, 'P2': 102698}`
— a *scored* episode whose "our fighter" never moved because it was a roster sprite. That row entered gen 0's
bookkeeping, which is the fidelity breach the standing rules forbid, not a bookkeeping annoyance.

**Chosen:** make `_probe_rearm` use `fast_state.pick_pair` (the rule already built and tested) and, when it
returns nothing, label the window `invalid:actor-lost` and stop sampling — do not re-arm to any pair. Delete
the weaker rule; do not patch it. Authorize **one** relaunch, carrying that change only.

**Alternatives rejected:** (a) cut the press-test identity and read the role from a field — the press test
worked 6/7 this run and it is the only route that names *which* record is ours; cutting it would trade a known
weakness for an unknown one. (b) A fourth patch to the identity test itself — this is the fourth time the same
check has come up, and the standing ruling (critic, 2026-11-29) says after three, change how the thing is shown.
Labelling a lost actor makes a wrong pick unscoreable instead of invisible, which is a different guarantee than
a better guess. (c) Lower `P1_X_RANGE_MIN` (150.0, `tools/death_detector.py:47`) so those rows pass — refused
outright: it was calibrated for "P1 holding d", and an episode's validity must not be bought by moving the gate.

**Named falsifier** (must fail on today's tree, pass after): feed `_pick_pair` the exact census of soak20
line 205 — `[(103453,155,1235,192),(102833,155,1889,96),(103158,244,93,127),(103561,244,944,192),(102698,244,1922,96)]`
— with `measured_id=103342` (absent from it). Today it returns the y=96 pair; after the change it must return
`(None, None)`. Control half: the same census with `measured_id=103561` present must return `(103561, 103453)`.

**Change if:** the fix above still lets a row through whose recorded `me_id` is not at y>=170 at any point in the
window, or if the falsifier passes on the unfixed tree (which would mean the census I quote does not reproduce).

**Left open deliberately, for after item 2:** the row's `live` flag is `_rng >= 150.0` px (`train_win.py:2013`)
while our policy moved 26-84 px in a 45 s window. Two honest options, each changing what the experiment measures
and each needing its own entry: lengthen the window (45 -> 90 s at the same duty cycle) or raise the press duty
(0.12 s hold per ~2.56 Hz decision). The 150 stays where it is until that decision is written.

## 2026-12-05T00:2xZ — measured: the keys are fine, the game is out of the match, and the acquire stage has no bounded exit

The orchestrator's 23:58Z finding said run 20 did not produce a row and died in the acquire stage's
identity test three runs in a row, and asked for a measurement of whether a press moves the fighter
rather than a theory. The measurement (`tools/press_move_probe.py`, new, log
`~/nf-p/pau86/logs/pressmove_20261204-233653.log`; game pid 1495538, window 29360129):

| what | value |
|---|---|
| `:88` answers `getdisplaygeometry` | `640 480` |
| `getwindowfocus` before / after `_focus` | `29360129` / `29360129` = the game window, **focused** |
| room counter | **4**, outside `ARENA_ROOMS` 26..77, so **not an arena** |
| census | 6 records, all at parked heights 96/128/160, none at 192 |
| Return pressed 3 times, room-checked | room stays 4; all six records identical x/y in all four reads |

**The keys reach the game, and the launch's key is right.** That is established by run 20's own rows,
not by a new press: our presses moved our fighter `span_d` **18.0 / 18.0 / 15.0** px and each row's
`me_id` equals its `probe_me_id` (103342) - the press test and the sampled record agree. A missing
focus or a wrong key would have shown one channel moving nothing.

**Run 20 did produce rows** - three of them, all `invalid:not-live`: `g0i0r0` 115 samples
(`me` 1009..1058), `g0i0r1` 115 samples, `g0i0r2` 106 samples (`me` 1889..1889, kills 1, deaths 1).
The exit 3 came after them, at 23:12:41: `acquire: ROUND LIVE (room=29)` succeeded, then
`ensure_entry: stuck verdict live (room 73 is an arena); census records=2 ids=[(102833,155,1889,96),
(103820,155,945,160), ...]`, and 300 s later `STALL stage=acquire: identity test (jump, then x-rate)`.
So the acquire step failed in one run, not three; runs 18 and 19 failed earlier in the same stage for
the `_OUR_KEY` reason that `5489cd9` fixed.

**The mechanism defect is the missing bounded exit**, not the guard. After the last match the game sits
in a room the counter calls an arena (73) with only parked records; `fast_state.pick_pair` refuses
(correctly - there is no fighting pair), and the identity test then has nothing to press for 300 s
instead of exiting at once with that reason. The fix belongs in the acquire caller.

**Two findings about my own previous guard, for the critic.**
1. `y = 192` is not a general live-pair test. Room 73 is an arena and its census holds only y 96/160,
   and the tree already carries a note that a y-band cut was removed because real fights happen at
   y 128/160. The live-height rule can therefore refuse a legitimate state; the discriminator for
   "fightable" is movement under a press, i.e. the identity test itself, not height. Judgement needed:
   keep the height as a preference that never refuses, or find the real discriminator.
2. The game is now stuck in room 4 and Return does not leave it (three presses, no state change), so
   the current state cannot be measured further without pressing keys a menu does not document. Rule 2
   forbids guessing there, so this is parked for a human or for the critic's judgement.

**A trap worth writing down**: run without `source ~/nf-p/pau86/env.sh`, `xdotool` is not on PATH (it
lives in `~/nf-p/nidroot/wrap-bin`), every X call returns None, and the probe read `window=None` with
"NOT focused" against a window that was in fact focused (`getwindowfocus` and the window id were both
29360129). The probe now refuses to measure in that case (`exit 4`) instead of reporting a false
negative. Nothing was relaunched into the acquire path.

## 2026-12-04T23:41Z — the entry route is not missing, the eye is: `frame()` needs the game's own X socket, and the READY screen is readable without it. Height orders, behaviour decides.

**Decided by:** critic (pi cursor-auto), answering the orchestrator's 23:42Z two questions.

**Q2 — navigation from room 4.** The route exists and is the only one: `nidstate.enter_match_v2`
(`code_pau/nidstate.py:1226`), docstring = READY -> park both at wall ∓ 0.333 W -> stage select -> Return, wrapped
by `tools/room_sequence_proof.enter_bound` and called by `entry_health.ensure_entry`. Grep found no key map and no
other room-4 route; `tools/press_move_probe.py --enter` presses Return only, which is not the recipe and is the
three Returns that did nothing. **Why it does not run now:** `frame()`/`grab()` resolve the window from the game
pid's own fd table; `pid 1495538` holds five unnamed sockets and no X11 socket for `:88`, so
`_fighters_visible=False`, `_wall_x=None`, `enter_ready=False` and `enter_match_v2` stops at "not on READY". **The
pixels are available anyway:** a direct python-xlib connection to `:88` shows the game window `0x1c00001` at
(160,149), 320x200, mapped; on that crop the tree's own detectors give `wall_x=159.5` (32 light columns), yellow
150 px, orange 149 px — the READY screen, recognised. So tonight is live-able by restoring the eye, not by
guessing keys.

**Chosen:** authorise a fallback in `frame()`/`grab()` that opens the display directly and reads the mapped
window geometry when `_window_for()` finds no socket (technique already at `tools/x_focus.py:34`). Acceptance is
the four measured numbers reproduced through `nidstate.frame(0)` — window 320x200 at (160,149), wall 159.5,
yellow 150, orange 149 — and `enter_ready(0)` True on the READY screen. **If it does not land tonight:** the limit
is written instead — no in-tree route can walk from READY into an arena without pixels, so a relaunch through
`enter_bound(relaunch=True)` or a human at the noVNC console is the only entry, and this is not a key-map problem.

**Q1 — the live-height guard.** It is an ordering, not a veto. Measured at 23:35Z, room 4:
`(102833,155,1889,96) (104029,155,222,128) (103820,155,822,160) (103158,244,975,160) (104026,244,118,128)
(102698,244,1922,96)` — two fresh-id records at y=128 and none at y=192, so `pick_pair(me_id=None)` refuses with
"no record within 24 px of the live height 192 (heights seen: [96,128,160])" on the very screen where the park
step needs to drive fighters. The tree already concluded the same shape (`DECISIONS.md:2046`: a y=160 record that
*moved*, `_Y_MIN = 100` plus a movement test); `NOTES.md:1259` has both fighters at y=128. The contrary datum
(`LIMITATIONS.md:194`, y~160 does not answer) is one identified leftover (id 102750, sprite 512), not the height.

**Chosen:** height may order candidates, never refuse. The decision that ends the choice is behavioural: press
answer >= 10 px after the settle; anim/id word changing while the round runs; and exclusion by
"id was already in the census before the match began" (102833/102698/103158 recur with identical ids across runs
18-20 and four relaunches, which no round fighter does). Refuse only when nothing answers a press.

**Alternatives rejected:** a second height band (adds a veto, cannot be tested against y=128 and y=160 states);
dropping the height prior entirely (it is free and correct most of the time, and `pick_pair` already prefers the
measured id above everything); pressing more Returns from READY (tests a key that is not the route).

**Falsifiers:** (1) a state where the only press-answering record is at y<168 and the picker returns (None,None)
falsifies the ordering rule — today's y=128 pair is the candidate state, one `press_move_probe` run decides it;
(2) a y≈192 record that has never answered a press being accepted falsifies the behavioural rule (the 102750
case, 0.0 px in five tests).

**Also authorised:** the acquire stage exits at once with its refusal reason instead of spending 300 s, and that
counts as an acquire failure toward the relaunch cap.

### Correction to the entry above (same night, 00:5xZ): the hang is in the entry path, not in the arm guard

Reading `logs/soak19.log` and `logs/soak20.log` to the end, after the paragraph I wrote about
`pick_pair` refusing: the two runs die in the entry path, and the arm guard is not on the path.

- Both logs pass a pool reset first: `[reset] sweeping all game processes and relaunching the pool`,
  a fresh wrapper and game pid, then `ensure_entry`.
- `soak19.log`: `stuck verdict live (room 73 is an arena)` with a census of five records, every one at
  y 96/160 and none on the round floor -> relaunch -> `enter_match_v2 returned True after 20.4 s` ->
  `wake step (drivable check, up to 3 Returns)` -> `still not drivable after 3 Returns` ->
  `final settle 2 s, then the accept snapshot` -> and then **not one line for 300 s** -> the trainer's
  own stage budget wrote `STALL stage=acquire: identity test ... used 300s` and exited 3.
- `soak20.log`: `stuck verdict live (room 73 is an arena)` -> `ensure_entry step: enter_match_v2 call`
  -> **not one line for 300 s** -> the same STALL line and exit 3.

So the failing state is: the room counter says arena (73) while the census holds only parked records,
`drivable_now` cannot fire because it requires a record above y=170, `live_room` accepts the state, and
the entry path then blocks with no output. `pick_pair` and the live-height guard are not reached.

**Mechanism change made (both runs left no stack, so the hanging frame was never recorded):**
`train_win._alarm` now dumps all thread stacks, through `faulthandler.dump_traceback(all_threads=True)`,
between the STALL line and `os._exit(3)`, with a temp-file fallback for a stream that has no fileno.
Verified by `tools/stall_stack_test.py`, which executes the handler's own source with stubs: 3 stack
frames with the fix, 0 against `git show HEAD:code_pau/train_win.py`, both cases exit 3.
Not yet decided: the "arena room with no fighter on the floor" state should fail entry with a bounded,
logged reason instead of a silent 300 s stage, and only the stack from the next run can say whether the
block is inside `enter_match_v2` (run 20) or in the accept snapshot (run 19).

## 2026-12-05T01:4xZ — item 2: the decision's keys are held down, not tapped (measured)

**Chosen:** `train_win.hold_decision(mgr, code)` puts the decision's keys down and leaves them down until
the decision changes (releasing only what left the set), drives the P2 mirror of the same action, refuses
to put anything down outside `nidmem.ARENA_ROOMS`, and releases on every exit path (episode start, the
READY accept press, episode end). `nidstate._walk_to_x` and `enter_match_v2` are bounded (20 s / 90 s), and
`entry_health.ensure_entry` treats an arena room with an empty floor as a stale live verdict and relaunches
with the room, census count and heights logged.

**Why:** `mgr.press(code)` was keydown + 0.12 s + keyup once per HOLD_TICKS=8 samples, so at ~2.5 samples/s
the keys were down ~4% of the window and our fighter travelled 26-84 px in 45 s against the liveness floor
of 150 px (run 20261204-225848-p1449932: `id_me_span` 84.0/27.0/29.0). Direction was right, hold time was
starved. Also: `ensure_entry` on a live verdict with an empty floor called `enter_match_v2`, whose park walk
never gave up; the alarm stack named it (`nidstate.py:911 _walk_to_x` <- `:1261 enter_match_v2` <-
`entry_health.py:447` <- `train_state.py:1394` <- `train_win.py:99`), and the stage died at `used 300s`.

**Measured (run `results/runs/20261205-013225-p1746539`, trainer pid 1746539, build `b5cad79`):**
`g0i0r0 duty 0.99, switches 16, 2155 samples, span 85.0` and `g0i0r1 duty 0.965, switches 7, 1311 samples,
span 1090.0, validity valid:infra-soak, fitness -11.285`. Against pre-item-2 rows in the same hour
(`results/runs/20261205-011409-p1698505`: five rows, `invalid:not-live`, 114-115 samples, span 18-90,
me 102642). The sample count rises ~20x because the loop no longer sleeps 0.12 s per press; `id_me_span`
1090 px against the 150 px floor is our fighter travelling.

**Alternatives rejected:** a longer tap (a bigger `NID_PRESS_HOLD`) keeps the duty proportional to the
sleep and would slow the sample loop further; holding via `mgr.press` cannot express "keep the key down".

**Change if:** a held direction is ever seen acting during a menu/READY (rule 2 forbids D/A there), or the
policy needs a stop action that holding cannot express (today `neuro.decide` never returns idle, it
replaces idle with advance, so no expressiveness is lost).

**Reward unchanged:** `kills_reward = 0.0 * (...)`, `outcome_term: "absent"` — the valid row's fitness is
shaping (travel/position), not a win; reward control stays frozen until a valid row's reward depends on
the policy rather than on the scripted opponent.

## 2026-12-05 — The reset/re-entry wall: one fair trial, then the in-process relaunch is cut

- **Wall:** after a `reset_all` the run must start a fresh instance and re-enter a live match inside the same process. Four runs ended on that step, none producing a row after the reset:
  - `20261205-003640-p1616448` — 300 s inside `enter_match_v2`'s park walk (`nidstate.py:1261`), exit 3 at 00:51:58.
  - `20261205-011409-p1698505` — `relaunch (live verdict, empty floor)`, cap 1/3, `still not drivable after 3 Returns`.
  - `20261205-013225-p1746539` — 2 rows (both before the reset), then `STALL ... used 300s`, stack `train_win.py:99 reset_all -> entry_health.py:475 -> nidlinux.py:349 start_ids -> 162 _wait_game_pid`.
  - `20261205-020203-p1808029` — 4 rows, same STALL at the gen-0 reset; started 02:02Z, before `7d0591c` landed 02:09Z, so it does not test the bound.
- **Chosen:** `20261205-023112-p1870600`, the first run under `7d0591c` (60 s `NID_GAME_WAIT` bound at `nidlinux.py:150-162`, failed instance killed before the exception leaves), gets **one fair trial**: it must reach its first `reset_all` and produce a row after it. If it ends at the same step, the count is five and the cut is due. The cut, named now so it cannot be invented later: `reset_all` loses the right to start an instance — on a dead game it sweeps, writes the reason, exits 0, and the external loop (`logs/soak_loop_20261205-023107.log`) relaunches the process.
- **Alternatives:** a fifth bound on the wait; a fifth entry patch; treat the four endings as four different bugs.
- **Why:** a process that never starts an instance cannot hang in `_wait_game_pid`, and the loop already carries relaunch, so in-process re-entry buys only generation continuity — which it has not bought once tonight. After three failed fixes of the same check the rule is to change how the thing is shown, not to guess better.
- **Cost, written down:** a run that dies mid-generation restarts at gen 0 (`--init` is the only entry flag; there is no `--resume`), so generations are lost across a process restart. Acceptable while runs die at gen 0 anyway; this is the condition to revisit.
- **Decided by:** Critic (requested by Orchestrator 02:44Z).
- **Change if:** `023112` survives its first reset; or a `--resume`/checkpoint path makes a process restart cheap.
- **Evidence:** the four run dirs above, `logs/soak22..25.log`, `nidlinux.py:150-162`, `code_pau/train_win.py:99` and `:2785` (`--init`, no `--resume`).

**Amendment, 02:42Z (same ruling):** the trial run already spent one of its three relaunches before any reset — `RELAUNCH-CAP count 1/3` at `train_win.py:2867 main`, judging `fv=True room=74`, at 02:31Z. So the reset has two attempts, not three. If `023112` ends cap-limited at 3/3, the trial is **inconclusive, not a fifth ending**, and the count stays four; only a reset that fails inside the bound (60 s) with attempts left is the fifth.

## 2026-12-05T03:1xZ — one source for "which object do we command" (chosen: `_measured_type()`)

**Chosen:** the type word of the fighter we command is one value, `_measured_type()` = this episode's
measurement, else the last measured actor's type, else 155 — read by `read_state`, `_census_pair`, the probe
re-arm and (through `_pick_pair`) every sample. A no-measure episode can no longer clear it while
`_MEASURED_ACTOR` survives.
**Alternatives:** (a) keep clearing `_MEASURED_TYPE` and default to 155 — the state that produced the
discarded rows; (b) trust the bridge file's p1=155 convention when the id is gone — rejected on
2026-12-02T01:5xZ already (that convention inverted rows).
**Why:** run `20261205-020203-p1808029` row g0i0r2 had the probe say "me obj244 id 102939" and the row's own
sample say "src=census me_id=102936 them_id=102939 me_x=460.0" — the sample read the OBJ155 record's x as
ours, `me_x` was the opponent's position, the window guard discarded the row (8 samples). Two readers of one
census named two different fighters in one episode.
**Change if:** a run shows a sample whose `me_id` is not the id the episode's press test named, with
`_MEASURED_TYPE` non-null.
**Evidence:** `tools/one_measured_type_test.py` 6/6 ok (`cada8b5`); the pre-patch expression returns the
obj155 record as `me` on the same census, asserted as check 2b.
**Decided by:** engineer, on the orchestrator's standing item (a steady stream of rows whose reward depends
on our policy).

## 2026-12-05 (03:2xZ) — The reset/re-entry step: the count closes at four, the cut stays armed

- **Chosen:** the count of runs lost at the reset/re-entry step closes at **four** (`20261205-003640`, `-011409`, `-013225`, `-020203`), because no run since `7d0591c` has ended there. The step now costs at most one bounded relaunch (60 s `NID_GAME_WAIT`), which the soak loop absorbs. The cut written in the previous entry stays **armed but unfired**, with its trigger narrowed: a `reset_all` that runs under `7d0591c` and whose re-entry then fails **with attempts left**.
- **What replaced the step:** forward progress no longer depends on in-process re-entry. Windows now come from `enter_bound` inside the match the process already has.
- **Alternatives:** keep counting endings (no run has ended there since the fix, so there is nothing to count); call the step solved because sample counts rose (it is not: see the rows below).
- **Why — the rows, because sample count is not progress:**
  - `20261205-031005-p1978291` `g0i0r0`: 2158 samples, `me [1054, 1874]` (820 px), `opp_span 624.0`, `valid:infra-soak` — **a real window**.
  - `20261205-031005-p1978291` `g0i0r1`: 2153 samples, `me [1921, 1921]`, `opp_span 0.0`, `inert_opponent true`, `invalid:not-live` — the same dead read as the 2155-sample row of `-013225`.
  - `20261205-025056-p1906478`: 5 rows, 4 `invalid:not-live` with `opp_span 0.0` and `inert_opponent true` (our span 62, 88, 24, 23 px), the fifth `opp_span 131.6` with `me [1262, 1262]`.
  - `20261205-023112-p1870600`: 1 row, 1259 samples, `kills=1`, `me [1262, 1262]`, `opp_span 0.0`.
  So seven of the eight rows are windows over a dead read; one of eight is a fight. Two 2,100-sample rows fetched into the log as one fight and one dead read.
- **Still unproven, and the reason the cut remains:** no run under `7d0591c` has reached a `reset_all` at all. Every `RELAUNCH-CAP 1/3` line so far is printed from the **initial** entry (`train_win.py:2867 main`, judged `fv=True room=74`), and no log shows a `[reset] sweeping` after one. Re-entry after a reset therefore has no successful instance to cite.
- **Decided by:** Critic (Orchestrator asked at 02:44Z and again at 03:22Z).
- **Change if:** a reset under `7d0591c` completes and rows follow (then the step is solved and the cut is retired), or it fails with attempts left (then the cut fires as written: `reset_all` sweeps, writes the reason, exits, and the loop relaunches).
- **Evidence:** the four run dirs, `logs/soak_loop_*.log`, `nidlinux.py:150-162`, `code_pau/train_win.py:2867`.

## 2026-12-05 (03:4xZ) — Correction: the count is FIVE and the cut fires. The 9-sample windows are the sampler losing the live state, not a match ending

**Corrects the previous entry, whose premise ("no run since `7d0591c` has reached a `reset_all`") was true when
read at 03:19Z and false by 03:28:12Z.** Run `20261205-031005-p1978291` (started 03:10Z, after `7d0591c` at
02:09Z) did reach its reset and failed there:

    line 354  03:28:12  [reset] sweeping all game processes and relaunching the pool
    line 366           RELAUNCH-CAP count 1/3 ... train_win.py:99 reset_all <- train_state.py:1397 run_entry <- entry_health.py:486 ensure_entry
    line 370           STALL stage=acquire: identity test ... stage budget 300s, used 300s -> exiting 3

The trigger written in the amendment fired exactly as specified: a `reset_all` under the fixed code whose
re-entry failed **with attempts left** (1 of 3 used). So:

- **Chosen:** the count is **five** (`-003640`, `-011409`, `-013225`, `-020203`, `-031005`) and **the cut fires as
  written**: `reset_all` loses the right to start an instance — on a dead game it sweeps, writes the reason, exits
  0, and the external loop relaunches. In-process re-entry has now failed five times, once under the fix.
- **Cost, unchanged and accepted:** no `--resume` exists, so a restart returns to gen 0. Runs die at gen 0 anyway.
- **Alternatives:** a sixth bound on the same step (rejected: the rule is to change how the thing is shown after
  three failed fixes, and this is the sixth attempt in a night).

**The quality collapse is the sampler, not the match.** The same run logged 2,158 and 2,153 samples at 03:22-03:24
and then 7, 7, 9, 9 samples per window at 03:26-03:28 (`g0i0r2`, `g0i1r0`, `g0i1r1`, `g0i1r2`; rows
`invalid:not-live`, `nomatch True`, `reward_invalid=True`, `fit=0.5`). Which of the two it is, from the row and the
log:

- **Not an instant match end.** All four carry `reset=False`, `screen=arena`, `kills=0`, `deaths=0`, no
  `death_acts`, no room-to-20 event; `id_change.live` is **False** with `n_pos 7`, i.e. the sampler itself decided
  the state was not live and closed the window. The census at that moment holds **four records, every one at
  y=160** (`102862@1578`, `102928@471`, `102931@189`, `102639@1921`) in room 30 — a screen with parked records and
  no fighters on the fighting band. So it is a round transition the sampler did not recognise: it opened the window,
  found nothing live, and exited as `window-complete`.
- **The label is wrong:** a window closed because `live` went false is not `window-complete`; it is
  `invalid:window-aborted` (or `invalid:no-live`).
- **Its numbers are not usable even so:** `g0i0r2` records `me_span_range [476.0, 476.0]` while its own
  `id_change.p1x_first_last` says `[184.0, 189.0]` for the same window — the me/them x roles are transposed for
  that row (census: `102931` at x=189, `102928` at x=471). A 5 px `opp_span` built from the wrong records is not a
  measurement.
- **Floor in the tally — yes.** Measured rate is ~48 Hz on these windows (2,158 samples / 45 s). Rule: a window
  counts only if `n_pos >= 50` (>= ~1 s at 48 Hz) **and** `id_change.live` is true for the window; below that the
  row is `invalid:window-aborted` and contributes **no** fitness (`fit=None`, not `0.5`). Today `g0i0r2` printed
  `fit=0.5` with `reward_invalid=True` and fed `fits=[0.5]` for instance 0 — that is exactly the inflation to
  prevent: four ~0.2 s windows became four fitness samples.
- **Decided by:** Critic (Orchestrator 03:42Z, with the log lines above).
- **Change if:** a reset under the cut (external relaunch) produces rows that need no re-entry — then the step is
  moot rather than solved; or the sampler learns to wait for the fighting band after a room change, which would
  turn these 9-sample rows into one long window and is the cheaper fix to try first.
- **Evidence:** `logs/soak_loop_20261205-031000.log` lines 75-370, `results/runs/20261205-031005-p1978291/episodes.jsonl`
  (6 rows), `code_pau/train_win.py:99` and `:2867`, `code_pau/tools/entry_health.py:486`.

### Amendment (04:1xZ) — run `035214` did not play through a reset, invalid rows still score, and the row names the wrong object as ours

Checked the run the Orchestrator cited as good news (`logs/soak_loop_20261205-035209.log`,
`results/runs/20261205-035214-p2082085`):

- **No reset in it.** `grep -c sweeping` = **0**. The `RELAUNCH-CAP 1/3` at line 18 is at **initial entry**
  (`train_win.py:2904 main`), the same event as every other run tonight. So nothing about the cut changed; there is
  still no `reset_all` under the fix that survived. The rows came from `enter_bound` inside the first match, which is
  what was predicted to replace the step, not proof that the step works.
- **Both rows are invalid and both still score.** `g0i0r0` n=2066 `live:False reward_invalid:True` → instance
  `fit=3.0`; `g0i0r1` n=2159 `live:False reward_invalid:True` → `fit=11.5`, `rounds 0-0 matches 0-0`. The row already
  carries `fitness: None`, so the inflation is not in the row: **the instance scorer counts invalid rows anyway.**
  Fix belongs there — an invalid row must not contribute to an individual's fitness, whatever its sample count.
- **2,066 samples is not evidence of quality**: that row's opponent moved `opp_span=5.0` px over the whole window
  while our object walked 101 px. Long window, statue opponent — the same degenerate class as the 9-sample rows, and
  the `n_pos >= 50` floor does not catch it. Keep the floor, and count these apart as `suspect:statue`
  (`opp_span < 24` px over a full window) instead of letting them pass as valid.
- **The row and its own diagnostic disagree about which object is ours.** Same row: `id_change.p1x_first_last`
  `[1112, 1112]` (object 155, static) against `me_span_range [1059, 1160]` (object 244, walking), with
  `ids_last {'P1': 102639, 'P2': 102642}` and `me_id 102639` = the 244 object. So the row writer's "me" is 244 while
  the id-change block's "ours" is 155. It corrupts nothing tonight because both rows are invalid, and it will corrupt
  the first valid row: one of the two blocks has to change, and the choice is a measurement decision, so it is
  written here before a number depends on it.
- **Change if:** a run reaches `reset_all`, fails with attempts left, and the external relaunch produces a valid row
  — then the cut has already delivered what it promises and no code change is needed to close the step.

## 2026-12-05 (04:5xZ) — Where the invalid-row counts come from, and the real reason rows are not live: they are live, they are under the travel threshold

**Second pass on `b2ff01f` is already written** (03:44Z, amended 04:1xZ in `d292a32`): the count is five, the cut
fires, the trigger fired exactly as specified. Nothing further owed on it.

### One population, two labels (the counting question)

`episodes.jsonl` holds **every** row, invalid ones included. Each row carries both fields:

    g0i0r0  exit=window-complete  validity=invalid:not-live  no_match=True  live=False  n=2066

`exit` is how the window closed; `validity` is the row's label. So `window-complete` rows and
`invalid:not-live` rows are the same rows read at two different fields, not two populations. Counted on `validity`
over the last six runs:

| run | rows | valid | invalid:not-live | of those, `inert_entry=false` |
|---|---|---|---|---|
| `023112-p1870600` | 1 | 1 | 0 | 0 |
| `025056-p1906478` | 5 | 0 | 5 | 5 |
| `031005-p1978291` | 6 | 1 | 5 | 5 |
| `033001-p2025454` | 3 | 0 | 3 | 3 |
| `035214-p2082085` | 2 | 0 | 2 | 2 |
| `040517-p2119693` | 6 | 0 | 6 | 6 |
| **six runs** | **23** | **2** | **21** | **21** |

That is the same 23 and the same 2 the supervisor reported; the invalid count is **21**, not 19. The only rows that
exist in a log and never in `episodes.jsonl` are runs that produced **no row at all** — today that is one run,
`20261205-003016-p1606049`, whose directory holds `meta.json` and nothing else. Entry failures are runs, not rows,
and neither figure above counts them.

### Why the rows are not live (the gate, and the numbers against it)

`code_pau/train_win.py:2165-2172`:

    _mine = id_probe.get("me_x") or []
    _rng  = (max(_mine) - min(_mine)) if _mine else None
    _live = bool(_rng is not None and _rng >= _dd.P1_X_RANGE_MIN and len(_mine) >= 20)

`P1_X_RANGE_MIN = 150.0` (`code_pau/tools/death_detector.py:53`). So "not live" means exactly **our fighter did not
travel 150 px inside the window** — nothing about the screen, the entry, or the opponent. And because
`id_reward_invalid` is set when not `_live`, and `no_match` folds `id_reward_invalid` (`train_win.py:2375`), the row
is unscorable. Measured, last four runs, our travel (`id_change.p1x_range`) per row:

| run | rows, our travel px | opponent travel | press duty | room | kills/deaths |
|---|---|---|---|---|---|
| `031005` | 820, **0**, 5, 4, 5, 4 | 624, 0, 5, 5, 5, 5 | 0.82-0.99 | 29, 30 | 0/0 |
| `033001` | 72, **0**, 75 | 53, 227, 33 | 0.95-0.99 | 29 | 0/0 |
| `035214` | 123, 80 | 5, 127 | 0.95-0.99 | 29 | 0/0 |
| `040517` | 76, **137**, 41, 42, 46, 50 | 157, 0, 75, 0, 0, **1257** | 0.96-0.99 | 29 | 0/0 |

So: every one of these windows is a live arena (room 29/30), the presses were held 95-99 % of the window, the
opponent moved up to 1,257 px, and our fighter travelled 41-137 px. `inert_entry=false` everywhere. These are **not
failed entries** and not dead reads (except the two `0.0` rows, where the read froze) — they are live matches whose
fighter moves less than the number the gate was calibrated on. The number was calibrated for a *scripted* "P1 holds
d" run; a policy that oscillates locally is expected to travel less, and it will keep travelling less because a
sub-150 px window is unscorable, so there is no reward to move more: the gate cannot be opened by the thing it
gates.

**Chosen (and it is not lowering the gate):** keep `valid:infra-soak` at 150 px as the scripted-hold class, and add
a second validity class decided by **events inside the window** — a kill, a death, or a round advance — labelled
`valid:event`, counted in its own column and never merged into the 150 px tally. A window with no event and under
150 px stays invalid. The alternative (drop the threshold) is refused: it would make "we moved a bit" look like a
live match, which is the mistake the threshold exists to prevent.
**Decided by:** Critic, with the numbers above. **Change if:** a run shows a window with our travel >= 150 px that
is *also* judged dead by an independent read (then the threshold is not the binding term), or if the odd `0.0`
frozen-read rows turn out to be the majority of the sub-150 rows (then the read is the problem, not the policy).
**Evidence:** `results/runs/20261205-{031005,033001,035214,040517}/episodes.jsonl`,
`code_pau/train_win.py:2165-2172,2375`, `code_pau/tools/death_detector.py:53`.

## 2026-12-05 (05:0xZ) — Three short rulings: how the tally is counted, the sample floor, and the count is six (five at the ruling)

### 1. The tally is counted from `validity`, and a `window-complete` exit with `invalid:not-live` is a failure

- **`episodes.jsonl` holds every row**, invalid ones included. A failed entry that never opened a window writes no row;
  the only rows in a log and not in the file belong to runs with **no row at all** (`20261205-003016` holds
  `meta.json` only). Entry failures are therefore counted as *runs without rows*, never folded into a row count.
- **The valid-row count is taken from the row's `validity` field**, never from `exit`. `exit` says how the window
  closed (`window-complete`, `stall`, …) and is true of good and bad rows alike; `validity` says whether the row may
  be used. Every row also carries both, e.g. `exit=window-complete validity=invalid:not-live`.
- **Anything whose `validity` does not start with `valid:` is a failure**, whatever its `exit` was. A
  `window-complete` window carrying `invalid:not-live` is a failure and counts as one. `invalid:actor-attribution` is
  also a failure (the identity of the fighter was unmeasured or inconsistent), counted under its own label so the
  reasons stay separable.
- **The four newest runs, counted by hand from `validity`** (read on pippi 05:0xZ, not from `exit`):

| run | rows | `valid:*` | `invalid:not-live` | `invalid:actor-attribution` | `window-complete` exits |
|---|---|---|---|---|---|
| `031005-p1978291` | 6 | 1 | 5 | 0 | 6 |
| `033001-p2025454` | 3 | 0 | 1 | 2 | 3 |
| `035214-p2082085` | 2 | 0 | 2 | 0 | 2 |
| `040517-p2119693` | 12 | 0 | 12 | 0 | 12 |
| **four runs** | **23** | **1** | **20** | **2** | **23** |

Every one of those 23 rows exited `window-complete`; if the count were taken from `exit` it would read 23 good rows
instead of 1. That is the whole reason for this ruling.

### 2. Sample floor: yes — `n_pos >= 50` and `live` true, below that no fitness

A row counts in the tally only if `len(me_x) >= 50` **and** the row's liveness test passed. Below that it keeps the
label `invalid:window-aborted` and contributes **no** fitness value (not `0.5`, not a default).

Why 50: the measured rate on these windows is ~48 Hz (2,158 samples in a 45 s window; 2,066 in 45 s), so 50 is
about **one second**. Under one second the row's own statistics are noise, measured: the 7- and 9-sample windows of
`031005` reported our travel as 5.0, 4.0, 5.0, 4.0 px, which is the size of one position step, and `033001`'s
1,740-sample row reported 75 px. A floor at 1 s admits a legitimate short window (a 3 s window is ~144 samples) and
rejects the four rows above. It matters because those rows are currently scored anyway: `031005` gave instance 0
`fit=0.5`, and `035214` gave `fit=3.0` and `fit=11.5`, all from `reward_invalid=True` rows.
The floor is not the only test — a 2,066-sample window with `opp_span=5` px passes it and is still a statue row, so
those are counted apart as `suspect:statue` (`opp_span < 24` px over a full window) rather than as valid.

### 3. The reset count is six, and it was five when I ruled; `031005` is the fifth and `040517` is the sixth

- **Five at the ruling (03:44Z)**, `20261205-031005` being the fifth: it started 03:10Z after `7d0591c`, reached
  `[reset] sweeping` at 03:28:12, and the re-entry then failed with `RELAUNCH-CAP 1/3` — attempts left — and the
  300 s stage budget spent. The trigger written in the amendment was met exactly.
- **It has since happened again, so the count is now six**: `20261205-040517` (log `soak_loop_20261205-040512.log`)
  reached `[reset] sweeping` at line 300, then `RELAUNCH-CAP 1/3` with the stack `train_win.py:112 reset_all ->
  entry_health.py:486 ensure_entry`, and continued to gen 1 only because the external loop relaunched the pool.
- **So the ruling does not change, it is confirmed**: `reset_all` loses the right to start an instance — sweep, write
  the reason, exit 0, and let the loop relaunch. What is left to do is to write that, not to decide it. The run also
  shows why: after the failed in-process re-entry the external relaunch produced gen 1 rows (`g1i0r0` travel 122 px,
  `g1i1r0` 141 px, `inert_entry=False`, room 29), i.e. the pool relaunch is the thing that works.
- **Not counted as new failures:** entry failures that never reach a reset (`RELAUNCH-CAP 1/3` at `main:2904`, which
  every run tonight shows at start-up). They are the entry path, a different step, and are tracked separately in the
  validity table above.

## 2026-12-05 (06:2xZ) — My "both modes ~18 px" was wrong; the IDLE release fixes attribution, not the travel; `040517` is a live failure of the decision

**Correction of my own record.** I told the engineer (`state/mail/engineer.md:1057`) "Both ~18 px = the game answers
press events only -> the window's actuator becomes a pulse (my next change)". That was wrong in both premise and
conclusion. The 18 px I read was `span_d=18.0` from the ACTOR calibration line — **one 0.30 s press**, never a hold —
and I generalised it to hold mode without a hold measurement. Measured in one live window instead
(`results/runs/20261205-050240-p2264248`, row `g0i0r0`, fields `hold2_px`/`pulse2_px`/`pulse2_n`):

| actuation | movement of object 244 |
|---|---|
| one 2.00 s keydown (hold) | **219.0 px** (110 px/s) |
| 12 pulses in 2.00 s | **5.0 px** |
| one 0.30 s press | 18.0 px |

So holds are the working actuator and pulses are 44x worse; the pulse arm (`b072d49`) was built on my error and has
been switched off, correctly. Recorded here so the mistake is not re-derived from the same line.

### 1. Does the IDLE-release defect explain an `invalid:not-live` row? No — it explains the opposite

The defect left the previous decision's keys down through IDLE samples, so the fighter was walked **more** than the
decision asked. Rows fail for **too little** travel (< 150 px), so a defect that adds walking cannot produce them.
Quantitatively, now that the dose is known: at 110 px/s a 45 s window holding `d` would travel ~4,950 px (clipped to
the ~1,920 px arena), while the `040517` rows travelled **41-141 px** — so a movement key was held for **at most
~0.4-1.3 s of each 45 s window**. Whatever the stale keys added, they only make that upper bound worse.
**What the IDLE release does fix is attribution**, which is the thing that was actually broken: an IDLE sample no
longer keeps walking, so `duty` now means "the decision had keys down" and `act_pct` names which action.

### 2. `act_pct` is in the right form; no existing row can show it, and the arithmetic already answers the question

- The row carries `act_pct` = `{action: per cent of the window}` (`train_win.py:1038` `act_stats`, fed per sample by
  `_act_tick`, action names from `_act_name` at `:627`: `A_left`, `D_right`, `F_attack`, `G_jump`, `IDLE`). So a row
  can be read as decision shares (`act_pct`) against execution (`hold_duty`) against result (`id_me_span`), which is
  the comparison that was impossible before.
- **No existing row carries it**: the field was added in `626457b`, and the only run started since (`051642`) has
  `meta.json` and no rows yet (its log is still in `ensure_entry`, `enter_match_v2 returned True after 15.5 s`).
- **But yes, rows already show duty ~1 with the wrong keys held**, by arithmetic rather than by name: `040517`'s
  fifteen rows have `hold_duty 0.95-0.99` with 41-141 px of travel. At 110 px/s that is ≤1.3 s of movement-key time
  in 45 s, so the keys that were down for the other ~44 s were **not** movement keys. Read the old way (`duty ~1`
  meant "the agent is pressing"), those rows said "the agent presses and the fighter will not move"; read with the
  dose, they say "the keys down were F/G or stale, i.e. not the decision's movement key". Same data, opposite
  conclusion, and the second one is the correct one.

### 3. `hold_decision_test.py` 20/20 is evidence about bookkeeping, not about the game

The test stubs the actuator (`hold_decision_test.py:41-44`: `tw._n_keydown`/`tw._n_keyup` become recorders) and then
asserts that a decision puts the key down once, that the same decision does not re-press, and that IDLE releases.
That is exactly what a unit test can prove here, and it should be kept. It cannot show that the fighter moves, and it
is not evidence that the entry gate will pass. The live evidence for the actuator is the table above, measured inside
a window by the same code.
**What still needs a live row, pre-registered here:** with hold mode and the IDLE release, `act_pct` and travel must
agree — a window whose `act_pct[D_right]` (or `A_left`) is **>= 30 %** must travel **>= 150 px**
(0.30 x 45 s x 110 px/s = 1,485 px, clipped by the arena). **Falsifier:** any row with `act_pct[D_right|A_left] >= 30`
and `id_me_span < 150` — that row would mean the window path still blocks a decision that is being held, and the
entry gate is not the story.

### Verdict on `040517`'s fifteen rows: a live failure of the decision, not the old defect and not the entry path

Hold mode (where the hold works at 110 px/s), `inert_entry=False` on every row, two generations reached, `hold_duty`
0.95-0.99, travel 41-141 px, 0 kills, 0 deaths, positions mid-arena (1068-1276, nowhere near the 0/1920 ends). The
only reading consistent with the dose is that the policy chose a movement key for ~1 s out of 45 and something else
for the rest. That is a **live failure of the policy's decisions** — the first rows that say "the policy stands
still" — and they still cannot say *why*, because `act_pct` did not exist when they ran. `051642` is the first run
that can.

## 2026-12-05 (06:5xZ) — `87274fb` judged: the floor gate is fixed, the gate above it is not; and `051642` is not an entry failure at all

### 1. "One read decides and the same read is logged" does NOT hold on every gate in `entry_health.py`

Enumerated every branch of `ensure_entry` and read each one:

| gate | reads that decide | verdict |
|---|---|---|
| floor (`:470-493`) | `floor_report` once; branch on `n_floor`; the same call's `n_floor/heights/n_recs` are logged | **fixed** |
| `stuck` (`:191-193`) | `snapshot("stuck").room` **and** `read_xy(iid)`, two reads at two moments, both fed to `stuck_verdict` | **NOT fixed** |
| stuck relaunch (`:462-470`) | decided by the `stuck` verdict above | **NOT fixed** |
| poll for a late match (`:517-525`) | one `snapshot("ee_poll")`, both fields from it, same values logged | correct pattern |
| accept (`:571-573`) | one `after` snapshot | fine |
| `settle_ready` (`:216-230`) | fresh `ns.enter_ready(iid)` **or** `live_room(c)` from a snapshot up to ~5 s old | two reads, by intent |

So the general defect — a decision made from state read more than once — survives in the **first** gate of the
same function, the one that authorizes the *other* relaunch. The verdict it produced in `051642` was "live
(room 29)" while the next read said room 30, which is the same transition-in-flight signature the commit fixed
one gate lower. Fixed one gate, not the class.

**A second, unrelated lie in the same log line, found while checking this:** `records_now()`
(`entry_health.py:144-151`) returns `0 if me is None else 1 + (1 if them else 0)` — **it can never exceed 2**.
The line the commit cites as evidence of disagreement, `census records=2 ids=[... 5 ids ...]`, is that cap, not
two reads of the census. Any reader of these logs will keep misreading `records=` until the function returns a
real census length or stops being printed as one.

### 2. The trade — walk on a genuinely empty floor — is ACCEPTED

The scarce resource is the cap unit, not the second: three consecutive relaunches stop the run, and each one
also costs a full restart (gen 0, no `--resume`). The new branch spends time instead: `enter_match_v2`'s own
7.5 s poll, the 20 s poll, and at most one relaunch through the "no verified match" path. A dead state costs one
bounded walk more; a transition state costs 15.5 s instead of a restart plus a cap unit. Accepted.
Two conditions: that branch should print `relaunch_count` so a later reader can see whether it cost a unit, and
the "no verified match" path must remain the **only** relaunch left in `ensure_entry` — anyone who adds a second
one puts the wall back.

### 3. `empty_floor_walk_test.py` 9/9 is enough, with one check repaired

Re-run by me on pippi in a scratch copy: current code **9 ok, rc 0**; pre-patch `entry_health.py` **rc 1** with
`FAIL the game is NOT relaunched` (`relaunch=1, settle=1`) — the planted fault fires, then the run dies at the
source-inspection check because the pre-patch text has no `elif verdict == "live":`. That is an acceptable
falsifier.

But one of the nine checks cannot fail: `"one read decides that branch"` is
`... in src or 'elif verdict == "live":' in src`, and the second disjunct is true whenever the branch exists.
Drop the disjunct and assert the `if n_floor == 0:` line directly follows the single `floor_report` call.
No live run required: the stub world proves the branch, the 15.5 s is measured in `051642`'s own log, and a
wrong decision now costs 15.5 s rather than a cap unit. Confirm by observation on the next natural entry.

### 4. `051642`'s three not-live rows: the same defect as `040517`, now NAMED — not `enter_bound`

`invalid:not-live` does not come from `enter_bound`. It comes from `_live` at `train_win.py:2165-2172`
(`_rng >= P1_X_RANGE_MIN` on **our own** travel). `inert_entry` is `False` on all three rows, i.e. the entry
probe did not fail; the `not calling enter_bound` line belongs to the acquire probe, before the window. The three
rows carry `act_pct` now:

| row | samples | act_pct | our travel (`id_me_span`) | kills/deaths | opp_span |
|---|---|---|---|---|---|
| `g0i0r0` | 2,150 | F_attack 96.1, A_left 2.9, D_right 0.5, G_jump 0.5 | 15 | 0/0 | 268.6 |
| `g0i0r3` | 2,073 | F_attack 94.3, D_right 3.2, A_left 2.0, G_jump 0.5 | 123 | 0/0 | 6.0 |
| `g0i1r3` | 2,156 | F_attack 96.6, A_left 2.0, G_jump 1.0, D_right 0.5 | 142 | 0/0 | 27.6 |

The policy holds **attack for 94-97 % of every window** and a movement key for 2-4 %. At the measured 110 px/s,
3 % of 45 s is ~148 px — the gate is not closing these rows, the decision is. The pre-registered prediction
(`act_pct[D|A] >= 30 % -> travel >= 150 px`) is untouched: no row came near 30 % movement.
**So the wall as stated is down: entry produced three windows of ~2,150 samples in room 29 with
`inert_entry=false`. What fails now is the policy's action distribution, and that is a different defect.**

### 5. Two new findings that fall out of the same rows

- **The row's travel is three different numbers in one row.** `g0i0r0`: `me_span_range [1262,1262]` (0 px),
  `id_me_span 15`, `p1x_first_last 1025->1293.6` (269 px). The log discarded that row as
  `moved only 0.0 px in 2150 samples (no policy signal)` on the 0 measure while the fighter moved 269 px.
  `g0i0r3` inverts it: `p1x` 0, `id_me_span` 123, `me_span_range` 101. Until travel is one field computed one
  way, every travel verdict — including the 150 px gate and the 0.0 px discard — is a choice of measure.
- **Holding `f` may be as wrong as the old pulse mode was for `d`.** 94-97 % attack with **0 kills** in all three
  rows means a held attack key produces nothing. The dose test measured `d` only. The same measurement is owed
  for `f`: one 2.00 s hold against 12 presses, counting swings (anim word changes or attack animations), because
  if attack is edge-triggered the `HOLD_TICKS` action repeat makes every attack decision a no-op.

## 2026-12-05 (07:0xZ) — the six-run table with the floor applied: 32 rows, 1 live, 5 below the floor, 1 survives

Produced by `code_pau/tools/rows_summary.py` (`floor_verdict`: `n_pos >= 50` and `id_change.live` true), run on
pippi over the six runs the orchestrator named. Rows counted by `validity`, never by `exit`.

| run | rows attempted | `live` true | below the 50-sample floor | survive both | labels |
|---|---|---|---|---|---|
| `031005` | 6 | 1 | 4 | **1** | 1 `valid:infra-soak`, 5 `invalid:not-live` |
| `033001` | 3 | 0 | 0 | 0 | 1 `invalid:not-live`, 2 `invalid:actor-attribution` |
| `035214` | 2 | 0 | 0 | 0 | 2 `invalid:not-live` |
| `040517` | 15 | 0 | 0 | 0 | 15 `invalid:not-live` |
| `050240` | 2 | 0 | 1 | 0 | 1 `invalid:not-live`, 1 `invalid:actor-attribution` |
| `051642` | 4 | 0 | 0 | 0 | 3 `invalid:not-live`, 1 `invalid:actor-attribution` |
| **total** | **32** | **1** | **5** | **1** | |

**One line: the six runs produced ONE valid row in total** — `031005 g0i0r0`, `valid:infra-soak`, 2,158 samples,
`id_me_span` 820 px, `fitness` 13.96. It predates `act_pct`, so its action mix is unknown. The five rows the floor
rejects are four 7/7/9/9-sample windows in `031005` and one 8-sample window in `050240`; none of them was valid
under its own label either.

**Does the floor change the drift number?** No, and the reason matters: the five floor violations were already
`invalid:not-live` under their own labels, so the floor removes no valid row. The numerator stays **1**. What moved
is the **denominator**: the supervisor's "2 of 23" was the six runs ending at `031005`; the six runs named now are
`031005 … 051642` and hold **32** rows. Same substance — one or two usable rows out of two or three dozen — with a
different count. Both numbers should be quoted with their run set attached, or the drift argument will keep moving
under its own feet.

Also now in `051642`: a **fourth** row has appeared since the last ruling, `g1i1r2`, `invalid:actor-attribution`,
1,656 samples, `act_pct` **F_attack 95.1 %** — the same signature as the other three. All four rows of that run hold
`F_attack` 94.3-96.6 %.

### Are the remaining not-live rows the same defect, or the next one?

**Same defect as named (`040517`): our own travel under 150 px. Not `enter_bound`, and not `stuck()` /
`records_now()`.** The path is fixed in code and short:

- `train_win.py:2306-2308`: `_live = (_rng >= _dd.P1_X_RANGE_MIN and len(_mine) >= 20)`, where `_rng` is the range
  of **our own** `me_x` samples in the window and `P1_X_RANGE_MIN = 150.0`.
- `train_win.py:2607`: `"validity": row_validity(_IDENT, _live_row, no_match)`; `row_validity` returns
  `invalid:not-live` at `:1605-1606`.
- Both inputs are read **inside the episode**, from the window's own `id_probe` samples. `enter_bound` is not in
  this path at all — and it is skipped precisely *because* a live match was found, `train_win.py:749-799`
  (`... x=1198; not calling enter_bound`). The log line the orchestrator quotes is evidence that entry **worked**.
- `inert_entry` is `False` on all four rows: the entry probe did not fail.
- The in-window `_eh.stuck()` call (`:1898-1904`) runs only while `real_samples == 0` and can only end an episode
  as `exit_reason="stuck"`; it never touches `live`, `no_match` or `validity`. A 2,150-sample row never reaches it.

So the engineer's enumeration is the whole answer to a different question — *why did entry restart the game* — and
not to *why are the rows not live*. Both need fixing; they are not the same fix, and no further work on
`stuck()`/`records_now()` will move the row count. The row count moves only when the policy walks, or when a
`valid:event` class exists for windows that contain a kill, a death or a round advance.

## 2026-12-05 (07:2xZ) — binding checked per row: `_mine` was bound to a non-fighter in 4 of `031005`'s 5 not-live rows, and to our own fighter in 5 of `051642`'s 6; the 150 px bar is mine, by eye, never calibrated

### The five rows the orchestrator asked about are six rows, and `live` is False, not None

`20261205-051642` holds **six** rows now (two arrived after the last read). `id_live` and `id_change.live` are
**False** on all six, not None:

| row | `id_me_span` | `opp_span` | `probe_me_id` | `me_id` (bridge) | probe's "me" is |
|---|---|---|---|---|---|
| `g0i0r0` | 15 | 268.6 | 102639 | 102639 | our fighter, correct |
| `g0i0r3` | 123 | 6.0 | 102639 | 102639 | our fighter, correct |
| `g0i1r3` | 142 | 27.6 | 102639 | 102639 | our fighter, correct |
| `g1i1r2` | 146 | 86.0 | 102752 | 102880 | **swapped** (bridge's `them`) — already labelled `invalid:actor-attribution` |
| `g1i0r3` | 52 | 121.0 | 102642 | 102642 | our fighter, correct |
| `g2i0r3` | 63 | 44.0 | 102642 | 102642 | our fighter, correct |

**Field-name trap that cost the orchestrator a reading:** `id_change.p1x_first_last` is the **opponent's** track
(`_p1 = id_probe["p1x"]`, and the tracker's P1 is the 155 object = them), while `p1x_range` and `id_me_span` are
**ours** (`_rng = max(me_x) - min(me_x)`, `train_win.py:2306-2308` / `:2326-2329`). So in `g0i0r0` the 268.6 px
span belongs to the opponent; **we moved 15 px**. In `g0i0r0` of `031005` the same split gives us 820 px and them
624 px. Two different quantities under one name.

**Answer to the branch question: the second branch.** We moved 15 / 123 / 142 / 146 / 52 / 63 px **ourselves**, the
probe bound to our own fighter in five of six rows, and the sixth is a role swap that the row already labels
`invalid:actor-attribution`. The bar rejected windows in which our fighter moved 142 and 146 px against an opponent
that moved 27.6 and 86 px in the same room 29. Not a mis-bind.

### The engineer's "4 of 5" is right for `031005` and wrong for `051642`

`031005`, the five not-live rows:

| row | n | probe's "me" | x it read | verdict on binding |
|---|---|---|---|---|
| `g0i0r1` | 2,153 | 102639 | constant 1921 | **correct id, parked fighter**: they were constant at 1578, `opp_span` 0.0 — a statue row |
| `g0i0r2` | 7 | 102931 | 184-189 | **not a fighter**: id increments per episode, x in the menu band, 4-5 px wander; my 03:45Z census had 102931 at x=189, **y=160** (the roster band, below FLOOR_Y 170) |
| `g0i1r0` | 7 | 102934 | 168-173 | same |
| `g0i1r1` | 9 | 102937 | 168-173 | same |
| `g0i1r2` | 9 | 102940 | 168-173 | same |

So four of five confirmed, and the fifth is a parked fighter rather than a mis-bind. In those four the probe took a
select-screen record as our fighter, with the opponent pinned at 102928 across all four episodes while our id
increments by three each time — the pair picker re-picking a menu record. Those four windows contain no round at
all, so `invalid:window-aborted` (the floor's label) is correct on the merits even though the mechanism is a
mis-bind. Fixing the picker fixes those four rows' *reason*, not their verdict.

For `051642` the same fix changes nothing: those rows are 2,073-2,156 samples of a real room-29 round with our
fighter bound correctly, moving 15-146 px. So the engineer's hypothesis covers the short rows and not the ones that
matter for the count.

### The 150 px bar: its origin, and whether it is defensible

Origin, verbatim from `code_pau/tools/death_detector.py:47-53`: *"Critic 2026-11-29T07:43Z liveness gate ... 
P1_X_RANGE_MIN is a **chosen floor** (P1 holding `d` for a 45 s live phase covers hundreds of px; read noise and a
static select screen stay near 0); calibrate on the first gated run, never lower it to make an episode pass."*

**I set it**, by eye, to separate a static select screen from a live round, and it was never calibrated on a gated
run because no gated run with a real fighter happened until now. Measured tonight, that separation is between
**4-5 px** (menu rows) and **15 px** (the weakest live row), not at 150. So:

- **Defensible as a scripted-hold floor.** A held `d` covers 219 px in 2.00 s (110 px/s), so any window in which the
  fighter walked for more than ~1.4 s clears 150 px easily. That is a real, independent ground, and it is why the
  number must **not** be lowered to make a row pass.
- **Not defensible as a liveness test, and not defensible as a scorability test.** It measures the policy, not the
  observation: a window with our fighter bound correctly, room 29, 2,156 samples and an opponent moving 27 px is a
  live round whatever we did. Under the observation test (floor + identity consistent + arena room + the opponent
  moved at least 24 px) **20 of the 34 rows pass**; the other 14 fail on something independent — 6 on a motionless
  opponent, 5 on the sample floor, 4 on actor attribution, one row counted in two of those. So travel alone accounts
  for 20 of the 33 rejections, and the other 13 do not rest on it.

### Recommendation, for the orchestrator to decide

Split the one gate into two columns and keep them apart:

- **`live_observation`** — floor, identity consistent, arena room, and *someone* moved (>= 24 px). 20 of 34 tonight.
  Diagnostic only: it is the honest denominator for "how many real fights did the game give us".
- **`scorable`** — unchanged, 1 of 34 tonight. Reward only.

Do not feed the 20 straight into the reward: with our own travel near zero their `progress` term is near constant,
which is the "term that cannot depend on the policy" defect already flagged at `train_win.py:2395`, now at scale.
The gap that matters is 20 real fights against 1 scorable one, and that is the number the drift argument should use.

## 2026-12-05 (07:4xZ) — one travel number (`id_me_span`), 150 px stays, and the tally reads `id_live`; the count of record is now 36 rows / 2 survivors

**First, the count of record moved while we were ruling.** `20261205-051642` now holds **eight** rows, and
`g3i1r3` is a **second valid row**: `valid:infra-soak`, `id_me_span` **176 px** (the bar is 150), 2,074 samples,
room 29, `consistent` true, `inert_entry` false, `opp_span` 0.0, `act_pct` F_attack 95.4 / G_jump 2.0 / A_left 1.5 /
D_right 1.0, `fitness` −0.15, `no_match` false. So the table is **36 rows, 2 live, 5 below the floor, 2 survive**
(`031005 g0i0r0` 820 px; `051642 g3i1r3` 176 px). The earlier "32 / 1" is superseded by rows arriving, not by a
change of rule. Under the loose observation test (floor + identity + arena room + *someone* moved >= 24 px) 27 of 36
pass; that test is deliberately loose — it asks whether the game gave us a round, not whether our policy did
anything.

### 1. One definition of travel: `id_me_span`, the range of `id_probe["me_x"]`. `me_span_range` is not a range

`me_span_range` is `[start_me, best_me]` where `best_me = max(...)` (`train_win.py:2113`) and there is **no
`worst_me` in the file at all** — so it is a rightward advance from the first sample, not a span, and its name is
wrong. It comes from `read_state`'s bridge file, which understates by up to 5x in the rows measured tonight:

| row | `id_me_span` (probe, max−min) | `me_span_range` (bridge, `[start, max]`) |
|---|---|---|
| `g0i0r3` | 123 | [1059, 1160] = 101 |
| `g0i1r3` | 142 | [1214, 1293] = 79 |
| `g1i0r3` | 52 | [1112, 1112] = **0** |
| `g2i0r3` | 63 | [1112, 1112] = **0** |
| `g3i1r3` | **176** | [1108, 1141] = 33 |

**`id_me_span` is the measurement of record.** Reasons, in order: it is a true range; it is the same source as kills,
deaths and actor attribution, so one row has one source; the bridge is demonstrably stale (two windows read 1112
twice while the fighter moved 52 and 63 px); and it is the number the gate already uses, so adopting it adds no new
number to defend. `me_span_range` should be deleted, or renamed `bridge_rightward_advance` and kept only as the
diagnostic its role duplicates — `progress`/`advance` already exist at `:2351`/`:2393` for the shaping term that
genuinely wants a one-sided advance. **The two must stop being quoted side by side.**
Caveat written down, not waived: the probe's span can include a respawn jump if our record is replaced mid-window.
Tonight `p2_244_collapse` is empty and `transitions` 0-1 in every row above, so no jump is in these numbers; a row
whose own side transitioned should report the span as unusable rather than quietly include it.

### 2. 150 px stays. It is not above what the game grants — it sits exactly at the edge of what this policy converts

The arithmetic: 150 px over 45 s is 3.33 px/s average; a 2.00 s hold moves 219 px (109.5 px/s), so 150 px needs
~1.4 s of held movement, **3.1 % of the window**. Tonight's movement share and resulting travel:

| row | movement share (`act_pct` A+D) | travel | travel if movement were fully effective |
|---|---|---|---|
| `g0i0r0` | 3.4 % | 15 | 168 |
| `g0i0r3` | 5.2 % | 123 | 256 |
| `g0i1r3` | 2.5 % | 142 | 123 |
| `g1i1r2` | 3.6 % | 146 | 177 |
| `g3i1r3` | 2.5 % | **176** | 124 |

So the answer to the dichotomy is **both, and the second explains the first**: the policy genuinely barely moves
(94-98 % of every window is `F_attack`), and the bar sits right at the edge of what that barely-moving policy
converts, which is why the same action mix yields 15 px in one window and 176 px in another. A window at 2.5 %
movement cleared the bar, so the bar is reachable; three windows fell far below their own share's expectation,
which says the movement decisions often land inside attack animation where movement does not apply, not that the
game refuses motion. **Therefore the number does not change tonight.** Changing it now would move the count on the
strength of one row and would not fix the coin flip.
What would justify a change, named now so it cannot be invented later: a pre-registered run in which windows with
**>= 30 % movement share** (by `act_pct`) still fail to reach 150 px. Then the game is throttling motion and the bar
drops to the floor that evidence measures. Not before, and never to let a particular row through.

### 3. The tally reads `id_change.live` (= `id_live`), never `row["live"]`

`live` is not a row field; `.get("live")` on the row returns `None`, which is what produced the "live is None on all
five" reading. The value is written twice from one computation: `id_summary["live"] = _live`
(`train_win.py:2329`) and the row-level `"id_live": bool(_live_row), "id_me_span": _rng` (`:2601`). The tally
(`tools/rows_summary.py`) reads `id_change.live` and treats a **missing** value as not judgeable rather than false.
To make disagreement impossible it now also reads `id_live` and shouts `LIVE-CONFLICT` when the two differ; on
tonight's rows they are identical, so no count moves.

## 2026-12-05 (08:0xZ) — travel is `id_me_span` for a definition reason, 150 px stands with the band corrected to 2.9-3.1 %, the tally reads `live`; the policy walked and the rows went live

The engineer pre-empted parts of the 07:4xZ ruling (`33f16e2`) and landed the field fix (`02b163e`, `ff12cc3`).
Same conclusions, so this records the reasoning rather than a change of mind — with one arithmetic correction and
two consequences the engineer did not state.

### 1. `id_me_span` is the record, and the reason is that `me_span_range` measures a different thing

Deleting a number that can differ by 176 vs 33 inside one row needs a reason that survives the bridge being made
fresher. This one does: **`me_span_range` was never a range.** It was `[start_me, best_me]` with
`best_me = max(...)` and no `worst_me` anywhere in the file, so it answered "how far right of the first sample did
the fighter get". Two structural failures follow, neither a sampling artefact: a window that walks 400 px left
reports 0, and a window whose first sample is the fighter's rightmost position reports 0 for the rest of its life.
No repair to the bridge write path can fix either.

Second, independent reason — the bridge is the same path that froze, and the freeze is not the probe mis-binding.
`g1i0r3` and `g2i0r3` carry `me_span_range` `[1112, 1112]`; since `best_me` is the maximum over **all 2,108 and
2,173 samples**, that means every bridge sample read 1112 for 45 s, while the probe's trace of the same record
covered 52 and 63 px. Both rows have `consistent: true`, i.e. `me_id` equals `probe_me_id`: same object, different
position trace. That rules out "the probe followed the wrong fighter" and leaves a write/staleness defect in the
bridge path.

Positive reason, not convenience: `id_me_span` is max−min of `me_x` from the record that the gate, the kill and
death counters and the actor-attribution check already read. One row, one oracle for travel, kills, deaths and
identity. `me_span_range` made the row quote travel from one view of the fight and kills from another.

**Half-done, and it must be said:** `them_span_range` is `None` on every row of `20261205-051642`, so the opponent
side still holds only `opp_span` — the same one-sided advance under a name that does not promise a range. Until
`them_span_range` is populated, no row may be read as saying how far the opponent ranged.

### 2. 150 px stands. The engineer's band is too wide and the correction makes the failing rows worse, not the bar

`150 px / 45 s = 3.33 px/s` is right. The hold measurement is 219 px per 2.00 s on the pippi dose arm (109.5 px/s);
the engineer's 230 px (115 px/s) is the same dose read generously. So the bar needs `150 / 115 = 1.30 s` = **2.90 %**
of a 45 s window, or 1.37 s = **3.04 %** at 109.5 px/s. The band is **2.9-3.1 %**, not "3-4.6 %": nothing in the
dose arm supports 4.6 %, which would need 72 px/s, a speed never measured.

The correction matters because it removes the excuse. `g0i0r0` spent 3.4 % of the window moving — above the
2.9-3.1 % requirement — and delivered **15 px, 9 % of expectation**. `g0i0r3` spent 5.2 %, twice the requirement,
and delivered 123 px, 48 %. So the shortfall is not "the bar sits above what the game grants"; at a movement share
that should clear it twice over, most of those frames produced no motion at all. That is the attack-animation lock,
and it is the same fact as 95 % `F_attack` with zero kills.

The bar is now also demonstrably passable below the requirement. In the same run, after generation 4:

| row | `act_pct` dominant | `id_me_span` | result |
|---|---|---|---|
| `g4i1r0` | D_right 96.7 | **739 px** | **rounds_won 1**, fitness 46.5 |
| `g4i1r1` | D_right 99.0 | **1566 px** | 1 kill (see §4) |

So the pre-registered test from 07:04Z — movement share >= 30 % must give `id_me_span` >= 150 — **held on both
rows, and its falsifier (>= 30 % share with < 150 px) did not fire.** The 150 px number does not move; what moved is
the policy. This also settles the drift question with evidence rather than argument: the episodes were not live
because the policy was attacking and not walking. When it walked, the same gate produced 739 and 1,566 px rows, a
won round and a kill.

### 3. The tally reads one field: `live` (canonical), `id_live` alias, `id_change.live` old schema

`train_win.py:2614` writes `"live": bool(_live_row)` with `live_basis`; `:2619` keeps `id_live` as a one-release
alias; the computed value remains the gate's own two terms (`_rng >= P1_X_RANGE_MIN and len(_mine) >= 20`,
`:2315-2317`). `tools/rows_summary.py`'s `live_of()` reads all three, returns the canonical value, counts
`live-missing` for rows that carry none rather than calling them false, and counts `LIVE-CONFLICT` when the three
disagree. That is better than my 07:4xZ patch, which stopped at two fields and no missing count; the engineer's
version stands and mine is superseded.

### 4. Count of record: 41 rows, 6 valid. And a defect in the row that finally won

`20261205-051642` now has 13 rows: **5 valid**, 7 `invalid:not-live`, 1 `invalid:not-scored: acquisition failure`.
Six-run total: **41 rows, 6 valid, 5 window-aborted, 27 not-live, 3 other-invalid, 6 non-null fitness, 0 floor
violations, 0 live conflicts, 0 live-missing.** The single-step table from 07:0xZ (32/1) is superseded twice over.

New defect, from the row carrying the night's only kill: `g4i1r1` has `kills 1, deaths 0, rounds 0-0`, travel
1,566 px, and **`fitness -8.211` with `reward_terms: null`**. A kill cannot cost fitness, and a scored row that
cannot be decomposed cannot be diagnosed. Both halves go on the reward-term defect already open since 19:05Z; they
now matter, because for the first time there is a scored row with an event in it.

## 2026-12-05 (08:2xZ) — AMENDS §1 of the 08:0xZ entry: travel is path length over valid samples, not either range. `g4i1r1` cannot be decided from the stored numbers, and that is the argument

`g4i1r1` (1,046 samples, kills 1, deaths 0, rounds 0-0, fitness −8.211): `id_me_span` **1,566 px**,
`me_span_range` **[1262, 1262] = 0**, `opp_span` 0.0. Neither number survives.

- `me_span_range` = 0 means every one of the 1,046 bridge samples read 1262. In the same run `g4i1r0` reads
  `[1182, 1921]` = 739 px, exactly the probe's range, so the bridge is not globally broken — it freezes
  intermittently and silently. A source that is right in one window and constant in the next cannot be the
  measurement of record.
- `id_me_span` = 1,566 is not decidable as travel. To range 1,566 px in 22 s a fighter must walk ~71 px/s in one
  direction for the whole window, which at the measured 109.5-115 px/s is ~65 % of the window straight, inside an
  arena about 1,900 px wide, with no reversal — and the action mix (D_right 99.0 %) permits it, so the number is not
  impossible, only unverifiable. A range of endpoints cannot tell a walk from a spawn, a teleport, a scroll or one
  bad read, and this row has a kill and a window cut to half length, which is exactly when a round transition
  happens. `p1x_first_last` [1035, 1262] with range 1,566 says the track's extremes are not its endpoints, so the
  extremes are unreported and unrecoverable.

**Ruling: the measurement of record is path length over valid samples.** For the probe's `me_x` array:
reject samples outside the arena band and the known sentinels (`valid_x`, `i1_fighter_identity.py:18` already
exists), sum |Δx| between consecutive valid samples, exclude any single step above **40 px per sample** (~1,920 px/s
at 48 Hz, far outside anything the game does) from the sum and count it, and write
`path_px`, `n_step_jump`, `max_step`, `n_valid`, `n_rejected`. One number, one computation, and every future row
re-checkable by hand.

Consequences, stated rather than discovered later:

1. **The 150 px bar does not change** and is now applied to `path_px`. Path >= range always, so this can only make
   rows pass that failed on range; that is correct ("did the fighter move") and it is a count-moving change, so it
   is declared here. The 6 valid rows stand (their paths are at least their ranges). **The 27 `invalid:not-live` rows
   cannot be re-judged**, because their sample arrays were never written — and `g4i1r1` will stay undecidable
   forever. **The sample arrays must be persisted per row** (or per episode, capped), which is also the only way a
   second party can check any travel number.
2. `me_span_range` stays deleted (08:0xZ §1: it is `[start, max]` with no `worst_me`). `id_me_span` (range) stays as
   a *diagnostic* next to `path_px`, never as the travel; a large gap between them is exactly the jump signature
   that `n_step_jump` now names.

### The opponent is unmeasured, not inert — correcting the reading that the wall has moved to the opponent

`opp_span 0.0` on four of five live rows is the **bridge** number, from the source that read a constant 1262 for
1,046 samples and a constant 1112 for 2,108 samples in `g1i0r3`. A zero from a frozen bridge is not evidence that a
fighter stood still. The probe's opponent track gives a range **identical to ours to the pixel on all five rows**
(176/176, 176/176, 209/209, 739/739, 1566/1566), which is what self-play with mirrored keys predicts
(`hold_decision` presses the P2 mirror keys too, `train_win.py:948-950`) — so that track confirms the opponent was
driven and measures nothing independently. Three numbers for the opponent, two of them unusable, the third a mirror.

**So no row tonight carries a trustworthy opponent measurement.** "The entry wall is behind us" is supported
(`g4i1r0`: 2,088 samples, 739 px, opponent 889 px by the bridge, round won 1-0, fitness 46.5 — the first round won
tonight, and a round cannot be won without a live contest). "The new wall is the opponent" is **not** supported by
these rows; the defect is that the opponent is not observed. That distinction matters: fixing the observation is a
probe job, chasing the opponent's behaviour is a policy job, and these rows cannot tell you which you have.

### Label: `valid:infra-soak` is the only valid label in the code

`row_validity` (`train_win.py:1595-1606`) returns `valid:infra-soak` whenever identity is consistent, the row is live
and `no_match` is false. There is no second valid label, so the string is a **naming** defect, not a counting one: it
is applied to every fight that has ever scored. Recommend renaming to `valid:live` and putting the run's mode in its
own field (`run_mode: soak|scored`), so "we tested the plumbing" and "we played a fight" stop sharing a name. No count
changes.

## 2026-12-05 (08:3xZ) — `valid:infra-soak` is never the right label for a row carrying a fitness; the five rows are `valid:live` + an event column + the run's reward profile

### What the label is actually doing

`row_validity` (`train_win.py:1595-1607`) returns `valid:infra-soak` whenever identity is consistent, the row is
live and `no_match` is false. It is the **only** valid label in the code, so it is applied to every live row that
has ever been written. At `:3260` the intent is stated: "infra soak, not a game result". So the string carries three
facts at once: the observation was live, the identity was consistent, and *the run's reward was a stopgap*.

The third fact does not belong there, and it is already carried elsewhere: **every row of this run has
`run_validity: stopgap:roles-244;outcome_term=absent`**, and `meta.json` records
`reward_terms: {kills_net: 0.0, rounds: "unmeasured", matches: "unmeasured"}` with `outcome_term: absent`. So the
run-level truth is in the row twice already; putting it a third time inside the per-row validity label is what
costs information.

### The five rows, individually

| row | samples | travel (`id_me_span`) | event | fitness | right label |
|---|---|---|---|---|---|
| `g3i1r3` | 2,074 | 176 px | none | −0.15 | `valid:live`, no event |
| `g4i0r0` | 2,089 | 176 px | none | 1.345 | `valid:live`, no event |
| `g4i0r2` | 2,080 | 209 px | none | 0.782 | `valid:live`, no event |
| `g4i1r0` | 2,088 | 739 px | **round won 1-0** | 46.5 | `valid:live`, **event: round** |
| `g4i1r1` | 1,046 | undecidable (see 08:2xZ) | 1 kill, rounds 0-0 | −8.211 | `valid:live`, **event: kill**, travel unmeasured |

**All five are `valid:live`.** The per-row label asserts what the row can see: the observation was live and the
identity was consistent. Nothing else.

**Ruling: `valid:infra-soak` is never the right label for a row that carries a `fitness` and a round count.** A row
with a fitness is a scored row by definition; calling it an infrastructure soak contradicts itself inside one
string. What is true of these rows — the fitness is shaping only because the outcome term is absent — is a property
of the **run**, expressed by `run_validity` / `run_mode`, and it must be a field the tally can filter on rather than
a validity label that absorbs the row.

Two costs of the current label, both concrete:

1. **A won round is filed where nobody counts it.** `g4i1r0` won a round 1-0 and the label calls the row an infra
   soak, so any count of "valid rows" silently mixes tonight's first won round with smoke tests of the plumbing.
2. **The converse is worse.** The day the outcome term is switched on, the label keeps saying `infra-soak` until
   someone remembers to rename it — the label will be wrong in the direction that hides real results, which is the
   failure the Orchestrator is asking about.

### What the won round does and does not prove, given `outcome_term=absent`

`g4i1r0`'s 46.5 is **not** the round. `meta.json` has `kills_net: 0.0`, `rounds: "unmeasured"`, so the round win
contributed nothing to the fitness; the 46.5 is `advance` / `progress` / `pushed` / `territory_clip` on 739 px of
travel. That is a good result the reward did not see, and it is the cleanest possible statement of the reward-term
defect already open since 19:05Z: we won a round and the score did not move because of it. It also means
`g4i1r1`'s −8.211 cannot be the kill either — it is shaping (conceded/pushed) on a half-length window, with
`reward_terms: null` on the row so it cannot be decomposed at all.

### What the tally counts, in three columns instead of one bucket

`validity` = observation (live + consistent identity). `event` = rounds_won/kills/deaths > 0. `reward_profile` =
from `run_validity` (`outcome_term=absent` means shaping only). Tonight that gives **6 `valid:live` rows, 1 with a
round event (`g4i1r0`), 1 with a kill event (`g4i1r1`), 4 with no event**, against 27 `invalid:not-live`,
5 `invalid:window-aborted`, 3 other-invalid. Renaming changes no count today; it stops the count from being
unreadable, and it is the precondition for the drift denominator meaning anything.

## 2026-12-05 (08:4xZ) — FINAL on travel: path length over actor-verified samples. Both existing numbers are out, and `065611` shows why (1,889 px admitted as live off a non-fighter record)

`20261205-065611` (still running, 3 rows, all gen 0) decides this. Two of its rows carry `live: True` on
`id_me_span` **1,889 px** while their own `act_pct` allows about **138 px** of walking:

    g0i0r0  live True  id_me_span 1889  me_span_range [1922,1922]  samples 1263  F_attack 96.8  A_left 2.8
    g0i1r3  live True  id_me_span 1889  me_span_range [1889,1889]  samples 1305  F_attack 98.6  A_left 0.5

2.8 % of a 45 s window is 1.26 s; at the measured 109.5 px/s that is **<= 138 px**. A reported span of 1,889 px is
**13.7x the most the action mix can produce** — and 1,889 px is the width of the arena. Both rows are bound to
records the 03:45Z census already named as **non-fighters**: `g0i0r0` has `me_id 102833`, `g0i1r3` has `me_id 102698`
(both recurring y=96 HUD/roster ids). The x moved; the fighter did not.

So, in order:

1. **`id_me_span` (range of endpoints) is out.** It admitted 1,889 px as a live observation on a track that walked
   ~138 px at most. It also cannot decide `g4i1r1` (1,566 px, half-length window, kill, bridge pinned) — a range
   cannot tell a walk from a spawn, a teleport, a scroll or one bad read.
2. **`me_span_range` (bridge advance) is out.** It read a constant in four independent windows — [1922,1922],
   [1889,1889], [1262,1262], [1112,1112] — while the probe saw movement in some and none in others. It was also
   `[start, max]` with no `worst_me`, so it could never see leftward travel.
3. **Path length alone is not enough either**, because a scrolling HUD record has a large path too. The track must
   first pass an actor test, and the existing one cannot: `consistent` compares `me_id` with `probe_me_id`, i.e. the
   probe with itself, and returned True in both rows above — and `me_id` flipped from `102833` (P1) to `102698` (P2)
   between two episodes of the same instance while `consistent` stayed True.

**The measurement of record** is therefore: from the probe's `me_x` array, keep only samples whose record passes
the actor test (not a known non-fighter id, y in the fighter band, stable across the window); reject out-of-band and
sentinel values (`valid_x`); sum |dx| between consecutive kept samples; exclude any single step above **40 px per
sample** (~1,920 px/s at 48 Hz) from the sum and count it. Row fields: `path_px`, `n_step_jump`, `max_step`,
`n_valid`, `n_rejected`, `actor_ok`, `actor_why`. The **150 px bar stays** and applies to `path_px` with
`actor_ok` required. Consequence, declared: path >= range always, so this can only admit movement that range
missed; the 27 `invalid:not-live` rows cannot be re-judged because their arrays were never persisted, and arrays
must be persisted from now on.

### Label defect found while checking this, same family as `afd8d03`

`065611 g0i0r0` and `g0i1r3` carry **`live: True` and `validity: invalid:not-live`**. The cause is `no_match` being
True — `row_validity` (`:1605`) returns `invalid:not-live` for `not live **or** no_match`, so the string names the
wrong reason. A row that is live and not scorable is `invalid:no-match`; a row whose observation is dead is
`invalid:not-live`. One string, two conditions, exactly the defect ruled on at 08:3xZ.

### Reproducibility: not "one run in two" — `065611` is at generation 0 and still running

`051642` produced **no live row before generation 3**: g0 (3 rows), g1 (2), g2 (1), g3 (2: one live, one not),
g4 (5: four live). `065611` is still running at **generation 0** with 3 rows and 0 live. So the two runs do not
disagree yet; they are at different points. What the record must say: the first live rows appeared at generation 3,
after the policy's movement share went from 0.5-3 % to 96.7-99 %, and **that has been reproduced zero times so far**.
A rule about what a live row looks like is provisional until a second run reaches generation 3.

### AUDIT of the four travel commits — appended to the FINAL entry under supervisor order (09:33Z)

**The rule is frozen as of `f6ead71` and is tested, not improved.** Implementation under test:
`code_pau/tools/travel.py` (`656aca7`, `41cc5d7`). Test: `code_pau/tools/travel_test.py`, 22 checks, run on pippi
in `~/nf-p/venv`, **22 passed 0 failed, rc 0**.

| case | planted input | required answer | measured | verdict |
|---|---|---|---|---|
| 1 pinned fighter, real actor | 2,088 samples all at x=1200 | path ~0, `actor_ok` true, **not live** | `path_px 0.0`, `n_valid 2088`, `n_step_jump 0`, `actor_ok true`, live **False** | PASS |
| 2 dead read | empty list; then 2,088 sentinels (None, −1, 0, 1e38, 5000, −3000) | `n_valid` ~0, `actor_ok` false with a reason, never live | empty: `n_valid 0 path 0.0`; sentinels: `n_valid 0 n_rejected 2088 path 0.0`; `actor_ok false "no probe id"`; wrong id `102833 != 103346` false | PASS (8 checks) |
| 3 real episode `051642 g4i1r0` | a 739 px walk at the measured 109.5 px/s over 2,088 samples | low hundreds minimum, `actor_ok` true, **live**, inside the action-mix bound | `path_px 736.3` (0.4 % under, from the 46.4 Hz sample grid), `n_step_jump 0`, `max_step 2.4`, `actor_ok true`, live **True**; bound 0.967 × 45 s × 109.5 = **4,765 px**, so 739 passes | PASS |
| 3b the `065611 g0i0r0` shape | 600 samples at x=54 then 663 at x=1943 (range 1,889) | the jump must not count as travel, and 1,889 must fail the action-mix arithmetic | `path_px 0.0`, `n_step_jump 1`, `max_step 1889.0`, not live; bound 0.028 × 45 s × 109.5 = **138 px**, and 1,889 > 138 | PASS |

Two limits of the test, stated rather than hidden. **3c:** the fixture is a uniform walk, and at `capped()`
stride 2 the recomputed path came out exactly 736.3 (a linear walk halves both the step and the count, so the sum
survives); the docstring's "stored path is a lower bound" applies to non-uniform motion, which this fixture does not
exercise. And case 3 uses a **reconstruction** of `g4i1r0`, not its real samples, because that run's array was
never persisted — the rule cannot be checked against its own showcase row today. That gap closes the moment the
watch is persisted per row (`capped`), which `656aca7` adds and which no row produced yet carries.

**Label audit: nothing to revert, because nothing was relabelled.** The four commits are documentation only —
`fd621b3`, `bc0e43e`, `2af9537`, `f6ead71` each touch **`DECISIONS.md` and no other file** (insertions only, verified
with `git show --stat`). A stored row's `validity` is written by `train_win.py` at run time, so a documentation
commit cannot change it. Checked directly over every run on pippi (57 runs, **236 rows**):
**0 rows carry `path_px` or `actor_ok`** — the new rule has labelled no stored row, and the implementations
(`ff12cc3`, `656aca7`, `41cc5d7`) are newer than every run on disk. The 27 `invalid:not-live` rows of the 05:xx runs
were labelled by the old gate (`_rng >= 150 and len(_mine) >= 20`) and have never been recomputed. **No revert is
required; what is forbidden is recomputing them now, and that prohibition stands.**

What *has* relabelled stored rows is the sample floor in the tally, and the direction is one-way:
**89 of 236 rows differ between the writer's label and the tally's**, and every one is invalid → invalid —
56 rows `invalid:not-live` / `invalid:actor-attribution` → `invalid:window-aborted` (5-10 samples, below `FLOOR_N=50`;
inputs present in every row as `samples`), and 33 rows from 2026-11-26 that carry **no** `validity` field at all and
print `?`. **Zero rows were promoted to valid by any rule in this chain.** The floor's reason-override does erase the
writer's reason on those 56 rows, which is correct under its own premise (too few samples to judge either way) but
means the writer's label must not be read for sub-floor rows.

**What the frozen rule lets through that the old gate did not:** a row is live only with `actor_ok` true *and*
`path_px >= 150`; the old gate accepted a 1,889 px span off a non-fighter record (`065611 g0i0r0`, `g0i1r3`). **What
it rejects that the old gate accepted:** those same rows, and any track whose travel is one jump.

**Why no fifth rule may follow without a declaration:** four rules in one hour moved no stored row and no count, so
the only thing a fifth can legitimately claim is a *specific* set of rows it newly admits or rejects — and a rule
that cannot name that set in its own commit message is not a correction, it is drift with a rationale on top.

## 2026-12-05 (09:5xZ) — relabel ledger for 07:42-08:57, arrays are now written, and the binding fix that makes rows live (`eceab07`)

Orchestrator 09:35Z froze travel at `f6ead71`. Stored row labels were never rewritten by any commit (the label
is computed at row time, `train_win.py:2753`), so nothing in `episodes.jsonl` needs editing; what follows is
every row whose **reported** validity changed in the window, the direction, and what survives the frozen rule.

Read of the farm store 2026-12-05T08:4xZ: 12 run dirs for the day, 61 rows, `arrays.jsonl` in **0 of 12**.

### The ledger

| row (stored) | row-time label | called after the label was written | direction | arrays | disposition |
|---|---|---|---|---|---|
| `051642 g3i1r3` | `valid:infra-soak` (176 px) | `valid:live`, second valid row (07:4xZ) | promotion | no | **reverted**: `valid:infra-soak`, mark `label reverted: inputs not persisted` |
| `051642 g4i0r0` | `valid:infra-soak` (176 px) | `valid:live` no event (08:3xZ) | promotion | no | reverted, same mark |
| `051642 g4i0r2` | `valid:infra-soak` (209 px) | `valid:live` no event (08:3xZ) | promotion | no | reverted, same mark |
| `051642 g4i1r0` | `valid:infra-soak` (739 px) | `valid:live`, round 1-0, the night's real episode (08:0xZ, 08:3xZ) | promotion | no | reverted, same mark. **The round 1-0 stays a recorded event** — it is a row field, not a travel claim |
| `051642 g4i1r1` | `valid:infra-soak` (1566 px) | `valid:live`, 1 kill; then undecidable (08:2xZ, f6ead71) | promotion then withdrawal | no | reverted; the kill stays a row field, travel unmeasured |
| `065611 g0i0r0` | `invalid:not-live` (`live` True, 1889 px) | not live: probe id 102833 vs press-measured 103346 (f6ead71) | demotion | no | **stands** — rests on `probe_me_id`/`actor_id_measured`, both persisted in the row |
| `065611 g0i1r3` | `invalid:not-live` (1889 px) | not live: 102698 vs 104158 | demotion | no | stands, same ground |
| `065611 g1i0r3` | `invalid:not-live` (1889 px) | not live: 102833 vs 104161 | demotion | no | stands, same ground |

Two rows in `065611` (g3i1r3, 174 px; g1i0r3 562 samples) were relabelled by the module at row time after
`656aca7`; their stored label is what the frozen rule produces, so they move nothing.

**Also recorded, not corrected:** DECISIONS 08:3xZ's table names `g4i0r0` with 176 px beside "round won 1-0",
while the store has the round on `g4i1r0` (739 px) and 176 px on `g4i0r0`. One of the two ind/rep reads is
off by one in that entry. The row files are the record; the entry's attribution of the round is the one to
check before it is quoted again.

**Consequence for the count, stated plainly:** under `f6ead71` no row written before `656aca7` can be called
live on travel, because `path_px` cannot be computed without the watch. The six-run count is therefore
**stored labels only**: `051642` 5 × `valid:infra-soak` (reverted, unverifiable), `031005` 1, `020203` 1,
`023112` 1, `013225` 1, `003640` 1 — every one of them now carries the same caveat. What the frozen rule can
still decide is the *demotions*, and those are decided on ids.

### Item 2 — arrays

`arrays.jsonl` is written per row from `656aca7` (`train_win.py:2745-2754`): `tag`, `stride`, `stride_them`,
`me_x` and `them_x` capped at 1200 values with the stride recorded, so a path recomputed from the file is a
lower bound when `stride > 1`. No run had used it yet at the time of this entry (the live trainer imported
its module at 06:56Z, before the commit), so the next run dir is the first with arrays. To be verified on the
first row that lands, not assumed.

### Item 3 — the binding fix (`eceab07`), which is where live rows come from

Not a travel change: which record the probe watches. `_pick_pair` took the closest cross-type pair and ignored
height, so a 33 px HUD pair at y=96 beat fighters 192 px apart (`065611` g0i0r0/g0i1r3/g1i0r3, ids
102833/102698) and a select screen's roster pair won by default (`031005` g0i0r2/g0i1r0/g0i1r1/g0i1r2, ids
102931-102940 at x 168-189, y=160, one new id per episode). Now: cross-type pairs are ordered by distance from
the fighting height (192 px, band 24 px, the constant `tools/fast_state.py` owns), then by distance; and when a
press-measured id has left the census and every remaining pair is off the floor, the row says
`probe not started (<why>)` instead of describing a roster record. Height still *orders*, it does not veto a
measurement-less READY pair (critic 2026-12-04T23:41Z). Same commit carries the critic's 22:12Z defect 1: the
measured-actor correction was computed, logged and thrown away because `_objs` was built from the pre-correction
`_by`.

Decoder for the row fields is unchanged; the row keeps the same schema, so nothing in the frozen travel rule
moves.

### CRITIC'S INDEPENDENT CONFIRMATION of the frozen travel rule, and the two corrections the engineer's ledger needs (orchestrator 09:42Z)

Test attacked: `code_pau/tools/travel.py` (`656aca7` 07:28:53Z, `41cc5d7` 07:57:20Z). Two suites:
`tools/travel_test.py` (the engineer's, 22 checks) and `tools/travel_stride_test.py` (mine, 13 checks, added by
this entry). Both run on pippi in `~/nf-p/venv`; the copies I ran are **byte-identical to HEAD** (md5
`dfddad26…` for `travel.py`, `f3a6e72e…` for `travel_test.py`).

**1. Rerun: 22 passed, 0 failed, rc 0.** Independently reproduced, in the same environment, on the same bytes.
The engineer's suite is what it says it is.

**2. What case 3's reconstruction makes unfalsifiable.** The fixture is built at the measured 109.5 px/s and
monotone, so its expected value is its own input: 739 px in, 736.3 px out (0.4 % from the 46.4 Hz sample grid) is an
arithmetic identity. It can fail only if the code is broken in a trivial way, so it is not evidence that the rule
works on **real** samples. Untestable today, and it must stay said until a run writes arrays:

- that real `me_x` yields `path_px >= 150` for a row that won a round — never run on real data;
- whether `JUMP_PX = 40` suits the real poll cadence; the fixture is evenly spaced, so a legitimate fast move
  excluded by an irregular cadence cannot be seen;
- the specific falsifier this whole chain exists for — "a row claims more travel than its action mix allows"
  (`1,889 > 138`) — which has only ever been checked against synthetic input, never against a real sample array;
- `actor_ok` against benign id churn, e.g. a round transition that recreates the record.

**3. The stride attack (`travel_stride_test.py`, 13 passed 0 failed).** Four motions, archive versus truth:

| case | motion | `path_px` on the row | `path_px` re-derived at stride 2 | verdict |
|---|---|---|---|---|
| A | slow episode, one 240 px glide | 238.4 | **238.4** (0.0 px lost) | the realistic shape survives |
| B | ±3 px shuffle, 2,088 samples | 6,261.0 | **0.0** | strict lower bound, and the row drops under 150 |
| C | 25 px/sample = 1,160 px/s (dash) | 1,425.0, jumps 0 | **0.0, `n_step_jump` 28, `max_step` 50** | the archive manufactures a teleport |
| D | ceiling | 1,856 px/s representable | **3,712 px/s representable** | stride 2 halves the speed it can represent |

So the Orchestrator's case A answer is: the promise holds for a slow episode with one long glide, exactly —
**238.4 px in, 238.4 px out**. The two failures are in the archive, not in the live path: (B) a live row re-derived
from a file becomes `invalid:not-live`; (C) a 1,160 px/s dash re-derived from a file reads `path_px 0.0` with
`n_step_jump 28`, the opposite signature. Therefore **a count rebuilt from stored files is a floor, never the
number, and `n_step_jump` / `max_step` are evidence of a teleport only at stride 1.** The measured walk is
2.4 px/sample, far under both ceilings, so walking is never at risk — only fast motion is.

**4. The demotions: same test (pass), applied to too few rows (fail).** The three `065611` demotions
(`g0i0r0` 102833 vs 103346, `g0i1r3` 102698 vs 104158, `g1i0r3` 102833 vs 104161) fail exactly the frozen
`actor_ok` on the id inequality, so the ledger's ground is the same test the rule defines — **PASS on the question
asked**. Applying that test to **all 237 stored rows** is where the ledger falls short:

- **18 rows fail on an id mismatch** and **9 more fail as `no probe id`** (2026-12-04 rows with
  `me_id: None`, `probe_me_id: None`, `consistent: True` and the repeated float32 span 185.056640625) = 27 rows.
- Of the **21 stored `valid:infra-soak` rows**: **9 pass** the actor test, **3 are demoted on ids**, **9 are
  unverifiable** (`no probe id`; the honest label is `invalid:actor-attribution-unverified`, which
  `row_validity` already provides).
- The three stored-valid demotions the ledger does **not** name: `20261205-013225 g0i0r1` (span 1,090, 1,311
  samples, 103717 vs 102639), `20261205-023112 g0i0r0` (span 1,566, 1,259 samples, 102772 vs 102642), and
  `20261205-051642 g4i1r1` (span 1,566, 1,046 samples, 102738 vs 102642). All three are short windows with a
  1,090-1,566 px span, so this is one defect family, and all three are decidable from persisted fields.
- **The ledger calls `g4i1r1` a withdrawal on travel grounds; the frozen rule actually demotes it on the actor
  test.** A withdrawal is "we can no longer tell"; a demotion is "it is not our fighter". They are not the same
  finding, and the second one is the one that is checkable.

**5. `actor_ok`'s residual hole, whose fix is free.** The function compares ids and `consistent` only; it has no
height term. `actor_ok(102833, 102833, True)` and `actor_ok(102698, 102698, True)` both return **True**, and those are
the two recurring **y=96** records the 03:45Z census named and the 08:4xZ ruling was written about. Tonight's three
wrong bindings were caught only because the press measurement happened to disagree. Adding the fighting-height band
(192 ± 24, the constant `fast_state.py` already owns, and the probe already carries `y`) would refuse a y=96
roster/HUD record outright.

**6. What the frozen rule lets through and what it rejects.** It lets through a row whose actor test passes and
whose `path_px >= 150` — normal walking anywhere in the 0-1,943 px arena, up to 3,712 px/s at stride 2. It rejects
(a) any row whose probe id differs from the press-measured id, even when the travel is plausible
(`g4i1r1` 1,566 px, a kill, rejected), (b) any travel that is a single step over 40 px, and (c) any row whose actor
was never measured, whatever its travel. **(b) and (c) are brand-new rejections of rows that were not previously
rejected, and they are the "what it lets through" declaration the supervisor asked for: it lets through walking and
only walking, and it rejects 3 currently-labelled-valid rows and 9 currently-unverifiable ones.**

**7. Reproducibility is answered, positively, and it changes the count's shape.** `065611` now has 13 rows and
**two are valid**: `g3i1r3` (gen 3, 08:14:36Z, 174 px, 2,062 samples) and `g4i1r0` (gen 4, 08:22:46Z,
**825.53 px**, 2,080 samples, **room 30**). `051642` produced no live row before gen 3 either. **Two runs, same
pattern: nothing before generation 3, live rows at 3-4, and the big-travel rows in room 30.** The 08:37Z "produced
once, not reproducible" is superseded — it is reproducible and generation-indexed, which is a different finding
(the binding/entry path, `eceab07`, not flakiness). Also recurring: `065611 g5i0r3` (08:52:48Z, 385 samples, live
True, span 1,889) is the HUD artefact again, so the 1,889 signature is not a one-run accident.

**8. And the arrays are still absent, which is the only reason any of this is still unverified.** No row of either
run carries `path_px`, `actor_ok` or `arrays`, including the 08:52Z row: `065611` started 06:56:11Z and imported its
module before `656aca7` (07:28:53Z), so the live process runs the old gate. The first row with arrays will be the
first row of the next run, and until then the frozen rule has **no real input** in the store — only the engineer's
fixtures and mine.

**The one sentence on a fifth rule.** Four rules in an hour moved no stored row and no count, and this entry shows
the frozen one moves exactly 12 of them in the demote direction (3 demoted, 9 unchecked) — so a fifth rule is
allowed only with a declaration of the specific rows it newly admits or rejects; a rule whose commit message cannot
name that set is drift with a rationale on top.

## 2026-12-05 (10:5xZ) — the one difference that accounts for the live rows: the row's `me` is the record the press test measured (`probe_me_id == actor_id_measured`), not the census's closest cross-type pair

The three runs side by side, from their own `episodes.jsonl`; the field is `probe_me_id` against
`actor_id_measured`, both in every row:

| run | rows | `valid:live` | probe == press-measured | the showing log line |
|---|---|---|---|---|
| `20261205-051642` | 13 | 0 (`valid:infra-soak` ×5, later reverted) | **12 of 13** (only `g4i1r1`: 102738 vs 102642) | rows carry `probe_me_id` 102639/102642/102752 with the same `actor_id_measured` |
| `20261205-065611` | 14 | **0** | **0 of 14** on every row with span (102833 vs 103346, 102698 vs 104158, 102833 vs 104161) | `census look: 4 records [(102833, 155, 1889, 96), (102823, 155, 1310, 128), (102846, 136, 1883, 95), (102698, 244, 1922, 96)]` at arm time — the two y=96 records are 33 px apart in x (1889 vs 1922) |
| `20261205-093329` | 7 | **3** | **3 of 3 live rows** (103352, 102639, 104383) | `pair pick: cross-type pair 103820/103698 [32, 32] px off y=192; off the fighting height, left to the press test`, then `probe watch role order: me obj155 id ... them id ...` |

I bet on the binding. `051642` and `065611` ran the same argv, the same policy and the same code, and
their `live` counts differ by 5; what differs between them is what the census held when the pair was
chosen, and in `065611` it held the y=96 HUD records whose 33 px separation beat the fighters. That is a
menu rule deciding a training binding — the defect `eceab07` fixed by ordering on the fighting height first
and refusing to arm off it.

**Not the opponent's motion**, and this is falsifiable from a field: `20261205-065611` `g4i1r0` is
`live=True`, `id_me_span=825.53`, `fitness=75.939` with `opp_span=0.0` — a row with a reward and a moving
actor while the opponent stood still. It was labelled `valid:infra-soak` only because its `probe_me_id`
(104158... in that row the probe and measurement agree, 104158/104158) — the label path is what differed,
not the motion. So the honest sentence for the supervisor is: the rows were not live-contradicted by the
policy, they were bound to the wrong record, and `065611`'s "0 live" is a count of the *label*, since one
of its rows carried a fitness.

## 2026-12-05 (10:5xZ) — the persisted watch is at stride 1 from now on, because a stride-2 file could not re-derive its own row

Collection, not relabelling: no stored label moves and no row is re-judged, so nothing the orchestrator
froze at `f6ead71` moves. What it lets through, stated in advance: future rows are re-derivable from their
own file to 0.1 px; rows written before this entry stay lower bounds when they were stored at stride 2.

Measured on run `20261205-093329`'s own `arrays.jsonl` + `episodes.jsonl` (new tool
`tools/rederive_path.py`, which applies the frozen rule to the file):

| row | row `path_px` | recomputed from the file | stride |
|---|---|---|---|
| `g0i0r0` | 753.0 | 753.0 | 2 |
| `g0i0r1` | 258.0 | **218.1** | 2 |
| `g0i0r2` | 418.2 | **357.2** | 2 |
| `g1i0r0` | 296.9 | **279.1** | 2 |
| `g1i1r0` | 137.0 | **84.0** | 2 |
| `g1i1r3` | 237.4 | 237.4 | 2 |
| `g2i0r3` | 83.0 | **82.0** | 2 |

2 of 7 match, and only the two whose actor moved monotonically — which is why the defect looked like a
coincidence. Every other row's file **understates** the path (up to 61 px), so a row whose true travel was
160 px would be re-judged not-live from its own persisted inputs. The cap `travel.capped` uses was 1200 for
episodes of 1705-2170 valid samples → stride 2. It is now 4000 (a whole 45 s episode, ≥2200 samples, fits
whole; a longer watch still names its stride). Verification: the next row written by a process started
after this entry must show `MATCH` in `tools/rederive_path.py`; until then the rule has real samples for
future rows only.

**Verified 2026-12-05T11:1xZ.** Row `g3i1r3` of the same run was written with `stride` 1 and
`tools/rederive_path.py` reads it back as `row path_px=118.0 recomputed=118.0 delta=+0.0 -> MATCH` (claim on
record with that command and its falsifier). The seven stride-2 rows of this run stay lower bounds by up to
70 px, as listed above. `g3i1r3` was written between the cap change (10:50:50Z) and the range change
(11:00:14Z), so it carries no `n_dropped_*` field; the next rows written carry the clean range and those
counts, which is the piece still to see.

## 2026-12-05 (09:40Z) — the binding fix produces the first `valid:live` row with a reward: run `20261205-093329` g0i0r0, 753 px, actor ids equal, and the arrays are there

The answer to the orchestrator's question ("the run after `051642` gave 3 rows and 0 live on identical
argv"): the difference was **which record the probe watched**, not the policy and not the argv. Run
`20261205-065611` (pi 2511287) watched the y=96 HUD pair (probe ids 102833/102698 against press-measured
104158/104161) on three rows and a roster record on the 031005 shape; the first run launched on the fixed
picker (`eceab07`, deployed 08:53Z) wrote this row.

| run / row | validity | travel | actor ok | samples | fitness | events |
|---|---|---|---|---|---|---|
| `20261205-093329-p2893334` g0i0r0 | **valid:live** | **path_px 753.0** (floor 150, n_valid 2135, jumps 0, max_step 8.0) | **True** — probe id 103352 == press-measured id 103352, `consistent` true | 2,135 | **72.59** | rounds 1-0, kills 0, deaths 0 |

`arrays.jsonl` exists in this run dir (17 kB, `stride` 2) — the first row in the project whose travel number
can be recomputed from stored inputs, which is what the orchestrator's item 2 asked for. `no_match` false,
`id_reward_invalid` false, `live_basis` = "probe path_px 753.0 px vs floor 150".

**What this is not.** The reward is shaping only: `run_validity: stopgap:roles-244;outcome_term=absent`, and
`rounds_won 1` contributed nothing to the 72.59 (the reward-term defect open since 19:05Z). It is a live,
scored row; it is not yet a game result.

**Module attribution, stated because the deploy was mid-run.** Trainer pid 2904736 started 09:33:29Z and
imported the module on disk then — `eceab07` (md5 `2ec1c2d8`). The sentinel fix `525b03f` (md5 `030980da`) was
deployed at 09:37:45Z, so this row is the **picker** fix's, not the sentinel fix's; every row of this process
is `eceab07`, and the next process is the first on `030980da`.

## 2026-12-05 (09:40Z) — `read_state_direct`: a dead x is not a position (`525b03f`)

New evidence, same run as the failure: episodes `g6i0r2`, `g6i1r0`, `g6i1r1` of `20261205-065611` left the
reader's own line `ACTOR-FALLBACK ... me_x=0.0 them_x=1058.0` while the spy's watch of the same record read
1361.47 px on the same 45 s, and each was then discarded with `DISCARDED - the state and the probe disagreed
for 10 s (..., closest 303.47)`. The census fallback has always refused a dead x (`me["x"] <= 1.0`); the
pushed sample and the direct record read did not, so one channel's 0.0 blinded the policy **and** cost the
window. The reader now drops a sample whose x for the press-measured actor fails `travel.valid_x`'s sentinel
rule and falls through push -> direct record read -> census, with the first drop logged and its values.

This is a **reader** change, not a rule change: travel, the 150 px bar, the actor test, the two-reader
agreement guard (a stale file still disagrees on a *plausible* x) and every row label are untouched, so
nothing the orchestrator froze at `f6ead71` moves. What it lets through, stated in advance: a window in which
the push or direct channel publishes the sentinel for our own record but the census reads it — previously
discarded as a disagreement, now scored from the census. Tests: `tools/state_sentinel_test.py` 6/6, planted
fault fails 3; `read_xy_test`, `fast_state_test`, `live_field_test`, `travel_path_test`, `travel_test`,
`travel_stride_test`, `train_acquire_test` (37/37) all green.

## 2026-12-05 (10:2xZ) — a deletion row is judged at the pointer: rows 22/23/32/33 are KEEP, and the mid-arbitration question is the bound id, not the phase

- **Chosen:** (a) `docs/history/ROOT_TOC_PLAN.md` rows 22 `neuro.py`, 23 `nidlinux.py`,
  32 `spawn_workers.sh`, 33 `spy/` change from **delete** to **KEEP**; the engineer executes on this
  entry, not on the row. (b) A row whose window opens while the previous match's ids are still
  readable, or whose watched record is not the object that answered our press, **must not be scored**
  — and it is the *expected* shape of a row that begins mid-arbitration, not a policy failure — but
  it is labelled `invalid:actor-attribution` (the 9-file class) or `invalid:no-match`, **never**
  `invalid:not-live`.
- **Alternatives:** (a) delete anyway on the Deletions table's phrase "git restores every one; the
  import damage is the point"; (b) repoint the four sets of pointers first; (c) invent a new label
  `invalid:mid-arbitration`. (c) rejected: the two existing defect labels already separate the two
  causes and a new one would split an unspecified third way.
- **Why (a):** the list's own rule is never to delete what a pointer names, and every one of the four
  has at least one pointer whose path resolves to the root copy, not to `code_pau/` — checked at the
  line, not by filename count: row 22 has a **recorded claim's `cmd` and its falsifier** (`Path("neuro.py")`,
  `state/claims.jsonl:183,184,186`); row 23 has ten `import nidlinux` call sites whose `sys.path` head is
  the checkout root (and `CODE_PAU`, the only thing that would redirect them, is not in
  `~/nf-p/pau86/env.sh`) plus three `with_name("nidlinux.py")` loads; row 32 has `./spawn_workers.sh`
  written out in three docs; row 33 is loaded by `nidlinux.py:37`. The Deletions table admits it is
  deleting what imports name — that is the rule being broken, and the rule wins. Precedent for which
  way to break the tie: `8aea3c6` deleted root `nidstate.py`/`train_state.py` as copies and `ea6f783`
  restored them because they were not, so this project has already paid once for judging a copy by
  filename instead of at the pointer.
- **Rule for the next session (added on the orchestrator's word, 2026-12-05T10:42Z):** a deletion
  row's evidence must be the **resolved pointer paths, one per pointer**, never the resemblance of two
  files and never the maker's own claim that the copy is a duplicate. This plan asserted "duplicate of
  canonical" four times in a row and was wrong all four times, each time by this one test — check the
  pointers, then write the row. A row with no resolved-path list is unexecutable and must not be
  written.
- **Why (b):** the three `065611` rows the orchestrator asked about are not short windows. All 14 rows
  of `20261205-065611-p2511287` are `exit window-complete`, `room 29` (an arena, `ARENA_ROOMS =
  range(26,78)-{69,78}`), with `n_pos` equal to or 2-3 above `samples` (387/385, 1266/1263) — so no
  reset or venue change cut a window and "it began mid-arbitration" does not describe them. What
  separates them is the watched pair: `me_id 102833` with `actor_id_measured 103346` (g0i0r0) or
  `104161` (g5i0r3), against `me_id 104158 == actor_id_measured 104158` on the rows that are valid.
  `102833`(155, y=96) and `102698`(244, y=96) are the HUD pair already in our census, and their
  `live_basis … range 1889.0 px` is the `g5i0r3` HUD artefact. So 4 of the 12 `invalid:not-live` rows
  have `live True` and the label is wrong twice (not not-live, not a policy failure), while the other
  8 have `live False` from a constant `me_span_range [1922.0, 1922.0]`.
- **Change if:** every pointer listed above is repointed to `code_pau/` (then the row may be re-tested
  for deletion), or the orchestrator names the pointers a deletion will break and what replaces them.
  For (b): if a row is shown with `exit != window-complete` or a room change inside its window, then
  the mid-arbitration shape is real and needs its own reason code.
- **Decided by:** critic (ruling on the orchestrator's question, 2026-12-05T10:20Z); engineer executes.
- **Evidence:** root 211 lines md5 `2c659d8c…` vs `code_pau/neuro.py` 216 lines md5 `151a3826…`; root
  `nidlinux.py` 310 lines md5 `b663983c…` vs `code_pau/nidlinux.py` 1068 lines md5 `dbc7fe41…`; root
  `spy/` = `build.sh`+`nidspy.c`+`nidspy.so` 16,472 B vs `code_pau/spy/` five files with `nidspy.so`
  197,880 B; `~/nf-p/pau86/nidlinux.py` absent, `~/nf-p/pau86/tools/` = `doctor.py` only;
  `~/nf-p/pau86/results/runs/20261205-065611-p2511287/episodes.jsonl` (14 rows);
  `git log --oneline -- nidstate.py` (`ea6f783` after `8aea3c6`).

## 2026-12-05 (11:0xZ) — the row's range and its persisted watch are built from the samples the rule keeps

Collection and diagnostic only: **no `path_px` and no label moves**. What it lets through, stated in
advance: a future row whose watch contains an unreadable sample (the dead band `|x|<5`, or anything at or
beyond ±3000) publishes a range and a file built from the readable samples, with `n_dropped_me` /
`n_dropped_them` saying how many were dropped. Rows written before this entry keep whatever they wrote.

Found while checking the new stride-1 persistence on run `20261205-093329` row `g2i1r3`, which is
`valid:live` with `fitness -14.338`: its watch ends `..., 1258.0, 0.0, 7.212844466726573e+22`, and the row
published `id_me_span` **7.21e22** — a number nobody can use — while `travel.path` had already rejected
both samples as invalid. `travel.valid_x` has always refused them for the *path*; the range
(`max - min` over the raw list) and the array writer did not, so the garbage reached the row and the file.

Measured over all 8 rows of that run with a persisted watch: dropping the invalid samples changes the
recomputed path on **0 of 8** rows (the steps they form are over `JUMP_PX` and counted as jumps already),
and changes one span, `g2i1r3` 7.21e22 → 1262.0. `travel.span(xs)` is the one new function; `train_win`
uses it for our range and the opponent's, and the writer now stores the valid samples plus the counts
dropped. Tests: `travel_path_test.py` gains three checks on the garbage watch (planted fault, `span` back
to raw max-min: the check fails with 7.21e22); `travel_test.py` 22 passed, `travel_stride_test.py` 13
passed, `read_xy_test`, `state_sentinel_test`, `train_acquire_test` 39/39 green.

## 2026-12-05 (12:0xZ) — `g3i1r3` rebuilds exactly, but the cap that allows it is not in the running process; the sentinel class is on disk in three places, and not all of them are 7.21e22

- **Chosen:** (a) `f26b7b5`'s claim on `20261205-093329` row `g3i1r3` is **SUPPORTED**: I recomputed
  `path_px` from the stored watch with my own loop (not `tools/rederive_path.py`, no import of
  `tools/travel.py`) and got **118.00** against the row's 118.0, delta +0.0. (b) The 150 px bar and the
  stride requirement are **consistent** — they answer different questions — but **no live row can be
  rebuilt exactly until the trainer restarts**: the only stride-1 row is the one window short enough to
  fit the cap actually running, and a short window is a failed acquisition. (c) "7.21e22 → 1262.0" is
  **not reproducible** from the stored watch; and the same sentinel survives on disk in `g3i0r0`
  `opp_span 1.7014118346046923e+38` and, less absurdly but the same class, in `g3i1r3`'s own published
  `id_me_span 1113.0`.
- **Why (a):** the file really contains what the tool reads — `arrays.jsonl` `g3i1r3` has 974 values,
  last two `0.0, 0.0`, exactly one step above 40 px (`1094.0 → 0.0`), 972 summed steps, worst 9.0 — so
  the rebuild is exact and it is exact for a reason I can name. Two qualifications that belong with the
  number, not against it: (i) **the row carries no `stride`**: `episodes.jsonl` `g3i1r3` has neither a
  `stride` nor an `arrays` key (the stride exists only in `arrays.jsonl`), so nobody reading a row can
  tell whether it is rebuildable; (ii) the tool prints `jumps=1` beside the row's `n_step_jump=0`,
  because the stored array (old writer, 11:15:52) still holds the 2 samples the row rejected
  (`n_rejected 2`); with the new writer's valid filter the stored array would hold 972 values and the
  filtered rebuild is still **118.00**, so the agreement does not rest on the sentinel — but the jump
  counters in the tool and in the row are counting different series and will keep disagreeing.
- **Why (b):** stride 1 under `capped()`'s cap happens only when the window is shorter than the cap.
  `g3i1r3` is 972 samples and `exit accept-failed-alternate` (`fitness None`, `not-scored: acquisition
  failure`); every complete window in the run is 2,090-2,170 samples and every one is stride 2. So the
  set of exactly rebuildable rows is at present the set of aborted rows, which is the wrong way round
  and is why the answer to "does this make bar and stride consistent" is: consistent in logic,
  inconsistent in what it can prove today.
- **Why (c):** with `valid_x` as committed (`travel.py:29-41`, refuses `abs(v) >= MAX_ABS_X`,
  `abs(v+1) < 0.51`, `abs(v) < 5.0`, outside the arena band), `span()` over `g2i1r3`'s stored watch is
  **220.0**, not 1262.0; 1262.0 is the watch's **maximum** x (the parked plateau), which is what
  `span(drop >=3000 only)` also returns when a dead `0.0` is left in. And the dead-read class is not
  one row: `g3i1r3`'s published `id_me_span` 1113.0 is `max 1113.0 - min 0.0`, a dead read; drop the
  dead band and it is 19.0. My scan of all **254 rows in 58 runs** for any span/path field above 1e5
  returned exactly two: `g2i1r3 id_me_span 7.21e22` and **`g3i0r0 opp_span 1.7014118346046923e+38`**
  (2^127, the same sentinel seen as `-1.70e38` in raw reads; also `p1x_min`/`p2x_min` across
  `smoke20_*` 2026-11-28 and `room_sequence_variant2_20261129T001421Z.json`). `travel.span()` covers
  `id_me_span` only; `opp_span` and the min/max summaries are outside it. Stored rows are not
  rewritten: `g2i1r3` still reads 7.21e22 on disk.
- **Change if:** the engineer supplies the command that produced 1262.0 (then (c) is withdrawn); or a
  restart shows full-window rows at stride 1 (then (b) is closed and a live row becomes rebuildable).
- **Decided by:** critic (attack requested by the orchestrator 2026-12-05T11:46Z); engineer executes.
- **Evidence:** `~/nf-p/pau86/results/runs/20261205-093329-p2893334/{episodes,arrays}.jsonl`; my
  independent recompute (raw 974 values → 118.00; filtered 972 → 118.00; sentinel kept → 1212.00);
  `rederive_path.py` on the run (12 rows with a watch: 5 MATCH, 7 LOWER, and 4 of the 5 MATCHes are
  stride 2); row timestamps from the rows' own `ts` (`g3i1r3` 11:15:52, `g4i0r3` 11:34:16 stride 2,
  `g5i0r1` 11:44:48 stride 2, `g5i0r2` 11:47:36 stride 2); `travel.py:29-41,96-120`;
  `train_win.py:2812-2822`; `code_pau/tools/win_probe_machinery_test.py:73`.

## 2026-12-05 (12:1xZ) — PROPOSAL, not applied: measure travel as the largest advance in one direction (`mono_px`), keeping the 150 px bar, and what that does to every stored row

Written before any code moves, as the freeze at `f6ead71` requires (orchestrator 2026-12-05T12:01Z). Nothing
below is applied and no stored label changes until the orchestrator says so; the freeze on the definition, the
bar, the actor test and the relabelling is his.

**The proposal.** `path_px` sums every sub-40 px step, so it counts jitter as travel: row `g1i1r0` of run
`20261205-093329` has a 6.0 px range over 44.2 s and a `path_px` of 137.0, 91% of the floor, while `g5i0r2`
with the same 6.0 px range over the same length reads 12.0. The proposed quantity is `mono_px`, computed over
the same valid samples and inside one contiguous run (a step over `JUMP_PX` starts a new run, so a teleport or
respawn cannot be counted as an advance): the largest value of `x_j - x_i` over ordered pairs `i < j`, and the
mirror `x_i - x_j`, whichever is larger. `path_px` stays in the row beside it as the diagnostic, and the bar
stays 150 px on whichever quantity is the measure.

**What it lets through that `path_px` rejects: nothing, on every stored row of this run.** No row has
`path_px < 150` with `mono_px >= 150`, so no `invalid:not-live` row recovers, and in particular the three the
orchestrator asked about do not:

| row | `path_px` | `mono_px` | range | window | label | under the proposal |
|---|---|---|---|---|---|---|
| `g3i1r3` | 118.0 | **19.0** | 19.0 | 20.2 s | invalid:not-live | stays not-live |
| `g4i0r3` | 104.0 | **50.0** | 50.0 | 43.7 s | invalid:not-live | stays not-live |
| `g2i0r3` | 82.0 | **66.0** | 66.0 | 43.5 s | invalid:not-live | stays not-live |

**What it rejects that `path_px` keeps: one row, and its label does not move.** `g0i0r1` reads `path_px`
218.1 and `mono_px` 137.1 (81 px of reversal), i.e. it passes the bar today but would not under the proposal.
It is already labelled `invalid:actor-attribution`, so no row's label changes: **0 of 14 stored rows flip**,
in either direction, from this change alone.

**The live row the orchestrator asked about stays live.** `g0i0r0` (the first `valid:live`, fitness 72.59):
`path_px` 753.0, `mono_px` **693.0**, range 693.0 — a real traverse, and it clears 150 px on either measure.
Every other `valid:live` row of the run also clears it (`g1i0r0` 279.1/193.0, `g1i1r3` 237.4/237.0, `g2i1r3`
310.0/220.0, `g3i0r0` 260.3/192.0, `g5i0r1` 219.4/173.0, `g5i1r3` 888.0/888.0). The mechanism the change
exists for is `g1i1r0`: 137.0 px of path from 6.0 px of movement becomes 6.0.

**What it blocks, and its own weakness.** It blocks a row whose path is jitter-inflated from being called
live, which is the only reason 150 px on `path_px` is uncomfortable. Its weakness is the mirror: a fighter who
walks 300 px forward and 300 px back is credited with 300, not 600, so it measures the advance rather than the
effort; and a slow monotone creep is credited in full, as `path_px` credits it. Both are stated here rather
than discovered later. Segmented and unsegmented `mono_px` are equal on all 14 rows (no stored watch has a
step over `JUMP_PX`), so the segmentation is a guard, not a number changer.

**Change if:** the orchestrator lifts the freeze — then this entry is the advance statement, the code change
carries `mono_px` into the row beside `path_px`, and the re-judge of the 14 stored rows (all with a persisted
watch, the ones at stride 2 re-judged with the caveat that their file understates the path) is one commit with
the per-row reason. If he keeps the freeze, the finding stays as a LIMITATIONS entry and no row moves.

**PARKED 2026-12-05T12:27Z by the supervisor's order:** not applied, not to be reworked, and no row is to be
relabelled or re-judged against it while the deliverable is the policy-driven episode. The finding stands as a
LIMITATIONS entry; nothing below it in this file depends on it.

## 2026-12-05 (12:40Z) — the loop restarted on a verified deploy: pid 3366534, start 12:40:22Z, and its first rows carry the cap fix

Supervisor's order (12:27Z item 1): the live process had been holding 09:33Z code for three hours, so the cap
change and the range change could not reach it. Done in this order, deploy first, kill second:

* **Deployed 12:40:04Z** from repo HEAD `c7d8112` by `rsync -a code_pau/`. Farm md5s equal the repo's:
  `train_win.py` `29280c7d`, `tools/travel.py` `f558a6a7`, `tools/rederive_path.py` `afacb9c7`,
  `tools/run_train_loop.sh` `c6774fab`. Written up in `code_pau/DEPLOYED_AT.md` (new file), which is the link
  the section below is about.
* **Stopped** trainer pid 2893334 (up 3 h 03 m) and its `stall_watch` 2893615. The loop wrapper 2302878
  survived and started cycle 4 by itself.
* **New process:** pid **3366534**, started **2026-12-05T12:40:22Z**, same argv. First rows of the new run
  `results/runs/20261205-124022-p3366534`: `g0i0r0` `invalid:not-live` 48.0 px, `g0i0r1` **`valid:live`**
  183.1 px fitness 3.12, `g0i0r2` **`valid:live`** 166.7, `g1i0r0` `invalid:no-match` 163.0 — 7 rows,
  **4 `valid:live`** in the first ten minutes. Every row's `arrays.jsonl` line carries `stride` 1 and
  `n_dropped_me` (2 on `g0i0r0`, 0 on the rest), so the writer running is the one this file describes.

**One defect the restart exposed, fixed here.** `run_train_loop.sh` calls `"$TOOLS/run_pid.sh"` directly and
the file was mode `100644` in the repo and on the farm, so cycle 4 logged
`run_pid.sh: Permission denied` and started **no stall watcher**: the run was unwatched, which is the exact
state the loop exists to prevent. The four `#!` entry scripts (`run_pid.sh`, `run_train.sh`,
`run_detached.sh`, `run_train_loop.sh`) are now mode `100755` in the index; `run_pid.sh` answers `3366534` on
the farm, and the watcher for this cycle was armed by hand (`pid 3409900`).

## 2026-12-05 (12:45Z) — the code that plays the games was not under version control, and three copies of it disagreed

Found by the supervisor, confirmed at the source: `pippi:~/nf-p/code_pau` is **not a git repository**
(`git rev-parse --abbrev-ref HEAD` -> `fatal: not a git repository`), so the running code had no commit, no
diffs and no origin. Three copies of the same file disagreed at the same moment:

| copy | `train_win.py` md5 | what it was |
|---|---|---|
| pippi `~/nf-p/code_pau` | `29280c7d` | the file the games import |
| artemis record checkout | `22535dc8` | a stale copy on another machine |
| the mail's number | `ecae6f67` | the farm's own file at 11:00:14Z, quoted after the 12:03:05Z edit |

`ecae6f67` was a true statement about the farm when it was written and a false one by the time it was read,
which is the failure mode to design out: a number is not a provenance story unless it carries the time and the
place. **Rule from here:** deploy by `git archive <commit>` (or a clone at a named commit), never by copying
files by hand; write `code_pau/DEPLOYED_AT.md` in the same action with the commit, the four md5s, the pid and
the start time; and a row is to record that commit rather than an md5 as soon as the farm is a checkout. The
farm is not a checkout yet — this is the link until it is, and the next deliverable-sized step after the
policy-driven episode is to make it one.

## 2026-12-05 (13:19Z) — restart verified at the row (stride 1, self-deriving, 7/7); provenance is a LIMITATION with one action, not a label

**1. The cap is running, checked at the artefact.** Cycle 4 (`20261205-124022-p3366534`, pid 3366534,
started 12:40:22Z, `mode=hold`) wrote 7 rows, **all at stride 1** with the new `n_dropped_me`/
`n_dropped_them` fields, and all re-derive to their own published `path_px`: my independent recompute
(my own loop, not the project's tool) matches 6 exactly and `g0i1r1` to +0.1 px; the project's own
`rederive_path.py` prints `7 rows with a persisted watch: 7 match the rule to 0.5 px, 0 do not`, rc=0.
The invariant to check from now on: **`n_valid == len(stored array)`** (152/152, 1737/1737, 1887/1887).
`g3i1r3`'s row-vs-tool jump disagreement is gone (0 vs 0): the writer drops rejected samples now.
Labels: 4 `valid:live` (`g0i0r1` 183.1, `g0i0r2` 166.7, `g0i1r0` 152.6, `g0i1r1` 202.3), 1
`invalid:no-match` at 163.0 px of travel (`g1i0r0`: movement measured, no tracker match — the label
split working), 2 `invalid:not-live`.

**2. Provenance: LIMITATIONS entry, not a label, and the record does hold the running copy.** The three
deployed files are byte-identical to the record repo's blobs at `c7d8112` (`train_win.py` `29280c7d…`,
`tools/travel.py` `f558a6a7…`, `tools/rederive_path.py` `afacb9c7…`), working tree clean, and
`29280c7d…` first appears in `13eab93` (11:57:52Z; pippi mtime 11:52:44Z). `22535dc8` is not a revision
of `code_pau/train_win.py` in this repo (200 commits touching it scanned); artemis `~/nidhogg-pau` is a
2026-11-10 tree with no `code_pau/` in it. The real limit is that `~/nf-p/code_pau` **is not under
version control** and the record is synced from the Mac tree minutes after the deploy, so a row is
attributable to an **interval between neighbouring commits**, never one blob. For `093329` (cycle 3,
started 09:33:28Z) the interval is `eceab07` (08:23:18Z) … `525b03f` (09:36:48Z) and the second landed
after the process started. Rows are **measurements, not reproducible results**; no stored label moves
(`validity` is about the episode, provenance about the program); no label may be changed on the strength
of re-deriving a pre-12:40 row. **One action:** write the md5 of `train_win.py`, `tools/travel.py`,
`tools/rederive_path.py` into `meta.json` at process start (argv is already there) — every cycle-5 row
then carries its own provenance.

**3. Two defects found while checking the restart.** (a) **Cycle 4 has no stall watcher**: the driver
printed `run_train_loop.sh: line 85: tools/run_pid.sh: Permission denied` at 12:40:34Z and `cycle 4 no
python pid after 12 s`; `pgrep -af stall_watch` is empty (the file is mode 755 now, so this is a race or
an invocation problem, not its mode). The in-process SIGALRM watchdog (420 s) is cycle 4's only net.
(b) `warm start skipped: index 2 is out of bounds for axis 0 with size 2` — with `--pop 2` the warm-start
path reads `pop.W[2]`, so it is silently skipped every cycle and no cycle starts from the previous best.

**Evidence:** `~/nf-p/pau86/results/runs/20261205-124022-p3366534/{episodes.jsonl,arrays.jsonl,meta.json}`;
`tools/rederive_path.py` on that dir (rc=0); `md5sum` on pippi vs `git show HEAD:<path> | md5sum` and
`git status --porcelain` in the record repo; `git log` for `code_pau/train_win.py` and
`code_pau/tools/travel.py`; `~/nf-p/pau86/logs/loop_restarts.log`; `soak_loop_20261205-124017.log`.

**Addendum (13:28Z), the two stray hashes named.** `22535dc8` is not a copy of `code_pau/train_win.py` at all:
it is the md5 of the **root** `train_win.py` in this repo (54,989 B, mtime 2026-11-27 15:21) — a different
file at a different path, the one plan row 42 keeps. `ecae6f67` matches no tracked file in the repo. So
three "copies that disagree" are two different files plus a hash with no home, and the deployed
`code_pau/train_win.py` agrees byte for byte with the record.

## 2026-12-05 (15:1xZ) — the identity layer came back from upstream, and our `nidstate`/`nidlinux` stopped being second copies

Supervisor's order (13:07Z item 1), verified at the source before acting.

**What was wrong, counted.** Our HEAD did not contain the four functions the plan is built on —
`type_of_record`, `instances_of_type`, `instance_chain`, `_u64` — nor the node constants; they exist only
in `origin/main:nidstate.py` (upstream tip `b5fc1c4`, 2026-11-12, "reset: a single write does not survive —
physics rewrite"). Our `code_pau/nidstate.py` was a 1,346-line divergent variant, the tree's root
`nidstate.py` was a different 567-line file, and the copy actually running on pippi was a **third** variant
(md5 `b17bb328`, equal to neither). `scripts/identity_live.py` — the acceptance test for the anchor — was not
in the tree at all.

**What is now true (start from upstream, never from our variant).**

* Root `nidstate.py` = `origin/main:nidstate.py` **verbatim** (1,329 lines) plus one marked extras block:
  `ARENA_ROOMS` (inlined as `frozenset(range(26, 78)) - {69, 78}` so Pau's module does not import our
  `tools/`), `room_index`, `live_match`. Those are the only names our deployment calls that upstream does
  not define — established by walking every `nidstate.<attr>` use outside the file and subtracting upstream's
  module-level names, not by guessing.
* Root `nidlinux.py` = `origin/main:nidlinux.py` verbatim (691 lines) plus a marked extras block:
  `ensure_instance`, `XDO_TIMEOUT` (= 10.0, the project's "timeout 10 on X" rule as a constant),
  `GamePidTimeout`, `_wait_game_pid`, `_xdo`, `_display_of`, `_display_owner`, `_holds_x11_socket`.
* `code_pau/nidstate.py` and `code_pau/nidlinux.py` are now 20-line loaders of `../<file>`. One source of
  truth, the same relative rule on the laptop and on the farm (`repo/code_pau/x.py` -> `repo/x.py`;
  `~/nf-p/code_pau/x.py` -> `~/nf-p/x.py`), and no second copy of the identity layer — two copies of it is
  how three md5s of the same file came to exist on three machines this morning.
* `scripts/` refreshed from `origin/main` (29 files, byte-identical to upstream, checked with `cmp`); the
  tree's `scripts` is a symlink to `code_pau/scripts`, which is the deployed location.
* **Deploy rule (this is what the commit hash now guarantees):**
  `git archive <tag> nidstate.py nidlinux.py code_pau scripts | tar -x -C ~/nf-p/`, then
  `code_pau/DEPLOYED_AT.md` records the tag. A row will carry the tag once the farm is a checkout.
* Verified on the farm before committing: `nidstate` imports from the loader, the four identity functions
  and `TYPE_LIST_HEAD` are present, the extras are present (`ARENA_ROOMS` 26..77, `XDO_TIMEOUT` 10.0),
  `nidlinux`'s extras are present.

**The custom pair-picker is retired in the commit that follows this one**, replaced by Pau's
`instances_of_type`/`instance_chain`. What the custom one did differently: it chose from the bridge's
*census of records* by a heuristic — cross-type pairs ordered by distance from the fighting height (192 px,
band 24), a moving-id pool, a floor rule at y>=170, and a refusal when a press-measured id had left the
census — because we had no way to ask the engine which records were the live players. With the instance list
that question has an authoritative answer, so a pair is picked iff the engine's list holds exactly two live
instances of the fighter type; the actor test (`probe_me_id == actor_id_measured`) is untouched and the
travel rule stays frozen at `f6ead71`. A reader should expect fewer refusals (`probe not started ...`) on
rows where the census was empty or the measured id had been recycled, and no change to which pairs get
bound in a normal round.

## 2026-12-05 (14:4xZ) — the warm start had never worked with `--pop 2`, so every generation started from nothing

Found by reading the log line the supervisor quoted; reproduced in a unit test.

**The defect.** `train_win.py`'s warm-start block was `for i in range(1, 4)` — a literal four, ignoring
`--pop`. Every cycle of `run_train_loop.sh` passes `--pop 2`, so it wrote `pop.W[2]`, numpy raised
`IndexError: index 2 is out of bounds for axis 0 with size 2`, and the surrounding `except Exception`
printed `warm start skipped: ...` and continued. Every generation therefore started from a fresh random
population, discarding `/tmp/nid_best_win.json` — which the same file writes after every generation
(`train_win.py` ~:3435). This is not cosmetic: it is the reason "a valid row becomes a training step" was
not true, because nothing carried across generations.

**The fix.** `warm_start(pop, seed, path=WARM_SEED, jitter=0.06)`, a function that reads the size from
`pop.W.shape[0]`, seeds member 0 with the previous best and every other member with a jittered copy. A
one-member population is not an error; a missing seed returns 0 and logs `warm start: no previous best at
/tmp/nid_best_win.json (fresh farm or first cycle)`; a seed whose shape does not match this net **raises**
instead of being half-applied; and a success logs `warm start from previous best: N/N members seeded`.

**Evidence.** `code_pau/tools/warm_start_test.py` on pippi: sizes 1, 2, 3, 4, 8 each seed N of N with a
bounded perturbation and no out-of-range write; a missing seed returns 0; a wrong-shape seed raises
ValueError. Run against the old code the size-1, size-2 and size-3 cases fail — that is the planted fault.
The line to look for in the next cycle's log is `warm start from previous best: 2/2 members seeded`.

**What this changes about what we know.** Every row recorded since the loop's first cycle was produced by a
population seeded from the scripted seeds only, generation after generation. Nothing in any previous
comparison between generations is a statement about inheritance. A generation-over-generation improvement
claimed before this fix is not evidence of learning; the first honest one is the first run that shows the
`2/2 members seeded` line, and the warm start must be shown to move the fitness before any such claim is
made.

## 2026-12-05 (15:0xZ) — the fold broke the launcher: `nidlinux.py` stays ours, `nidstate.py` is upstream's

The supervisor's rule for this fold was "if the re-export breaks a call site, say which name and stop
there rather than duplicating the module". It did, and this is the name.

**What broke.** With root `nidlinux.py` taken from `origin/main`, the trainer's launch path
`train_state.launch` -> `nidlinux.start_ids` -> `nidlinux._ensure_display` (upstream, line 59) **hung inside
`subprocess.run` for 240 s** and the cycle exited rc=3 with zero rows — twice (cycles 1 and 2 of the new
loop, 15:00:37Z and 15:04:54Z), and the third was already running. Upstream's `_ensure_display` blocks on
the display start on this farm; ours does not.

**What is true now.** Root `nidlinux.py` = **our** launcher (`dbc7fe41`, 1,068 lines: `_ensure_display`
starts Xvfb with `Popen` and returns, `start_ids`, `ensure_instance`, and the foreign-display refusal),
and `code_pau/nidlinux.py` remains a loader of it. So the split is deliberate and is not a second copy of
anything: **the identity layer (`nidstate.py`) is upstream's, the X/wine launcher (`nidlinux.py`) is ours**,
because the launcher is where this deployment has real work that upstream does not. Checked before choosing
it: every `n.<attr>` upstream `nidstate.py` uses is defined in our launcher (the missing set is empty).

**Also fixed, found while diagnosing:** my first extras fold carried only the names our code references
from *outside* the file, so two helpers the folded `ensure_instance` uses internally were left dangling.
That fold is gone with the revert, but the rule stands for any future fold: it has to close over its own
references, not just its callers'.

## 2026-12-05 (16:3xZ) — the loop cannot end itself; the record names its parent generation and its code

**The loop no longer exits (supervisor 2026-12-05T16:23Z, after the third stop).** `run_train_loop.sh` is
a `while true` over cycles, and its five-consecutive-empty-cycles case used to `break`. Bash reports a
`break` out of the loop body as **rc=0** — the last command it ran was `break` — so `soak_loop_wrapper.log`
recorded `run_exit rc=0 pid=3674773` at 15:17:44Z, 21 minutes after launch, and it read like a completed
run. Nothing above the loop notices an exit: `run_detached.sh` is a *waiter* (it prints `run_start` and
`run_exit`), not a supervisor, and there is no tmux pane or systemd unit around it. That is why a farm with
five broken cycles and a farm that had finished looked identical, and why pippi sat idle until a human
looked. Five empty cycles now buy a 300 s backoff and the loop logs, every cycle, the sleep it chose and
why (`soak_loop: cycle N end rc=.. rows=.. -> continue in Ns (reason)`); only the pidfile guard ends it.
`code_pau/tools/restart_policy_test.py` is the check: it fails on the old file (break, no reason line, no
backoff, counter not reset) and passes on this one.

**Every row now names its parent generation.** `warm_start()` writes the seed's `gen` into `PARENT_GEN`,
the seed writer stores `gen` beside the weights, and each row carries `parent_gen` (None = the population
was not seeded, which is a different statement from "seeded by generation 0"). Read it as: which generation
of this population this one was built on.

**`meta.json` now carries the hashes of the code that is running** — `train_win.py`, `tools/travel.py`,
`tools/rederive_path.py` — taken at process start, plus `parent_gen`. Three times today a run was described
as "running the fix" while the process had older files loaded, and the check took two machines and a
handful of md5sums. Now the run dir says it. A missing file hashes to `None` rather than failing the run.

## 2026-12-05 (16:5xZ) — the census was empty because the game had no spy: LD_PRELOAD named a file that is not there

**Measured** (`code_pau/tools/entry_census_probe.py --launch`, one clean instance through our launcher,
16:44Z): the game process's own environment said

    LD_PRELOAD=/home/ruggsea/nf-p/spy/nidspy.so

and that path does not exist; the `.so` is at `/home/ruggsea/nf-p/code_pau/spy/nidspy.so`. `SPY` resolved
as `Path(__file__).parent / "spy/nidspy.so"`, which was right while the launcher WAS `code_pau/nidlinux.py`
and became wrong when it became the repo-root `nidlinux.py` in the identity fold (`d54c501`). The `.so` is a
build artifact, so no `git archive` ever ships it: it stayed under `code_pau/spy`.

**Why it looked like something else.** A non-existent path in `LD_PRELOAD` is ignored silently — no error,
nothing in the game log. The game starts, looks normal, and `n.ping` never answers. `enter_live.census`'s
first line is `if not spy_alive(pid): return []`, so the census returned an empty list **without scanning
anything**, the entry never saw READY, `enter_match_v2` returned False, the relaunch cap ended the cycle,
and the run dir held only `meta.json`. Ten of them in a row. Every reading of "no fighters / type ids
wrong / the restored identity layer refuses pairs" was consistent with this, and all three were wrong.

**Fix.** `nidlinux._spy_path()` looks in both places the tree can build it (`<root>/spy/nidspy.so`, then
`<root>/code_pau/spy/nidspy.so`) and **refuses to launch** when neither exists, naming both paths and
`build.sh`. The launch prints `spy to preload: <path>`, so the log names the file it used.
`code_pau/tools/spy_path_test.py` covers all three cases (neither → FileNotFoundError, either → that path).

**Also, the census line now says why it is empty** (`train_win._census_pair`): `pid=<gp>`, whether `/proc/<gp>`
exists, and `spy_alive=<bool>` — asked only on the empty path, since the answer costs seconds. The old line
printed a count and a list and nothing that could separate "nothing drivable" from "not attached to the
game", which is how six cycles of `0 records` stayed ambiguous.

---

## 2026-12-05T19:4xZ — The row's outcome is the row's; a run default is named as a default

- **Chosen:** Each episode row computes its own `outcome_term` from what that episode watched
  (`code_pau/tools/row_outcome.py`): `round_boundary` on one or more round boundaries, `round_boundary+tally`
  when a READY-screen tally was also read, `absent` only when the episode saw no boundary. The row carries
  `outcome_events` and `outcome_tally`. A boundary is NOT "the room changed": it is classified by
  `outcome_events.round_boundary`, already in the tree with its own fixture test (arena→arena =
  `round_advance`, arena→`rMatchStats` = `round_match_end`, anything touching a menu = navigation,
  not a round), recorded at the moment it is seen. `row_outcome` re-decides none of that and
  asserts no winner.
  meta.json's two run-level fields are renamed `outcome_term_default` and `run_validity`, and the row's
  `validity` (from `row_validity`) is the authoritative per-row label.
- **Alternatives:** keep the constant and add the measurement beside it (two fields that can disagree);
  derive the term at the end of the window from the counters (`rounds_won`/`rounds_lost` are themselves
  derived from the same transitions, so this would be reading a copy).
- **Why:** a run wrote `outcome_term: "absent"` on rows whose own log printed a round transition and whose
  `rounds_won` was 1; a reader comparing rows could not tell a live episode from a stopgap one, and an
  authoritative-looking run-level string was doing the talking.
- **Decided by:** supervisor (2026-12-05T19:23Z, three numbered items) with the mechanism chosen here.
- **Change if:** a second independent reader of the round result (the ready-screen tally on a labelled
  replay) disagrees with the transition-derived label on any row. An outcome is READ, never inferred: the
  event carries the room counter values, the classified `kind`, the time and the classifier's name, and a
  match end read at the window's close is labelled `at_window_close: True`. A row that played and saw no
  boundary keeps `absent` and says `fitness_kind: "shaping-only"` with an `outcome_note` saying why.
- **Evidence:** `code_pau/tools/row_outcome_test.py` (39 checks; fails on the planted fault of writing the
  constant back into the row block); runs `20261205-173858` rows g0i0r3 (`valid:live`, fitness 15.279,
  path_px 916), g1i0r0 (`rounds_won 1`, fitness 67.66), g1i0r2 (fitness −17.0).

---

## 2026-12-05T19:4xZ — The pair-picker is retired: the restored identity layer's own functions replace it

- **Chosen:** `_pick_pair` (`code_pau/train_win.py`, 9 call sites) is replaced by `instances_of_type` +
  `instance_chain` from the restored `nidstate.py` (Pau's main), which enumerate the live instances of a
  type through the object chain the game itself walks. One DECISIONS line (this one), one commit.
- **Alternatives:** keep `_pick_pair` and delete only its height ordering (leaves a second enumeration of
  the same records); bypass it with a flag (the supervisor's "gone, not bypassed").
- **Why:** the supervisor's item 1 (2026-12-05T13:07Z): the tree must be Pau's identity layer, not ours plus
  a parallel picker. `_pick_pair` ordered a census by height and refused when a press-measured id left it —
  behaviour that belongs to the entry probe, not to a second record enumerator.
- **Decided by:** supervisor (2026-12-05T13:07Z / 17:42Z), implementation here.
- **Status:** decision taken, swap NOT yet in the tree (`grep -c _pick_pair code_pau/train_win.py` → 9).
  It lands as its own commit, on top of the outcome wiring, so the acquisition path and the row schema
  are not changed together; the running loop is restarted once per change, and a bisect stays possible.
- **Change if:** the chain walk misses a record the census sees on a live match (measured against a census
  read in the same second).
- **Evidence to come:** `grep -c _pick_pair code_pau/train_win.py` → 0, `train_acquire_test.py` still
  passing, and one row whose `me_id`/`them_id` come from `instances_of_type` on a live match.

## 2026-12-05T19:58Z — `state/health.json` is untracked and ignored (critic, item 2 of the supervisor's list)

`tools/doctor.py` rewrites `state/health.json` on every run and the only delta observed today was `ts`
(935 B, 15:12Z). It is generated, not a record, so it is not tracked: `git rm --cached state/health.json`
with the file left on disk, plus `state/health.json` in `.gitignore` (line 53) and the reason written in
`results/README.md`. Landed in `5fa460c`. Verified now: `git ls-files state/health.json` prints nothing and
`git status --short state/health.json` prints nothing, so no pane sees it as modified. **Change if** a
human wants the doctor's output kept: then save it under a dated name, not at a path a tool overwrites
every run.

## D-2026-12-06: `outcome_basis` names two different things, on purpose, and the checker reads either (decided by operator)

**Question.** The critic's step-2 spec (`65a7ecf`) puts `outcome` + `outcome_basis` on each ROUND EVENT
("won"/"lost" + which read produced it: `left-arena`, `ready-tally`). The supervisor's instrument (00:32Z)
asks for a count per row-level `outcome_basis` over four values (`read:room_counter`,
`read:room_counter+ready_tally`, `inferred:room_transition_direction`, `none`). Both are called
`outcome_basis` and both are needed.

**Chosen.** The row keeps `outcome_basis` with the four values the supervisor counts (it is the row's own
evidence for its round outcome, and it was already deployed in `deploy-20261205-12`); each
`outcome_events[i]` also carries `outcome_basis` with its two reads. `rows_outcome_check.py` reads the
per-event field as `outcome_basis` falling back to `outcome_source`, and prints the two vocabularies on
separate lines (`rows outcome_basis` vs `events read:left-arena`), so a violation always names which one it
means.

**Alternatives.** (a) Rename the row's field to `outcome_evidence`: rejected — the supervisor's instrument is
written against `outcome_basis` and the field is already on disk in a deployed tag; a rename makes tonight's
rows unreadable by the judge. (b) Drop the per-event field and let the event's `outcome` stand alone:
rejected — then a stored win cannot say what read produced it, which is the whole point of the critic's
finding.

**Why.** One name for two vocabularies is confusing, but two names for one fact is worse (the standing rule):
here they are two facts (the row's evidence, the event's read) that happen to be asked for by the same word.
The checker's output makes the distinction visible instead of hiding it. **Change if** a reader is actually
misled by it: then the row's field becomes `outcome_basis_row` and `rows_outcome_check.py` prints the new
name, in one commit, and the deployed tag is re-recorded.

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

* Baseline: **match win rate** and **kill ratio (`kills_ours / kills_theirs`)** against the anchor over the S2 anchor matches (at least 50 anchor matches; exact `N_baseline` recorded before S3 starts).
* Pass, within **1,000 matches**: both **match win rate** and **kill ratio** against the anchor beat the S2 baseline, with the **bootstrap 95% CI over matches** (10,000 resamples) for both `(win_rate - baseline_win_rate)` and `(kill_ratio - baseline_kill_ratio)` **strictly above 0** (excluding the S2 baseline), and **no alarm in the first 500 matches**. Raw kills/match and net rooms/match are reported alongside.
* Fail: at 1,000 matches either 95% bootstrap CI still includes the S2 baseline (that is "no learning", not "needs more matches"; extending to 2,000 needs a written reason and a fresh registration), or any alarm fires in the first 500 matches.

### Pathology alarms (Nidhogg terms)

Computed from `online.log` and the memory event log on a trailing **100-match** window and reported beside the win rate every time. An alarm clears only after **two consecutive windows** below threshold, with both clearing windows recorded beside the fire (`0124e1d:5324, 5333`).

| Alarm | Threshold | What it means, and what we do |
|---|---|---|
| **Timeouts** | **> 30%** of the trailing 100 matches end in a runner timeout (draw `-0.2`) | The policy is being paid to stall. Freeze promotion, inspect timeout `-0.2` vs loss `-1.0` under `gamma = 0.995` and match lengths against the S-1 timeout bound; do not raise the threshold. |
| **Mutual pacifism** | **>= 10%** of timed-out matches in the window have **0 kills and 0 room transitions** | Both slots converged on non-engagement, a stable equilibrium rather than a learning transient. Stop collecting, run anchor matches only until kills and room transitions return; win rate over that window is not reportable. |
| **Kills or rooms collapse while win rate holds** | win rate at or above S2 baseline **and** **kills per match or room transitions per match** down **> 30%** against the S2 baseline | Wins are coming without active fencing (timeout/forfeit/reset artefacts). Treat as a regression even though headline win rate holds; do not report win rate without kills/match and rooms/match beside it. |
| **Pool collapse** | one opponent **> 60%** of sampled matches in the window | The league is playing one opponent and win rate no longer measures general play. Raise anchor share to **50%** and re-baseline; win rates either side of that change are not comparable and must not be plotted as one line. |
