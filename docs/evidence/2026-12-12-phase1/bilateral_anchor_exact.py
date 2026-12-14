"""Secondary diagnostic: bilateral_anchor_exact. ZERO model/API calls; dev-fast only (tune split, ids from devfast-ids.txt).

  PYTHONPATH=. .venv/bin/python docs/evidence/2026-12-12-phase1/bilateral_anchor_exact.py

A bilateral rule is one whose registry basis is "drafting": its defect is a conflict between two clauses, and gold names one
clause (the anchor). For every gold-present key of such a rule, a recorded pass either
  exact    - predicted present at the gold (rule, clause);
  partner  - predicted present for the same rule in the same case, but only at another clause (right defect, wrong anchor);
  miss     - neither.
bilateral_anchor_exact = exact / (exact + partner): of the bilateral hits, the share anchored on the gold clause. It is a
diagnostic only; it is not part of gate.py or score.py and decides nothing. Writes bilateral_anchor_exact.json next to itself.
"""
from __future__ import annotations
import json
from pathlib import Path
from pipeline.eval.common import ROOT, load_rows, read_json, read_jsonl

HERE = Path(__file__).resolve().parent
P0 = HERE.parent / "2026-12-12-phase0"
IDS = set((P0 / "devfast-ids.txt").read_text().strip().split(","))
gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in IDS}
basis = {r["id"]: r["basis"] for r in read_json(ROOT / "rules.json")["rules"]}
PASSES = {"main": ["main-devfast-1", "main-devfast-2"], "cand-2.2": ["cand-devfast-1", "cand-devfast-2"],
          "cand-2.3": ["cand-devfast-v23-1", "cand-devfast-v23-2"]}
out = {}
for arm, names in PASSES.items():
    rows = []
    for name in names:
        pred = {r["id"]: r for r in read_jsonl(P0 / "passes" / f"{name}-predictions.jsonl")}
        c = {"exact": 0, "partner": 0, "miss": 0}
        for cid, g in gold.items():
            present = {(f["rule_id"], f["clause_id"]) for f in pred[cid]["findings"] if f["status"] == "present"}
            for l in g["labels"]:
                if l["status"] != "present" or basis.get(l["rule_id"]) != "drafting":
                    continue
                if (l["rule_id"], l["clause_id"]) in present:
                    c["exact"] += 1
                elif any(r == l["rule_id"] for r, _ in present):
                    c["partner"] += 1
                else:
                    c["miss"] += 1
        hits = c["exact"] + c["partner"]
        rows.append({"pass": name, **c, "gold": hits + c["miss"], "bilateral_anchor_exact": c["exact"] / hits if hits else None,
                     "either_clause_recall": hits / (hits + c["miss"]) if hits + c["miss"] else None})
    out[arm] = rows
(HERE / "bilateral_anchor_exact.json").write_text(json.dumps(out, indent=1) + "\n")
for arm, rows in out.items():
    for r in rows:
        print(arm, r)
