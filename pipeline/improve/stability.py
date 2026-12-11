"""Pass-to-pass stability of a candidate against a baseline, on a stratified sample of cases.

Passes are interleaved (C, B, C, B, C) so that drift in the backend over time lands on both arms. Two strata:
  * disagreement: every case whose flagged set differs between the first candidate and first baseline pass (complete);
  * rest: a deterministic sample of the remaining cases, ordered by sha256(case id).
The disagreement stratum is weighted by its population share, the rest by the complement, and the paired 95% CI
bootstraps within each stratum.

Verdict (pre-registered in docs/plans/2026-12-11-stability-run.md): NOISE when the CI covers zero and |difference| <= 0.015;
SYSTEMATIC_LOSS / SYSTEMATIC_GAIN when the whole CI is below / above zero; otherwise INCONCLUSIVE.

Detector arms may be factories (called with the pass number, so every pass gets fresh replay draws) or detector
objects with analyze(). Replay mode refuses any arm that would spend money.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
from collections import Counter
from itertools import combinations
from pathlib import Path
from typing import Literal

from pipeline.defects import DefectDetector, DefectInput
from pipeline.eval.common import input_hash, model_input, read_jsonl
from pipeline.improve.replay import (BOOTSTRAP_RESAMPLES, ReplayClient, ReplayIndex, exact_case, load_noise_profile,
                                     load_split_records, present_pairs, rule_version)


PARITY_MARGIN = 0.015
Verdict = Literal["NOISE", "SYSTEMATIC_LOSS", "SYSTEMATIC_GAIN", "INCONCLUSIVE"]


class RecordedDetector:
    """Answers analyze() from already-recorded prediction rows. It costs nothing and has no pass-to-pass variance."""

    def __init__(self, rows):
        rows = list(rows)
        if not rows:
            raise ValueError("no recorded rows")
        versions = {row["rule_version"] for row in rows}
        if len(versions) != 1:
            raise ValueError("recorded rows mix rule versions")
        self.registry = {"version": versions.pop()}
        self._by_input: dict[str, dict] = {}
        for row in rows:
            if row["input_sha256"] in self._by_input:
                raise ValueError(f"duplicate recorded input {row['id']}")
            self._by_input[row["input_sha256"]] = row

    def analyze(self, payload: DefectInput) -> dict:
        row = self._by_input.get(input_hash(payload.model_dump()))
        if row is None:
            raise KeyError("no recorded run for this input")
        return {k: v for k, v in row.items() if k != "id"}


def _by_id(rows) -> dict[str, dict]:
    if isinstance(rows, dict):
        return dict(rows)
    result: dict[str, dict] = {}
    for row in rows:
        if not isinstance(row.get("id"), str) or row["id"] in result:
            raise ValueError("missing or duplicate record ID")
        result[row["id"]] = row
    return result


def interleave(passes_cand: int, passes_base: int) -> list[str]:
    """Pass order: C, B, C, B, C for (3, 2)."""
    order, c, b = [], 0, 0
    while c < passes_cand or b < passes_base:
        if c < passes_cand:
            order.append("C")
            c += 1
        if b < passes_base:
            order.append("B")
            b += 1
    return order


def select_stratified_ids(base_preds, cand_preds, all_ids: list[str], target_n: int = 50) -> tuple[list[str], list[str]]:
    """(disagreement_ids, rest_ids): every case the two first passes flag differently, then a sha256-ordered sample of the
    rest, sized so the two together come to target_n. The disagreement list is never truncated."""
    base, cand = _by_id(base_preds), _by_id(cand_preds)
    ids = list(all_ids)
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate case IDs")
    missing = [i for i in ids if i not in base or i not in cand]
    if missing:
        raise ValueError(f"no prediction for {missing[:5]}")
    disagreement = sorted(i for i in ids if present_pairs(base[i]) != present_pairs(cand[i]))
    chosen = set(disagreement)
    rest = sorted((i for i in ids if i not in chosen), key=lambda i: hashlib.sha256(i.encode("utf-8")).hexdigest())
    return disagreement, rest[:max(0, target_n - len(disagreement))]


def _stage_flip_rates(passes: list[dict], ids: list[str]) -> dict[str, float | None]:
    flips: Counter = Counter()
    seen: Counter = Counter()
    for cid in ids:
        decisions = [{(s["stage"], k): json.dumps(a.get("decision"), sort_keys=True)
                      for s in p[cid].get("raw", []) for k, a in (s.get("answers") or {}).items() if isinstance(a, dict)}
                     for p in passes]
        for key in set.intersection(*(set(d) for d in decisions)):
            seen[key[0]] += 1
            flips[key[0]] += len({d[key] for d in decisions}) > 1
    return {stage: (flips[stage] / seen[stage]) for stage in sorted(seen)}


def _stratified_bootstrap(diff: dict[str, float], disagreement: list[str], rest: list[str], w_d: float, w_r: float,
                          seed: int) -> tuple[float, float]:
    rng = random.Random(seed)
    dd = [diff[i] for i in disagreement]
    rr = [diff[i] for i in rest]
    samples = []
    for _ in range(BOOTSTRAP_RESAMPLES):
        a = math.fsum(rng.choice(dd) for _ in dd) / len(dd) if dd else 0.0
        b = math.fsum(rng.choice(rr) for _ in rr) / len(rr) if rr else 0.0
        samples.append(w_d * a + w_r * b)
    samples.sort()
    return samples[int(0.025 * BOOTSTRAP_RESAMPLES)], samples[int(0.975 * BOOTSTRAP_RESAMPLES) - 1]


def _verdict(point: float, lo: float, hi: float) -> Verdict:
    if lo <= 0 <= hi and abs(point) <= PARITY_MARGIN:
        return "NOISE"
    if hi < 0:
        return "SYSTEMATIC_LOSS"
    if lo > 0:
        return "SYSTEMATIC_GAIN"
    return "INCONCLUSIVE"


def _resolve(spec, number: int, arm: str, mode: str):
    """A factory is called with the pass number; a detector object is used as given."""
    detector = spec(number) if not hasattr(spec, "analyze") else spec
    client = getattr(detector, "client", None)
    if mode == "replay":
        if isinstance(client, ReplayClient) and hasattr(spec, "analyze"):
            raise ValueError(f"{arm} arm: replay arms must be factories so every pass draws fresh answers")
        if not isinstance(client, ReplayClient) and not isinstance(detector, RecordedDetector):
            raise ValueError(f"{arm} arm is not replay-backed; replay mode refuses any arm that could spend money")
    return detector


def run_stability(detector_cand, detector_base, cases, *, passes_cand: int = 3, passes_base: int = 2,
                  mode: Literal["replay", "live"] = "replay", gold=None, target_n: int = 50, seed: int = 0) -> dict:
    """Interleaved passes of both arms over a stratified sample; returns difference, CI, disagreement, flips and verdict.

    The first candidate and first baseline pass run over every case (they define the strata); later passes run on the
    selected cases only. Gold is needed for the exact-match comparison and the verdict; without it the verdict is
    INCONCLUSIVE. In live mode a pass that does not complete every case aborts the run, as in pipeline.eval."""
    if mode not in ("replay", "live"):
        raise ValueError("mode must be 'replay' or 'live'")
    if passes_cand < 1 or passes_base < 1:
        raise ValueError("each arm needs at least one pass")
    cases = list(cases)
    ids = [c["id"] for c in cases]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("cases must be non-empty with unique IDs")
    case_by = {c["id"]: c for c in cases}
    gold_by = None if gold is None else _by_id(gold)
    if gold_by is not None and set(ids) - set(gold_by):
        raise ValueError("gold is missing for some cases")
    specs = {"C": detector_cand, "B": detector_base}
    runs: dict[str, list[dict]] = {"C": [], "B": []}
    versions: dict[str, object] = {}
    usage = {"calls": 0, "tokens": 0}
    strata = None
    for arm in interleave(passes_cand, passes_base):
        number = len(runs[arm]) + 1
        if number == 1:
            selected = cases
        else:
            if strata is None:
                strata = select_stratified_ids(runs["B"][0], runs["C"][0], ids, target_n)
            keep = set(strata[0]) | set(strata[1])
            selected = [case_by[i] for i in ids if i in keep]
        detector = _resolve(specs[arm], number, arm, mode)
        versions.setdefault(arm, rule_version(detector))
        client = getattr(detector, "client", None)
        start_calls = getattr(client, "calls", 0)
        start_tokens = getattr(client, "predicted_tokens", 0)
        rows = {}
        for case in selected:
            rows[case["id"]] = {"id": case["id"], **detector.analyze(DefectInput.model_validate(model_input(case)))}
        if mode == "live" and any(row["status"] != "completed" for row in rows.values()):
            raise RuntimeError(f"live {arm} pass {number} did not complete every case; the run is halted")
        if isinstance(client, ReplayClient):
            usage["calls"] += client.calls - start_calls
            usage["tokens"] += client.predicted_tokens - start_tokens
        runs[arm].append(rows)
    if strata is None:
        strata = select_stratified_ids(runs["B"][0], runs["C"][0], ids, target_n)
    disagreement, rest = strata
    if rest == [] and len(disagreement) < len(ids):
        raise ValueError("target_n leaves no sample for the cases the arms agree on")
    n = len(ids)
    w_d = len(disagreement) / n
    w_r = 1 - w_d
    sel = disagreement + rest
    passes = {arm: [{i: rows[i] for i in sel} for rows in runs[arm]] for arm in runs}

    def strat(f) -> float:
        d = math.fsum(f(i) for i in disagreement) / len(disagreement) if disagreement else 0.0
        r = math.fsum(f(i) for i in rest) / len(rest) if rest else 0.0
        return w_d * d + w_r * r

    def pairwise(arm_passes):
        pairs = list(combinations(range(len(arm_passes)), 2))
        if not pairs:
            return None
        return lambda i: math.fsum(present_pairs(arm_passes[a][i]) != present_pairs(arm_passes[b][i]) for a, b in pairs) / len(pairs)

    result: dict = {
        "mode": mode,
        "order": interleave(passes_cand, passes_base),
        "passes": {"cand": passes_cand, "base": passes_base},
        "n_cases": n,
        "strata": {"disagreement": len(disagreement), "rest": len(rest), "weights": {"disagreement": w_d, "rest": w_r},
                   "disagreement_ids": disagreement, "rest_ids": rest},
        "predicted": {"calls": usage["calls"], "usd": usage["tokens"] * 0.042 / 1_000_000},
        "pairwise_disagreement": {arm: (strat(p) if p else None) for arm, p in
                                  (("cand", pairwise(passes["C"])), ("base", pairwise(passes["B"])))},
        "per_stage_flip_rate": {"cand": _stage_flip_rates(passes["C"], sel), "base": _stage_flip_rates(passes["B"], sel)},
    }
    if gold_by is None:
        result.update(exact=None, exact_diff_cand_minus_base=None, verdict="INCONCLUSIVE",
                      verdict_basis="no gold supplied; disagreement and flip rates only")
        return result

    def exact_rate(arm_passes, version):
        return lambda i: math.fsum(exact_case(case_by[i], gold_by[i], p[i], version) for p in arm_passes) / len(arm_passes)

    exact_c = exact_rate(passes["C"], versions["C"])
    exact_b = exact_rate(passes["B"], versions["B"])
    diff = {i: exact_c(i) - exact_b(i) for i in sel}
    point = strat(lambda i: diff[i])
    lo, hi = _stratified_bootstrap(diff, disagreement, rest, w_d, w_r, seed)
    verdict = _verdict(point, lo, hi)
    result.update(
        exact={"cand": strat(exact_c), "base": strat(exact_b)},
        exact_diff_cand_minus_base={"point": point, "ci95": [lo, hi]},
        verdict=verdict,
        verdict_basis=f"paired 95% CI [{lo:.4f}, {hi:.4f}], point {point:.4f}, parity margin {PARITY_MARGIN}",
    )
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Stratified, interleaved stability analysis of a candidate against a baseline.")
    parser.add_argument("--mode", choices=["replay", "live"], required=True)
    parser.add_argument("--budget-usd", type=float, required=True, help="ceiling: predicted cost in replay, live spend limit in live")
    parser.add_argument("--passes-cand", type=int, default=3)
    parser.add_argument("--passes-base", type=int, default=2)
    parser.add_argument("--candidate-predictions", type=Path, required=True, help="candidate prediction JSONL (replay and live)")
    parser.add_argument("--baseline-predictions", type=Path, action="append", required=True,
                        help="baseline prediction JSONL; repeat once per baseline pass (one file is reused)")
    parser.add_argument("--noise-profile", type=Path, help="replay only: JSON of stage -> noise statistics")
    parser.add_argument("--target-n", type=int, default=50)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--ledger", type=Path, default=Path(".cache/contract-eval/budget.sqlite"), help="live only")
    parser.add_argument("--max-calls", type=int, default=60, help="live only")
    parser.add_argument("--backend", default="jev", choices=["jev", "kev", "kev-local"], help="live only")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    if args.passes_cand < 1 or args.passes_base < 1:
        parser.error("--passes-cand and --passes-base must be >= 1")
    if args.budget_usd <= 0:
        parser.error("--budget-usd must be > 0")
    cand_rows = read_jsonl(args.candidate_predictions)
    ids = [r["id"] for r in cand_rows]
    base_files = [read_jsonl(p) for p in args.baseline_predictions]
    if len(base_files) not in (1, args.passes_base):
        parser.error("give one --baseline-predictions file, or exactly --passes-base of them")
    for rows in base_files:
        if {r["id"] for r in rows} != set(ids):
            parser.error("baseline and candidate predictions cover different case IDs")
    cases, gold = load_split_records(set(ids))
    gold_list = [gold[i] for i in ids]
    case_list = [cases[i] for i in ids]

    def baseline(number: int):
        return RecordedDetector(base_files[min(number - 1, len(base_files) - 1)])

    if args.mode == "replay":
        index = ReplayIndex.from_predictions_jsonl(args.candidate_predictions, cases=cases)
        profile = load_noise_profile(args.noise_profile) if args.noise_profile else None

        def candidate(number: int):
            rng = random.Random(args.seed * 1_000_003 + number)
            return DefectDetector(ReplayClient(index, rng=rng, noise_profile=profile))
    else:
        from pipeline.eval.budget import make_client

        def candidate(number: int):
            return DefectDetector(make_client(args.budget_usd, args.ledger, args.max_calls, args.backend))

    result = run_stability(candidate, baseline, case_list, passes_cand=args.passes_cand, passes_base=args.passes_base,
                           mode=args.mode, gold=gold_list, target_n=args.target_n, seed=args.seed)
    report = {"candidate": str(args.candidate_predictions), "baseline": [str(p) for p in args.baseline_predictions],
              "budget_usd": args.budget_usd, "noise_profile": str(args.noise_profile) if args.noise_profile else None,
              **result}
    text = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text + "\n", encoding="utf-8")
    print(text)
    if args.mode == "replay" and result["predicted"]["usd"] > args.budget_usd:
        print(f"predicted live cost ${result['predicted']['usd']:.4f} exceeds --budget-usd {args.budget_usd}")
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
