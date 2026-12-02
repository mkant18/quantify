"""Flag explanation text: LLM, or a deterministic word-diff template so the demo runs keyless."""
from __future__ import annotations

import difflib

from pipeline.models.interfaces import llm_json, require_key


def word_diff(clause: str, baseline: str) -> list[tuple[str, str, str]]:
    a, b = baseline.split(), clause.split()
    return [(op, " ".join(a[i1:i2]), " ".join(b[j1:j2]))
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op != "equal"]


class TemplateExplainer:
    def explain(self, clause, baseline):
        d = word_diff(clause, baseline)
        if not d:
            return {"text": "Matches the baseline wording.", "backend": "template"}
        parts = [{"replace": f'"{o}" became "{n}"', "delete": f'"{o}" was removed', "insert": f'"{n}" was added'}[op] for op, o, n in d[:5]]
        more = f" (+{len(d) - 5} more changes)" if len(d) > 5 else ""
        return {"text": "Differs from the baseline: " + "; ".join(parts) + more + ".", "backend": "template"}


class LLMExplainer:
    def __init__(self, provider: str):
        require_key(provider)
        self.provider = provider

    def explain(self, clause, baseline):
        r = llm_json(self.provider, "Explain in two plain sentences how the clause departs from the baseline. Use only the given text.",
                     f'Baseline:\n{baseline}\n\nClause:\n{clause}\nJSON: {{"text": "<explanation>"}}')
        return {"text": r["text"], "backend": self.provider}
