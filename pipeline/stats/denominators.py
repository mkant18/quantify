"""Real empirical per-pattern denominator accounting (Risk 7).

A pattern's membership is split by what each contract can honestly tell us:
  n_full_contract       full contracts with a known dispute history: the at-risk census (disputed + undisputed)
  n_history_unknown     full contracts whose history is unknown: counted, but neither disputed nor undisputed
  n_history_partial     the part of n_full_contract whose history is 'partial' (a public-record litigation search was done):
                        at risk and counted, but "undisputed" there means only "no public match found", so any rate over
                        them is a lower bound on the true dispute rate
  n_opinion_excerpt     clauses quoted in a court opinion: every one is disputed by construction, so they are a case-control
                        numerator and never enter the denominator
Corpus holders (`is_corpus`) are not contracts and are never counted. Full contracts are deduplicated by contract identity
(the ordered hash of the whole contract's clauses, lowest contract id kept), never by one clause's text_hash.
A full contract is disputed only through a verified dispute_contract link (contract_litigation_evidence) or an approved/edited
attribution whose evidence grade is not model_inferred.

Conservation: total_observed_contracts == n_full_contract == disputed_contracts + undisputed_contracts.
`rate_eligible` is true only when the pattern has at least one at-risk full contract AND measured exposure
(`contract_years_observed` > 0). Partial-history contracts make any rate a lower bound: their "undisputed" means only "no public
match found". A pattern with zero measured exposure has no rate that may be shown, however many contracts it has. Exposure comes
from the observation window; a contract with only term_months contributes that term (imputed) and one with neither contributes
0.0, and either sets `years_imputed`.

Note (Overview §7 / Decision 47): Demo UI claims remain descriptive; no real-data rates or dollar
figures are surfaced in the demo UI.

Run:
    uv run python -m pipeline.stats.denominators --version 1
"""
from __future__ import annotations

import argparse
import json
from datetime import date

DISPUTED_SQL = """SELECT dc.contract_id
                  FROM dispute_contract dc
                  JOIN contract_litigation_evidence cle ON cle.dispute_id = dc.dispute_id AND cle.contract_id = dc.contract_id
                  UNION
                  SELECT ci.contract_id
                  FROM attribution a
                  JOIN clause_instance ci ON ci.id = a.clause_instance_id
                  WHERE a.role <> 'none' AND a.status IN ('approved', 'edited') AND a.evidence_grade <> 'model_inferred'"""
FINGERPRINT_SQL = """SELECT contract_id, md5(string_agg(text_hash, ',' ORDER BY position))
                     FROM clause_instance GROUP BY contract_id"""
MEMBER_SQL = """SELECT DISTINCT c.id, c.contract_origin, c.history_known, c.observation_start, c.observation_end, c.term_months
                FROM clause_pattern_member m
                JOIN clause_instance ci ON ci.id = m.clause_instance_id
                JOIN contract c ON c.id = ci.contract_id
                WHERE m.pattern_id = %s AND m.pattern_version = %s AND NOT c.is_corpus
                  AND c.contract_origin IN ('full_contract', 'opinion_excerpt')
                ORDER BY c.id"""


def exposure_years(start: date | None, end: date | None, term_months: int | None) -> tuple[float, bool]:
    """(years, imputed). A real observation window is measured; a term is a stand-in; with neither there is no exposure."""
    if start is not None and end is not None:
        return max((end - start).days / 365.25, 0.0), False
    if term_months is not None:
        return max(term_months / 12.0, 0.0), True
    return 0.0, True


# How much of a contract's dispute history is known. Duplicates of one whole contract share its history, so a group takes the
# best-known history among its copies: a researched copy ('partial') or a known one must not be hidden by an unresearched copy.
HISTORY_RANK = {"unknown": 0, "partial": 1, "no": 2, "yes": 2}


def tally(members: list[tuple], disputed: set[int], fingerprints: dict[int, str]) -> dict:
    """Count one pattern's members. `members` are (contract_id, contract_origin, history_known, observation_start,
    observation_end, term_months) rows, one per contract and ordered by contract id so the kept duplicate is deterministic."""
    kept: dict[str, list] = {}
    dropped = excerpts = 0
    for cid, origin, history, start, end, term in sorted(members, key=lambda m: m[0]):
        if origin == "opinion_excerpt":
            excerpts += 1
            continue
        identity = fingerprints.get(cid) or f"contract:{cid}"
        if identity in kept:
            dropped += 1
            kept[identity][0] = kept[identity][0] or cid in disputed
            if HISTORY_RANK.get(history, 0) > HISTORY_RANK.get(kept[identity][1], 0):
                kept[identity][1] = history
            continue
        kept[identity] = [cid in disputed, history, start, end, term]
    unknown = sum(1 for _, history, *_ in kept.values() if history == "unknown")
    partial = sum(1 for _, history, *_ in kept.values() if history == "partial")
    at_risk = [v for v in kept.values() if v[1] != "unknown"]
    exposures = [exposure_years(start, end, term) for _, _, start, end, term in at_risk]
    years_observed = round(sum(y for y, _ in exposures), 3)
    n_disputed = sum(1 for v in at_risk if v[0])
    return {
        "disputed_contracts": n_disputed,
        "undisputed_contracts": len(at_risk) - n_disputed,
        "total_observed_contracts": len(at_risk),
        "contract_years_observed": years_observed,
        "dedup_dropped_contracts": dropped,
        "n_full_contract": len(at_risk),
        "n_opinion_excerpt": excerpts,
        "n_history_unknown": unknown,
        "n_history_partial": partial,
        "years_imputed": any(imputed for _, imputed in exposures),
        "rate_eligible": len(at_risk) > 0 and years_observed > 0,
    }


def compute_denominators(conn, *, version: int = 1) -> list[dict]:
    """Compute and upsert pattern_denominator rows for every clause_pattern in `version`."""
    patterns = conn.execute(
        "SELECT pattern_id, clause_type FROM clause_pattern WHERE version = %s ORDER BY pattern_id",
        (version,),
    ).fetchall()
    disputed = {r[0] for r in conn.execute(DISPUTED_SQL).fetchall()}
    fingerprints = dict(conn.execute(FINGERPRINT_SQL).fetchall())

    results: list[dict] = []
    for pid, ctype in patterns:
        row = tally(conn.execute(MEMBER_SQL, (pid, version)).fetchall(), disputed, fingerprints)
        assert row["total_observed_contracts"] == row["disputed_contracts"] + row["undisputed_contracts"]
        conn.execute(
            """INSERT INTO pattern_denominator
               (pattern_id, pattern_version, disputed_contracts, undisputed_contracts, total_observed_contracts,
                contract_years_observed, dedup_dropped_contracts, n_full_contract, n_opinion_excerpt, n_history_unknown,
                n_history_partial, years_imputed, rate_eligible, computed_at)
               VALUES (%(pid)s,%(version)s,%(disputed_contracts)s,%(undisputed_contracts)s,%(total_observed_contracts)s,
                       %(contract_years_observed)s,%(dedup_dropped_contracts)s,%(n_full_contract)s,%(n_opinion_excerpt)s,
                       %(n_history_unknown)s,%(n_history_partial)s,%(years_imputed)s,%(rate_eligible)s,now())
               ON CONFLICT (pattern_id, pattern_version) DO UPDATE SET
                 disputed_contracts = EXCLUDED.disputed_contracts,
                 undisputed_contracts = EXCLUDED.undisputed_contracts,
                 total_observed_contracts = EXCLUDED.total_observed_contracts,
                 contract_years_observed = EXCLUDED.contract_years_observed,
                 dedup_dropped_contracts = EXCLUDED.dedup_dropped_contracts,
                 n_full_contract = EXCLUDED.n_full_contract,
                 n_opinion_excerpt = EXCLUDED.n_opinion_excerpt,
                 n_history_unknown = EXCLUDED.n_history_unknown,
                 n_history_partial = EXCLUDED.n_history_partial,
                 years_imputed = EXCLUDED.years_imputed,
                 rate_eligible = EXCLUDED.rate_eligible,
                 computed_at = now()""",
            {**row, "pid": pid, "version": version},
        )
        results.append({"pattern_id": pid, "clause_type": ctype, **row})
    return results


def main(argv: list[str] | None = None) -> int:
    from pipeline.db import connect

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version", type=int, default=1)
    args = ap.parse_args(argv)
    with connect(register=False) as conn:
        rows = compute_denominators(conn, version=args.version)
        conn.commit()
    summary = {
        "patterns": len(rows),
        "sum_disputed": sum(r["disputed_contracts"] for r in rows),
        "sum_undisputed": sum(r["undisputed_contracts"] for r in rows),
        "sum_total": sum(r["total_observed_contracts"] for r in rows),
        "sum_dedup_dropped": sum(r["dedup_dropped_contracts"] for r in rows),
        "sum_opinion_excerpt": sum(r["n_opinion_excerpt"] for r in rows),
        "sum_history_unknown": sum(r["n_history_unknown"] for r in rows),
        "sum_history_partial": sum(r["n_history_partial"] for r in rows),
        "rate_eligible_patterns": sum(r["rate_eligible"] for r in rows),
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
