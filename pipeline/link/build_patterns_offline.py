"""Wording-family pattern builder over the hosted-embedded clauses, for a local Postgres.

Selects the two-sided clause types (`patterns.select_types`), clusters their clauses via `pipeline.link.patterns.build`
(vectors come from the cache-first hosted embedder, so a rebuild after `embed_clauses` makes no paid call), then writes
SYNTHETIC-labelled placeholder `estimate` rows (Decision 19/47; Overview §7) and computes the real empirical
`pattern_denominator` counts via `pipeline.stats.denominators`.

`HashedNgramEmbedder` is a feature-hashing test tool for clustering without a database; `patterns.build` refuses it.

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
from pipeline.models.embed_gateway import GatewayEmbedder
from pipeline.stats.denominators import compute_denominators

DIM = 1024
TOKEN_RE = re.compile(r"[a-z0-9]+")


class HashedNgramEmbedder:
    """Deterministic 1024-d L2-normalized word+bigram hashing embedder for tests that cluster without a database.
    It is not a real embedding space: `offline_only` makes `patterns.build` raise rather than store its vectors."""

    name = "hashed-ngram-1024"
    offline_only = True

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
    """Write placeholder estimate rows via pipeline.stats.estimates.write (Decision 19/47; Overview §7).

    No outcome has been fitted: the rate and severity figures are fixed placeholders, `is_synthetic` is set, and every
    count is None so no row reads as a measurement. Real counts live in pattern_denominator."""
    from pipeline.stats import estimates

    pats = conn.execute(
        """SELECT pattern_id, clause_type FROM clause_pattern WHERE version = %s ORDER BY pattern_id""", (version,)
    ).fetchall()
    conn.execute("DELETE FROM estimate WHERE pattern_version = %s", (version,))
    flags = [
        {
            "pattern_id": pid,
            "clause_type": ctype,
            "is_synthetic": True,
            "n_contracts": None,
            "n_disputes": None,
            "exposure_years": None,
            "n_amounts_disclosed": None,
            "n_amounts_missing": None,
            "rate_per_contract_year": 0.04,
            "rate_interval_90": (0.015, 0.09),
            "rate_interval_95": (0.01, 0.11),
            "severity_median": 250000.0,
            "severity_interval_90": (60000.0, 950000.0),
            "covariates_adjusted": ["deal_size_band", "industry", "governing_law"],
            "caveats": ["SYNTHETIC placeholder: no outcome was fitted for this pattern and no count is measured (Decision 19/47); "
                        "real counts live in pattern_denominator."],
            "sources": ["SYNTHETIC"],
        }
        for pid, ctype in pats
    ]
    return estimates.write(conn, flags, version, model_run)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--threshold", type=float, default=0.50)
    ap.add_argument("--min-size", type=int, default=3)
    ap.add_argument("--embedder", choices=["gateway"], default="gateway", help="the hosted embedder is the only one that may write")
    ap.add_argument("--min-disputes", type=int, default=3, help="a type needs this many US disputes with an attributed clause")
    ap.add_argument("--min-contracts", type=int, default=5, help="and this many full contracts that carry it")
    ap.add_argument("--reembed", action="store_true", help="clear existing embeddings on target types before embedding")
    args = ap.parse_args(argv)

    with connect() as conn:
        emb = GatewayEmbedder(conn)
        types = patterns.select_types(conn, min_disputes=args.min_disputes, min_contracts=args.min_contracts)

        if args.reembed:
            conn.execute("UPDATE clause_instance SET embedding = NULL, embed_model = NULL WHERE clause_type = ANY(%s)", (types,))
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
        "embedder": emb.name,
        "embedder_stats": emb.stats,
        "types_clustered": len(types),
        "patterns_built": sum(v["patterns"] for v in pat_summary.values()),
        "estimates_written": est_count,
        "denominators_computed": len(denom_rows),
        "rate_eligible_patterns": sum(r["rate_eligible"] for r in denom_rows),
        "sum_disputed_contracts": sum(r["disputed_contracts"] for r in denom_rows),
        "sum_undisputed_contracts": sum(r["undisputed_contracts"] for r in denom_rows),
        "sum_total_observed_contracts": sum(r["total_observed_contracts"] for r in denom_rows),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
