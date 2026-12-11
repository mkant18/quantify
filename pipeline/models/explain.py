"""Flag explanation text: LLM, or a deterministic structured clause-delta template so the demo runs keyless."""
from __future__ import annotations

import difflib
import re

from pipeline.models.interfaces import llm_json, require_key


def word_diff(clause: str, baseline: str) -> list[tuple[str, str, str]]:
    a, b = baseline.split(), clause.split()
    return [(op, " ".join(a[i1:i2]), " ".join(b[j1:j2]))
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op != "equal"]


_ONES = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen "
                                    "sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}
_NUMWORD = "|".join(sorted([*_ONES, *_TENS, "hundred"], key=len, reverse=True))
_NUM = rf"(?:\d[\d,]*(?:\.\d+)?|(?:{_NUMWORD})(?:[- ](?:{_NUMWORD}))*)"
_PAREN = r"(?:\s*\(\s*\d[\d,]*\s*\))?"  # "twelve (12) months"
_QUANTITIES = [  # (kind, regex); earlier kinds claim their text first
    ("amount", re.compile(rf"\$\s?(?P<n>\d[\d,]*(?:\.\d+)?)(?:\s*(?P<s>million|billion|thousand|[mkb])\b)?|(?P<n2>{_NUM}){_PAREN}\s+dollars\b", re.I)),
    ("percentage", re.compile(rf"(?P<n>{_NUM}){_PAREN}\s*(?:%|per\s?cent\b)", re.I)),
    ("multiplier", re.compile(rf"\b(?P<n>{_NUM})\s*(?:x\b|times\b)", re.I)),
    ("time period", re.compile(rf"\b(?P<n>{_NUM}){_PAREN}[- ]+(?P<m>(?:business|calendar|working|consecutive)\s+)?(?P<u>day|week|month|quarter|year|hour)s?\b", re.I)),
]
_SCALE = {"thousand": 1e3, "k": 1e3, "million": 1e6, "m": 1e6, "billion": 1e9, "b": 1e9}

# Operative phrases: presence in one text but not the other is a substantive change, however the surrounding prose is reworded.
_OPERATIVE = [(label, re.compile(rx, re.I)) for label, rx in [
    ("fraud", r"\bfraud(?:ulent)?\b"), ("gross negligence", r"\bgross(?:ly)?\s+negligen\w*"),
    ("willful misconduct", r"\bwil+ful(?:ly)?\s+(?:misconduct|breach|default)\b"),
    ("consequential damages", r"\bconsequential\b"), ("indirect damages", r"\bindirect\b"),
    ("punitive damages", r"\b(?:punitive|exemplary)\b"), ("sole discretion", r"\bsole\s+(?:and\s+absolute\s+)?discretion\b"),
    ("reasonableness", r"\breasonabl[ey]\b"), ("written notice", r"\bwritten\s+notice\b"),
    ("written consent", r"\bwritten\s+consent\b"), ("uncapped or unlimited liability", r"\b(?:uncapped|unlimited)\b"),
    ("amount cap", r"\b(?:exceed|capped|cap)\b"), ("indemnification", r"\bindemnif\w*"),
    ("termination for convenience", r"\bfor\s+convenience\b|\bwithout\s+cause\b"), ("cure period", r"\bcure\b"),
    ("material breach", r"\bmaterial\s+breach\b"), ("exclusivity", r"(?<!non-)(?<!non)\bexclusive(?:ly)?\b"),
    ("non-exclusivity", r"\bnon-?exclusive\b"), ("automatic renewal", r"\bautomatic(?:ally)?\s+renew\w*"),
    ("waiver", r"\bwaive\w*"), ("best efforts", r"\bbest\s+efforts\b"), ("arbitration", r"\barbitrat\w+"),
    ("injunctive relief", r"\binjunctive\b"), ("an exception", r"\b(?:except|excluding|unless|notwithstanding)\b"),
    ("good faith", r"\bgood\s+faith\b"), ("perpetual or irrevocable terms", r"\b(?:perpetual|irrevocabl[ey])\b"),
]]


def _number(text: str) -> float | None:
    t = text.lower().replace(",", "")
    try:
        return float(t)
    except ValueError:
        pass
    total = cur = 0
    for w in re.split(r"[- ]+", t):
        if w in _ONES:
            cur += _ONES[w]
        elif w in _TENS:
            cur += _TENS[w]
        elif w == "hundred":
            cur = max(cur, 1) * 100
        else:
            return None
    return float(total + cur)


def _quantities(text: str) -> list[tuple[str, str, float, str]]:
    """(kind, unit, value, text as written), in order of appearance. Spelled-out and digit forms of one number compare equal."""
    out, claimed = [], []
    for kind, rx in _QUANTITIES:
        for m in rx.finditer(text):
            if any(m.start() < e and s < m.end() for s, e in claimed):
                continue
            g = m.groupdict()
            v = _number(g.get("n") or g.get("n2") or "")
            if v is None:
                continue
            unit = ""
            if kind == "amount":
                v *= _SCALE.get((g.get("s") or "").lower(), 1)
            elif kind == "time period":
                unit = ((g.get("m") or "").strip().lower() + " " + g["u"].lower()).strip()
            claimed.append((m.start(), m.end()))
            out.append((m.start(), kind, unit, v, " ".join(m.group(0).split())))
    return [q[1:] for q in sorted(out)]


def _numeric_changes(clause: str, baseline: str) -> list[dict]:
    base, new = _quantities(baseline), _quantities(clause)
    for q in list(base):  # identical quantities (same kind, unit, value) cancel, however they are spelled
        match = next((c for c in new if c[:3] == q[:3]), None)
        if match is not None:
            base.remove(q)
            new.remove(match)
    changes = []
    for same_unit in (True, False):  # pair like with like, then the same kind with another unit (30 days -> 2 months)
        for b in list(base):
            c = next((c for c in new if c[0] == b[0] and (not same_unit or c[1] == b[1])), None)
            if c is not None:
                base.remove(b)
                new.remove(c)
                changes.append({"kind": b[0], "from": b[3], "to": c[3]})
    changes += [{"kind": b[0], "from": b[3], "to": None} for b in base] + [{"kind": c[0], "from": None, "to": c[3]} for c in new]
    return changes


def _terms(clause: str, baseline: str) -> tuple[list[str], list[str]]:
    """Operative phrases (carve-outs, discretion standards, caps...) added to / removed from the clause relative to the baseline."""
    added, removed = [], []
    for label, rx in _OPERATIVE:
        a, b = bool(rx.search(baseline)), bool(rx.search(clause))
        if b and not a:
            added.append(label)
        elif a and not b:
            removed.append(label)
    return added, removed


def _tokens(text: str) -> list[str]:
    return [t for t in (w.strip(".,;:()[]\"'\u201c\u201d\u2018\u2019").lower() for w in text.split()) if t]


def _wording_diffs(clause: str, baseline: str) -> list[tuple[str, str]]:
    """Concise differing phrases (baseline side, clause side), punctuation and case ignored, each side capped at six words."""
    a, b = _tokens(baseline), _tokens(clause)
    cut = lambda ws: " ".join(ws[:6]) + (" ..." if len(ws) > 6 else "")  # noqa: E731
    return [(cut(a[i1:i2]), cut(b[j1:j2]))
            for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op != "equal"]


def _join(items: list[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _change_phrase(c: dict) -> str:
    if c["from"] and c["to"]:
        return f"the {c['kind']} changes from {c['from']} to {c['to']}"
    return f"it adds the {c['kind']} {c['to']}" if c["to"] else f"it drops the {c['kind']} {c['from']}"


class TemplateExplainer:
    """Deterministic, keyless. Reports operative deltas (changed numbers and periods, added/removed carve-outs and standards) in a
    sentence or two; falls back to the concise differing words when nothing operative changed."""

    def explain(self, clause, baseline):
        empty = {"numeric_changes": [], "added_terms": [], "removed_terms": []}
        if " ".join(clause.split()).lower() == " ".join(baseline.split()).lower():
            return {"text": "Matches the baseline wording.", "backend": "template", "deltas": empty}
        numeric, (added, removed) = _numeric_changes(clause, baseline), _terms(clause, baseline)
        if numeric or added or removed:
            sentences = []
            if numeric:
                shown = [_change_phrase(c) for c in numeric[:3]]
                more = f" (+{len(numeric) - 3} more)" if len(numeric) > 3 else ""
                sentences.append("Compared with the baseline, " + "; ".join(shown) + more + ".")
            wording = [f"{verb} wording on {_join(items)}" for verb, items in (("adds", added), ("drops", removed)) if items]
            if wording:
                sentences.append(("It " if numeric else "Compared with the baseline, it ") + " and ".join(wording) + ".")
            return {"text": " ".join(sentences), "backend": "template", "deltas": {"numeric_changes": numeric, "added_terms": added, "removed_terms": removed}}
        diffs = _wording_diffs(clause, baseline)
        if not diffs:  # only case/punctuation differ
            return {"text": "Matches the baseline wording.", "backend": "template", "deltas": empty}
        parts = [(f'"{o}" is replaced by "{n}"' if o and n else f'"{o}" is dropped' if o else f'"{n}" is added') for o, n in diffs[:3]]
        more = f" (+{len(diffs) - 3} more differences)" if len(diffs) > 3 else ""
        return {"text": "Wording differs from the baseline: " + "; ".join(parts) + more + ".", "backend": "template",
                "deltas": {"numeric_changes": [], "added_terms": [n for o, n in diffs[:6] if n], "removed_terms": [o for o, n in diffs[:6] if o]}}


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
