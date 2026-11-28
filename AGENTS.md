# AGENTS.md — nidhogg-pau (project-local, deliberately short)

You are the **operator / engineer** for this project. Work list = newest `## Critic plan` in
`state/mail/engineer.md`, then Orchestrator notes. Read `state/mail/mission_status.txt` first.

## The one thing that matters

Train on **Pau’s versus path** in real Nidhogg. No simulator. Memory reads only.

**Stack to build on (only):** `code_pau` `nidstate.enter_match_v2` + `nidlinux` + spy/bridge +
`docs/PROVEN.md`. Entry = MULTIPLAYER **local versus (2P)**. Not TRAINING-vs-CPU.

**Mac = git / state / claims mirror only. Never train or launch the game here.**

## Protocol (binding, adopted 2026-11-28)
`docs/PROTOCOL.md` = the ML Experiment Protocol. Every experiment follows it: proposal (hypothesis, metric, win margin, matched baseline), code tests shown failing once on a planted fault, launch sign-off (premises verified at the source, detectors shown able to fire with a silent control), validity checks, an outside reviewer per result, a written verdict, and the auditor who closes. **No result counts and no issue closes unless the result follows the protocol.** Gap list: `docs/PROTOCOL_GAPS.md`.

| | |
|---|---|
| Farm root | `pippi:~/nf-p/pau86` |
| Code | `pippi:~/nf-p/code_pau` |
| Venv | `pippi:~/nf-p/venv` |
| Display | `:88`; noVNC `ssh -L 6088:localhost:6088 pippi` → http://127.0.0.1:6088/vnc.html |

## Shed / do not continue

- `InstanceManager.run_entry` / TRAINING / `partner_downs` for I1 or “training works”
- PLAN15 BESTs as partner strength; Mac `train_win` runbook; worktree `step01-rescope` docs
- Multi-probe spam; engineer.md essay re-pastes; inventing a second entry family

## Integrity hold (before any real training)

No run with **>1 generation** until I1–I4 each have claim+falsifier the critic re-ran, **on versus**:

1. **I1** me≠them stable + dose on `enter_match_v2` match
2. **I2** Predict sign of Δme_x from state+key
3. **I3** Inert/no-match never counts as BEST
4. **I4** Reward terms event-tied; scripted vs random ≥2σ

Do **not** `plan.py done 02/03` on forfeit-only / B5-only evidence.

## Tools that already exist — use them, do not rewrite them

| command | purpose |
|---|---|
| `python3 tools/plan.py show / next / done / block` | plan; `done` needs evidence |
| `python3 tools/doctor.py --gate` | env health |
| `python3 tools/claim.py record/verify/fixtures` | every number needs `--cmd` + `--falsifier` |
| `python3 tools/mailbox.py check --as operator` | mail |
| farm: `train_win.py` / `enter_match_v2` / `nid_state_bridge.py` | live match + state |

Mac `tools/gameslot.py acquire` is **legacy** — the game is not on this Mac.

## Rules that cost hours to learn

1. Never trust motion-only liveness: title attract demo is a live arena. Need D/A control gate.
2. Never press D/A outside an arena (menus = sliders / language).
3. Never write `/tmp/nid_room_<id>.txt` — that is `room_goto`.
4. No new load-bearing helpers in `/tmp` — durable code under `code_pau/tools/`.
5. Never report a win rate you have not measured under I1–I4.
6. Between waits: execute critic `docs/REPO_SCORE.md` top fixes; refresh `mission_status.txt` only when content changed; append engineer.md ≥ every 30 min when working.

## Reporting

Results, not activity. Numbers with their command. Half a sentence for anything uncertain.

## Standing rules (Ruggero 2026-11-27c/d — write once)

1. **Little code.** Prefer existing tools; new code short, few files, a human can run by hand.
2. **Push the fork** `ruggsea/nidhogg-rl-linux`. Day-to-day work lives there.
3. **Follow Pau's plan.** Departures need a written reason in DECISIONS/NOTES.
4. **PRs to Pau are small:** one purpose, clean core, PR text says what it does. Code+tests only — not mail/state/critic noise. New branches from Pau `main`; no rewrite/force-push of old branches. **No Pau PR without Ruggero seeing the candidate list.**
5. **Document tries and failures** in DECISIONS/NOTES (including why an approach changed).
6. **Multiplayer route + memory checks.** Always enter training matches through the game's **multiplayer** mode (policy vs policy / self-play): `nidstate.enter_match_v2` — exact sequence in `docs/STATE.md` §Multiplayer entry. Not TRAINING/`run_entry`/`train_state._try_entry`. Memory checks = I1–I4 claim+falsifier on that stack before real (>1 gen) training.
7. **Fork goal (order):** (a) finish Pau's training setup, (b) then reward designs. Work that serves neither waits. When a check keeps failing, ask what Pau's setup still needs — not how to pass the check.
8. **Work on top of Pau's repository (Ruggero 2026-11-27f).** New work starts from Pau's current `main` plus the still-open PR branches, and goes back to Pau as a small PR when it works; do not wait for his merges. Stack open PR branches on the fork; when he merges or changes something, rebase a NEW branch onto his main. Never force-push or rewrite a branch that has an open PR — add commits. `contrib/replication-and-protocol` is the fork's working record, never proposed to Pau. PRs: code + its test + the short docs that explain it only; no mail/state/critic notes. The one authorized PR is **B** (multiplayer training entry + entry health helper + one proving run + test), opened from a new branch cut from Pau `main` when proven; critic reviews the diff against Pau main first; link goes at the top of `~/.pi/agent/handoff/open-questions.md`.
9. **An idle agent is not finished (Ruggero 2026-11-27h).** While a run trains or the other agent thinks, do one bounded upkeep piece (~20 min, one commit, one channel line), then stop. Priority: (1) adversarial correctness review of the other agent's code/experiment — read the real code path and command, not the summary; findings to LIMITATIONS/DECISIONS with file:line; (2) make code short and readable (few files, linear, clear names, ≤400–500 lines/file, seeds/config logged); (3) delete what is not needed (one-off scripts, stale dumps) only if git can bring it back, in a commit that says what was removed; (4) plain-English docs that match today's code, a newcomer can run one experiment by hand; (5) records up to date from raw files. Never touch a file a running/queued job uses; a cleanup commit must not change behaviour (re-run the smallest same-numbers check if it touches training/eval). Nidhogg upkeep serves the five-step path and PR B, never replaces a step. Orchestrator enforces the rhythm and names the piece.
