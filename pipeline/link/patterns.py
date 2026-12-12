"""Wording-family patterns inside each clause type (doc 11: agglomerative, cosine, average linkage, fixed cut).

select_types(): clause types with disputes and full contracts on both sides, most two-sided first.
build():  embed clauses that lack an embedding from this embedder, cluster per type, write clause_pattern + clause_pattern_member,
          recording embed_model on every clause_instance and clause_pattern it writes.
match():  nearest pattern centroid for a draft clause (pgvector), with an abstain threshold.
CLI:      uv run python -m pipeline.link.patterns --types "Cap On Liability,..." --threshold 0.25 --version 1
"""
from __future__ import annotations

import argparse
import json
import math
import os
from pathlib import Path
import re
import threading

import numpy as np
from pgvector.psycopg import register_vector


def _load_thresholds(path: Path | None = None) -> tuple[float, float]:
    """Load and validate (floor_sim, min_sim) from thresholds.json."""
    target = Path(__file__).with_name("thresholds.json") if path is None else Path(path)
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"failed to load thresholds from {target}: {exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError(f"thresholds file {target} must contain a JSON object")
    floor_sim = raw.get("floor_sim")
    min_sim = raw.get("min_sim")
    for name, val in (("floor_sim", floor_sim), ("min_sim", min_sim)):
        if isinstance(val, bool) or not isinstance(val, (int, float)) or not math.isfinite(val):
            raise ValueError(f"invalid {name} in {target}")
    floor_sim, min_sim = float(floor_sim), float(min_sim)
    if not (0.0 < floor_sim < min_sim < 1.0):
        raise ValueError(f"thresholds must satisfy 0 < floor_sim < min_sim < 1, got {floor_sim}, {min_sim}")
    return floor_sim, min_sim


FLOOR_SIM, MIN_SIM = _load_thresholds()

_QWEN3_EMBED = re.compile(r"qwen3(?:[-_ ]?embedding)?[-_ ]?(\d+(?:\.\d+)?)b", re.I)


def corpus_model() -> str:
    """The model the stored clause vectors and pattern centroids were built with (set when rebuilding them)."""
    return os.getenv("PATTERN_EMBED_MODEL", "qwen3-0.6b")


def qwen3_embedding_size(name) -> str | None:
    match = _QWEN3_EMBED.search(str(name or ""))
    return match.group(1) if match else None


def corpus_compatible_model(name) -> bool:
    """Whether a query embedder's declared model shares the stored vectors' space.

    The centroids and clause vectors come from one Qwen3-Embedding size; a different size is a different space, so
    a cosine against it is meaningless. Only a declared Qwen3-Embedding of another size is rejected: other families
    and undeclared names (custom workers, test doubles) are not judged here."""
    size = qwen3_embedding_size(name)
    return size is None or size == qwen3_embedding_size(corpus_model())


def normalise(t: str) -> str:
    """Whitespace and quote style only (bake-off: Qwen3 is whitespace-sensitive, BGE-M3 is not)."""
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"')):
        t = t.replace(a, b)
    return re.sub(r"\s+", " ", t).strip()


def cluster(vecs: np.ndarray, threshold: float) -> np.ndarray:
    """Cluster ids (0..k-1, ordered by first appearance) for L2-normalised rows; cut at cosine distance `threshold`."""
    if len(vecs) < 2:
        return np.zeros(len(vecs), dtype=int)
    from sklearn.cluster import AgglomerativeClustering
    raw = AgglomerativeClustering(n_clusters=None, metric="cosine", linkage="average",
                                  distance_threshold=threshold).fit_predict(vecs)
    first = {c: i for i, c in enumerate(dict.fromkeys(raw))}
    return np.array([first[c] for c in raw])


def nearest(vec: np.ndarray, centroids: np.ndarray, min_sim: float = -1.0):
    """(index, cosine) of the closest centroid, or None below min_sim."""
    sims = centroids @ vec
    i = int(sims.argmax())
    return None if sims[i] < min_sim else (i, float(sims[i]))


# The seven types the demo UI and the type bake-offs show; the rebuild selects its pattern types with select_types().
DEMO_TYPES = ["Cap On Liability", "Uncapped Liability", "Termination For Convenience", "Non-Compete", "Exclusivity", "Liquidated Damages",
              "Change Of Control"]

DERIVED_US_SOURCE_KINDS = ("opinion_excerpt_extractor", "contract_litigation_research")
METADATA_TYPES = ("Document Name", "Parties", "Agreement Date", "Effective Date", "Expiration Date")


def us_source_kinds() -> tuple[str, ...]:
    """The allowlist of source kinds that may reach patterns and embeddings: the US loaders plus the US-derived kinds written by
    the opinion extractor and the litigation-research import. A kind in neither list is excluded, never assumed US."""
    from pipeline.ingest.load_all import US_SOURCES
    return (*US_SOURCES, *DERIVED_US_SOURCE_KINDS)


def select_types(conn, *, min_disputes: int, min_contracts: int) -> list[str]:
    """Clause types present on both sides of the graph, most two-sided first.

    A type qualifies with at least min_disputes disputes, and at least min_contracts full contracts, from allowlisted US source
    kinds (`us_source_kinds`); the disputes have a non-rejected attribution to a clause of the type and the contracts carry it. Document metadata types never qualify. The rank is the smaller
    of the two counts, so a type with 400 contracts and 2 disputes sorts below one with 40 of each; ties break by name."""
    rows = conn.execute(
        """WITH disputes AS (
             SELECT ci.clause_type, count(DISTINCT a.dispute_id) AS n
             FROM attribution a
             JOIN clause_instance ci ON ci.id = a.clause_instance_id
             JOIN dispute d ON d.id = a.dispute_id
             JOIN source s ON s.id = d.source_id
             WHERE a.role <> 'none' AND a.status <> 'rejected' AND s.kind = ANY(%(us_kinds)s) AND ci.clause_type IS NOT NULL
             GROUP BY ci.clause_type
           ), contracts AS (
             SELECT ci.clause_type, count(DISTINCT c.id) AS n
             FROM clause_instance ci
             JOIN contract c ON c.id = ci.contract_id
             JOIN source s ON s.id = c.source_id
             WHERE c.contract_origin = 'full_contract' AND NOT c.is_corpus AND s.kind = ANY(%(us_kinds)s) AND ci.clause_type IS NOT NULL
             GROUP BY ci.clause_type
           )
           SELECT d.clause_type FROM disputes d JOIN contracts c USING (clause_type)
           WHERE d.n >= %(min_disputes)s AND c.n >= %(min_contracts)s AND d.clause_type <> ALL(%(metadata)s)
           ORDER BY LEAST(d.n, c.n) DESC, d.clause_type""",
        {"us_kinds": list(us_source_kinds()), "min_disputes": min_disputes, "min_contracts": min_contracts,
         "metadata": list(METADATA_TYPES)}).fetchall()
    return [r[0] for r in rows]


def _embed_model(embedder) -> str:
    """The model name to record. An offline-only embedder (feature hashing) never writes to the database."""
    if getattr(embedder, "offline_only", False):
        raise ValueError(f"{type(embedder).__name__} is an offline test tool; it must not write vectors or patterns to the database")
    name = getattr(embedder, "name", None)
    if not isinstance(name, str) or not name:
        raise ValueError("embedder has no name to record as embed_model")
    return name


def build(conn, embedder, types: list[str], threshold: float, version: int, min_size: int = 3) -> dict:
    """Rebuilds the whole pattern set of `version` from `types`: one pattern per cluster with at least min_size members, smaller
    clusters stay unassigned (counted, not dropped). Everything of that version (patterns, members, estimates and denominators)
    is deleted first and saved flags are detached from it. Ids are then assigned from 1 in sorted clause_type order and, within
    a type, by each cluster's lowest clause id, so rebuilding the same graph reproduces the same ids. Clauses whose stored vector came from another embedder are
    re-embedded, so every pattern is built in one vector space."""
    model = _embed_model(embedder)
    register_vector(conn)
    conn.execute("UPDATE flag SET pattern_id = NULL, pattern_version = NULL, estimate_id = NULL WHERE pattern_version = %s", (version,))
    for table in ("estimate", "pattern_denominator", "clause_pattern_member"):
        conn.execute(f"DELETE FROM {table} WHERE pattern_version = %s", (version,))
    conn.execute("DELETE FROM clause_pattern WHERE version = %s", (version,))
    next_id = 1
    summary = {}
    for ctype in sorted(set(types)):
        todo = conn.execute("""SELECT id, text FROM clause_instance WHERE clause_type = %s AND text <> ''
                               AND (embedding IS NULL OR embed_model IS DISTINCT FROM %s) ORDER BY id""", (ctype, model)).fetchall()
        for i in range(0, len(todo), 256):
            chunk = todo[i:i + 256]
            vs = embedder.embed([normalise(t) for _, t in chunk])
            with conn.cursor() as cur:
                cur.executemany("UPDATE clause_instance SET embedding = %s, embed_model = %s WHERE id = %s",
                                [(v, model, cid) for (cid, _), v in zip(chunk, vs)])
        rows = conn.execute("""SELECT id, embedding FROM clause_instance
                               WHERE clause_type = %s AND embedding IS NOT NULL AND embed_model = %s ORDER BY id""", (ctype, model)).fetchall()
        ids, vecs = [r[0] for r in rows], np.array([np.asarray(getattr(r[1], "to_numpy", lambda: r[1])(), dtype=np.float32) for r in rows])
        labels, n_pat, unassigned = cluster(vecs, threshold), 0, 0
        for c in sorted(set(labels.tolist())):  # cluster ids are ordered by first appearance, i.e. by lowest clause id
            members = np.flatnonzero(labels == c)
            if len(members) < min_size:
                unassigned += len(members)
                continue
            cen = vecs[members].mean(0)
            cen /= np.linalg.norm(cen)
            n_pat += 1
            conn.execute("INSERT INTO clause_pattern (pattern_id, version, label, clause_type, centroid, embed_model) VALUES (%s,%s,%s,%s,%s,%s)",
                         (next_id, version, f"{ctype}: wording family {n_pat} ({len(members)} clauses)", ctype, cen, model))
            with conn.cursor() as cur:
                cur.executemany("INSERT INTO clause_pattern_member VALUES (%s,%s,%s,%s)",
                                [(ids[m], next_id, version, float(vecs[m] @ cen)) for m in members])
            next_id += 1
        summary[ctype] = {"clauses": len(ids), "patterns": n_pat, "unassigned": unassigned}
    return summary


_VECTOR_LOCK = threading.Lock()


def _ensure_vector(conn) -> None:
    # pgvector's type lookup opens a transaction, so register once; the check stays under the lock because the type shows up before its ndarray dumper does.
    with _VECTOR_LOCK:
        if conn.adapters.types.get("vector") is None:
            register_vector(conn)


def match(conn, vec: np.ndarray, version: int, min_sim: float = -1.0, clause_type: str | None = None) -> dict | None:
    """Closest pattern by centroid, with its most typical member clause as `exemplar`; None if below min_sim or no patterns."""
    _ensure_vector(conn)
    if clause_type:
        rows = conn.execute(
            """SELECT pattern_id, label, clause_type, 1 - (centroid <=> %s) FROM clause_pattern
               WHERE version = %s AND clause_type = %s ORDER BY centroid <=> %s LIMIT 2""",
            (vec, version, clause_type, vec),
        ).fetchall()
    else:
        rows = conn.execute(
            """SELECT pattern_id, label, clause_type, 1 - (centroid <=> %s) FROM clause_pattern
               WHERE version = %s ORDER BY centroid <=> %s LIMIT 2""",
            (vec, version, vec),
        ).fetchall()
    if not rows or rows[0][3] < min_sim:
        return None
    r = rows[0]
    margin = float(r[3] - rows[1][3]) if len(rows) > 1 else None
    ex = conn.execute("""SELECT c.text FROM clause_pattern_member m JOIN clause_instance c ON c.id = m.clause_instance_id
                         WHERE m.pattern_id = %s AND m.pattern_version = %s ORDER BY m.similarity DESC LIMIT 1""", (r[0], version)).fetchone()
    return {"pattern_id": r[0], "pattern_version": version, "label": r[1], "clause_type": r[2], "similarity": float(r[3]),
            "margin": round(margin, 3) if margin is not None else None,
            "exemplar": ex[0] if ex else None}


if __name__ == "__main__":
    from pipeline.db import connect
    from pipeline.models.embed_gateway import GatewayEmbedder

    ap = argparse.ArgumentParser()
    ap.add_argument("--types", help="comma-separated clause types; default: select_types(--min-disputes, --min-contracts)")
    ap.add_argument("--min-disputes", type=int, default=3)
    ap.add_argument("--min-contracts", type=int, default=5)
    ap.add_argument("--threshold", type=float, default=0.25)
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--min-size", type=int, default=3)
    a = ap.parse_args()
    with connect() as conn:
        types = a.types.split(",") if a.types else select_types(conn, min_disputes=a.min_disputes, min_contracts=a.min_contracts)
        for t, s in build(conn, GatewayEmbedder(conn), types, a.threshold, a.version, a.min_size).items():
            print(f"{t:30} {s}")
