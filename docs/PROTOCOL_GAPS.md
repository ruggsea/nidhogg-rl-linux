# Protocol gap list — nidhogg-pau, 2026-11-28T18:40Z

Adopted `docs/PROTOCOL.md` (ML Experiment Protocol) for Nidhogg. Below: what the protocol asks, what we
do today, the fix, and who owns it. Short by design; re-checked at natural boundaries.
Owners: **eng** = nid-engineer, **critic** = nid-critic (judge/outside review), **orch** = orchestrator
(coordinator) — the orchestrator commits and pushes.

| § | Protocol asks | Today | Fix | Owner |
|---|---|---|---|---|
| 1 | STATE / DECISIONS / LIMITATIONS / TRIED / issues, each idea with its verdict | STATE, DECISIONS, LIMITATIONS kept; **no TRIED**; ideas live only in engineer.md prose and `state/claims.jsonl` | add `TRIED.md` (idea, verdict valid/invalid/under-powered/not-run, evidence); one issue row per experiment in `state/plan.json` with a check that says when it is done | eng (write), critic (verify) |
| 5 | issue before any compute: hypothesis, metric, win margin, matched baseline, cost, run id | designs are written in Critic plans / DECISIONS, no issued hypothesis+margin row | file one issue row per run (hypothesis, metric, margin, baseline, cost measured/inferred, run id) before launch | eng |
| 6 | each test first shown to fail on a planted fault; flags parsed must reach the tensor | `nidstate_entry_test.py` / `entry_health_test.py` exist but were never shown failing on a planted fault; no "flag reaches code" test | each new test gets a planted-fault control run once; a parsed-but-unused flag is a failure | eng |
| 7 | **premise verified at the source; detector shown able to fire, control silent** | burned twice: `dead`/`myroundswon` were invented names (L28/L51); `KillDetector` could never fire (`smoke20.py:299-303`, L48) | before any search, confirm every field/variable/offset exists in the schema/binary (name tables); every detector gets an on-demand event caught **and** a control that stays silent | eng (prove), critic (verify) — **applies now to the outcome signal** |
| 8 | run folder with exact command, config, commit, data hash, seed, logs | `results/runs/*.jsonl` holds samples; command/config/commit/hash/seed not in every run | write a `manifest.json` per run next to the jsonl | eng |
| 9 | scripted validity pass/fail from the run's own files | none; validity is read by eye | one `validity.py` over smoke20/training output (completed, same inputs, learning happened, not collapsed), each check shown failing on a known-bad file | eng |
| 10–11 | numbers from raw files, seed counts, a fresh-context reviewer per result | claim+falsifier re-read raw files (good); no fresh-context reviewer, no seed counts (no trained result yet) | before any number counts: recompute from per-example output; a reviewer that is **not told the hypothesis** answers the 18 checks, and is shown failing on known-bad runs | critic, orch |
| 12 | written verdict template; **the auditor closes, never the worker** | claim rc=0/falsifier rc=1 exist; verdict text not templated; the engineer marks its own done | adopt the section-12 verdict template in DECISIONS; only an independent auditor (fresh context, or Opus) closes a result | critic, orch |
| 16 | status file fresh each round; **3 failed fixes = another approach**; every result line committed the same hour | `mission_status.txt` stale at times; 3-fail rule already adopted (room-index way); commits/pushes deferred to orchestrator | refresh `mission_status.txt` when content changes; keep the 3-fail rule; orchestrator commits results the same hour | eng, orch |

Two protocol rules already in force here: **§16 three failed fixes means a different approach** (the
outcome signal: FLAG, room-index-as-round-end, kill signature all failed → the room-index table), and
**§7 detectors shown able to fire** (the outcome reader must be produced on demand with a silent control
before its counts are trusted).

**Consequence for the outcome signal (Ruggero 2026-11-28 20:00):** continue the room-index way; the
step-4 proof is exactly a §7 check — an event produced on demand (castle 29→28→27→26→20) with a control
that stays silent (P2 holds `Right` → room stays 29). No result count and no issue close until that
stands and the verdict follows the section-12 template.