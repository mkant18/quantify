"""Wording-family patterns inside each clause type (doc 11: agglomerative, cosine, average linkage, fixed cut).

build():  embed clauses that lack an embedding, cluster per type, write clause_pattern + clause_pattern_member.
match():  nearest pattern centroid for a draft clause (pgvector), with an abstain threshold.
CLI:      .venv/Scripts/python -I -m pipeline.link.patterns --types "Cap On Liability,..." --threshold 0.25 --version 1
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


def build(conn, embedder, types: list[str], threshold: float, version: int, min_size: int = 3) -> dict:
    """Writes one pattern per cluster with at least min_size members. Smaller clusters stay unassigned (counted, not dropped)."""
    register_vector(conn)
    # Only the requested types are rebuilt, so adding a type leaves other families (and their estimate rows) alone.
    conn.execute("""DELETE FROM clause_pattern_member WHERE pattern_version = %s AND pattern_id IN
                    (SELECT pattern_id FROM clause_pattern WHERE version = %s AND clause_type = ANY(%s))""", (version, version, types))
    conn.execute("DELETE FROM clause_pattern WHERE version = %s AND clause_type = ANY(%s)", (version, types))
    next_id = conn.execute("SELECT coalesce(max(pattern_id), 0) + 1 FROM clause_pattern").fetchone()[0]
    summary = {}
    for ctype in types:
        todo = conn.execute("SELECT id, text FROM clause_instance WHERE clause_type = %s AND embedding IS NULL AND text <> ''",
                            (ctype,)).fetchall()
        for i in range(0, len(todo), 256):
            chunk = todo[i:i + 256]
            vs = embedder.embed([normalise(t) for _, t in chunk])
            with conn.cursor() as cur:
                cur.executemany("UPDATE clause_instance SET embedding = %s WHERE id = %s", [(v, cid) for (cid, _), v in zip(chunk, vs)])
        rows = conn.execute("SELECT id, embedding FROM clause_instance WHERE clause_type = %s AND embedding IS NOT NULL ORDER BY id",
                            (ctype,)).fetchall()
        ids, vecs = [r[0] for r in rows], np.array([np.asarray(getattr(r[1], "to_numpy", lambda: r[1])(), dtype=np.float32) for r in rows])
        labels, n_pat, unassigned = cluster(vecs, threshold), 0, 0
        for c in sorted(set(labels.tolist())):
            members = np.flatnonzero(labels == c)
            if len(members) < min_size:
                unassigned += len(members)
                continue
            cen = vecs[members].mean(0)
            cen /= np.linalg.norm(cen)
            n_pat += 1
            conn.execute("INSERT INTO clause_pattern (pattern_id, version, label, clause_type, centroid) VALUES (%s,%s,%s,%s,%s)",
                         (next_id, version, f"{ctype}: wording family {n_pat} ({len(members)} clauses)", ctype, cen))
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


DEMO_TYPES = ["Cap On Liability", "Uncapped Liability", "Termination For Convenience", "Non-Compete", "Exclusivity", "Liquidated Damages",
              "Change Of Control"]

if __name__ == "__main__":
    from pipeline.db import connect
    from pipeline.models.embed import get_embedder

    ap = argparse.ArgumentParser()
    ap.add_argument("--types", default=",".join(DEMO_TYPES))
    ap.add_argument("--threshold", type=float, default=0.25)
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--min-size", type=int, default=3)
    ap.add_argument("--embedder", default="qwen3-0.6b")
    a = ap.parse_args()
    with connect() as conn:
        for t, s in build(conn, get_embedder(a.embedder), a.types.split(","), a.threshold, a.version, a.min_size).items():
            print(f"{t:30} {s}")
