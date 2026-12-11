#!/usr/bin/env bash
# Stability run: 50 tune(val) cases, redesign (2db8007) x3 fresh passes, baseline (b129dbd) x2 fresh passes,
# interleaved so a budget halt still leaves paired data. One shared ledger => one hard cap.
set -euo pipefail
Q=/home/micha/dev/quantify; SP=/tmp/claude-1000/-home-micha-dev-quantify/a7928d3e-a8ae-4cbd-8bb8-8ad837c0b93b/scratchpad; OUT=$SP/stability; LEDGER=$OUT/budget.sqlite
CAP=${CAP:-1.20}; MAXCALLS=2000
PY=$Q/.venv/bin/python
D="doppler --no-check-version run -p quantify -c dev --only-secrets TYPESAFE_API_KEY --"
guard() { test -z "$(find $Q/.cache /tmp/q-baseline/.cache -name holdout-access.jsonl)" || { echo "HOLDOUT FILE PRESENT"; exit 9; }; }
guard; mkdir -p $OUT
test "$(git -C $Q rev-parse --short HEAD)" != "" && test "$(git -C /tmp/q-baseline rev-parse --short HEAD)" = "b129dbd"
red()  { (cd $Q && $D $PY $SP/stability.py $SP/stability-ids.json 1 $OUT redesign --live $LEDGER $CAP $MAXCALLS); }
base() { (cd /tmp/q-baseline && $D $PY $SP/stability.py $SP/stability-ids.json 1 $OUT baseline --live $LEDGER $CAP $MAXCALLS); }
red; base; red; base; red
guard
cd $Q && $PY $SP/analyze_stability.py $SP/stability-ids.json $OUT $OUT/analysis.json
echo DONE
