"""One thin Protocol per job plus the shared checks. Backends skip (BackendUnavailable) when a key is missing."""
from __future__ import annotations

import json
import os
import re
from typing import Protocol

import numpy as np

from pipeline import config  # loads .env (HF_HOME etc.) before any model library is imported

ANTHROPIC_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")  # cheap frontier tier; override in .env
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
KEYS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}


class BackendUnavailable(RuntimeError):
    """Missing key, missing weights or not running. The message says what to fix."""


class Embedder(Protocol):
    name: str

    def embed(self, texts: list[str], kind: str = "doc") -> np.ndarray:
        """kind is "doc" or "query"; rows are L2-normalised."""


class Classifier(Protocol):
    def classify(self, text: str, labels: list[str]) -> dict:
        """{"label", "score", "backend"}"""


class Extractor(Protocol):
    def extract(self, text: str) -> dict:
        """{"amounts": [{"value", "context", "in_source"}], "outcome", "backend"}"""


class Linker(Protocol):
    def link(self, dispute: str, clause: str) -> dict:
        """{"linked", "evidence_span", "clause_span", "span_verbatim", "clause_span_verbatim", "rationale", "backend"}"""


class Explainer(Protocol):
    def explain(self, clause: str, baseline: str) -> dict:
        """{"text", "backend"}"""


def _norm(s: str) -> str:
    for a, b in (("‘", "'"), ("’", "'"), ("“", '"'), ("”", '"')):
        s = s.replace(a, b)
    return re.sub(r"\s+", " ", s).strip().lower()


def span_verbatim(span: str, source: str) -> bool:
    """True if span occurs in source, ignoring only whitespace, quote style and case."""
    return bool(span and span.strip()) and _norm(span) in _norm(source)


def number_in_source(value: str, source: str) -> bool:
    """True if the figure appears in source (digits compared with commas and $ removed; spelled-out words fall back to a span check)."""
    digits = re.sub(r"[^\d.]", "", value).strip(".")
    if not digits:
        return span_verbatim(value, source)
    return re.search(rf"(?<![\d.]){re.escape(digits)}(?!\d|\.\d)", re.sub(r"(?<=\d),(?=\d)", "", source)) is not None


def require_key(provider: str) -> None:
    if not config.key(KEYS[provider]):
        raise BackendUnavailable(f"{KEYS[provider]} not set in .env")


def llm_json(provider: str, system: str, user: str) -> dict:
    """One JSON-object reply from Anthropic or OpenAI. Raises BackendUnavailable before any call if the key is missing."""
    require_key(provider)
    system += " Reply with one JSON object only."
    if provider == "anthropic":
        import anthropic
        r = anthropic.Anthropic(api_key=config.key("ANTHROPIC_API_KEY")).messages.create(
            model=ANTHROPIC_MODEL, max_tokens=1024, system=system, messages=[{"role": "user", "content": user}])
        txt = r.content[0].text
    else:
        import openai
        r = openai.OpenAI(api_key=config.key("OPENAI_API_KEY")).chat.completions.create(
            model=OPENAI_MODEL, response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}])
        txt = r.choices[0].message.content
    m = re.search(r"\{.*\}", txt, re.S)
    return json.loads(m.group(0) if m else txt)
