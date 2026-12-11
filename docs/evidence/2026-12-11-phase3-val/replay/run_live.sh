#!/usr/bin/env bash
# Live runs approved by the user: B injection (cap $0.05), A val (cap $0.35). Tune split only.
set -euo pipefail
cd /home/micha/dev/quantify
SP=/tmp/claude-1000/-home-micha-dev-quantify/a7928d3e-a8ae-4cbd-8bb8-8ad837c0b93b/scratchpad
PY=.venv/bin/python
D="doppler --no-check-version run -p quantify -c dev --only-secrets TYPESAFE_API_KEY --"
test -z "$(find .cache -name holdout-access.jsonl)" || { echo "HOLDOUT FILE PRESENT - abort"; exit 9; }
echo "== B injection"; mv -f $SP/inj-redesign.sqlite $SP/inj-redesign-attempt1.sqlite 2>/dev/null || true
$D $PY $SP/inj.py $SP/inj-redesign.sqlite $SP/injection-live-redesign.json 2>&1 | tail -8
echo "== A val run"
$D $PY -m pipeline.eval run --split tune --ids "$(cat $SP/val-ids.txt)" --budget-usd 1.25 --max-calls 2000 --cache .cache/contract-eval-redesign --output $SP/redesign-val-manifest.json > $SP/redesign-val.log 2>&1 || { echo "val run exit $?"; tail -20 $SP/redesign-val.log; exit 1; }
P=$($PY -c "import json;print(json.load(open('$SP/redesign-val-manifest.json'))['predictions'])")
$PY -m pipeline.eval score --ids "$(cat $SP/val-ids.txt)" --predictions "$P" --output $SP/redesign-val-score.json > $SP/redesign-score.log 2>&1
$PY -m pipeline.eval.gate judge --evidence docs/evidence/recursive-improvement --baseline-commit b129dbd --candidate-commit 2db8007 --baseline-predictions /tmp/q-baseline/.cache/contract-eval/runs/20261211T014834-1a490a92/predictions.jsonl --candidate-predictions "$P" --thresholds docs/evidence/recursive-improvement/ri-campaign-2026-12-04/gate-thresholds.json --external $SP/external-redesign.json --cache .cache/contract-eval-redesign --holdout-access-rows 0 --output $SP/gate-redesign.json > $SP/gate.log 2>&1 || echo "gate exit nonzero (expected if any rule fails)"
test -z "$(find .cache -name holdout-access.jsonl)" && echo "holdout guard ok"
echo "DONE predictions=$P"
