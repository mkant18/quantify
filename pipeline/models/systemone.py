"""One client for System One-shaped typed decisions (noul / choice / score):
Jev over the TypeSafe API, Laya on local weights, ScaleDown classify and Kev over OpenRouter's decisions endpoint,
and Kev self-hosted (`python -m kev.serve`, github.com/jaredpalmer/kev, which mirrors the System One API).
All of them take the same request: {"model", "state", "questions"}. Keyed backends raise BackendUnavailable without a key."""
from __future__ import annotations

import json
import math
import os
import threading

from pipeline import config, spend
from pipeline.models.interfaces import BackendUnavailable

JEV_MODEL = os.getenv("JEV_MODEL", "jev-1.14.0")  # pinned: the jev-latest alias moves between releases
# Kev (Apache-2.0, jaredpalmer/kev): open decision models built to mirror Jev. Only kev-4b is hosted (OpenRouter, 8K context);
# 9B/27B must be self-hosted and reached through kev-local.
KEV_MODEL = os.getenv("KEV_MODEL", "jaredpalmer/kev-4b")
KEV_LOCAL_URL = os.getenv("KEV_LOCAL_URL", "http://127.0.0.1:8009/v1/systemone")
KEV_LOCAL_MODEL = os.getenv("KEV_LOCAL_MODEL", "kev-latest")
BACKENDS = {  # name -> (url, key env var, model)
    "jev": ("https://api.typesafe.ai/v1/systemone", "TYPESAFE_API_KEY", JEV_MODEL),
    "scaledown-classify": ("https://openrouter.ai/api/alpha/decisions", "OPENROUTER_API_KEY", "scaledown/classify-1"),
    "kev": ("https://openrouter.ai/api/alpha/decisions", "OPENROUTER_API_KEY", KEV_MODEL),
    "kev-local": (KEV_LOCAL_URL, "KEV_API_KEY", KEV_LOCAL_MODEL),  # key optional: the server only checks it when KEV_API_KEY is set
    # not System One-shaped: chat completions, used by extract_local.ScaleDownExtractor through the same HttpTransport
    "scaledown-extract": ("https://openrouter.ai/api/v1/chat/completions", "OPENROUTER_API_KEY", "scaledown/extract"),
}


_PROVIDER = {"jev": "typesafe", "scaledown-classify": "openrouter", "scaledown-extract": "openrouter",
             "kev": "openrouter", "kev-local": "local"}
DEFECT_BACKENDS = ("jev", "kev", "kev-local")  # System One backends the defect detector's eval runner may use
_KEY_OPTIONAL = {"kev-local"}
# Questions per request. Jev takes 64. Kev-4B's context is 8K: on stored Jev dev-fast requests a request costs about
# 2,060 + 211 x questions tokens, so 32 questions (median 8,820) overflow while 16 (about 5,400) fit with margin.
MAX_QUESTIONS = {"kev": 16, "kev-local": 16}
_ATTEMPT_TIMEOUT_S = 120


def _scaledown_state(state):
    """ScaleDown classify-1 accepts a string or {'text'|'document', ...}, not arbitrary dicts like {'clause': ...}."""
    if isinstance(state, dict) and not ({"text", "document"} & state.keys()):
        if len(state) == 1 and isinstance(next(iter(state.values())), str):
            return next(iter(state.values()))
        return json.dumps(state, ensure_ascii=False)
    return state


class RequestRejected(RuntimeError):
    """The backend refused the request itself (HTTP 400/413/422, e.g. over Kev-4B's 8K context). Nothing was served."""


class HttpTransport:
    def __init__(self, name: str):
        self.name, (self.url, key_env, self.model) = name, BACKENDS[name]
        self.key = config.key(key_env)
        if not self.key and name not in _KEY_OPTIONAL:
            raise BackendUnavailable(f"{key_env} not set (run under `doppler run -p quantify -c dev --`)")

    def post(self, body: dict, tries: int = 5) -> dict:
        import httpx
        if tries < 1:
            raise ValueError("At least one attempt is required.")
        if self.name == "scaledown-classify" and "state" in body:
            body = {**body, "state": _scaledown_state(body["state"])}
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        if len(str(body.get("state", ""))) > 100_000:  # roughly over the 32k-token default per-question limit
            headers["TypeSafe-Danger-Zone-Long-Context"] = "true"
        payload = {"model": self.model, **body}
        model = payload["model"]
        if not isinstance(model, str) or not model or "://" in model:
            raise ValueError("Invalid provider model identifier.")
        for i in range(tries):
            r, d = spend.http_attempt(
                _PROVIDER[self.name], model,
                lambda: httpx.post(self.url, headers=headers, json=payload, timeout=_ATTEMPT_TIMEOUT_S),
                stage=self.name,
            )
            if r.status_code == 429 or r.status_code >= 500:
                if i + 1 == tries:
                    break
                try:
                    delay = float(r.headers.get("retry-after") or 2 ** i)
                    if not math.isfinite(delay) or delay < 0:
                        delay = 2 ** i
                except ValueError:
                    delay = 2 ** i
                if delay > _ATTEMPT_TIMEOUT_S:
                    break
                if not spend.retry_wait(delay):
                    raise spend.AdmissionClosed("Paid work has closed.")
                continue
            if r.status_code in (401, 403):  # e.g. OpenRouter "API key expired": skip the backend, don't score it
                raise BackendUnavailable(f"{self.name}: key rejected (HTTP {r.status_code}): {r.text[:200]}")
            if r.status_code in (400, 413, 422):
                raise RequestRejected(f"{self.name} HTTP {r.status_code}: {r.text[:300]}")
            if r.status_code != 200:
                raise RuntimeError(f"{self.name} HTTP {r.status_code}")
            if d is None:
                raise ValueError(f"{self.name}: provider returned an invalid response")
            return d
        raise RuntimeError(f"{self.name}: gave up after {i + 1} tries (last HTTP {r.status_code})")


class LayaTransport:
    def __init__(self, name: str = "laya", *, device=None):
        from pipeline.models.laya import Laya
        self.name, self.agent = name, Laya(device=device)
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

    @property
    def max_questions(self) -> int:
        return MAX_QUESTIONS.get(self.t.name, 64)

    def ask(self, state, questions: dict) -> dict:
        r = self.t.post({"state": state, "questions": questions})
        tin, tout = spend.usage_tokens(r.get("usage"))
        with self._lock:  # bake-offs call ask() from a thread pool
            self.usage["requests"] += 1
            self.usage["input_tokens"] += tin or 0
            self.usage["output_tokens"] += tout or 0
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


def get_client(name: str, *, device=None) -> SystemOne:
    """'jev', 'kev', 'scaledown-classify' (keyed), 'kev-local' (self-hosted server) or 'laya' (local weights)."""
    return SystemOne(LayaTransport(device=device) if name == "laya" else HttpTransport(name))
