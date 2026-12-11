"""Deterministic offline wording-family pattern & synthetic-estimate builder for local dev Postgres.

Uses L2-normalized 1024-d character/word-ngram feature hashing (zero paid API calls, zero GPU)
to cluster real clauses per clause_type via `pipeline.link.patterns.build`, then writes
SYNTHETIC-labelled `estimate` rows (per Decision 19/47) and computes real empirical
`pattern_denominator` counts via `pipeline.stats.denominators`.

Run:
    uv run python -m pipeline.link.build_patterns_offline --version 1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re

import numpy as np

from pipeline.db import connect
from pipeline.link import patterns
from pipeline.stats.denominators import compute_denominators

DIM = 1024
TOKEN_RE = re.compile(r"[a-z0-9]+")


class HashedNgramEmbedder:
    """Deterministic 1024-d L2-normalized word+bigram hashing embedder (compatible with pgvector(1024))."""

    name = "hashed-ngram-1024"

    def embed(self, texts: list[str]) -> np.ndarray:
        out = np.zeros((len(texts), DIM), dtype=np.float32)
        for row_i, t in enumerate(texts):
            toks = TOKEN_RE.findall(t.lower())
            feats = list(toks) + [f"{toks[i]}_{toks[i+1]}" for i in range(len(toks) - 1)]
            if not feats:
                out[row_i, 0] = 1.0
                continue
            for f in feats:
                h = int.from_bytes(hashlib.blake2b(f.encode("utf-8"), digest_size=4).digest(), "little")
                idx = h % DIM
                sign = 1.0 if ((h >> 16) & 1) == 0 else -1.0
                out[row_i, idx] += sign
            norm = float(np.linalg.norm(out[row_i]))
            if norm > 0:
                out[row_i] /= norm
            else:
                out[row_i, 0] = 1.0
        return out


def seed_synthetic_estimates(conn, *, version: int = 1, model_run: str = "SYNTHETIC-outcomes:2026-12-11") -> int:
    """Write labelled SYNTHETIC estimate rows via pipeline.stats.estimates.write (Decision 19/47)."""
    from pipeline.stats import estimates

    pats = conn.execute(
        """SELECT p.pattern_id, p.clause_type, count(m.clause_instance_id)
           FROM clause_pattern p
           LEFT JOIN clause_pattern_member m ON m.pattern_id = p.pattern_id AND m.pattern_version = p.version
           WHERE p.version = %s
           GROUP BY p.pattern_id, p.clause_type
           ORDER BY p.pattern_id""",
        (version,),
    ).fetchall()
    conn.execute("DELETE FROM estimate WHERE pattern_version = %s", (version,))
    flags = [
        {
            "pattern_id": pid,
            "clause_type": ctype,
            "n_contracts": int(members),
            "n_disputes": 0,
            "exposure_years": float(max(1, members)),
            "n_amounts_disclosed": 0,
            "n_amounts_missing": 0,
            "rate_per_contract_year": 0.04,
            "rate_interval_90": (0.015, 0.09),
            "rate_interval_95": (0.01, 0.11),
            "severity_median": 250000.0,
            "severity_interval_90": (60000.0, 950000.0),
            "covariates_adjusted": ["deal_size_band", "industry", "governing_law"],
            "caveats": ["SYNTHETIC outcomes (Decision 19/47); real counts live in pattern_denominator."],
            "sources": ["SYNTHETIC"],
        }
        for pid, ctype, members in pats
    ]
    return estimates.write(conn, flags, version, model_run)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--threshold", type=float, default=0.50)
    ap.add_argument("--min-size", type=int, default=3)
    ap.add_argument("--max-types", type=int, default=15)
    ap.add_argument("--embedder", choices=["hashed", "openrouter"], default="hashed")
    ap.add_argument("--reembed", action="store_true", help="clear existing embeddings on target types before embedding")
    args = ap.parse_args(argv)

    if args.embedder == "openrouter":
        from pipeline.models.embed import get_embedder
        emb = get_embedder("openrouter")
    else:
        emb = HashedNgramEmbedder()

    with connect(register=False) as conn:
        demo_types = [
            "Cap On Liability", "Uncapped Liability", "Termination For Convenience",
            "Non-Compete", "Exclusivity", "Liquidated Damages", "Change Of Control",
        ]
        types = []
        for dt in demo_types:
            cnt = conn.execute("SELECT count(*) FROM clause_instance WHERE clause_type = %s", (dt,)).fetchone()[0]
            if cnt >= args.min_size:
                types.append(dt)
        extra = [
            r[0]
            for r in conn.execute(
                """SELECT ci.clause_type
                   FROM clause_instance ci
                   JOIN contract c ON c.id = ci.contract_id
                   WHERE ci.clause_type IS NOT NULL AND ci.clause_type <> '' AND c.is_corpus = false
                   GROUP BY ci.clause_type
                   HAVING count(*) >= %s
                   ORDER BY count(*) DESC
                   LIMIT 40""",
                (args.min_size,),
            ).fetchall()
        ]
        for et in extra:
            if et not in types and len(types) < args.max_types:
                types.append(et)

        if args.reembed:
            conn.execute("UPDATE clause_instance SET embedding = NULL WHERE clause_type = ANY(%s)", (types,))
            conn.commit()

        conn.execute("DELETE FROM pattern_denominator WHERE pattern_version = %s", (args.version,))
        conn.execute("DELETE FROM estimate WHERE pattern_version = %s", (args.version,))
        conn.commit()

        pat_summary = {}
        for ctype in types:
            part = patterns.build(conn, emb, [ctype], args.threshold, args.version, min_size=args.min_size)
            pat_summary.update(part)
            conn.commit()
        est_count = seed_synthetic_estimates(conn, version=args.version)
        denom_rows = compute_denominators(conn, version=args.version)
        conn.commit()

    print(json.dumps({
        "embedder": args.embedder,
        "types_clustered": len(types),
        "patterns_built": sum(v["patterns"] for v in pat_summary.values()),
        "estimates_written": est_count,
        "denominators_computed": len(denom_rows),
        "sum_disputed_contracts": sum(r["disputed_contracts"] for r in denom_rows),
        "sum_undisputed_contracts": sum(r["undisputed_contracts"] for r in denom_rows),
        "sum_total_observed_contracts": sum(r["total_observed_contracts"] for r in denom_rows),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
