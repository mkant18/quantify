#!/usr/bin/env bash
# Unified test runner. Usage: scripts/test-all.sh [--tier unit|integration|frontend|e2e|offline|all]... [--full]
# No arguments runs the unit and frontend tiers. Stops at the first failure.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# Resolved lazily: only the Python tiers need it, so the frontend tier runs on a Node-only machine (CI web-unit).
PYTHON_BIN="${PYTHON:-}"
require_python() {
  [[ -n "$PYTHON_BIN" ]] && return 0
  if [[ -x .venv/bin/python ]]; then
    PYTHON_BIN=".venv/bin/python"
  elif [[ -f .venv/Scripts/python.exe ]]; then
    PYTHON_BIN=".venv/Scripts/python.exe"
  else
    echo "error: no Python found. Create .venv (uv sync) or set PYTHON=/path/to/python." >&2
    exit 2
  fi
}

ALL_TIERS=(unit integration frontend e2e offline)
tiers=()
usage() {
  echo "usage: $0 [--tier unit|integration|frontend|e2e|offline|all]... [--full]" >&2
  echo "  no arguments: --tier unit --tier frontend;  --full: every tier" >&2
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --tier)
      [[ $# -ge 2 ]] || { usage; exit 2; }
      if [[ "$2" == "all" ]]; then tiers+=("${ALL_TIERS[@]}"); else tiers+=("$2"); fi
      shift 2 ;;
    --tier=*)
      t="${1#--tier=}"
      if [[ "$t" == "all" ]]; then tiers+=("${ALL_TIERS[@]}"); else tiers+=("$t"); fi
      shift ;;
    --full) tiers+=("${ALL_TIERS[@]}"); shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "error: unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done
[[ ${#tiers[@]} -gt 0 ]] || tiers=(unit frontend)

banner() { printf '\n==================== tier: %s ====================\n' "$1"; }

tier_unit() {
  require_python
  local out status=0
  out="$(mktemp)"
  "$PYTHON_BIN" -m pytest -q -m "not postgres and not accounting and not legacy_local and not live and not local_data" 2>&1 | tee "$out" || status=$?
  if [[ $status -ne 0 ]]; then
    rm -f "$out"
    echo "error: unit tier failed (pytest exit $status)" >&2
    return "$status"
  fi
  # `deselected` is expected (the -m filter); `skipped` is not: a skip hides a test that did not run.
  if grep -Eq '[0-9]+ skipped' "$out"; then
    echo "error: unit tier must not skip tests:" >&2
    grep -E '[0-9]+ skipped' "$out" >&2
    rm -f "$out"
    return 1
  fi
  rm -f "$out"
}

tier_integration() {
  if [[ -x ./scripts/test-postgres.sh ]]; then
    ./scripts/test-postgres.sh
  else
    echo "error: Postgres integration harness is not installed (scripts/test-postgres.sh missing); it arrives in Phase 1." >&2
    return 1
  fi
}

tier_frontend() {
  npm --prefix web run lint
  npm --prefix web test
}

tier_e2e() {
  if [[ -f web/playwright.config.ts ]]; then
    npm --prefix web run test:e2e
  else
    echo "error: e2e tier requested but web/playwright.config.ts does not exist yet." >&2
    return 1
  fi
}

tier_offline() {
  require_python
  "$PYTHON_BIN" -m pipeline.eval validate
  "$PYTHON_BIN" -m pipeline.eval.stress --mode offline --output /tmp/quantify-stress-offline.json
}

for tier in "${tiers[@]}"; do
  case "$tier" in
    unit|integration|frontend|e2e|offline) ;;
    *) echo "error: unknown tier: $tier" >&2; usage; exit 2 ;;
  esac
done

for tier in "${tiers[@]}"; do
  banner "$tier"
  "tier_$tier"
done
printf '\nAll requested tiers passed: %s\n' "${tiers[*]}"
