#!/bin/bash
# Falsifier (rc=1 while the claim holds): plant a wrong expectation (object 74 as
# YellowPlayer) and require the check to reject it (tool rc=1). If the planted check
# still passed, the name check would be blind and the claim false (falsifier rc=0).
set -e
OUT=$(ssh pippi '~/nf-p/venv/bin/python ~/nf-p/code_pau/tools/parse_names.py ~/nf-p/game/data.win --check --plant object:74=YellowPlayer; echo RC=$?')
echo "$OUT"
if echo "$OUT" | grep -q "RC=1"; then
  exit 1        # claim holds: the planted fault was caught
fi
exit 0          # claim false: the planted fault slipped through