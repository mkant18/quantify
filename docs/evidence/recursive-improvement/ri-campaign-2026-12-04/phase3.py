"""Phase 3 figures: noise between two runs of the unchanged detector on 30 dev-fast cases, and the gate thresholds.
Run from a clean checkout of main. Reads dev-fast gold only for the repeat cases; val is scored for summary totals only."""
import json, math, sys
from pathlib import Path
from pipeline.eval import gate
from pipeline.eval.common import ROOT, digest, read_json, read_jsonl
from pipeline.eval.score import score
C = "M:/Coding_Projects/quantify-ri/"
splits = read_json(gate.EVIDENCE / "splits.json")
reg, auth = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
rules = {"rule_version": reg["version"], "rule_hash": digest({"rules": reg, "authorities": auth})}
rep_ids = open(C + "ids/repeat.txt").read().split(",")
cases, gold = gate.select(ROOT, rep_ids)
first = [p for p in read_jsonl(Path(C + "out/baseline-dev.predictions.jsonl")) if p["id"] in set(rep_ids)]
second = read_jsonl(Path(C + "out/repeat.predictions.jsonl"))
g = {r["id"]: r for r in gold}
def per_case(preds):
    p = {r["id"]: r for r in preds}
    return {c["id"]: score([c], [g[c["id"]]], [p[c["id"]]], **rules)["summary"] for c in cases}
a, b = per_case(first), per_case(second)
kind = {c["id"]: c["kind"] for c in cases}
flips = lambda key, k=None: sum(a[i][key] != b[i][key] for i in a if k is None or kind[i] == k)
faulty = [c for c in cases if c["kind"] == "faulty"]
def recall(preds):
    ids = {c["id"] for c in faulty}
    s = score(faulty, [g[i] for i in ids], [p for p in preds if p["id"] in ids], **rules)["summary"]
    return s["grounded_recall"] or 0, s["legal_source_recall"] or 0
(ga, sa), (gb, sb) = recall(first), recall(second)
noise = {"repeat_cases": len(cases), "exact_status_flips": flips("exact_cases"), "clean_cases": 10,
         "clean_flips": flips("clean_false_alarms", "clean"), "context_cases": 10,
         "context_overreach_flips": flips("context_overreach", "insufficient_context"),
         "grounded_recall_diff": abs(ga - gb), "legal_source_recall_diff": abs(sa - sb),
         "identical_prediction_rows": sum(json.dumps({k: v for k, v in x.items()}, sort_keys=True) == json.dumps(y, sort_keys=True)
                                          for x, y in zip(sorted(first, key=lambda r: r["id"]), sorted(second, key=lambda r: r["id"])))}
out = {"noise": noise}
if len(sys.argv) > 1 and sys.argv[1] == "full":
    def summary(name, ids):
        cs, gs = gate.select(ROOT, ids)
        full = score(cs, gs, read_jsonl(Path(C + f"out/baseline-{name}.predictions.jsonl")), **rules)
        keep = ("cases", "exact_cases", "exact_case_accuracy", "clean_cases", "clean_false_alarms", "context_cases", "context_overreach",
                "grounded_recall", "legal_source_recall", "full_corpus_recall", "precision", "recall", "f1", "execution_errors")
        return {k: full["summary"].get(k) for k in keep}, {f: m["cases"] for f, m in full["by_family"].items()}
    dev, _ = summary("dev", splits["ids"]["dev-fast"])
    val, fam = summary("val", splits["ids"]["val"])
    rate = noise["exact_status_flips"] / 30
    regress = gate.EVIDENCE / "regressions.jsonl"
    n_reg = len(read_jsonl(regress)) if regress.exists() else 0
    out["baseline"] = {"dev-fast": dev, "val": val}
    out["thresholds"] = {"min_rise": .02, "noise": rate,
                         "clean_allowance": math.ceil(noise["clean_flips"] / 10 * val["clean_cases"]),
                         "context_allowance": math.ceil(noise["context_overreach_flips"] / 10 * val["context_cases"]),
                         "grounded_drop": max(.02, 2 * noise["grounded_recall_diff"]),
                         "source_drop": max(.02, 2 * noise["legal_source_recall_diff"]),
                         "family_loss": max(2, math.ceil(rate * max(fam.values()))),
                         "regression_allowance": math.ceil(rate * n_reg)}
    out["largest_family_val_cases"] = max(fam.values())
print(json.dumps(out, indent=2))
