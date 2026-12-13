"""Promotion gate: cuts tune into dev-fast / val / reserve and judges a candidate run against a baseline run.

Plan: docs/superpowers/specs/2026-12-04-recursive-improvement-plan.md, sections 5.1, 6 and 7.
  python -m pipeline.eval.gate cut      writes splits.json and dev-fast-gold.jsonl (once)
  python -m pipeline.eval.gate judge    writes gate.json; exit 0 only if every rule passes
Rules 8 to 13 are commands the gate runner runs itself; their results come in through --external.
Rule 15 compares clause-level gold counts (pipeline/link/clause_gold.py); it fails when no counts are given.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import subprocess
from collections import defaultdict
from pathlib import Path

from .common import ROOT, canonical, digest, load_rows, read_json, read_jsonl, write_json
from .score import score

REPO = ROOT.parents[1]
EVIDENCE = REPO / "docs/evidence/recursive-improvement"
TARGETS = (("dev-fast", 150), ("val", 300))
FROZEN_TREES = ("benchmarks/contracts", "pipeline/eval", "docs/research/litigation-2026-12-03")
ALLOWED = ("pipeline/defects.py",)
TEST_DIRS = ("pipeline/tests/", "api/tests/")
# Infrastructure PRs may touch the improvement/evaluation spine while every contract and holdout artifact stays
# byte-identical. dev-fast-gold.jsonl is pinned by content here and by splits.json elsewhere.
SYSTEM_FROZEN = ("benchmarks/contracts", "docs/research/litigation-2026-12-03",
                 "docs/evidence/recursive-improvement/dev-fast-gold.jsonl")
SYSTEM_ALLOWED = ("pipeline/improve/", "pipeline/eval/budget.py", "pipeline/eval/gate.py",
                  "pipeline/symbolic_verifiers.py", "pipeline/link/", "scripts/",
                  ".github/workflows/ci.yml", "api/")
PROFILES = ("narrow", "system")
# Starting values (section 7). Phase 3 replaces them once, in gate-thresholds.json.
START = {"min_rise": .02, "noise": 0.0, "clean_allowance": 0, "context_allowance": 0, "grounded_drop": .02,
         "source_drop": .02, "family_loss": 2, "regression_allowance": 0, "clause_rejected_allowance": 0, "clause_confirmed_drop": 0}
EXTERNAL = {8: "pytest", 9: "verify-package", 10: "validate", 11: "self_test", 12: "verify scripts", 13: "analogy probe"}


def cut_splits(cases: list[dict]) -> dict[str, list[str]]:
    """Whole scenarios, in order of the hash of scenario_id, fill dev-fast, then val; the rest is the reserve."""
    scenarios = defaultdict(list)
    for case in cases:
        scenarios[case["scenario_id"]].append(case["id"])
    out, names = {"dev-fast": [], "val": [], "reserve": []}, iter(TARGETS)
    name, target = next(names)
    for sid in sorted(scenarios, key=lambda s: hashlib.sha256(s.encode("utf-8")).hexdigest()):
        if name != "reserve" and len(out[name]) >= target:
            name, target = next(names, ("reserve", 0))
        out[name] += sorted(scenarios[sid])
    return out


def dev_gold(root: Path, ids: list[str]) -> list[dict]:
    keep = set(ids)
    return sorted((g for g in load_rows(root, "gold", split="tune") if g["id"] in keep), key=lambda g: g["id"])


def select(root: Path, ids: list[str]) -> tuple[list[dict], list[dict]]:
    keep = set(ids)
    return ([c for c in load_rows(root, "inputs", split="tune") if c["id"] in keep],
            [g for g in load_rows(root, "gold", split="tune") if g["id"] in keep])


def _report(cases, gold, preds, **rules):
    """One full score() for totals and its own provenance checks, then one per case for exact status."""
    full = score(cases, gold, preds, **rules)
    g, p = ({r["id"]: r for r in rows} for rows in (gold, preds))
    exact = {c["id"]: score([c], [g[c["id"]]], [p[c["id"]]], **rules)["summary"]["exact_cases"] for c in cases}
    return full, exact


def paired_bootstrap(cases, base_exact, cand_exact, *, resamples=2000, seed=0) -> float:
    """95% lower bound of the paired difference in exact-case accuracy, resampling scenarios, not cases."""
    groups = defaultdict(lambda: [0, 0])
    for c in cases:
        groups[c["scenario_id"]][0] += cand_exact[c["id"]] - base_exact[c["id"]]
        groups[c["scenario_id"]][1] += 1
    rows, rng = list(groups.values()), random.Random(seed)
    diffs = []
    for _ in range(resamples):
        pick = rng.choices(rows, k=len(rows))
        diffs.append(sum(d for d, _ in pick) / sum(n for _, n in pick))
    return sorted(diffs)[int(.025 * resamples)]


def judge(cases, gold, base_preds, cand_preds, *, rule_version, rule_hash=None, thresholds=None, regressions=(),
          dev=None, external=None, freeze=None, clause_gold=None) -> dict:
    """Rules 1 to 14 of section 7, plus rule 15 (clause-level gold). `dev` is (cases, gold, candidate predictions) on dev-fast, needed for rule 7.
    `external` maps rule number to {"status": "pass" | "fail" | "not applicable", ...}; a missing one fails,
    and only rules 12 and 13 may be "not applicable"."""
    t = {**START, **(thresholds or {})}
    rules = {"rule_version": rule_version, "rule_hash": rule_hash}
    (base, base_exact), (cand, cand_exact) = _report(cases, gold, base_preds, **rules), _report(cases, gold, cand_preds, **rules)
    b, c = base["summary"], cand["summary"]
    rise = c["exact_case_accuracy"] - b["exact_case_accuracy"]
    lower = paired_bootstrap(cases, base_exact, cand_exact)
    out = {}

    def rule(n, ok, **numbers):
        out[str(n)] = {"status": "pass" if ok else "fail", **numbers}

    rule(1, rise > 0 and lower > 0, baseline=b["exact_case_accuracy"], candidate=c["exact_case_accuracy"], lower_95=lower)
    need = max(t["min_rise"], 2 * t["noise"])
    rule(2, rise >= need - 1e-12, rise=rise, needed=need)
    for n, key, allow in ((3, "clean_false_alarms", "clean_allowance"), (4, "context_overreach", "context_allowance")):
        rule(n, c[key] <= b[key] + t[allow], baseline=b[key], candidate=c[key], allowance=t[allow])
    drops = {k: (b[k] or 0) - (c[k] or 0) for k in ("grounded_recall", "legal_source_recall")}
    rule(5, drops["grounded_recall"] <= t["grounded_drop"] + 1e-12 and drops["legal_source_recall"] <= t["source_drop"] + 1e-12,
         drops=drops, allowed={"grounded_recall": t["grounded_drop"], "legal_source_recall": t["source_drop"]})
    lost = {f: m["exact_cases"] - cand["by_family"][f]["exact_cases"] for f, m in base["by_family"].items()}
    rule(6, max(lost.values()) <= t["family_loss"], worst_net_loss=max(lost.values()), allowed=t["family_loss"])
    if not regressions:
        rule(7, True, listed=0)
    elif dev is None:
        rule(7, False, listed=len(regressions), reason="no dev-fast candidate run given")
    else:
        dev_exact = _report(*dev, **rules)[1]
        broken = sum(not dev_exact.get(i) for i in regressions)  # an id missing from the run counts as broken
        rule(7, broken <= t["regression_allowance"], listed=len(regressions), not_exact=broken, allowance=t["regression_allowance"])
    for n, what in EXTERNAL.items():
        got = (external or {}).get(str(n)) or {"status": "fail", "reason": "not run"}
        fine = got.get("status") == "pass" or (n in (12, 13) and got.get("status") == "not applicable")
        out[str(n)] = {"check": what, **got, "status": got["status"] if fine else "fail"}
    out["14"] = freeze or {"status": "fail", "reason": "freeze checks not run"}
    # rule 15 is never "not applicable": without counts the candidate cannot be shown to keep its clause matches
    out["15"] = (clause_rule(clause_gold, t) if clause_gold is not None
                 else {"status": "fail", "reason": "no clause-level counts given"})
    return {"pass": all(r["status"] != "fail" for r in out.values()), "cases": len(cases), "thresholds": t, "rules": out}


def clause_confirmed(counts: dict) -> int:
    """Reviewed-correct clause matches: confirmed analogies plus contract-consistent actual links."""
    return counts["analogy"]["confirmed"] + counts["actual"]["contract_consistent"]


def clause_rule(clause_gold, t) -> dict:
    """Rule 15: on the clause-level gold, the candidate may not hit more reviewer-rejected (litigation, clause) pairs
    or inconsistent contracts than the baseline, and may not lose confirmed matches. `clause_gold` is
    {"baseline": counts, "candidate": counts} from clause_gold.score_clause_links. Counts only, no rates: the gold
    is tens of links. Analogy and actual-link counts stay separate, so an analogy can never offset an actual
    link (migration 0007 firewall)."""
    if clause_gold is None:
        return {"status": "not applicable", "reason": "no clause-level counts given"}
    b, c = clause_gold["baseline"], clause_gold["candidate"]

    def bad(x):
        return (x["analogy"]["rejected_hit"], x["actual"]["contract_inconsistent"])

    drop = {"analogy": b["analogy"]["confirmed"] - c["analogy"]["confirmed"],
            "actual": b["actual"]["contract_consistent"] - c["actual"]["contract_consistent"]}
    ok = (all(cb <= bb + t["clause_rejected_allowance"] for cb, bb in zip(bad(c), bad(b)))
          and max(drop.values()) <= t["clause_confirmed_drop"])
    return {"status": "pass" if ok else "fail", "baseline_bad": bad(b), "candidate_bad": bad(c),
            "confirmed_baseline": clause_confirmed(b), "confirmed_candidate": clause_confirmed(c), "confirmed_drop": drop}


def _git(repo, *args) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True, text=True).stdout.strip()


def _under(path: str, prefixes) -> bool:
    return any(path == p or path.startswith(p.rstrip("/") + "/") for p in prefixes)


def freeze_checks(base: str, cand: str, *, repo=REPO, dev_gold_ok: bool | None = None,
                  holdout_access_grew: bool | None = None, profile: str = "narrow") -> dict:
    """Section 6: frozen trees equal, existing tests untouched, every other change on the allow-list.

    `narrow` is the per-detector profile: only pipeline/defects.py and newly added tests may change. `system` is the
    infrastructure profile: the improvement/evaluation spine and existing tests may change, but every contract, the
    litigation corpus, dev-fast-gold.jsonl and holdout access stay cryptographically frozen."""
    if profile not in PROFILES:
        raise ValueError(f"unknown gate profile: {profile}")
    narrow = profile == "narrow"
    frozen = FROZEN_TREES if narrow else SYSTEM_FROZEN
    allowed = ALLOWED if narrow else SYSTEM_ALLOWED
    failures = [f"{tree} differs" for tree in frozen
                if _git(repo, "rev-parse", f"{base}:{tree}") != _git(repo, "rev-parse", f"{cand}:{tree}")]
    for line in _git(repo, "diff", "--no-renames", "--name-status", f"{base}..{cand}").splitlines():
        status, path = line.split("\t", 1)
        if narrow:
            new_test = status == "A" and path.startswith(TEST_DIRS)
            if path.startswith(TEST_DIRS) and not new_test:
                failures.append(f"existing test changed: {path}")
            elif path not in ALLOWED and not new_test:
                failures.append(f"outside the allow-list: {path}")
        elif _under(path, frozen):
            continue  # already reported above, and never allowed to move in this profile
        elif path.startswith(TEST_DIRS):
            continue  # infrastructure PRs may update tests as well as add them
        elif not _under(path, allowed):
            failures.append(f"outside the system allow-list: {path}")
    if dev_gold_ok is False:
        failures.append("dev-fast-gold.jsonl no longer matches the shards")
    if holdout_access_grew is not False:  # None means nobody looked, which is not a pass
        failures.append("holdout-access.jsonl has grown" if holdout_access_grew else "holdout access not checked")
    return {"status": "fail" if failures else "pass", "baseline": base, "candidate": cand,
            "profile": profile, "failures": sorted(set(failures))}


def main() -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.eval.gate")
    ap.add_argument("command", choices=["cut", "judge"])
    ap.add_argument("--root", type=Path, default=ROOT)
    ap.add_argument("--evidence", type=Path, default=EVIDENCE)
    ap.add_argument("--baseline-commit")
    ap.add_argument("--candidate-commit")
    ap.add_argument("--baseline-predictions", type=Path)
    ap.add_argument("--candidate-predictions", type=Path)
    ap.add_argument("--dev-predictions", type=Path, help="candidate run on dev-fast, for rule 7")
    ap.add_argument("--thresholds", type=Path)
    ap.add_argument("--external", type=Path)
    ap.add_argument("--clause-counts", type=Path, help='JSON {"baseline": counts, "candidate": counts} for rule 15; required, judge fails rule 15 without it')
    ap.add_argument("--holdout-access-rows", type=int, help="rows in holdout-access.jsonl when the campaign began")
    ap.add_argument("--profile", choices=PROFILES, default="narrow", help="narrow: detector-only; system: infrastructure PR")
    ap.add_argument("--cache", type=Path, help="campaign cache directory holding holdout-access.jsonl")
    ap.add_argument("--output", type=Path)
    args = ap.parse_args()
    splits_path, gold_path = args.evidence / "splits.json", args.evidence / "dev-fast-gold.jsonl"
    if args.command == "cut":
        if splits_path.exists():
            ap.error(f"{splits_path} exists; redrawing the splits needs Michael's yes")
        cases = load_rows(args.root, "inputs", split="tune")  # tune shards only; holdout is never opened here
        ids, kind = cut_splits(cases), {c["id"]: c["kind"] for c in cases}
        counts = {name: {k: sum(kind[i] == k for i in members) for k in ("faulty", "clean", "insufficient_context")}
                  for name, members in ids.items()}
        if min(counts["dev-fast"].values()) < 10:
            raise SystemExit(f"dev-fast cannot supply 10 repeat cases per class: {counts['dev-fast']}")
        rows = dev_gold(args.root, ids["dev-fast"])
        args.evidence.mkdir(parents=True, exist_ok=True)
        gold_path.write_bytes(b"".join(canonical(r) + b"\n" for r in rows))
        # shortcut: hash of the canonical rows, not the file bytes, so a CRLF checkout does not break it
        write_json(splits_path, {"cut_by": "sha256(scenario_id), whole scenarios", "targets": dict(TARGETS),
                                 "counts": counts, "dev_fast_gold_sha256": digest(rows), "val_judgings": 0, "ids": ids})
        print(json.dumps({"counts": counts, "dev_fast_gold_rows": len(rows)}, indent=2))
        return 0
    for need in ("baseline_commit", "candidate_commit", "baseline_predictions", "candidate_predictions", "output",
                 "cache", "holdout_access_rows"):
        if getattr(args, need) is None:
            ap.error(f"judge requires --{need.replace('_', '-')}")
    splits = read_json(splits_path)
    registry, authorities = read_json(args.root / "rules.json"), read_json(args.root / "authorities.json")
    rules = {"rule_version": registry["version"], "rule_hash": digest({"rules": registry, "authorities": authorities})}
    dev_ids = splits["ids"]["dev-fast"]
    gold_ok = digest(dev_gold(args.root, dev_ids)) == splits["dev_fast_gold_sha256"] == digest(read_jsonl(gold_path))
    access = args.cache / "holdout-access.jsonl"
    grew = (len(read_jsonl(access)) if access.exists() else 0) > args.holdout_access_rows
    regress_path = args.evidence / "regressions.jsonl"
    regressions = [r["id"] for r in read_jsonl(regress_path)] if regress_path.exists() else []
    dev = (*select(args.root, dev_ids), read_jsonl(args.dev_predictions)) if args.dev_predictions else None
    result = judge(*select(args.root, splits["ids"]["val"]), read_jsonl(args.baseline_predictions),
                   read_jsonl(args.candidate_predictions), **rules, regressions=regressions, dev=dev,
                   thresholds=read_json(args.thresholds) if args.thresholds else None,
                   external=read_json(args.external) if args.external else None,
                   clause_gold=read_json(args.clause_counts) if args.clause_counts else None,
                   freeze=freeze_checks(args.baseline_commit, args.candidate_commit, dev_gold_ok=gold_ok,
                                        holdout_access_grew=grew, profile=args.profile))
    write_json(args.output, result)
    print(json.dumps({"pass": result["pass"], "failed": [n for n, r in result["rules"].items() if r["status"] == "fail"]}))
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
