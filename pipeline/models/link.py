"""Dispute-to-clause linking. A link needs a quoted span that appears verbatim in the source; otherwise linked is forced False."""
from __future__ import annotations

import re

from pipeline.models.interfaces import llm_json, require_key, span_verbatim


def _finish(r: dict, dispute: str, clause: str, backend: str) -> dict:
    ev, cl = r.get("evidence_span") or "", r.get("clause_span") or ""
    ok_ev, ok_cl = span_verbatim(ev, dispute), span_verbatim(cl, clause)
    return {"linked": bool(r.get("linked")) and ok_ev and ok_cl, "evidence_span": ev, "clause_span": cl,
            "span_verbatim": ok_ev, "clause_span_verbatim": ok_cl, "rationale": r.get("rationale", ""), "backend": backend}


class LLMLinker:
    def __init__(self, provider: str):
        require_key(provider)
        self.provider = provider

    def link(self, dispute, clause):
        r = llm_json(self.provider, "Decide whether the dispute turns on the clause. Quote spans exactly; never paraphrase them.",
                     f'Dispute:\n{dispute}\n\nClause:\n{clause}\nJSON: {{"linked": bool, "evidence_span": "<exact quote from the dispute>", '
                     '"clause_span": "<exact quote from the clause>", "rationale": "<one sentence>"}')
        return _finish(r, dispute, clause, self.provider)


def _sents(t):
    return [s.strip() for s in re.split(r"(?<=[.;])\s+", t) if len(s.split()) > 3]


class TemplateLinker:
    """Keyless: pick the dispute and clause sentences with the most shared words. A proposal for the lawyer, never a verdict."""

    def link(self, dispute, clause, min_shared=4):
        w = lambda s: set(re.findall(r"[a-z]{4,}", s.lower()))
        best = max(((len(w(d) & w(c)), d, c) for d in _sents(dispute) for c in _sents(clause)), default=(0, "", ""))
        n, d, c = best
        return _finish({"linked": n >= min_shared, "evidence_span": d, "clause_span": c,
                        "rationale": f"Template match: {n} shared content words (no model used)."}, dispute, clause, "template")
