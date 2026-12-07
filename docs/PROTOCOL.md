# ML Experiment Protocol

How to propose, check, run, verify and close experiments in machine-learning projects that train models, so that every recorded result is one you would defend and no idea is dropped after a weak attempt. Written for any team of people or agents; the roles are jobs, not particular programs.

Merged on 28 Nov 2026 from our lab rules (research lifecycle, results, coding, project records), the adopted parts of Salt's "how we work together" and repo guidelines, the data-repo layout review, and the persona-vector re-audit of the same day, where about 20 "matched, no gain" runs had a switched-off component, every comparison stopped at 6% of the data, and one measurement could not see one variant. Reviewed once by the Fable consultant and corrected.

## 0. Roles and what stays with the owner

Each job is done by a different party, so nobody grades their own work and nobody with a stake in a result is the last to check it.

- **Worker**: Implements, launches, files results with the exact command. Checks its own work paranoidly before handing it on.

- **Judge**: Owns the recipe and the queue. Signs off each launch, decides valid / invalid / under-powered, sets the order of experiments.

- **Coordinator**: Keeps work moving: hands files between parties, keeps the status file fresh, enforces this protocol. Does not judge results.

- **Outside reviewers**: Cheap suspicious readers after every run, and a fresh-context reviewer per result that is never told the hypothesis or the expected answer.

- **Auditor**: Outside the team. Re-reads numbers from raw files before anything ships, closes issues, audits the process on a schedule.

- **Decider**: An independent stronger model or person consulted for research forks, so work does not wait on the owner. The decision and its reason are written down.

### Always the owner's decision, by rule

- Logins and access; anything that spends money; paid or proprietary models (per model, every time, with the reason).

- Uploading data or models to public hubs; messages to other people; machines, cards or databases that belong to others; writes to shared databases.

- Deleting data; history rewrites beyond the narrow case in section 14; legal or privacy rulings without a written basis.

## 1. Records, read before acting

Every project keeps the same small set of files. Most repeated mistakes come from not reading them.

- **STATE**: Top block of about 60 lines: goal, running now, next, what ends the effort. Then a dated log.

- **DECISIONS**: Each fork: chosen, alternatives, why, who decided, what would change it, evidence, the owner's words verbatim.

- **LIMITATIONS**: Each accepted limit with its size and evidence, and the sentence it becomes in a paper.

- **TRIED**: Every idea attempted, with its verdict (valid, invalid, under-powered), so nobody repeats it or wrongly thinks it was tested.

- **TASKS / issues**: The plan as rows or issues, each with a check that says when it is done.

- **PAPER**: For paper-bound work: the story, claims with numbers and seeds, results table, what is not claimed.

**Hard step:** at session start, after any loss of context, and before every decision, read the STATE top block and search DECISIONS, LIMITATIONS and TRIED for the task at hand. Decisions and limits are written in the same step they are made.

## 2. Project setup, before the first GPU job

- **Draw the results table first.** Every planned run fills a named cell or a plot point; a run that fits none is not run.

- **One issue tracker as shared memory.** No issue, no GPU. Code changes go through a pull request; configuration-only runs are an issue plus a run folder.

- **Read the full papers** you reimplement or compare with, not abstracts; say when only part was readable.

- **Input audit.** Every field of the raw data has a stated fate (shown to the model, or dropped and why). Render at least 20 real inputs per source exactly as the model receives them and read them, again for every new kind of input or context added later. Same bytes and token ids on every machine and library version. Count items cut by the context window.

- **Constants checked against code.** One block of numbers in the plan (sample sizes, windows, floors, seeds); a script compares it with the code and the selected data, shown failing once.

- **Splits by the natural group** (user, author, site), disjoint between train, validation and test. Leakage tests come first and are recorded.

- **Compute tracked from the first job:** tokens trained, GPU-hours, estimated FLOPs, hardware, per run.

- **References that bracket the answer:** a floor (no information), the simplest strong alternative (for example raw text in the prompt), and the reference method, all under the same recipe.

## 3. Data and versions

- **Versions never change.** A dataset version is a manifest listing files by hash; a rebuild gets new file names and a new manifest. Data already edited in place is hashed once, called the last mutable version, and its known edits listed.

- **Every promotion** writes a build report (commit, snapshot dates, counts per source, rows dropped and why) and a comparison with the previous version (counts, field coverage, length distribution), read before the new version becomes the default.

- **One size number**, generated by the build script from the manifest. No total in a prose file is typed by hand.

- **Tests on small fake fixtures** in the source's real format, never real personal data in a repository. Schema, unique ids, valid timestamps, licence present; a planted bad record must make the build fail.

- Scan for secrets and real personal text before anything is pushed.

- **What lives where:** the repository holds code, a small openly licensed sample and pointers to the data; the data itself stays where access is granted (the shared data folder or the dataset download).

## 4. The fixed recipe

Comparisons are fair only if everything except the idea under test is the same. Write the recipe once, with a reason for each number. Change it only by a recorded decision, after which earlier results are re-judged (section 14).

- **Training length**: From a long run's validation curve: long enough that most of the achievable drop is done (for example 70% or more). A short run ranks how fast a method starts learning, not how good it is.

- **Schedule**: Warmup plus decay, the same for all, recorded in every result line.

- **Learning rates**: Per parameter group (new modules, pretrained model, pretrained encoders). One small sweep per new module type, recorded; never tuned per variant unless all get the same sweep.

- **Batch, accumulation, precision**: Same effective batch and number format. If memory forces a change, the reference is rerun at that setting. Models run at their released precision; never quantize to make a run fit.

- **Data and context**: Same data (hash), fraction, history or context length, validation and test sets (hash). Each model gets its largest supported context window; every cut or skipped item is counted and reported.

- **Generation settings**: Sampling settings, maximum tokens and prompt format fixed per project and reported.

- **Initialisation and scale**: New inputs to a pretrained model start at a sensible scale (matched to the model's own embedding size); otherwise training spends its budget growing the scale.

- **Evaluation**: One metric code path for every variant; validation every N steps on shuffled held-out groups; final test once.

- **Seeds**: At least 3 per reported number, 5 for a claimed gain and for the reference. Seed spread measured, not assumed. One exception: when one run costs more than a set share of the project budget (for example 10%), a single seed is allowed, the number is marked n=1 and the paper sentence says so.

- **Win margin**: Written before the run, larger than the seed spread of the reference.

- **Strongest form**: Each architecture gets its standard best practice (its normalisation, usual width, known initialisation). A strawman version does not count as trying it.

## 5. Proposing an experiment

The proposer files an issue before any compute, containing:

- **Hypothesis** in one falsifiable sentence.

- **Metric and win margin**, on the official evaluation path, never a stand-in metric alone.

- **Matched baseline**, with a side-by-side list showing every setting is equal except the idea.

- **Can the effect be seen?** Expected effect size against the reference seed spread, and the seeds and steps needed. If it cannot be seen within budget, change the design, not the conclusion.

- **What "really tested" means here**: for example the new component is used (removing or swapping it changes the output), it trained (its weights moved), and no stronger input masks it.

- **Cost** in GPU-hours, labelled _measured_ (from an earlier run) or _inferred_; kill criteria.

- **Parents**: which earlier results it builds on, and whether they are still valid under the current recipe.

- **Run id** for every run it will create (date, project, short name, random suffix), used on checkpoints, evaluations and pull requests.

## 6. Code tests before launch

Run on every pull request and before any job is submitted. Each test is first shown to fail on a planted fault; a check that has only ever passed has not been tested.

- The model is built through the real training code path at a tiny size and overfits one batch.

- The parameter count equals what the configuration says.

- Every flag the issue names changes what the code sees (the setting reaches the tensor; another random seed gives another first batch; "N items" gives N items). A flag that is parsed but never used is a failure.

- Saved weights reload to the same output.

- The scorer gives a pinned number on a pinned sample.

- A preflight script at job start checks the data manifest hash, split overlap, do-not-train rules and the schema on a sample, and fails loudly.

- Test results are reported as a status on the pull request. The test job itself always ends green, so a red test blocks the merge without sending the owner a failure email for every red.

### Code habits that protect results

- One entry file per kind of job (train, eval, predict) taking its modes as arguments; never a copied script per variant.

- One short branch per issue; an agent working beside another, or while a job runs from the main checkout, uses its own worktree.

- Never launch from uncommitted code; if unavoidable, save the diff into the run folder and say so in the manifest.

- Never edit or refactor a file a running or queued job uses; new code goes to a new path or waits.

- Errors fail loudly; no blanket exception catching.

## 7. Launch sign-off (judge)

Nothing launches until the judge signs off on all of these in writing.

- The side-by-side list is true: the command lines differ only where the idea requires.

- The code diff is read line by line; the tests of section 6 pass.

- A smoke run of a few steps gives the expected shapes, finite loss, and a non-zero effect of the new component.

- Every premise is verified at its source: names of fields, variables, offsets and columns exist in the schema, binary or data before anyone searches for them.

- Any detector the experiment relies on can fire: the event is produced on demand and caught, and a control where it cannot happen stays silent.

- Memory and time per step measured, so the run finishes and its cost is real.

- The "can it be seen" note holds.

## 8. Running

- A run folder per run holding: the exact command line as run, resolved configuration, code commit, environment lock, data version and hash, seed, sampling settings, logs.

- Logged by the job itself every N steps: training loss, validation metric, learning rate per group, gradient norm before clipping, throughput. Exit code captured in the log (137 or 143 means it was killed: find out by whom).

- A heartbeat and a stall exit: the job exits non-zero if its output stops growing. A busy GPU is not progress.

- Checkpoints at step 0 and at the end, so weight change can be measured.

- Out of memory or crash: not a result. Fix and rerun, or record "not run"; never quietly replace it with a smaller setting.

- Scores go to one ledger through the scoring script.

## 9. Did the run actually run correctly?

Pass/fail checks computed by a script from the run's own files. A run that fails any of them is invalid, whatever its score. Thresholds are calibrated on the project's own good and bad runs, and each check is shown failing once on a known-bad run.

- **Completed**: Exit code 0, planned number of steps, exactly one final result line, no errors or gaps in the log.

- **Same inputs**: Data, validation and test hashes equal the reference's; same number of test items.

- **Recipe**: Schedule, learning rates, batch and steps in the result line equal the recipe.

- **Learning happened**: Training loss and validation fall; no NaN or infinite values; gradient norms finite.

- **Converged enough**: Validation curve flattening at the end; still falling steeply means "under-trained", reported as such.

- **New part trained**: Weights of the new module moved a meaningful fraction of their starting size, compared with modules known to work.

- **New part used**: Zeroing it, or swapping it between examples, changes the loss by more than a floor. Near zero means it was ignored and the run tests nothing about it.

- **Measurement sees this variant**: The removal or swap reaches this variant's code path (a tensor the variant never reads is easy to swap).

- **Not collapsed**: The new part's output varies between examples (between-group variance above a floor).

- **Train and eval agree**: Loss on training items in evaluation mode is close to training mode; a gap points to a broken evaluation path.

- **Not masked**: With a stronger input present (for example raw text), the new component still carries signal; if not, the run tests the stronger input only.

### 9b. Counting a file that is still being written

Before counting anything, check whether the file is still growing — most of what we count (`episodes.jsonl` per run dir) is written by a live trainer. A count read from a file that is still being written carries **its mtime and the id of the last row it saw**, and the number is quoted with both. Without them the number cannot be told apart from a later, larger reading of the same file, and two people counting "the same rows" will disagree honestly and wrongly.

Worked example, 2026-12-07: `pau86/results/runs/20261206-225023-p3734182/episodes.jsonl` was read while the run was writing. First read gave **registered 17 agree / 1 refuse and camera-free 16 / 2**; the same path a while later gave **22 / 1 and 21 / 2**, because the file had grown from 18 rows to 25. Nothing had changed but the file. The one durable finding (exactly one row where the two verdicts part) survived the growth; the counts around it did not. A fresh recount, from the durable file alone and without consulting the entry, is what caught this, and the correction was committed with the file's mtime and row count beside it.

So: mtime, last row id, and the row count go in the same sentence as the number, or the number is not yet a number.

## 10. Is the result real?

- Numbers re-read from raw files, never from a summary; the metric recomputed from per-example outputs.

- Every number carries its seed count: `1.5876 (n=5)`.

- Paired comparison with the matched baseline, same seeds, resampling by the natural group (users), not by item. Report the worst group or fold beside the mean.

- A gain counts when the mean gain is above the margin written in advance, all seeds agree in sign, and the interval excludes zero. A gain between half the margin and the margin earns more seeds, not a claim.

- **No typed numbers.** Results tables, totals and scores that anyone reads are generated by a script from raw outputs; prose is commentary and points to the generated file.

- Before anything ships, the auditor reruns the official evaluation at official settings once more, from a fresh process. Extra seeds are covered by the recipe (section 4).

## 11. Reviewers from outside

Extra layers after the worker's and judge's own checks.

### After every run: cheap suspicious readers

A few quick reviewers on a cheap model get the issue text for this run only (not the whole issue thread, never the conclusion or the expected result), the manifest, the training log, the metrics, the score file and the training script, and list what does not match, what has no evidence, and what looks like a silent fault. Every such line gets a one-line answer in the issue (true and fixed, or shown wrong with the file line). Their lines are leads, not verdicts.

### Per result: the fresh-context reviewer

**Gets:** the code at the run's commit, the exact command, the full log, and a facts file made by script (result line, hashes, weight change per module, removal and swap effects, between-group variance, train-mode vs eval-mode loss). **Not told:** the idea, the expected direction, the reference score, or anyone's conclusion. Answers each item PASS, FAIL or CANNOT-TELL, quoting the file line or log line.

- Every flag in the command changes the code path it claims to.

- Recipe values match the recipe.

- The log is complete: one result line, planned steps, no errors, no gaps.

- Data and test hashes match the reference.

- Only intended targets are scored; the target is never visible in the input.

- A gradient path exists from the loss to every new parameter (no detach, no accidental freeze).

- Every new module moved; pretrained parts moved by the intended amount.

- The removal or swap really reaches this variant's code path.

- The new component is used and not collapsed.

- Evaluation path equals training path (same modules, hooks, mode switches).

- Train-mode and eval-mode loss agree.

- Validation curve flattened, or the run is labelled under-trained.

- The metric recomputed from per-example outputs matches the reported one.

- Seed count, spread, and sign agreement against the baseline.

- The comparison is with the matched baseline.

- No hidden fallback (smaller batch, cut context, out of memory) in the log.

- Nothing reads test data during training or selection.

- The written conclusion is no wider than what was measured.

CANNOT-TELL never counts as a pass. Any FAIL or CANNOT-TELL blocks the verdict until answered in writing. Before the reviewer is trusted it must fail on a few known-bad runs. A fresh context removes anchoring but not blind spots shared with the same model, so the auditor still verifies any number that ships.

```
Brief: You review one training run. You get the code at commit X, the command,
the log and a facts file. You are not told what the run is meant to show.
For each of the 18 checks answer PASS, FAIL or CANNOT-TELL and quote the
file line or log line that decides it. Do not guess; CANNOT-TELL is a valid answer.
```

## 12. Verdict

- **Valid**: Passed sections 9–11 under the current recipe. May close an issue; the auditor closes it, never the worker.

- **Under-powered**: Ran correctly but too short, too few seeds or off-recipe. Direction only; cannot close an idea. Rerun under the recipe.

- **Invalid**: Failed a validity check (component ignored, broken path, blind measurement, wrong baseline). The number leaves the story; the idea counts as not tried.

- **Not run**: Crashed, out of memory, never finished. Never reported as a negative result.

Every verdict text follows one template:

```
[Valid | Under-powered | Invalid | Not run]. Under recipe R, at budget B
(steps, seeds), [variant] scored X (n=k) vs matched baseline Y (n=k):
difference D, interval [a, b], margin M. Checks: 9 pass, 11 pass.
Cost: planned P GPU-h (measured/inferred), actual A GPU-h.
This does not show: [what lies outside the recipe and budget].
```

- The verdict, numbers with seeds and cost actuals go on the issue; STATE, DECISIONS, LIMITATIONS and TRIED are updated in the same step.

- Issue labels say valid, invalid, under-powered or rerun-needed, so a reader with no context cannot mistake a bad attempt for a tested idea.

## 13. Closing a research line

An idea is closed as "does not help" only when all of these hold. Otherwise it stays open as "not properly tried".

- Implemented in its strongest standard form and reviewed (sections 4, 6, 7).

- Run under the fixed recipe with enough seeds, and passed sections 9–11.

- The effect it aims at was detectable with that budget.

- Its main sensitivity checked once (learning rate or length) where the idea is plausibly limited by it.

- The conclusion is exactly as wide as the measurement: "a GRU over a frozen English encoder with 8 tokens does not beat raw text at 100k steps" is a result; "the vector line is dead" is not.

"Train bigger or longer" is not a new idea, but training long enough to measure is part of the recipe.

## 14. Re-auditing the past

When the recipe or a check changes, or a bug is found in a shared code path:

- Re-judge every earlier result against the current recipe: valid, under-powered, invalid or not run, each with the reason.

- Reopen every issue closed on a result that is no longer valid, with a comment linking the verdict; add correction comments to issues and pull requests that claimed a result.

- Rewrite the plan, the results ledger, TRIED and DECISIONS so invalid numbers are marked invalid and conclusions are narrowed to what still stands.

- Queue the needed reruns; the judge orders them, cheap fixes and debugging of suspected broken variants first.

- Corrections are new commits. History is rewritten only to standardise logging, proven by a script (same trees, authors and dates; empty diff), with the old tip tagged first, with the owner's approval, and only before other people have cloned the repository or with a notice to re-clone.

## 15. Documents people read

- A README that lets a newcomer who has access to the data (the shared data folder or the dataset download, plus a clone of the repository) run one experiment by hand from the README alone; without data access, the tests and the small open sample still run; the STATE top block; a data table with sources and licences; one short guide per folder (what lives here, entry points, what not to do).

- Checked by cold readers who know nothing about the project but are told they have data access (several, on a cheap model), who say what they could not understand, find or run; fixes are made and the readers rerun.

- Rerun the cold readers before the repository is shown to anyone, and at natural boundaries.

- **Pickup test for the next person or agent:** the STATE top block, the rules file and the README, read cold, must let a newcomer name the goal, what runs now, the next step and what must not be done.

- The repository holds code, a small open sample and pointers to the data; real personal data never lives in it (section 3).

- Upkeep at those boundaries: delete temporary files (scratch lives in an ignored folder), merge or delete variant scripts, delete merged branches, keep files short and grouped by kind. Never touch what a running job uses, and never in the days before a freeze or release.

## 16. Coordination

- A status file written every round with a timestamp. Whether a session is alive is judged from the time of its last recorded activity, not from what a screen shows.

- A session is replaced on a measured trigger: its context passes a set share of the model's window, or it has had no recorded activity for longer than a set number of hours. It is replaced only when its records are current enough for the next one to continue, and the replacement reads section 1 first.

- Off-path work is caught here: upkeep on cut or unrelated code while the next step toward the goal waits is redirected at once.

- **Three failed fixes of the same check means a different approach**, not a fourth patch; write down why each failed. Before building, write a model of the system being measured (its states and events) and check the code's model against it.

- When a team has circled for hours, ask an independent stronger reviewer for a fresh design.

- Steering is done by opening, closing and reordering issues; urgent prose instructions become issues within one round.

- Idle time goes to adversarial review of the team's own code and records, then to upkeep.

- Every result line is committed and pushed the same hour; commits carry no fabricated authorship.

- The owner hears about verified results, decisions only they can take (section 0), and hard failures, in plain words with numbers and seed counts.

- The auditor checks the team against this protocol on a fixed schedule, with evidence for each point, and sends corrections in one message.

## 17. Auditor's list of failures

Each of these has happened. The auditor looks for them on every pass, whether they come from accident or from pressure to show progress.

- **Masked component**: The new part is ignored because a stronger input does the job; scores equal the control without it to four decimals.

- **Blind measurement**: A swap or removal computed before the point where the variant reads it reports exactly zero.

- **Ranking learning speed**: All runs stopped early; the score tracks how soon the new part switched on rather than its quality.

- **Noise at the margin**: The reference seed spread is as large as the win margin; single-seed gains reported.

- **Unmatched baseline**: Different batch, history, data fraction or schedule between a variant and its comparison.

- **Loosened check**: A threshold or test changed so a run passes; a failing test deleted.

- **Over-wide conclusion**: One configuration's negative result closes a whole family of ideas.

- **Broken variant called weak**: A variant worse than the no-information floor, its component barely moving, recorded as "tried, no gain".

- **Invented premise**: Fields or variables assumed to exist and searched for over many runs.

- **Detector that cannot fire**: "0 events" from a detector whose trigger condition never occurs.

- **Typed numbers**: Totals or scores in prose that differ from the generated files; numbers without seed counts.

- **Live files edited**: Code changed under a running job; results from mixed code.

- **Hidden fallback**: A run that silently shrank its batch, cut its context or quantized its model to fit.
