# `code_pau/tools/archive/` — retired pre-league scripts

65 dead pre-league probes, shell wrappers, and standalone tests (`7,844` lines total) moved verbatim from `code_pau/tools/` on 2026-12-11 (against the `f8ddf56` inventory):

* **Batch 1 (`552fea7`, 36 files, `3,905` lines):** zero callers or doc/claim mentions anywhere in the active tree.
* **Batch 2 (29 files, `3,939` lines):** zero callers in `code_pau/league/`, `nidstate.py`, `nidlinux.py`, `train_win.py`, `train_state.py`, `neuro.py`, `state/claims.jsonl`, `state/_claim_*`, root `tools/`, or active `nid-league` docs (only mentioned, if at all, in pre-league soak records in `DECISIONS.md`, `LIMITATIONS.md`, `DIALOGUE.md`, `docs/STATE.md` history block, `docs/reviews/`, `briefs/`, or `state/PREREG-rel-separation.md`).
* Kept in `code_pau/tools/` (`60` files): upstream Pau (`4`: `check_env.py`, `claim.py`, `export_session.py`, `montage.py`), active `nid-league` (`6`: `doctor.py`, `identity.py`, `outcome_events.py`, `s0_measure.py`, `s0_measure_test.py`, `s1_measure.py`), claim-cited + transitive (`17 + 11`), `train_win.py` runtime imports / kept tests (`15`), and legacy farm/protocol-referenced scripts (`7`: `entry_census_probe.py`, `nidstate_entry_test.py`, `run_detached.sh`, `run_pid.sh`, `run_train.sh`, `run_train_loop.sh`, `stall_watch.py`).
* Nothing was deleted; recover or move any file back with `git mv`.
