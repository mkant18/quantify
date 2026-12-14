#!/usr/bin/env bash
# usage: run_pass.sh <main|baseline> <n>   -- one fresh full-val pass; its own empty cache and ledger.
set -euo pipefail
ARM=$1; N=$2
Q=/home/micha/dev/quantify
S=/tmp/claude-1000/-home-micha-dev-quantify/6ee39f1f-2721-47ed-8103-3d49b5ef76aa/scratchpad
E=$Q/docs/evidence/2026-12-12-main-vs-baseline
PY=$Q/.venv/bin/python
if [ "$ARM" = main ]; then TREE=$Q; CAP=0.80; WANT=$(git -C $Q rev-parse HEAD); else TREE=$S/q-baseline; CAP=1.45; WANT=$(git -C $TREE rev-parse HEAD); fi
test "$(git -C $TREE rev-parse HEAD)" = "$WANT"
test -z "$(find $Q/.cache $S/passes $TREE/.cache -name holdout-access.jsonl 2>/dev/null)" || { echo "HOLDOUT FILE PRESENT - abort"; exit 9; }
CACHE=$S/passes/$ARM$N
test ! -e $CACHE || { echo "cache $CACHE exists: passes must be fresh"; exit 8; }
cd $TREE
doppler --no-check-version run -p quantify -c dev --only-secrets TYPESAFE_API_KEY -- \
  $PY -m pipeline.eval run --split tune --ids "$(cat $S/val-ids.txt)" --budget-usd $CAP --max-calls 2500 \
  --cache $CACHE --output $E/passes/$ARM$N-manifest.json > $S/passes/$ARM$N.log 2>&1 || { echo "run exit $?"; tail -15 $S/passes/$ARM$N.log; exit 1; }
P=$($PY -c "import json;print(json.load(open('$E/passes/$ARM$N-manifest.json'))['predictions'])")
cp "$P" $E/passes/$ARM$N-predictions.jsonl
echo "DONE $ARM$N $(python3 -c "import json;m=json.load(open('$E/passes/$ARM$N-manifest.json'));print(m['code_commit'][:7],m['completed'],'/',m['selected'],'calls',m['budget']['calls'],'usd',round(m['budget']['charged_or_reserved_usd'],4))")"
