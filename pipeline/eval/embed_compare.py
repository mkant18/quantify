"""Two embedders, one clause set, side by side.

The lawyer-labelled same-pattern pairs that would settle "which embedder groups wording the way a lawyer would"
do not exist (docs/setup/bakeoff-results.md), so this reports structure and agreement, not accuracy: family
counts, unassigned rates, ARI between the two clusterings, cross-model family Jaccard, held-out nearest-family
separation, and a per-clause side-by-side sample for human review.

The left side can read the stored `clause_instance.embedding` values ("stored") instead of re-embedding, which is
the exact hosted 0.6B space production uses; the right side then pays only for its own embeddings.

CLI:
  python -m pipeline.eval.embed_compare --left stored --right openrouter \
      --types "Cap On Liability,Uncapped Liability,Termination For Convenience,Non-Compete,Exclusivity,Liquidated Damages" \
      --out data/derived/embed-compare.json
"""
from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from pipeline.link import patterns

DEMO_TYPES = ["Cap On Liability", "Uncapped Liability", "Termination For Convenience", "Non-Compete",
              "Exclusivity", "Liquidated Damages"]


def unit(v) -> np.ndarray:
    v = np.asarray(v, dtype=np.float32)
    return v / np.clip(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12, None)


def load_clauses_jsonl(path) -> list[dict]:
    rows = []
    for line in Path(path).read_text("utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        rows.append({"id": r["id"], "clause_type": r["clause_type"], "text": r["text"],
                     "embedding": None if r.get("embedding") is None else unit(r["embedding"])})
    return rows


def load_clauses_db(types) -> list[dict]:
    from pipeline.db import connect
    with connect() as conn:
        rows = conn.execute("""SELECT id, clause_type, text, embedding FROM clause_instance
                               WHERE clause_type = ANY(%s) AND text <> '' ORDER BY id""", (types,)).fetchall()
    return [{"id": r[0], "clause_type": r[1], "text": r[2],
             "embedding": None if r[3] is None else unit(getattr(r[3], "to_numpy", lambda: r[3])())}
            for r in rows]


def embed_rows(embedder, rows, batch: int = 256) -> np.ndarray:
    chunks = []
    for i in range(0, len(rows), batch):
        chunks.append(unit(embedder.embed([patterns.normalise(r["text"]) for r in rows[i:i + batch]])))
    return np.concatenate(chunks, 0) if chunks else np.zeros((0, 0), dtype=np.float32)


def stored_vectors(rows) -> np.ndarray:
    if any(r["embedding"] is None for r in rows):
        raise ValueError("stored side needs an embedding on every row")
    return unit(np.stack([r["embedding"] for r in rows]))


def vectors_from_jsonl(path, rows) -> np.ndarray:
    by_id = {}
    for line in Path(path).read_text("utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            by_id[str(r["id"])] = unit(r["embedding"])
    missing = [r["id"] for r in rows if str(r["id"]) not in by_id]
    if missing:
        raise ValueError(f"{len(missing)} clauses have no vector in {path}")
    return unit(np.stack([by_id[str(r["id"])] for r in rows]))


def heldout_indices(rows, fraction: float) -> list[int]:
    """Deterministic by text, so both sides hold out exactly the same clauses."""
    if not 0 <= fraction < 1:
        raise ValueError("holdout fraction must be in [0, 1)")
    cut = int(fraction * 10_000)
    return [i for i, r in enumerate(rows)
            if int(hashlib.sha256(r["text"].encode("utf-8")).hexdigest(), 16) % 10_000 < cut]


@dataclass
class Side:
    name: str
    labels: np.ndarray  # family index per row, -1 for unassigned or held out
    families: list[dict]
    unassigned: int
    vectors: np.ndarray


def build_side(name, rows, vectors, train: list[int], threshold: float, min_size: int) -> Side:
    labels = np.full(len(rows), -1, dtype=int)
    families: list[dict] = []
    unassigned = 0
    for clause_type in sorted({rows[i]["clause_type"] for i in train}):
        members = [i for i in train if rows[i]["clause_type"] == clause_type]
        local = patterns.cluster(vectors[members], threshold)
        for cluster in sorted(set(local.tolist())):
            picked = [members[j] for j in np.flatnonzero(local == cluster)]
            if len(picked) < min_size:
                unassigned += len(picked)
                continue
            centroid = unit(vectors[picked].mean(0))
            same_type = sum(f["clause_type"] == clause_type for f in families) + 1
            exemplar = max(picked, key=lambda m: float(centroid @ vectors[m]))
            families.append({"clause_type": clause_type,
                             "label": f"{clause_type}: family {same_type} ({len(picked)} clauses)",
                             "members": picked, "centroid": centroid,
                             "exemplar": rows[exemplar]["text"][:160]})
            labels[picked] = len(families) - 1
    return Side(name, labels, families, unassigned, vectors)


def nearest(side: Side, vec, clause_type: str):
    """(family, similarity, margin to the same-type runner-up) for one query, or (None, best, None)."""
    candidates = [f for f in side.families if f["clause_type"] == clause_type]
    if not candidates:
        return None, None, None
    sims = np.array([float(f["centroid"] @ vec) for f in candidates])
    order = np.argsort(-sims)
    margin = float(sims[order[0]] - sims[order[1]]) if len(order) > 1 else None
    return candidates[order[0]], float(sims[order[0]]), margin


def jaccard(a, b) -> float:
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a or b else 0.0


def _for_ari(labels, indices) -> list[int]:
    """-1 means unassigned; give each one its own label so ARI does not merge every unassigned clause."""
    out, extra = [], -1
    for i in indices:
        if labels[i] >= 0:
            out.append(int(labels[i]))
        else:
            out.append(extra)
            extra -= 1
    return out


def ari(left_labels, right_labels, indices) -> float:
    from sklearn.metrics import adjusted_rand_score
    return float(adjusted_rand_score(_for_ari(left_labels, indices), _for_ari(right_labels, indices)))


def _summary(values):
    if not values:
        return {"n": 0, "median": None, "mean": None}
    return {"n": len(values), "median": float(np.median(values)), "mean": float(np.mean(values))}


def compare(left: Side, right: Side, rows, holdout: list[int], *, floor: float, typical: float,
            sample: int = 10) -> dict:
    train = [i for i in range(len(rows)) if i not in set(holdout)]
    report = {
        "corpus": {"clauses": len(train), "holdout": len(holdout)},
        "caveat": ("No lawyer same-pattern labels exist, so these are structure, agreement and separation "
                   "metrics, not accuracy. The sample is for human review."),
        "sides": {},
        "ari": {"overall": ari(left.labels, right.labels, train),
                "by_type": {t: ari(left.labels, right.labels, [i for i in train if rows[i]["clause_type"] == t])
                            for t in sorted({rows[i]["clause_type"] for i in train})}},
        "family_overlap": {},
        "heldout": {},
        "sample": [],
    }
    for side in (left, right):
        sizes = [len(f["members"]) for f in side.families]
        report["sides"][side.name] = {
            "families": len(side.families), "unassigned": side.unassigned,
            "median_family_size": float(np.median(sizes)) if sizes else None,
            "singleton_families": sum(n == 1 for n in sizes),
        }
    for a, b, key in ((left, right, "left_to_right"), (right, left, "right_to_left")):
        best = []
        for fam in a.families:
            same_type = [other for other in b.families if other["clause_type"] == fam["clause_type"]]
            best.append(max((jaccard(fam["members"], other["members"]) for other in same_type), default=0.0))
        report["family_overlap"][key] = {"matched": len(best), **_summary(best)}
    held = {}
    for side in (left, right):
        sims, margins, covered, unusual = [], [], 0, 0
        for i in holdout:
            fam, sim, margin = nearest(side, side.vectors[i], rows[i]["clause_type"])
            if sim is None:
                continue
            sims.append(sim)
            if margin is not None:
                margins.append(margin)
            covered += sim >= floor
            unusual += sim < typical
        held[side.name] = {"clauses": len(holdout), "coverage_at_floor": covered,
                           "below_typical": unusual, "similarity": _summary(sims), "margin": _summary(margins)}
    agreement, both = [], 0
    for i in holdout:
        fa, _, _ = nearest(left, left.vectors[i], rows[i]["clause_type"])
        fb, _, _ = nearest(right, right.vectors[i], rows[i]["clause_type"])
        if fa and fb:
            both += 1
            agreement.append(jaccard(fa["members"], fb["members"]))
    held["agreement"] = {"clauses_with_both": both, "chosen_family_jaccard": _summary(agreement)}
    report["heldout"] = held
    for i in holdout[:sample]:
        row = rows[i]
        entry = {"id": row["id"], "clause_type": row["clause_type"], "text": row["text"][:160]}
        for side in (left, right):
            fam, sim, margin = nearest(side, side.vectors[i], row["clause_type"])
            entry[side.name] = {"family": fam["label"] if fam else None,
                                "similarity": None if sim is None else round(sim, 4),
                                "margin": None if margin is None else round(margin, 4),
                                "exemplar": (fam["exemplar"] if fam else None)}
        report["sample"].append(entry)
    return report


def markdown(report: dict) -> str:
    sides = report["sides"]
    names = list(sides)
    lines = ["# Embedder comparison", "", report["caveat"], "",
             "| | " + " | ".join(names) + " |", "|---|" + "---|" * len(names)]
    for key in ("families", "unassigned", "median_family_size", "singleton_families"):
        lines.append(f"| {key} | " + " | ".join(str(sides[n][key]) for n in names) + " |")
    lines += ["", f"ARI overall: {report['ari']['overall']:.3f}", ""]
    for side, data in report["heldout"].items():
        if side == "agreement":
            continue
        lines.append(f"- {side}: coverage {data['coverage_at_floor']}/{data['clauses']}, "
                     f"median similarity {data['similarity']['median']}, "
                     f"median margin {data['margin']['median']}")
    lines += ["", "| clause | type | " + " | ".join(names) + " |",
              "|---|---|" + "---|" * len(names)]
    for row in report["sample"]:
        cells = []
        for name in names:
            hit = row[name]
            cells.append(f"{hit['family']} ({hit['similarity']}, margin {hit['margin']})" if hit["family"] else "abstain")
        lines.append(f"| {row['text'][:60]} | {row['clause_type']} | " + " | ".join(cells) + " |")
    if report.get("queries"):
        lines += ["", "## Queries", "", "| clause | type | " + " | ".join(names) + " |",
                  "|---|---|" + "---|" * len(names)]
        for row in report["queries"]:
            cells = [f"{row[n]['family']} ({row[n]['similarity']}, margin {row[n]['margin']})"
                     if row[n]["family"] else "abstain" for n in names]
            lines.append(f"| {row['text'][:60]} | {row['clause_type']} | " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def run(left_embedder, right_embedder, rows, *, threshold=0.45, min_size=3, holdout=0.2, floor=None,
        typical=None, sample=10, left_vectors=None, right_vectors=None, queries=None,
        left_query_vectors=None, right_query_vectors=None) -> dict:
    if not rows:
        raise ValueError("no clauses to compare")
    left_vecs = unit(left_vectors) if left_vectors is not None else embed_rows(left_embedder, rows)
    right_vecs = unit(right_vectors) if right_vectors is not None else embed_rows(right_embedder, rows)
    if left_vecs.shape[0] != len(rows) or right_vecs.shape[0] != len(rows):
        raise ValueError("every clause needs one vector on each side")
    if left_vecs.shape[1] != right_vecs.shape[1]:
        raise ValueError(f"the two sides have different dimensions ({left_vecs.shape[1]} vs {right_vecs.shape[1]})")
    held = heldout_indices(rows, holdout)
    train = [i for i in range(len(rows)) if i not in set(held)]
    if not train:
        raise ValueError("holdout fraction leaves no corpus")
    left_name = str(getattr(left_embedder, "name", "left") or "left")
    right_name = str(getattr(right_embedder, "name", "right") or "right")
    if left_name == right_name:  # same class on both sides: keep the report keys distinct
        left_name, right_name = f"{left_name}_left", f"{right_name}_right"
    left = build_side(left_name, rows, left_vecs, train, threshold, min_size)
    right = build_side(right_name, rows, right_vecs, train, threshold, min_size)
    report = compare(left, right, rows, held, floor=patterns.FLOOR_SIM if floor is None else floor,
                     typical=patterns.MIN_SIM if typical is None else typical, sample=sample)
    if queries:
        lq = unit(left_query_vectors) if left_query_vectors is not None else embed_rows(left_embedder, queries)
        rq = unit(right_query_vectors) if right_query_vectors is not None else embed_rows(right_embedder, queries)
        report["queries"] = []
        for i, query in enumerate(queries):
            entry = {"text": query["text"][:160], "clause_type": query["clause_type"]}
            for side, vec in ((left, lq[i]), (right, rq[i])):
                fam, sim, margin = nearest(side, vec, query["clause_type"])
                entry[side.name] = {"family": fam["label"] if fam else None,
                                    "similarity": None if sim is None else round(sim, 4),
                                    "margin": None if margin is None else round(margin, 4),
                                    "exemplar": fam["exemplar"] if fam else None}
            report["queries"].append(entry)
    return report


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--left", default="stored", help="embedder name, or 'stored' for clause_instance.embedding")
    ap.add_argument("--right", default="openrouter", help="embedder name, or 'stored'")
    ap.add_argument("--clauses", help="JSONL rows {id, clause_type, text, embedding?}; default reads the DB")
    ap.add_argument("--left-vectors", help="JSONL {id, embedding} for the left side (skips embedding it)")
    ap.add_argument("--right-vectors", help="JSONL {id, embedding} for the right side")
    ap.add_argument("--types", default=",".join(DEMO_TYPES))
    ap.add_argument("--threshold", type=float, default=0.45)
    ap.add_argument("--min-size", type=int, default=3)
    ap.add_argument("--holdout", type=float, default=0.2)
    ap.add_argument("--floor", type=float, default=None)
    ap.add_argument("--typical", type=float, default=None)
    ap.add_argument("--sample", type=int, default=10)
    ap.add_argument("--queries", help="JSONL {text, clause_type} to compare against both corpora")
    ap.add_argument("--out", help="write the JSON report here")
    args = ap.parse_args(argv)
    types = [t.strip() for t in args.types.split(",") if t.strip()]
    rows = load_clauses_jsonl(args.clauses) if args.clauses else load_clauses_db(types)
    if args.clauses is None:
        rows = [r for r in rows if r["clause_type"] in types]
    if "stored" in (args.left, args.right):  # both sides must score the same clauses
        rows = [r for r in rows if r["embedding"] is not None]
        if not rows:
            raise SystemExit("the stored side needs clause_instance.embedding values")
    from pipeline.models.embed import get_embedder

    def side(name, vectors_path):
        if vectors_path:
            return type("Vectors", (), {"name": name})(), vectors_from_jsonl(vectors_path, rows)
        if name == "stored":
            return type("Stored", (), {"name": "stored"})(), stored_vectors(rows)
        emb = get_embedder(name)
        return emb, None

    left_emb, left_vecs = side(args.left, args.left_vectors)
    right_emb, right_vecs = side(args.right, args.right_vectors)
    queries = None
    if args.queries:
        if args.left == "stored" or args.right == "stored":
            raise SystemExit("--queries needs a live embedder on both sides (stored has no query vectors)")
        queries = load_clauses_jsonl(args.queries)
    report = run(left_emb, right_emb, rows, threshold=args.threshold, min_size=args.min_size,
                 holdout=args.holdout, floor=args.floor, typical=args.typical, sample=args.sample,
                 left_vectors=left_vecs, right_vectors=right_vecs, queries=queries)
    text = markdown(report)
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(report, indent=1, default=float), "utf-8")
        print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
