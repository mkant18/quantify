"""Clause-level gold for clause <-> litigation matching, derived from the reviewed 2026-12-03 research package.

Two channels that never mix (migration 0007: analogies are research judgments, not evidence that the CUAD party
litigated, and stay out of dispute_contract, attribution, outcome and estimate):
  actual   verified-matches.json: a CUAD contract (or its amended lineage) is the subject of a real dispute.
           The link is contract-level only, so it cannot confirm which clause a prediction should point at.
  analogy  analogous/curated-cases.json + verified-matches.json + rejected-links.json: a clause in another contract is
           comparable to the clause a court decided. Published cases give positives; clauses the review removed give
           negatives, keyed by (case_key, clause_id) because one clause can be right for one case and wrong for another.
Gold is not exhaustive. A prediction outside it is "unjudged", never counted as wrong. Only counts are reported; the
sample is too small to claim a rate. No database, no model, no spend: pure JSON.
"""
from __future__ import annotations

import json
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / "docs/research/litigation-2026-12-03"
CHANNELS = ("actual", "analogy")
# Keys that must never appear on an analogy row: they would let it leak into attribution, outcome or estimate.
FORBIDDEN_ON_ANALOGY = ("dispute_id", "attribution", "outcome", "estimate", "amounts", "damages")


def _json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def load_clause_gold(package: Path = PACKAGE) -> dict:
    """Return {"contract_links", "analogy_positive", "analogy_rejected"} as lists of plain dicts."""
    seen, contract_links = set(), []
    for row in _json(package / "verified-matches.json"):
        if row.get("disposition") == "withhold":
            continue
        key = (row["contract_id"], row["source_url"])
        if key in seen:
            continue
        seen.add(key)
        contract_links.append({"channel": "actual", "contract_id": row["contract_id"], "litigation": row["source_url"],
                               "clause_id": None, "relationship": row.get("relationship"),
                               "agreement_scope": row.get("agreement_scope")})
    analogous = package / "analogous"
    reviews = {r["case_key"]: r for r in _json(analogous / "verified-matches.json")}
    positive = []
    for case in _json(analogous / "curated-cases.json"):
        if reviews.get(case["case_key"], {}).get("disposition") != "publish":
            continue
        for link in case["links"]:
            positive.append({"channel": "analogy", "litigation": case["case_key"], "clause_id": link["clause_id"],
                             "contract_id": link["contract_id"], "clause_type": link.get("clause_type")})
    rejected = []
    for row in _json(analogous / "rejected-links.json"):
        for cid in row.get("clause_ids") or [row["clause_id"]]:
            rejected.append({"channel": "analogy", "litigation": row["case_key"], "clause_id": cid})
    gold = {"contract_links": contract_links, "analogy_positive": positive, "analogy_rejected": rejected}
    check_gold(gold)
    return gold


def check_gold(gold: dict) -> None:
    """The firewall and consistency rules; raises ValueError on a violation."""
    for row in gold["analogy_positive"] + gold["analogy_rejected"]:
        leaked = [k for k in FORBIDDEN_ON_ANALOGY if k in row]
        if row.get("channel") != "analogy" or leaked:
            raise ValueError(f"analogy row not firewalled: {row} {leaked}")
    if any(row.get("channel") != "actual" or row.get("clause_id") is not None for row in gold["contract_links"]):
        raise ValueError("contract-level rows must be channel 'actual' with no clause id")
    pos = {(r["litigation"], r["clause_id"]) for r in gold["analogy_positive"]}
    neg = {(r["litigation"], r["clause_id"]) for r in gold["analogy_rejected"]}
    if len(pos) != len(gold["analogy_positive"]) or len(neg) != len(gold["analogy_rejected"]) or pos & neg:
        raise ValueError(f"clause gold is duplicated or contradictory: {sorted(pos & neg)}")


def score_clause_links(gold: dict, predictions: list[dict]) -> dict:
    """Counts only. A prediction is {"channel", "litigation", "clause_id", "contract_id"?}.

    analogy: confirmed (reviewed positive), rejected_hit (reviewer removed this pair), unjudged, missed (positives not
    predicted). actual: contract_consistent (the clause's contract is a verified link for that litigation),
    contract_inconsistent (litigation known, contract is not one of its links), unjudged, missed_contract_links.
    Contract-consistent is weaker than confirmed: it says nothing about which clause the dispute turned on.
    A channel is scored only against its own gold; an unknown channel is an error, never silently skipped."""
    check_gold(gold)
    pos = {(r["litigation"], r["clause_id"]) for r in gold["analogy_positive"]}
    neg = {(r["litigation"], r["clause_id"]) for r in gold["analogy_rejected"]}
    linked: dict[str, set] = {}
    for r in gold["contract_links"]:
        linked.setdefault(r["litigation"], set()).add(r["contract_id"])
    out = {"claims_rates": False,
           "analogy": {"confirmed": 0, "rejected_hit": 0, "unjudged": 0, "missed": 0,
                       "gold_positive": len(pos), "gold_rejected": len(neg)},
           "actual": {"contract_consistent": 0, "contract_inconsistent": 0, "unjudged": 0, "missed_contract_links": 0,
                      "gold_links": len(gold["contract_links"])}}
    hit, hit_contracts, seen = set(), set(), set()
    for p in predictions:
        if p.get("channel") not in CHANNELS:
            raise ValueError(f"unknown channel: {p.get('channel')!r}")
        # actual predictions carry no clause id, so the contract is what tells two predictions apart
        key = (p["channel"], p["litigation"], p["clause_id"], p.get("contract_id") if p["channel"] == "actual" else None)
        if key in seen:
            continue  # the same pair predicted twice is one prediction
        seen.add(key)
        pair = (p["litigation"], p["clause_id"])
        if p["channel"] == "analogy":
            bucket = "confirmed" if pair in pos else "rejected_hit" if pair in neg else "unjudged"
            out["analogy"][bucket] += 1
            if pair in pos:
                hit.add(pair)
        else:
            known = linked.get(p["litigation"])
            if known is None or p.get("contract_id") is None:
                out["actual"]["unjudged"] += 1
            elif p["contract_id"] in known:
                out["actual"]["contract_consistent"] += 1
                hit_contracts.add((p["litigation"], p["contract_id"]))
            else:
                out["actual"]["contract_inconsistent"] += 1
    out["analogy"]["missed"] = len(pos - hit)
    all_links = {(r["litigation"], r["contract_id"]) for r in gold["contract_links"]}
    out["actual"]["missed_contract_links"] = len(all_links - hit_contracts)
    return out
