"""Paired analysis of fresh full-val passes: main vs baseline. Rules fixed in docs/plans/2026-12-12-main-vs-baseline-live-test.md.

  python docs/evidence/2026-12-12-main-vs-baseline/analyze.py [--out analysis.json]
Reads passes/<arm><n>-predictions.jsonl and -manifest.json next to this file. Scores every case with pipeline.eval.score.
"""
from __future__ import annotations

import argparse
import json
import random
import re
from collections import defaultdict
from pathlib import Path

from pipeline.eval.common import ROOT, digest, load_rows, read_json, read_jsonl
from pipeline.eval.score import score

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
IDS = json.loads((REPO / "docs/evidence/recursive-improvement/splits.json").read_text())["ids"]["val"]


def passes():
    out = defaultdict(list)
    for p in sorted((HERE / "passes").glob("*-predictions.jsonl")):
        m = re.fullmatch(r"(main|baseline)(\d+)-predictions", p.stem)
        out[m[1]].append((int(m[2]), p))
    return {a: [p for _, p in sorted(v)] for a, v in out.items()}


def present(pred):
    return frozenset((d.get("rule_id"), d.get("clause_id")) for d in pred.get("findings", []) if d.get("status") == "present") \
        if "findings" in pred else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "analysis.json")
    ap.add_argument("--resamples", type=int, default=10000)
    args = ap.parse_args()
    cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if c["id"] in set(IDS)}
    gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in cases}
    registry, authorities = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
    rv, rh = registry["version"], digest({"rules": registry, "authorities": authorities})
    assert len(cases) == len(gold) == 300, (len(cases), len(gold))
    arms, summary, exact = passes(), {}, {}
    for arm, files in arms.items():
        exact[arm], summary[arm] = [], []
        for f in files:
            preds = {r["id"]: r for r in read_jsonl(f)}
            assert set(preds) == set(IDS), f"{f.name}: {len(preds)} predictions, expected 300"
            assert all(r["status"] == "completed" for r in preds.values()), f"{f.name}: incomplete case"
            full = score([cases[i] for i in IDS], [gold[i] for i in IDS], [preds[i] for i in IDS], rule_version=rv, rule_hash=rh)
            per = {i: score([cases[i]], [gold[i]], [preds[i]], rule_version=rv, rule_hash=rh)["summary"]["exact_cases"] for i in IDS}
            assert sum(per.values()) == full["summary"]["exact_cases"], "per-case exact does not sum to the pass total"
            exact[arm].append(per)
            s = full["summary"]
            man = read_json(f.with_name(f.name.replace("-predictions.jsonl", "-manifest.json")))
            summary[arm].append({"file": f.name, "commit": man["code_commit"][:7], "calls": man["budget"]["calls"],
                                 "usd": round(man["budget"]["charged_or_reserved_usd"], 4),
                                 **{k: s[k] for k in ("tp", "fp", "fn", "exact_case_accuracy", "clean_false_alarm_rate",
                                                      "context_overreach_rate", "grounded_recall", "legal_source_recall", "f1")},
                                 "_present": {i: sorted(map(list, x)) if (x := present(preds[i])) is not None else None for i in IDS}})
    result = {"cases": len(IDS), "passes": {a: len(v) for a, v in arms.items()}}
    pa = {a: [{k: v for k, v in r.items() if k != "_present"} for r in rs] for a, rs in summary.items()}
    result["per_pass"] = pa
    mean = {a: {i: sum(p[i] for p in ps) / len(ps) for i in IDS} for a, ps in exact.items()}
    result["exact_mean"] = {a: round(sum(m.values()) / len(IDS), 4) for a, m in mean.items()}
    # pairwise disagreement in exact outcome and in present-finding set between two passes of one arm
    def pair_rate(f, items):
        n = d = 0
        for i in range(len(items)):
            for j in range(i + 1, len(items)):
                for c in IDS:
                    n += 1
                    d += f(items[i], items[j], c)
        return round(d / n, 4) if n else None
    result["flip_exact"] = {a: pair_rate(lambda x, y, c: x[c] != y[c], ps) for a, ps in exact.items()}
    result["flip_present_set"] = {a: pair_rate(lambda x, y, c: x["_present"][c] != y["_present"][c], rs) for a, rs in summary.items()}
    if {"main", "baseline"} <= set(mean):
        diff = [mean["main"][i] - mean["baseline"][i] for i in IDS]
        rng = random.Random(0)
        n = len(IDS)
        boots = sorted(sum(diff[rng.randrange(n)] for _ in range(n)) / n for _ in range(args.resamples))
        lo, hi = boots[int(.025 * args.resamples)], boots[int(.975 * args.resamples) - 1]
        d = sum(diff) / n
        verdict = "GAIN" if lo > 0 else "LOSS" if hi < 0 else "PARITY" if abs(d) <= .015 else "INCONCLUSIVE"
        result["delta_exact"] = {"main_minus_baseline": round(d, 4), "ci95": [round(lo, 4), round(hi, 4)], "verdict": verdict,
                                 "cases_main_better": sum(x > 0 for x in diff), "cases_baseline_better": sum(x < 0 for x in diff)}
        # paired by pass index too, so one lucky pass cannot carry the result
        by_pass = []
        for a, b in zip(exact["main"], exact["baseline"]):
            by_pass.append(round(sum(a.values()) / n - sum(b.values()) / n, 4))
        result["delta_exact_pass_by_pass"] = by_pass
        mu = {a: sum(r["usd"] for r in rs) / len(rs) for a, rs in summary.items()}
        mc = {a: sum(r["calls"] for r in rs) / len(rs) for a, rs in summary.items()}
        result["cost"] = {"mean_usd_per_pass": {a: round(v, 4) for a, v in mu.items()}, "mean_calls_per_pass": {a: round(v) for a, v in mc.items()},
                          "baseline_over_main_usd": round(mu["baseline"] / mu["main"], 2),
                          "total_usd": round(sum(r["usd"] for rs in summary.values() for r in rs), 4)}
        result["by_family_exact_delta"] = {}
        fam = defaultdict(list)
        for i in IDS:
            fam[cases[i]["family"]].append(mean["main"][i] - mean["baseline"][i])
        result["by_family_exact_delta"] = {k: round(sum(v) / len(v), 4) for k, v in sorted(fam.items())}
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
