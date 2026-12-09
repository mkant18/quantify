"""Analogy probe: how the live matcher treats the clauses the litigation research reviewed.

Counts only, never rates: 20 links and 6 rejected clause ids cannot support accuracy figures.
Run on Postgres with no provider keys: python -m pipeline.link.analogy_probe
"""
from __future__ import annotations

import json

from pipeline import config

PKG = config.REPO_ROOT / "docs/research/litigation-2026-12-03/analogous"


def load(pkg=PKG) -> tuple[list[dict], list[int]]:
    read = lambda name: json.loads((pkg / name).read_text(encoding="utf-8"))
    published = {v["case_key"] for v in read("verified-matches.json") if v["disposition"] == "publish"}
    links = [l for c in read("curated-cases.json") if c["case_key"] in published for l in c["links"]]
    rejected = sorted({i for r in read("rejected-links.json") for i in (r.get("clause_ids") or [r["clause_id"]])})
    return links, rejected


def run_probe(repo, links: list[dict], rejected_texts: dict[int, str | None]) -> dict:
    if repo.name != "postgres":  # the in-memory fallback is a failed run, not a pass
        raise SystemExit(f"analogy probe needs Postgres, got repo={repo.name!r}")
    handled = {p["clause_type"] for p in repo.patterns()}
    out = dict.fromkeys(("links_in_handled_types", "links_matched", "links_type_agree", "links_abstained",
                         "rejected_text_found", "rejected_matched", "rejected_abstained", "null_similarity"), 0)
    for link in links:
        m = repo.match(link["clause_quote"])
        out["links_in_handled_types"] += link["clause_type"] in handled
        out["links_matched" if m else "links_abstained"] += 1
        out["links_type_agree"] += bool(m) and m["clause_type"] == link["clause_type"]
        out["null_similarity"] += bool(m) and m.get("similarity") is None  # null means the keyword fallback ran
    for text in rejected_texts.values():
        if text:
            m = repo.match(text)
            out["rejected_text_found"] += 1
            out["rejected_matched" if m else "rejected_abstained"] += 1
            out["null_similarity"] += bool(m) and m.get("similarity") is None
    return {"repo": repo.name, "links_total": len(links), "rejected_total": len(rejected_texts),
            "handled_types": len(handled), **out}


if __name__ == "__main__":
    from api.repo import get_repo

    repo, (links, rejected) = get_repo(), load()
    rows = dict(repo.conn.execute("SELECT id, text FROM clause_instance WHERE id = ANY(%s)", (rejected,)).fetchall()) \
        if repo.name == "postgres" else {}
    print(json.dumps(run_probe(repo, links, {i: rows.get(i) for i in rejected}), indent=2))
