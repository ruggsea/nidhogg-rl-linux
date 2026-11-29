#!/bin/bash
# Claim (rc=0): the binary's own name tables on pippi's data.win contain every name an
# outcome/death detector rests on. parse_names.py --check reads data.win read-only and
# asserts object 74/106/155/244, sprite 243/445 and room 29. Step 0 of the Critic's
# 2026-11-29T00:57Z plan (ML Experiment Protocol section 7: premises at the source).
set -e
OUT=$(ssh pippi '~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/parse_names.py ~/nf-p/game/data.win --check; echo RC=$?')
echo "$OUT"
echo "$OUT" | grep -q "RESULT OK"
echo "$OUT" | grep -q "RC=0"