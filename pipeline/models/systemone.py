"""One client for System One-shaped typed decisions (noul / choice / score):
Jev over the TypeSafe API, Laya on local weights, ScaleDown classify over OpenRouter's decisions endpoint.
All three take the same request: {"model", "state", "questions"}. Keyed backends raise BackendUnavailable without a key."""
from __future__ import annotations

import json
import os
import threading
import time

from pipeline import config, spend
from pipeline.models.interfaces import BackendUnavailable

JEV_MODEL = os.getenv("JEV_MODEL", "jev-1.14.0")  # pinned: the jev-latest alias moves between releases
BACKENDS = {  # name -> (url, key env var, model)
    "jev": ("https://api.typesafe.ai/v1/systemone", "TYPESAFE_API_KEY", JEV_MODEL),
    "scaledown-classify": ("https://openrouter.ai/api/alpha/decisions", "OPENROUTER_API_KEY", "scaledown/classify-1"),
    # not System One-shaped: chat completions, used by extract_local.ScaleDownExtractor through the same HttpTransport
    "scaledown-extract": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY", "scaledown/extract"),
}


_PROVIDER = {"jev": "typesafe", "scaledown-classify": "openrouter", "scaledown-extract": "openrouter"}


def _scaledown_state(state):
    """ScaleDown classify-1 accepts a string or {'text'|'document', ...}, not arbitrary dicts like {'clause': ...}."""
    if isinstance(state, dict) and not ({"text", "document"} & state.keys()):
        if len(state) == 1 and isinstance(next(iter(state.values())), str):
            return next(iter(state.values()))
        return json.dumps(state, ensure_ascii=False)
    return state


class HttpTransport:
    def __init__(self, name: str):
        self.name, (self.url, key_env, self.model) = name, BACKENDS[name]
        self.key = config.key(key_env)
        if not self.key:
            raise BackendUnavailable(f"{key_env} not set (run under `doppler run -p quantify -c dev --`)")

    def post(self, body: dict, tries: int = 5) -> dict:
        import httpx
        if self.name == "scaledown-classify" and "state" in body:
            body = {**body, "state": _scaledown_state(body["state"])}
        headers = {"Authorization": f"Bearer {self.key}"}
        if len(str(body.get("state", ""))) > 100_000:  # roughly over the 32k-token default per-question limit
            headers["TypeSafe-Danger-Zone-Long-Context"] = "true"
        for i in range(tries):
            r = httpx.post(self.url, headers=headers, json={"model": self.model, **body}, timeout=120)
            if r.status_code == 429 or r.status_code >= 500:
                time.sleep(float(r.headers.get("retry-after") or 2 ** i))
                continue
            if r.status_code in (401, 403):  # e.g. OpenRouter "API key expired": skip the backend, don't score it
                raise BackendUnavailable(f"{self.name}: key rejected (HTTP {r.status_code}): {r.text[:200]}")
            if r.status_code != 200:
                raise RuntimeError(f"{self.name} HTTP {r.status_code}: {r.text[:300]}")
            d = r.json()
            spend.record(_PROVIDER[self.name], self.model, d.get("usage"))
            return d
        raise RuntimeError(f"{self.name}: gave up after {tries} tries (last HTTP {r.status_code})")


class LayaTransport:
    def __init__(self, name: str = "laya"):
        from pipeline.models.laya import Laya
        self.name, self.agent = name, Laya()
        self.model = self.agent.cfg["model_name"]

    def post(self, body: dict) -> dict:
        return self.agent.system_one(body["state"], body["questions"])


class SystemOne:
    def __init__(self, transport):
        self.t = transport
        self.usage = {"requests": 0, "input_tokens": 0, "output_tokens": 0}
        self._lock = threading.Lock()

    @property
    def name(self) -> str:
        return f"{self.t.name}:{self.t.model}"

    def ask(self, state, questions: dict) -> dict:
        r = self.t.post({"state": state, "questions": questions})
        with self._lock:  # bake-offs call ask() from a thread pool
            self.usage["requests"] += 1
            for k in ("input_tokens", "output_tokens"):
                self.usage[k] += int((r.get("usage") or {}).get(k, 0))
            self.served_by = r.get("model", self.t.model)
        return r["answers"]

    def noul(self, instructions: str, state) -> float:
        return float(self.ask(state, {"q": {"type": "noul", "instructions": instructions}})["q"]["noul"])


def choice(instructions: str, labels: list[str], descriptions: dict | None = None) -> dict:
    d = descriptions or {}
    return {"type": "choice", "instructions": instructions, "criteria": {l: d.get(l, "") for l in labels}}


class SystemOneClassifier:
    """Classifier protocol over any System One backend: one Choice question; score = the chosen label's probability."""

    def __init__(self, client: SystemOne, instructions: str = "Which type of contract clause is `clause`?"):
        self.client, self.instructions = client, instructions

    def classify(self, text: str, labels: list[str], descriptions: dict | None = None) -> dict:
        a = self.client.ask({"clause": text}, {"clause_type": choice(self.instructions, labels, descriptions)})["clause_type"]
        if a["choice"] not in labels:
            raise ValueError(f"{self.client.name} returned a label outside the list: {a['choice']!r}")
        return {"label": a["choice"], "score": float(a["probabilities"][a["choice"]]),
                "confidence": float(a.get("confidence", 0)), "backend": self.client.name}


def get_client(name: str) -> SystemOne:
    """'jev', 'scaledown-classify' (both keyed) or 'laya' (local weights)."""
    return SystemOne(LayaTransport() if name == "laya" else HttpTransport(name))
