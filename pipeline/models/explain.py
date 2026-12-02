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


class LocalExplainer:
    """Small local instruct model (Qwen3-1.7B, Apache-2.0, thinking off), quote-only. Every quote must appear verbatim in the
    clause or the baseline; otherwise, or on invalid JSON, the deterministic template answers and the reason is returned."""
    REPO = "Qwen/Qwen3-1.7B"
    PROMPT = ("Compare a contract clause with the usual wording (baseline). In at most two plain sentences, say how the clause "
              "departs from the baseline. Quote the exact words that differ, copied character for character.\n\n"
              "Baseline:\n{baseline}\n\nClause:\n{clause}\n\n"
              'Reply with JSON only: {{"text": "<explanation>", "quotes": ["<exact words from the clause or baseline>", ...]}}')

    def __init__(self, generate=None):
        self._gen = generate

    def _generate(self, prompt: str) -> str:
        if self._gen is None:
            self._gen = _qwen_generate(self.REPO)
        return self._gen(prompt)

    def explain(self, clause, baseline):
        import json
        import re
        from pipeline.models.interfaces import span_verbatim
        raw = self._generate(self.PROMPT.format(clause=clause, baseline=baseline))
        m = re.search(r"\{.*\}", raw, re.S)
        try:
            r = json.loads(m.group(0) if m else raw)
            text, quotes = str(r["text"]), [str(q) for q in r.get("quotes") or []]
        except (ValueError, KeyError, TypeError):
            return {**TemplateExplainer().explain(clause, baseline), "fallback_reason": "invalid JSON"}
        bad = [q for q in quotes if not (span_verbatim(q, clause) or span_verbatim(q, baseline))]
        if bad or not quotes:
            why = f"quote not in source: {bad[0]!r}" if bad else "no quotes"
            return {**TemplateExplainer().explain(clause, baseline), "fallback_reason": why}
        return {"text": text, "quotes": quotes, "backend": "local:qwen3-1.7b"}


def _qwen_generate(repo: str):
    """Greedy, thinking disabled, weights from HF_HOME only."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    from pipeline import config  # noqa: F401
    tok = AutoTokenizer.from_pretrained(repo, local_files_only=True)
    model = AutoModelForCausalLM.from_pretrained(repo, local_files_only=True, dtype=torch.bfloat16, device_map="cuda" if torch.cuda.is_available() else None)

    def gen(prompt: str) -> str:
        ids = tok.apply_chat_template([{"role": "user", "content": prompt}], add_generation_prompt=True, enable_thinking=False,
                                      return_tensors="pt", return_dict=True).to(model.device)
        out = model.generate(**ids, max_new_tokens=200, do_sample=False)
        return tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)
    return gen
