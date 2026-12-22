#!/bin/bash
# Wait for the pre-registered 60 judged confirmatory rows, then run the permutation test EXACTLY ONCE.
#
# The test is pre-registered in state/PREREG-rel-separation.md and enforced by tools/rel_permutation.py,
# which exits 2 while the confirmatory set is below 60 judged rows and computes the p-value only when it
# reaches 60. This wrapper exists so that waiting cannot become peeking: it prints nothing but the row
# count until that boundary, then prints the result once and exits. It also refuses to compute on a
# subset, and it stops after 10 hours rather than sitting forever.
set -u
PY=/home/ruggsea/nf-p/venv/bin/python3
cd /home/ruggsea/nf-p/code_pau || exit 1
i=0
while [ "$i" -lt 60 ]; do
    i=$((i + 1))
    out=$("$PY" tools/rel_permutation.py 2>&1)
    rc=$?
    echo "$(date -u +%H:%MZ) $(echo "$out" | grep -E '^confirmatory rows')"
    if [ "$rc" -eq 0 ]; then
        echo "=== PRE-REGISTERED RESULT, computed once at the boundary ==="
        echo "$out"
        exit 0
    fi
    sleep 600
done
echo "$(date -u +%H:%MZ) gave up after 10 h without reaching 60 judged confirmatory rows"
exit 3
