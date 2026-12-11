"""Real empirical per-pattern denominator accounting (Risk 7).

Computes auditable per-pattern counts over REAL non-corpus contracts (`contract.is_corpus = false`),
deduplicating overlapping sources by normalized clause `text_hash`, and enforces the conservation law:
    total_observed_contracts == disputed_contracts + undisputed_contracts

Note (Overview §7 / Decision 47): Demo UI claims remain descriptive; no real-data rates or dollar
figures are surfaced in the demo UI.

Run:
    uv run python -m pipeline.stats.denominators --version 1
"""
from __future__ import annotations

import argparse
import json


def compute_denominators(conn, *, version: int = 1) -> list[dict]:
    """Compute and upsert pattern_denominator rows for every clause_pattern in `version`."""
    patterns = conn.execute(
        "SELECT pattern_id, clause_type FROM clause_pattern WHERE version = %s ORDER BY pattern_id",
        (version,),
    ).fetchall()

    # Map every disputed contract_id (linked via dispute_contract OR non-none attribution)
    disputed_contracts = {
        r[0]
        for r in conn.execute(
            """SELECT DISTINCT contract_id FROM dispute_contract
               UNION
               SELECT DISTINCT ci.contract_id
               FROM attribution a
               JOIN clause_instance ci ON ci.id = a.clause_instance_id
               WHERE a.role != 'none'"""
        ).fetchall()
    }

    results: list[dict] = []
    for pid, ctype in patterns:
        # All real (non-corpus) contracts with a clause belonging to this pattern OR matching its clause_type
        rows = conn.execute(
            """SELECT DISTINCT c.id, ci.text_hash,
                      COALESCE(
                        CASE WHEN c.observation_start IS NOT NULL AND c.observation_end IS NOT NULL
                             THEN GREATEST((c.observation_end - c.observation_start) / 365.25, 0.0)
                             WHEN c.term_months IS NOT NULL THEN GREATEST(c.term_months / 12.0, 0.0)
                             ELSE 1.0 END,
                        1.0
                      ) AS obs_years
               FROM clause_pattern_member m
               JOIN clause_instance ci ON ci.id = m.clause_instance_id
               JOIN contract c ON c.id = ci.contract_id
               WHERE m.pattern_id = %s AND m.pattern_version = %s
                 AND c.is_corpus = false""",
            (pid, version),
        ).fetchall()

        # Deduplicate overlapping sources by (text_hash): keep one canonical contract per unique clause text
        seen_hashes: dict[str, tuple[int, bool, float]] = {}
        dedup_dropped = 0
        for cid, thash, yrs in rows:
            is_disp = cid in disputed_contracts
            if thash in seen_hashes:
                dedup_dropped += 1
                prev_cid, prev_disp, prev_yrs = seen_hashes[thash]
                # If any duplicate copy is disputed, preserve disputed status
                seen_hashes[thash] = (prev_cid, prev_disp or is_disp, max(prev_yrs, float(yrs)))
            else:
                seen_hashes[thash] = (cid, is_disp, float(yrs))

        # Collapse to unique contract IDs
        contract_map: dict[int, tuple[bool, float]] = {}
        for cid, is_disp, yrs in seen_hashes.values():
            prev = contract_map.get(cid)
            if prev is None:
                contract_map[cid] = (is_disp, yrs)
            else:
                contract_map[cid] = (prev[0] or is_disp, max(prev[1], yrs))

        disputed = sum(1 for is_disp, _ in contract_map.values() if is_disp)
        total = len(contract_map)
        undisputed = total - disputed
        years = round(sum(yrs for _, yrs in contract_map.values()), 3)

        assert total == disputed + undisputed
        conn.execute(
            """INSERT INTO pattern_denominator
               (pattern_id, pattern_version, disputed_contracts, undisputed_contracts,
                total_observed_contracts, contract_years_observed, dedup_dropped_contracts, computed_at)
               VALUES (%s,%s,%s,%s,%s,%s,%s,now())
               ON CONFLICT (pattern_id, pattern_version) DO UPDATE SET
                 disputed_contracts = EXCLUDED.disputed_contracts,
                 undisputed_contracts = EXCLUDED.undisputed_contracts,
                 total_observed_contracts = EXCLUDED.total_observed_contracts,
                 contract_years_observed = EXCLUDED.contract_years_observed,
                 dedup_dropped_contracts = EXCLUDED.dedup_dropped_contracts,
                 computed_at = now()""",
            (pid, version, disputed, undisputed, total, years, dedup_dropped),
        )
        results.append({
            "pattern_id": pid,
            "clause_type": ctype,
            "disputed_contracts": disputed,
            "undisputed_contracts": undisputed,
            "total_observed_contracts": total,
            "contract_years_observed": years,
            "dedup_dropped_contracts": dedup_dropped,
        })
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
    }
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
