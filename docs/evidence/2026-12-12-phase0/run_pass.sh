#!/usr/bin/env bash
# usage: run_pass.sh <main|cand> <devfast|val2> <n>  -- one fresh pass; its own empty cache and ledger.
# main = frozen worktree at c1620c5 (detector identical to 114b25a); cand = this tree (Phase 0 fixes, must be committed).
set -euo pipefail
ARM=$1; SPLIT=$2; N=$3
Q=/home/micha/dev/quantify
S=/tmp/claude-1000/-home-micha-dev-quantify/97f92792-99b9-47f4-b367-abdc6268906e/scratchpad
E=$Q/docs/evidence/2026-12-12-phase0
PY=$Q/.venv/bin/python
case $SPLIT in devfast) IDS=$E/devfast-ids.txt; CAP=1.05;; val2) IDS=$Q/docs/evidence/2026-12-12-val2-ids.txt; CAP=1.20;; devwide) IDS=$E/devwide-ids.txt; CAP=1.20;; *) exit 2;; esac
if [ "$ARM" = main ]; then TREE=$S/q-main; test "$(git -C $TREE rev-parse HEAD)" = c1620c53a47d016eff2b42f4ebb8fee7ec640b8d
else TREE=$Q; test -z "$(git -C $Q status --porcelain -- pipeline)" || { echo "commit pipeline/ changes first"; exit 7; }; fi
test -z "$(find $Q/.cache $S/passes $TREE/.cache -name holdout-access.jsonl 2>/dev/null)" || { echo "HOLDOUT FILE PRESENT - abort"; exit 9; }
mkdir -p $S/passes $E/passes
CACHE=$S/passes/$ARM-$SPLIT-$N
test ! -e $CACHE || { echo "cache $CACHE exists: passes must be fresh"; exit 8; }
cd $TREE
TYPESAFE_API_KEY="$(doppler --no-check-version secrets get TYPESAFE_API_KEY --plain -p quantify -c dev)" \
  $PY -m pipeline.eval run --split tune --ids "$(cat $IDS)" --budget-usd $CAP --max-calls 2500 \
  --cache $CACHE --output $E/passes/$ARM-$SPLIT-$N-manifest.json > $S/passes/$ARM-$SPLIT-$N.log 2>&1 || { echo "run exit $?"; tail -15 $S/passes/$ARM-$SPLIT-$N.log; exit 1; }
P=$($PY -c "import json;print(json.load(open('$E/passes/$ARM-$SPLIT-$N-manifest.json'))['predictions'])")
cp "$P" $E/passes/$ARM-$SPLIT-$N-predictions.jsonl
echo "DONE $ARM-$SPLIT-$N $($PY -c "import json;m=json.load(open('$E/passes/$ARM-$SPLIT-$N-manifest.json'));print(m['code_commit'][:7],m['completed'],'/',m['selected'],'calls',m['budget']['calls'],'usd',round(m['budget']['charged_or_reserved_usd'],4))")"
