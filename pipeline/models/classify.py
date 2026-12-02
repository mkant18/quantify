"""Clause-type classification: LLM (Anthropic/OpenAI) or a keyless nearest-centroid over embeddings."""
from __future__ import annotations

import numpy as np

from pipeline.models.interfaces import llm_json, require_key


class LLMClassifier:
    def __init__(self, provider: str):
        require_key(provider)
        self.provider = provider

    def classify(self, text, labels):
        r = llm_json(self.provider, "Classify the contract clause into exactly one of the given labels.",
                     f'Labels: {labels}\nClause:\n{text}\nJSON: {{"label": <one label>, "confidence": <0-1>}}')
        if r.get("label") not in labels:
            raise ValueError(f"model returned a label outside the list: {r.get('label')!r}")
        return {"label": r["label"], "score": float(r.get("confidence", 0)), "backend": self.provider}


class CentroidClassifier:
    """No LLM. fit() with labelled examples, then classify() picks the nearest label centroid by cosine."""

    def __init__(self, embedder):
        self.e, self.c = embedder, {}

    def fit(self, examples: dict[str, list[str]]):
        for lab, texts in examples.items():
            v = self.e.embed(texts).mean(0)
            self.c[lab] = v / np.linalg.norm(v)
        return self

    def classify(self, text, labels=None):
        labs = [l for l in (labels or self.c) if l in self.c]
        sims = self.e.embed([text])[0] @ np.stack([self.c[l] for l in labs]).T
        i = int(sims.argmax())
        return {"label": labs[i], "score": float(sims[i]), "backend": f"centroid:{self.e.name}"}
