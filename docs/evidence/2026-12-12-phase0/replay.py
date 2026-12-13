"""Offline replay of the Phase 0 dedupe fix over the recorded main-vs-baseline passes. ZERO model/API calls.

  .venv/bin/python docs/evidence/2026-12-12-phase0/replay.py [--out replay.json]

What the recorded rows (passes/main{1,2,3}-predictions.jsonl, commit 114b25a, defects-2.1) contain, and so what is replayable:

  replayable   dedupe(): the recorded "evidence_and_reason" answers give every finding's located clause, "applicability"
               and "defects" give strength = P(assessable) x P(defect), and the raw "dedupe" record snapshots every copy
               main dropped, so the state just before dedupe is reconstructed exactly (and is self-checked: replaying main's
               own dedupe over it must reproduce the recorded findings for every case, or this script aborts).
  NOT replayable
    _reason prompt   the recorded reason answers were produced by the weakened prompt; the restored prompt needs new live
                     model answers. Its effect is NOT estimated here.
    select_rules     the contrast text is part of the model's input; recorded selection answers cannot be re-derived.
    ask_voted chunk  a transport fix: no recorded answer changes (it only matters when a resample batch exceeds 64).

Scoring uses pipeline.eval.score.score read-only against the tune-split val gold (no holdout is touched).
"""
from __future__ import annotations

import argparse
import copy
import json
import re
from collections import defaultdict
from pathlib import Path

import pipeline.defects as D
from pipeline.eval.common import ROOT, digest, load_rows, read_json, read_jsonl
from pipeline.eval.score import score

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PASSES = REPO / "docs/evidence/2026-12-12-main-vs-baseline/passes"
IDS = json.loads((REPO / "docs/evidence/recursive-improvement/splits.json").read_text())["ids"]["val"]
FOCUS = ("RESTRICTION_EXCEPTION_CONFLICT", "COC_TRIGGER", "COC_REORG", "TERM_CURE_CONFLICT", "CONF_IP_RIGHTS_MISMATCH")


def main_dedupe(findings, raw, located, strength=None):
    """Verbatim logic of DefectDetector.dedupe at 114b25a (zero-margin guard, cycles drop nothing); the self-check oracle."""
    present = {(f["rule_id"], f["clause_id"]): f for f in findings if f["status"] == "present"}

    def holder(r, a):
        seen, cur = {a}, a
        while True:
            b = located.get((r, cur))
            if b in (None, "missing_protection") or (r, cur) not in present:
                return None
            if b == cur:
                return cur if cur != a else None
            if b in seen or (r, b) not in present:
                return None
            seen.add(b)
            cur = b

    for (r, a) in list(present):
        t = holder(r, a)
        if t is None or (strength is not None and strength.get((r, t), 0.0) < strength.get((r, a), 0.0)):
            continue
        D.absent(present[(r, a)], f"Same defect is located in {t}, which is reported.")


def reconstruct(pred):
    """(pre-dedupe findings, located, strength) for one recorded row; None when the row had no evidence stage."""
    stages = {e["stage"]: e for e in pred["raw"]}
    ev, gates, defects = (stages.get(s) for s in ("evidence_and_reason", "applicability", "defects"))
    if ev is None:
        return None
    pos_keys = sorted((k for k in ev["answers"] if re.fullmatch(r"q\d+", k)), key=lambda k: int(k[1:]))
    findings = copy.deepcopy(pred["findings"])
    tail = findings[len(findings) - len(pos_keys):] if pos_keys else []  # model findings end with the positives, in key order
    dropped = {(f["rule_id"], f["clause_id"]): f for e in pred["raw"] if e["stage"] == "dedupe" for f in e["dropped"]}
    located, strength = {}, {}
    for key, f in zip(pos_keys, tail):
        k = (f["rule_id"], f["clause_id"])
        a = ev["answers"][key]
        located[k] = a.get("decision") or a["choice"]
        strength[k] = gates["answers"][key]["probabilities"]["assessable"] * defects["answers"][key]["noul"]
    for i, f in enumerate(findings):
        k = (f["rule_id"], f["clause_id"])
        if k in dropped:
            assert k in located, ("dropped finding is not a positive", pred["id"], k)
            findings[i] = copy.deepcopy(dropped[k])
    return findings, located, strength


def rerun(pred, dedupe_fn):
    rec = reconstruct(pred)
    if rec is None:
        return pred
    findings, located, strength = rec
    dedupe_fn(findings, [], located, strength)
    return {**pred, "findings": findings}


def present_set(pred):
    return {(f["rule_id"], f["clause_id"]) for f in pred["findings"] if f["status"] == "present"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=HERE / "replay.json")
    args = ap.parse_args()
    cases = {c["id"]: c for c in load_rows(ROOT, "inputs", split="tune") if c["id"] in set(IDS)}
    gold = {g["id"]: g for g in load_rows(ROOT, "gold", split="tune") if g["id"] in cases}
    registry, authorities = read_json(ROOT / "rules.json"), read_json(ROOT / "authorities.json")
    rv, rh = registry["version"], digest({"rules": registry, "authorities": authorities})
    assert len(cases) == len(gold) == 300

    def scored(preds):
        return score([cases[i] for i in IDS], [gold[i] for i in IDS], [preds[i] for i in IDS], rule_version=rv, rule_hash=rh)

    def summarize(res):
        s = res["summary"]
        return {"exact": s["exact_cases"], "exact_pct": round(100 * s["exact_case_accuracy"], 2), "tp": s["tp"], "fp": s["fp"], "fn": s["fn"],
                "clean_fa": s["clean_false_alarms"], "fp_by_rule": {r: m["fp"] for r, m in res["by_rule"].items() if m["fp"]},
                "tp_by_rule": {r: m["tp"] for r, m in res["by_rule"].items() if m["tp"]}}

    margins = [0.0, 0.05, 0.10, 0.15, 0.25, 1.0]
    out = {"cases": len(IDS), "not_replayable": ["_reason prompt (needs live model answers)", "select_rules contrast (model input)",
                                                 "ask_voted chunking (transport only)"], "passes": {}}
    saved = D.DEDUPE_STRENGTH_MARGIN
    try:
        for n in (1, 2, 3):
            rows = {r["id"]: r for r in read_jsonl(PASSES / f"main{n}-predictions.jsonl")}
            assert set(rows) == set(IDS) and all(r["status"] == "completed" for r in rows.values())
            recorded = summarize(scored(rows))
            # self-check: main's own dedupe over the reconstructed state reproduces the recorded findings exactly
            oracle = {i: rerun(r, main_dedupe) for i, r in rows.items()}
            bad = [i for i in IDS if present_set(oracle[i]) != present_set(rows[i])]
            assert not bad, f"reconstruction does not reproduce main1 dedupe for {len(bad)} cases, e.g. {bad[:3]}"
            variants = {}
            for m in margins:
                D.DEDUPE_STRENGTH_MARGIN = m
                new = {i: rerun(r, D.DefectDetector.dedupe) for i, r in rows.items()}
                v = summarize(scored(new))
                v["cases_changed"] = sum(present_set(new[i]) != present_set(rows[i]) for i in IDS)
                variants[f"margin_{m}"] = v
            D.DEDUPE_STRENGTH_MARGIN = saved
            new = {i: rerun(r, D.DefectDetector.dedupe) for i, r in rows.items()}
            after = summarize(scored(new))
            after["cases_changed"] = sum(present_set(new[i]) != present_set(rows[i]) for i in IDS)
            out["passes"][f"main{n}"] = {"before_recorded": recorded, "after_shipped_margin": after, "margin_sweep": variants,
                                         "reconstruction_check": "main dedupe replay == recorded present set for all 300 cases",
                                         "fp_delta_focus": {r: after["fp_by_rule"].get(r, 0) - recorded["fp_by_rule"].get(r, 0) for r in FOCUS}}
    finally:
        D.DEDUPE_STRENGTH_MARGIN = saved
    out["shipped_margin"] = saved
    args.out.write_text(json.dumps(out, indent=2) + "\n")
    for name, p in out["passes"].items():
        b, a = p["before_recorded"], p["after_shipped_margin"]
        print(f"{name}: exact {b['exact']}/300 ({b['exact_pct']}%) -> {a['exact']}/300 ({a['exact_pct']}%)  fp {b['fp']}->{a['fp']}  "
              f"tp {b['tp']}->{a['tp']}  fn {b['fn']}->{a['fn']}  cases_changed {a['cases_changed']}")
        print("   fp delta focus:", p["fp_delta_focus"])
        print("   sweep exact/fp:", {k.replace('margin_', ''): (v['exact'], v['fp']) for k, v in p["margin_sweep"].items()})


if __name__ == "__main__":
    main()
