"""Explain bake-off: Qwen3-1.7B (quote-only, verbatim-checked) vs the template, on real CUAD clause pairs.

Pairs: for each wording-family pattern, a member clause vs the pattern's exemplar (most central member). No gold exists for
explanation quality, so this reports mechanical checks (valid JSON, every quote verbatim, fallback rate, time) and writes a
side-by-side sample for a human to judge: derived/bakeoff/explain-handcheck.md (not gold).
CLI: .venv/Scripts/python -I -m pipeline.models.bakeoff_explain --n 60
"""
from __future__ import annotations

import argparse
import json
import time

from pipeline import config
from pipeline.models.explain import LocalExplainer, TemplateExplainer

OUT = config.DATA_DIR / "derived" / "bakeoff"


def pairs(conn, n: int, version: int = 1) -> list[tuple[str, str, str]]:
    return conn.execute("""SELECT p.label, mem.text, ex.text FROM clause_pattern p
        CROSS JOIN LATERAL (SELECT c.text FROM clause_pattern_member m JOIN clause_instance c ON c.id = m.clause_instance_id
                            WHERE m.pattern_id = p.pattern_id AND m.pattern_version = p.version ORDER BY m.similarity DESC LIMIT 1) ex
        CROSS JOIN LATERAL (SELECT c.text FROM clause_pattern_member m JOIN clause_instance c ON c.id = m.clause_instance_id
                            WHERE m.pattern_id = p.pattern_id AND m.pattern_version = p.version ORDER BY m.similarity ASC LIMIT 1) mem
        WHERE p.version = %s AND mem.text <> ex.text AND length(mem.text) < 1500 AND length(ex.text) < 1500
        ORDER BY p.pattern_id LIMIT %s""", (version, n)).fetchall()


def main():
    from pipeline.db import connect
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=60)
    a = ap.parse_args()
    with connect() as conn:
        ps = pairs(conn, a.n)
    loc, rows, t0 = LocalExplainer(), [], time.time()
    loc.explain("warm up clause", "warm up baseline")
    t0 = time.time()
    for label, clause, base in ps:
        rows.append((label, clause, base, loc.explain(clause, base), TemplateExplainer().explain(clause, base)))
    secs = (time.time() - t0) / max(len(ps), 1)
    n = len(rows)
    fb = [r[3].get("fallback_reason") for r in rows]
    res = {"pairs": n, "local_answered": sum(f is None for f in fb), "fallback_invalid_json": sum(f == "invalid JSON" for f in fb),
           "fallback_bad_quote": sum(bool(f) and f.startswith("quote not in source") for f in fb),
           "fallback_no_quotes": sum(f == "no quotes" for f in fb), "seconds_per_pair": round(secs, 2)}
    (OUT / "explain-qwen3-1.7b.json").write_text(json.dumps(res, indent=1), "utf-8")
    md = ["# Explanation hand-check sample (NOT gold)\n", "Member clause vs its pattern exemplar. Judge: is the local text right and useful?\n"]
    for label, clause, base, l, t in rows[:15]:
        md += [f"## {label}\n", f"**Baseline (exemplar):** {base[:600]}\n", f"**Clause:** {clause[:600]}\n",
               f"**Qwen3-1.7B ({l['backend']}{', ' + l['fallback_reason'] if l.get('fallback_reason') else ''}):** {l['text']}\n",
               f"**Template:** {t['text'][:400]}\n"]
    (OUT / "explain-handcheck.md").write_text("\n".join(md), "utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
