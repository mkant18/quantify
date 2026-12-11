"""One client for System One-shaped typed decisions (noul / choice / score):
Jev over the TypeSafe API, Laya on local weights, ScaleDown classify and Kev over OpenRouter's decisions endpoint,
and Kev self-hosted (`python -m kev.serve`, github.com/jaredpalmer/kev, which mirrors the System One API).
All of them take the same request: {"model", "state", "questions"}. Keyed backends raise BackendUnavailable without a key.
`kev` (the hosted `jaredpalmer/kev-4b`) is delisted on OpenRouter: selecting it raises BackendUnavailable at once instead of
reaching the provider for an opaque 404. `CascadeTransport` routes a batch fast-first and re-asks only the borderline or
positive questions of a stronger backend."""
from __future__ import annotations

import inspect
import json
import math
import os
import threading

from pipeline import config, spend
from pipeline.models.interfaces import BackendUnavailable  # re-exported: callers import it from this module

JEV_MODEL = os.getenv("JEV_MODEL", "jev-1.14.0")  # pinned: the jev-latest alias moves between releases
# Kev (Apache-2.0, jaredpalmer/kev): open decision models built to mirror Jev. Only kev-4b is hosted (OpenRouter, 8K context);
# 9B/27B must be self-hosted and reached through kev-local.
KEV_MODEL = os.getenv("KEV_MODEL", "jaredpalmer/kev-4b")
KEV_LOCAL_URL = os.getenv("KEV_LOCAL_URL", "http://127.0.0.1:8009/v1/systemone")
KEV_LOCAL_MODEL = os.getenv("KEV_LOCAL_MODEL", "kev-latest")
# Deprecated/delisted backends that stay registered (BYOD pricing, batching and CLI choices still name them) but must
# never reach the provider: an explicit, actionable failure beats an opaque HTTP 404 from OpenRouter.
DELISTED_BACKENDS = {
    "kev": "jaredpalmer/kev-4b is delisted on OpenRouter (HTTP 404); use 'jev' or 'kev-local'",
}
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
        if name in DELISTED_BACKENDS:  # after the key check, so a keyless run still names the missing key first
            raise BackendUnavailable(DELISTED_BACKENDS[name])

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


def _accepts_tries(transport) -> bool:
    """HttpTransport retries on `tries`; BudgetTransport.post(body) reserves once and forwards `tries=1` itself, so the
    cascade must not pass a second positional argument to it (that would be a TypeError, not a billable call)."""
    try:
        params = inspect.signature(transport.post).parameters
    except (TypeError, ValueError):  # exotic callables: assume the simple one-argument form
        return False
    return "tries" in params or any(p.kind is inspect.Parameter.VAR_POSITIONAL for p in params.values())


def _escalates(answer, radius: float) -> bool:
    """True when an answer is borderline or positive, i.e. NOT a high-certainty negative worth keeping on the fast model.

    `noul`: a clear negative is `p <= 0.5 - radius`; a borderline (|p - 0.5| < radius) or positive (p >= 0.5) answer
    escalates, which the single threshold `p >= 0.5 - radius` states exactly. Choice/probabilities: the exact decision
    radius `min(|p_top - 0.5|, (p_top - p_second) / 2)` (the cut and argmax boundaries of the stage-adaptive kernel)
    below `radius` is borderline, and a top label under `0.5 - radius` means no label dominates at all, so the answer is
    not a clear negative either. Unreadable answers fail open to the strong model.
    """
    if not isinstance(answer, dict):
        return True
    if "noul" in answer:
        try:
            p = float(answer["noul"])
        except (TypeError, ValueError):
            return True
        return not math.isfinite(p) or p >= 0.5 - radius
    probs = answer.get("probabilities")
    if isinstance(probs, dict) and probs:
        try:
            values = sorted((float(v) for v in probs.values()), reverse=True)
        except (TypeError, ValueError):
            return True
        if not all(math.isfinite(v) for v in values):
            return True
        p_top = values[0]
        p_second = values[1] if len(values) > 1 else None
        argmax_gap = (p_top - p_second) / 2.0 if p_second is not None else math.inf
        return min(abs(p_top - 0.5), argmax_gap) < radius or p_top < 0.5 - radius
    return True  # a score/unknown answer shape carries no negative band: never silently trust it


def _sum_usage(*usages) -> dict:
    """Transparent token aggregation: the cascade answers are served by two models, so their usage adds up."""
    total: dict = {}
    for usage in usages:
        for key, value in (usage or {}).items():
            if isinstance(value, (int, float)) and not isinstance(value, bool):
                total[key] = total.get(key, 0) + value
            else:
                total.setdefault(key, value)
    return total


class CascadeTransport:
    """Fast-first routing: high-certainty negatives keep their `fast_transport` answer, every borderline or positive
    question is re-asked of `strong_transport` in ONE extra batched call.

    INV-1: the escalated request carries the caller's own `body["state"]` object unmodified and only the escalated keys
    of `body["questions"]`; nothing is rewritten, normalised or augmented. Both legs are separate transports, so nothing
    is served outside `BudgetTransport` when either (or both) are budget-wrapped: every call still goes through `.post()`.
    """

    def __init__(self, fast_transport, strong_transport, escalate_radius: float = 0.20):
        if isinstance(escalate_radius, bool) or not isinstance(escalate_radius, (int, float)) \
                or not 0.0 <= escalate_radius <= 0.5:
            raise ValueError("escalate_radius must be a number in [0, 0.5]")
        self.fast_transport, self.strong_transport = fast_transport, strong_transport
        self.escalate_radius = float(escalate_radius)
        self.name = f"cascade:{fast_transport.name}->{strong_transport.name}"
        self.model = strong_transport.model
        self._fast_retries = _accepts_tries(fast_transport)
        self._strong_retries = _accepts_tries(strong_transport)

    @property
    def max_questions(self) -> int:
        """The tighter of the two backends, because the escalated batch must fit the strong model too."""
        return min(MAX_QUESTIONS.get(t.name, 64) for t in (self.fast_transport, self.strong_transport))

    @staticmethod
    def _post(transport, body: dict, tries: int, retries: bool) -> dict:
        return transport.post(body, tries) if retries else transport.post(body)

    def post(self, body: dict, tries: int = 3) -> dict:
        fast = self._post(self.fast_transport, body, tries, self._fast_retries)
        answers = fast.get("answers") if isinstance(fast, dict) else None
        questions = body.get("questions") or {}
        if not isinstance(answers, dict) or not isinstance(questions, dict) or not questions:
            return fast
        escalated = {k: q for k, q in questions.items() if _escalates(answers.get(k), self.escalate_radius)}
        if not escalated:
            return fast
        strong = self._post(self.strong_transport, {**body, "questions": escalated}, tries, self._strong_retries)
        strong_answers = strong.get("answers") if isinstance(strong, dict) else None
        return {**fast,
                "answers": {**answers, **(strong_answers if isinstance(strong_answers, dict) else {})},
                "model": strong.get("model", self.model),
                "usage": _sum_usage(fast.get("usage"), strong.get("usage")),
                "cascade": {"fast": self.fast_transport.name, "strong": self.strong_transport.name,
                            "escalated": sorted(escalated), "kept": sorted(k for k in questions if k not in escalated)}}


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
        override = getattr(self.t, "max_questions", None)  # a composite transport knows the tightest batch
        if isinstance(override, int) and not isinstance(override, bool):
            return override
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
    """'jev', 'kev', 'scaledown-classify' (keyed), 'kev-local' (self-hosted server) or 'laya' (local weights).
    'kev' is delisted and raises BackendUnavailable before any request."""
    return SystemOne(LayaTransport(device=device) if name == "laya" else HttpTransport(name))
