"""Where a candidate run gains and loses gold findings: attribution of false negatives and false positives.

Attribution uses only recorded prediction rows (no detector run, no network). A false negative is attributed to the
detector stage that made the candidate's decision for that (rule, clause) pair, read from the finding's reason text.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Literal, get_args

from pipeline.eval.common import read_json, read_jsonl
from pipeline.improve.replay import load_split_records

FnStage = Literal["router_family", "gate_not_applicable", "gate_unresolved", "defect_noul", "reason", "grounding",
                  "select_prune", "select_pick", "dedupe", "other"]
FN_STAGES: tuple[str, ...] = get_args(FnStage)
SIBLING = "sibling_rule_same_clause"
BINS = 20

# Reason strings written by DefectDetector.analyze / route_rules / select_rules / dedupe, mapped to the stage that set them.
REASON_STAGES: tuple[tuple[str, str], ...] = (
    ("No deal brief supplied", "router_family"),
    ("No basis for this rule's subject matter", "router_family"),
    ("Rule not applicable.", "gate_not_applicable"),
    ("Material applicability or context is unresolved", "gate_unresolved"),
    ("Defect not established under this rule.", "defect_noul"),
    ("The candidate defect reason is not established", "reason"),
    ("A candidate defect lacked grounded evidence", "grounding"),
    ("Candidate evidence offsets failed", "grounding"),
    ("Another rule family is clearly stronger", "select_prune"),
    ("names the defect established on this clause", "select_pick"),
    ("Same defect is located in", "dedupe"),
)


def _by_id(rows) -> dict[str, dict]:
    if isinstance(rows, dict):
        return dict(rows)
    result: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row.get("id"), str) or row["id"] in result:
            raise ValueError("missing or duplicate record ID")
        result[row["id"]] = row
    return result


def _finding(row: dict, rule_id: str, clause_id: str) -> dict | None:
    return next((f for f in row.get("findings", []) if f["rule_id"] == rule_id and f["clause_id"] == clause_id), None)


def _pairs(row: dict, status: str) -> set[tuple[str, str]]:
    return {(f["rule_id"], f["clause_id"]) for f in row.get("findings", []) if f["status"] == status}


def classify_fn_stage(pred_row: dict, rule_id: str, clause_id: str) -> FnStage:
    """The stage that left this (rule, clause) pair unflagged in pred_row. Anything unrecognised is 'other'."""
    finding = _finding(pred_row, rule_id, clause_id)
    if finding is None or finding.get("status") in ("present", "error"):
        return "other"
    reason = finding.get("reason") or ""
    for needle, stage in REASON_STAGES:
        if needle in reason:
            return stage  # type: ignore[return-value]
    return "other"


def _probability(row: dict, pair: tuple[str, str]) -> float | None:
    finding = _finding(row, *pair)
    if finding is None or finding.get("probability") is None:
        return None
    return float(finding["probability"])


def _bin(histogram: list[int], probability: float | None) -> None:
    if probability is not None:
        histogram[min(BINS - 1, int(probability * BINS))] += 1


def build_attribution(cases, gold, base_preds, cand_preds) -> dict:
    """Attribute the candidate's false negatives and false positives, and its gains and losses against the baseline.

    fn_by_stage: candidate misses of gold-present pairs, by the stage that left them unflagged.
    fp_by_stage: candidate flags absent from gold; SIBLING when the same clause has a gold-present rule the candidate missed.
    sibling_confusion_matrix[gold_rule][reported_rule]: clauses where a gold rule was missed while another rule was flagged.
    margin_histograms: candidate probability of its true positives, false positives and false negatives, in 1/20 bins."""
    cases_by, gold_by = _by_id(cases), _by_id(gold)
    base, cand = _by_id(base_preds), _by_id(cand_preds)
    if set(base) != set(cand):
        raise ValueError("baseline and candidate cover different case IDs")
    if not set(cand) <= set(gold_by) or not set(cand) <= set(cases_by):
        raise ValueError("predictions reference IDs without matching gold and input")
    fn_by_stage: Counter = Counter()
    fp_by_stage: Counter = Counter()
    lost_by_stage: Counter = Counter()
    matrix: dict[str, Counter] = defaultdict(Counter)
    margins = {"tp": [0] * BINS, "fp": [0] * BINS, "fn": [0] * BINS}
    totals: Counter = Counter()
    for cid in sorted(cand):
        truth = {(l["rule_id"], l["clause_id"]) for l in gold_by[cid]["labels"] if l["status"] == "present"}
        c_row, b_row = cand[cid], base[cid]
        c_pos, b_pos = _pairs(c_row, "present"), _pairs(b_row, "present")
        totals["gold_positive"] += len(truth)
        missed = truth - c_pos
        for pair in sorted(missed):
            fn_by_stage[classify_fn_stage(c_row, *pair)] += 1
            _bin(margins["fn"], _probability(c_row, pair))
        for pair in sorted((truth & b_pos) - c_pos):
            lost_by_stage[classify_fn_stage(c_row, *pair)] += 1
        totals["gained_tp"] += len((truth & c_pos) - b_pos)
        totals["lost_tp"] += len((truth & b_pos) - c_pos)
        for pair in sorted(truth & c_pos):
            _bin(margins["tp"], _probability(c_row, pair))
        missed_by_clause: dict[str, set[str]] = defaultdict(set)
        for rule, clause in missed:
            missed_by_clause[clause].add(rule)
        for rule, clause in sorted(c_pos - truth):
            _bin(margins["fp"], _probability(c_row, (rule, clause)))
            siblings = missed_by_clause.get(clause, set())
            if siblings:
                fp_by_stage[SIBLING] += 1
                for gold_rule in sorted(siblings):
                    matrix[gold_rule][rule] += 1
            else:
                fp_by_stage["other"] += 1
    return {
        "n_cases": len(cand),
        "totals": {"gold_positive": totals["gold_positive"], "candidate_fn": sum(fn_by_stage.values()),
                   "candidate_fp": sum(fp_by_stage.values()), "lost_tp": totals["lost_tp"], "gained_tp": totals["gained_tp"]},
        "fn_by_stage": dict(sorted(fn_by_stage.items())),
        "fp_by_stage": dict(sorted(fp_by_stage.items())),
        "lost_tp_by_stage": dict(sorted(lost_by_stage.items())),
        "sibling_confusion_matrix": {rule: dict(sorted(row.items())) for rule, row in sorted(matrix.items())},
        "margin_histograms": {"bin_edges": [round(i / BINS, 2) for i in range(BINS + 1)], **margins},
    }


def load_ids(spec: str) -> list[str]:
    """IDs from a JSON file, or from one key of it when spec is PATH:KEY (for example splits.json:val)."""
    path, _, key = spec.partition(":")
    data = read_json(Path(path))
    if key:
        data = data[key]
    if isinstance(data, dict) and "ids" in data:
        data = data["ids"]
    if not isinstance(data, list) or not all(isinstance(x, str) for x in data):
        raise ValueError(f"{spec} must name a list of case IDs")
    return data


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Attribute a candidate run's false negatives and false positives (no network, $0).")
    parser.add_argument("--baseline", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--split", choices=["tune"], default="tune")
    parser.add_argument("--ids-file", help="PATH or PATH:KEY holding the case IDs to attribute")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    wanted = set(load_ids(args.ids_file)) if args.ids_file else None
    base_rows = [r for r in read_jsonl(args.baseline) if wanted is None or r["id"] in wanted]
    cand_rows = [r for r in read_jsonl(args.candidate) if wanted is None or r["id"] in wanted]
    cases, gold = load_split_records({r["id"] for r in cand_rows}, split=args.split)
    report = build_attribution(list(cases.values()), list(gold.values()), base_rows, cand_rows)
    report = {"baseline": str(args.baseline), "candidate": str(args.candidate), "split": args.split, **report}
    text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
