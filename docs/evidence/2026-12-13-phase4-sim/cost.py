"""Estimate added dollars per pass of escalation (P2, 5% cap) from recorded call counts. Offline, no API calls.
PYTHONPATH=. .venv/bin/python docs/evidence/2026-12-13-phase4-sim/cost.py"""
import math
from pathlib import Path
import importlib.util
HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("sim", HERE / "sim.py"); S = importlib.util.module_from_spec(spec); spec.loader.exec_module(S)
from pipeline.eval.common import read_jsonl
# recorded first-pass cost of one pass (plan 3.3: dev-fast x2 = 0.28 USD; dev-wide x2 = 0.57 USD)
for name, idf, stem, cost_pass in (("devfast-v26-1", "devfast-ids.txt", "cand-devfast-v26-1", 0.14), ("devwide-v26-1", "devwide-ids.txt", "cand-devwide-v26-1", 0.285)):
    ids, truth = S.load(name, idf)
    path = S.P0 / "passes" / (stem + "-predictions.jsonl")
    preds = {r["id"]: r for r in read_jsonl(path)}
    calls = sum(len(e.get("samples", [])) for p in preds.values() for e in p["raw"])
    Q, ki, ex = S.analyse(path, ids, truth)
    for band in (0.10, 0.15, 0.20):
        budget = math.floor(S.CAP * len(Q))
        cand = sorted((q for q in Q if q["r"] < band and S.POLICIES["P2 defect/location/reason only"](q)), key=lambda q: (q["r"], q["case"], q["k"]))[:budget]
        groups = {(q["case"], "reason" if q["role"] == "reason" else q["stage"]) for q in cand}
        frac = len(groups) / calls
        print("%s band %.2f: %d questions escalated in %d calls vs %d first-pass calls (%.1f%%); added <= %.3f USD/pass at first-pass per-call cost, %.3f at 2x price"
              % (name, band, len(cand), len(groups), calls, 100 * frac, frac * cost_pass, 2 * frac * cost_pass))
