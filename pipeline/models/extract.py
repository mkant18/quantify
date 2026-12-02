"""Damages/amount extraction. Every returned number is checked against the source text; failures are flagged, never trusted."""
from __future__ import annotations

import re

from pipeline.models.interfaces import llm_json, number_in_source, require_key

_AMT = re.compile(r"(?:US|CA|C)?\$\s?\d[\d,]*(?:\.\d+)?(?:\s?(?:million|billion|thousand))?", re.I)


def _flag(amounts: list[dict], text: str) -> list[dict]:
    for a in amounts:
        a["in_source"] = number_in_source(str(a.get("value", "")), text)
    return amounts


class LLMExtractor:
    def __init__(self, provider: str):
        require_key(provider)
        self.provider = provider

    def extract(self, text):
        r = llm_json(self.provider, "Extract monetary amounts and the outcome from a court decision. Copy figures exactly as written.",
                     f'Text:\n{text}\nJSON: {{"amounts": [{{"value": "<figure as written>", "context": "<what it is>"}}], "outcome": "<short or null>"}}')
        return {"amounts": _flag(r.get("amounts", []), text), "outcome": r.get("outcome"), "backend": self.provider}


class RegexExtractor:
    """Keyless fallback: dollar figures only, no outcome."""

    def extract(self, text):
        amts = [{"value": m.group(0), "context": text[max(0, m.start() - 60):m.start()].strip()} for m in _AMT.finditer(text)]
        return {"amounts": _flag(amts, text), "outcome": None, "backend": "regex"}
