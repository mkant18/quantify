"""Dispute-to-clause link proposals (doc 10, job 2): retrieval finds candidates, a System One model judges, a lawyer confirms.

1. Cut the decision text into overlapping windows; each window is a verbatim span (start, end) of decision_text.
2. Embed windows; nearest clause pattern per window (centroids from clause_pattern); keep the `top` most similar windows.
3. Ask the model, per candidate: does the dispute turn on a clause like the pattern's exemplar (noul), and what role (choice).
4. Write an `attribution` row (judge_type 'model', status 'proposed') when the noul clears min_noul. Nothing is approved here.
CLI: doppler run -p quantify -c dev -- .venv/Scripts/python -I -m pipeline.link.propose --backend jev --forum ASBCA --limit 50
"""
from __future__ import annotations

import argparse

import numpy as np
from pgvector.psycopg import register_vector

from pipeline.link.patterns import normalise
from pipeline.link.provenance_bridge import domain_compatible, domain_of

ROLES = {"primary": "The dispute turns mainly on this clause (its meaning or application decides the outcome).",
         "contributing": "The clause matters to the outcome but is not the main issue.",
         "mentioned": "The clause is quoted or mentioned but does not affect the outcome.",
         "none": "The excerpt is not about this kind of clause."}


def windows(text: str, size: int = 1200, stride: int = 800) -> list[tuple[int, int, str]]:
    """Overlapping (start, end, text[start:end]) windows that cover the whole text."""
    starts = list(range(0, max(len(text) - size, 0) + 1, stride))
    if starts[-1] + size < len(text):
        starts.append(len(text) - size)
    return [(s, min(s + size, len(text)), text[s:s + size]) for s in starts]


def _patterns(conn, version):
    register_vector(conn)
    rows = conn.execute("""SELECT p.pattern_id, p.centroid, p.clause_type,
                             (SELECT m.clause_instance_id FROM clause_pattern_member m WHERE m.pattern_id = p.pattern_id
                              AND m.pattern_version = p.version ORDER BY m.similarity DESC LIMIT 1)
                           FROM clause_pattern p WHERE p.version = %s ORDER BY p.pattern_id""", (version,)).fetchall()
    cen = np.array([np.asarray(getattr(r[1], "to_numpy", lambda: r[1])(), dtype=np.float32) for r in rows])
    return rows, cen


def propose(conn, client, embedder, dispute_ids: list[int], version: int, top: int = 3, min_sim: float = 0.5,
            min_noul: float = 0.5, size: int = 1200, stride: int = 800) -> int:
    pats, cen = _patterns(conn, version)
    ex_text = dict(conn.execute("SELECT id, text FROM clause_instance WHERE id = ANY(%s)", ([p[3] for p in pats],)).fetchall())
    # Domain of each pattern = its exemplar clause's contract source; a pattern with no known domain is never proposed.
    pat_domain = {i: domain_of(None, k) for i, k in conn.execute(
        """SELECT ci.id, s.kind FROM clause_instance ci JOIN contract ct ON ct.id = ci.contract_id
           JOIN source s ON s.id = ct.source_id WHERE ci.id = ANY(%s)""", ([p[3] for p in pats],)).fetchall()}
    n = 0
    for did in dispute_ids:
        row = conn.execute("""SELECT d.decision_text, d.forum, s.kind FROM dispute d LEFT JOIN source s ON s.id = d.source_id
                              WHERE d.id = %s""", (did,)).fetchone()
        text = row[0] or ""
        dispute_domain = domain_of(row[1], row[2])
        # Commercial clauses never link to federal-procurement disputes and vice versa (unknown fails closed).
        ok = [i for i, p in enumerate(pats) if domain_compatible(dispute_domain, pat_domain.get(p[3], "unknown"))]
        ws = windows(text, size, stride) if text.strip() and ok else []
        if not ws:
            continue
        sims = np.full((len(ws), len(pats)), -np.inf, dtype=np.float32)
        sims[:, ok] = embedder.embed([normalise(w[2]) for w in ws]) @ cen[ok].T  # only domain-compatible patterns compete
        best = sims.argmax(1)
        order = [i for i in np.argsort(-sims.max(1)) if sims[i, best[i]] >= min_sim]
        seen = set()
        for i in order:
            p = pats[best[i]]
            if p[2] in seen:  # one proposal per clause type per dispute: its best window
                continue
            seen.add(p[2])
            if len(seen) > top:
                break
            s, e, w = ws[i]
            a = client.ask({"dispute_excerpt": w, "clause": ex_text[p[3]], "clause_type": p[2]}, {
                "turns_on": {"type": "noul", "instructions": "Does the dispute described in `dispute_excerpt` turn on a contract "
                             "clause like `clause` (a " + p[2] + " clause), meaning its wording or application is at issue?"},
                "role": {"type": "choice", "instructions": "What role does a clause like `clause` play in the dispute in "
                         "`dispute_excerpt`?", "criteria": ROLES}})
            pr = float(a["turns_on"]["noul"])
            if pr < min_noul or a["role"]["choice"] == "none":
                continue
            cur = conn.execute(
                """INSERT INTO attribution (dispute_id, clause_instance_id, role, judge_type, evidence_grade,
                   evidence_text, evidence_start, evidence_end, confidence, created_by, status)
                   VALUES (%s,%s,%s,'model','model_inferred',%s,%s,%s,%s,%s,'proposed')
                   ON CONFLICT (dispute_id, clause_instance_id, role, created_by, COALESCE(evidence_start, -1), COALESCE(evidence_end, -1))
                   DO NOTHING""",
                (did, p[3], a["role"]["choice"], w, s, e, pr, client.name),
            )
            n += cur.rowcount
    return n


if __name__ == "__main__":
    from pipeline.db import connect
    from pipeline.models.embed import get_embedder
    from pipeline.models.systemone import get_client

    ap = argparse.ArgumentParser()
    ap.add_argument("--backend", default="jev", help="jev | laya | scaledown-classify")
    ap.add_argument("--forum", default="ASBCA", help="dispute.forum prefix, e.g. ASBCA, CBCA, CL:")
    ap.add_argument("--limit", type=int, default=50)
    ap.add_argument("--version", type=int, default=1)
    ap.add_argument("--top", type=int, default=3)
    a = ap.parse_args()
    client, emb = get_client(a.backend), get_embedder("qwen3-0.6b")
    with connect() as conn:
        ids = [r[0] for r in conn.execute("""SELECT id FROM dispute WHERE forum LIKE %s AND decision_text IS NOT NULL
                                             ORDER BY id LIMIT %s""", (a.forum + "%", a.limit)).fetchall()]
        print(f"proposed {propose(conn, client, emb, ids, a.version, a.top)} links from {len(ids)} disputes; usage {client.usage}")
