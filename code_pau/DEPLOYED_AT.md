# What is running on the farm, and from where

**Deploy is by tag: `git archive <tag> nidstate.py nidlinux.py code_pau scripts | tar -x -C ~/nf-p/`.**
The box writes its own record at `~/nf-p/DEPLOYED` (commit, tag, six md5s, `date -u`) in the same action.

## 2026-12-05T14:11Z - tag `deploy-20261205-1` (commit b648435) - the identity layer restored from origin/main

Root `nidstate.py` = `origin/main:nidstate.py` (b5fc1c4) verbatim + a marked extras block;
root `nidlinux.py` the same; `code_pau/nidstate.py` and `code_pau/nidlinux.py` are **loaders** of
`../<file>` (so the same relative rule holds on the laptop and on the farm), `scripts/` from origin/main.
`md5 nidstate.py` `22c113e1`, `nidlinux.py` `308db78f`, `code_pau/nidstate.py` `c4d36d32` (loader),
`code_pau/nidlinux.py` `07663ce0` (loader).

**A trap for the next audit:** `md5 code_pau/nidstate.py` must be compared against the *repo's*
`code_pau/nidstate.py` (both loaders, both `c4d36d32`), and the four identity functions live in the
*loaded* file `~/nf-p/nidstate.py` (`grep -c 'def type_of_record'` = 1 there, 0 in the loader, which is
correct and not a sign of stale code). The in-process check is
`python3 -c "import nidstate; print(nidstate.__file__, nidstate.instances_of_type)"`.

The farm root that plays the games is `pippi:~/nf-p/pau86`; the code it imports is
`pippi:~/nf-p/code_pau`. **That directory is not a git checkout** (checked 2026-12-05T12:45Z by the
supervisor: `git rev-parse --abbrev-ref HEAD` -> `fatal: not a git repository`), so a row cannot name the
commit that produced it. Until that is fixed, this file is the link, and it is written at every deploy.

## 2026-12-05T12:40:04Z - record commit c7d8112 (repo HEAD at the time), deployed by `rsync -a code_pau/`

| farm file | md5 on pippi | md5 in repo at c7d8112 | equal |
|---|---|---|---|
| `code_pau/train_win.py` | `29280c7decc91e5b4bedab00c73fec47` | `29280c7decc91e5b4bedab00c73fec47` | yes |
| `code_pau/tools/travel.py` | `f558a6a7e26bc0cc67776b0f5e94ca33` | `f558a6a7e26bc0cc67776b0f5e94ca33` | yes |
| `code_pau/tools/rederive_path.py` | `afacb9c7bcbdc42e8e19ea056033e988` | `afacb9c7bcbdc42e8e19ea056033e988` | yes |
| `code_pau/tools/run_train_loop.sh` | `c6774fab9fb8fed5f099f68458fe731f` | `c6774fab9fb8fed5f099f68458fe731f` | yes |

The process that imported those files: pid **3366534**, started **2026-12-05T12:40:22Z**, argv
`train_win.py --instances 1 --gens 8 --pop 2 --reps 3 --window 45 --init` (loop cycle 4 of
`code_pau/tools/run_train_loop.sh`, wrapper pid 2302878). The two files whose md5 this file does not carry
are the ones the process does not read at import.

**Three copies disagreed on 2026-12-05, and that is the reason for this file:** `29280c7d` (the file actually
running on pippi), `22535dc8` (the copy in the artemis record checkout), `ecae6f67` (the number the mail
quoted, which was the farm's own file at 11:00:14Z *before* the 12:03:05Z edit - a correct number at the time,
recorded without the time that made it stale). From here on, a deploy is `git archive <commit>` into the farm
or a clone at a named commit, this file is written in the same action, and the claim "the fix is running" is
checked by the table above, not by a sentence.

## 2026-12-31T14:50Z - commit 459b5c923c09e1ad438384f2c3ce2772b90fc899 (fork sword-reward-tweak, r_death trial)

Deployed by `git archive 459b5c9 nidstate.py nidlinux.py code_pau | tar -x -C ~/nf-p/base_459b5c9/` on freja (2026-12-31T14:50Z), same layout/pattern as base_f51a926. The box wrote its own record at `~/nf-p/DEPLOYED` (commit + md5s: `nidstate.py d18f95d5...`, `nidlinux.py 6238c31d...`, `code_pau/nidstate.py c4d36d32...`, `code_pau/nidlinux.py 07663ce0...`). `~/nf-p/base_459b5c9/code_pau` is the r_death trial code (r_death=-0.5, commit 459b5c9, stream rdeath option 1000 matches); the `selfplay-best-long-sword-rdeath-w24-s0` launch script points COMMIT at 459b5c9.

## 2026-12-31T15:05Z - re-pin 8801b4b deployed over the 459b5c9 deploy (r_death trial)

The 14:50Z deploy left the tree at 459b5c9, which pins only the f51a926-tree five-clip hashes in `code_pau/tools/paired_launch.py` (the 459b5c9 entry already reads "Five-clip gate not re-pinned yet"). The first launch therefore crashed at the config check (`training sources differ from the five-clip check`; run_exit rc=1, 14:56:05Z). The r_death trial code is unchanged: 8801b4b touches only `paired_launch.py` (allowlist re-pin) and `paired_launch_test.py`; training code is byte-identical to 459b5c9. Deployed by `git archive 8801b4b nidstate.py nidlinux.py code_pau | tar -x -C ~/nf-p/base_459b5c9/` (2026-12-31T15:05Z). Box record `~/nf-p/DEPLOYED` rewritten with the 8801b4b tree (md5s: `nidstate.py d18f95d5...`, `nidlinux.py 6238c31d...`, `code_pau/nidstate.py c4d36d32...`, `code_pau/nidlinux.py 07663ce0...`, `code_pau/tools/paired_launch.py 1fc064a9...`). Verified on the deployed tree: `checked_config` resolves cleanly (kind=stream_training, git_commit=459b5c9, check_commit=459b5c923c09e1ad438384f2c3ce2772b90fc899, config_hash=85329083...), `~/nf-p/base_459b5c9/code_pau/tools/paired_launch.py` contains `43efaa6908...`, `92e4ee70...`, `7a1f8f89...`.
