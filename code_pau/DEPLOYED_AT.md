# What is running on the farm, and from where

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
