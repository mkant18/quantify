"""Small local specialist extractors (parties, dates, amounts, outcome) plus the deterministic checks and scoring helpers.
Backends: gliner2, nuextract2, qwen3-1.7b-json. Weights missing -> BackendUnavailable. Never trust_remote_code; offline only."""
from __future__ import annotations

import json
import os
import re
from datetime import date

os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("USE_HUB_KERNELS", "NO")  # offline: do not fetch kernels from the Hub

from pipeline.models.embed import _cached  # noqa: E402  (imports config first, which sets HF_HOME)
from pipeline.models.interfaces import BackendUnavailable, number_in_source, span_verbatim  # noqa: E402

REPOS = {"gliner2": "fastino/gliner2-base-v1", "nuextract2": "numind/NuExtract-2.0-2B", "qwen3-1.7b-json": "Qwen/Qwen3-1.7B"}


# ---------- scoring helpers ----------
def norm_name(s: str) -> str:
    """Lowercase, punctuation to space, whitespace collapsed."""
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s.lower())).strip()


def names_match(a: str, b: str) -> bool:
    """Normalised equality, or all tokens of the shorter name appear in the longer ('Acme Corp.' ~ 'ACME CORP, a Delaware corporation')."""
    ta, tb = norm_name(a).split(), norm_name(b).split()
    if not ta or not tb:
        return False
    s, l = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    return set(s) <= set(l)


def prf(pred: list[str], gold: list[str]) -> tuple[int, int, int]:
    """(tp_pred, n_pred, tp_gold-covered) counts; precision = tp_pred/n_pred, recall = covered/n_gold."""
    return sum(any(names_match(p, g) for g in gold) for p in pred), len(pred), sum(any(names_match(p, g) for p in pred) for g in gold)


_MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
_MON = r"(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?"
_D1 = re.compile(rf"{_MON}\s+(\d{{1,2}})(?:st|nd|rd|th)?\s*,?\s*(\d{{4}})", re.I)                       # September 7, 1999
_D2 = re.compile(rf"(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:day\s+of\s+)?{_MON}\s*,?\s*(\d{{4}})", re.I)       # 7th day of September, 1999
_D3 = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
_D4 = re.compile(r"\b(\d{1,2})/(\d{1,2})/(\d{4})\b")                                                     # US month/day/year


def iso_date(s: str) -> str | None:
    """First full calendar date found in s, as ISO; None if there is none. Month-year only dates are not parsed."""
    try:
        if m := _D3.search(s):
            return date(int(m[1]), int(m[2]), int(m[3])).isoformat()
        if m := _D1.search(s):
            return date(int(m[3]), _MONTHS.index(m[1][:3].lower()) + 1, int(m[2])).isoformat()
        if m := _D2.search(s):
            return date(int(m[3]), _MONTHS.index(m[2][:3].lower()) + 1, int(m[1])).isoformat()
        if m := _D4.search(s):
            return date(int(m[3]), int(m[1]), int(m[2])).isoformat()
    except ValueError:
        return None
    return None


# ---------- validation and deterministic checks ----------
def validate_payload(obj) -> dict | None:
    """Strict shape check of a model's JSON; returns the cleaned payload or None. No coercion beyond number -> str."""
    if not isinstance(obj, dict) or not {"parties", "dates", "amounts", "outcome"} <= obj.keys():
        return None
    if not isinstance(obj["parties"], list) or not all(isinstance(p, str) for p in obj["parties"]):
        return None
    if obj["outcome"] is not None and not isinstance(obj["outcome"], str):
        return None
    dates, amounts = [], []
    for d in obj["dates"] if isinstance(obj["dates"], list) else [None]:
        if not isinstance(d, dict) or not isinstance(d.get("value"), str):
            return None
        dates.append({"value": d["value"], "kind": d.get("kind") if isinstance(d.get("kind"), str) else None})
    for a in obj["amounts"] if isinstance(obj["amounts"], list) else [None]:
        v = a.get("value") if isinstance(a, dict) else None
        if isinstance(v, bool) or not isinstance(v, (str, int, float)):
            return None
        amounts.append({"value": str(v), "context": a.get("context") if isinstance(a.get("context"), str) else ""})
    return {"parties": obj["parties"], "dates": dates, "amounts": amounts, "outcome": obj["outcome"] or None}


def parse_json_reply(txt: str) -> dict | None:
    """Parse a model reply to a validated payload, or None. Looks for the outermost {...}; nothing unparsed is trusted."""
    m = re.search(r"\{.*\}", txt or "", re.S)
    try:
        return validate_payload(json.loads(m.group(0))) if m else None
    except json.JSONDecodeError:
        return None


def check(payload: dict, text: str, backend: str, valid_json: bool = True) -> dict:
    """Common output. Amounts: in_source via number_in_source (False -> exclude downstream). Parties/dates: verbatim flag via span_verbatim."""
    return {
        "parties": [p for p in payload["parties"]],
        "parties_verbatim": [span_verbatim(p, text) for p in payload["parties"]],
        "dates": [{**d, "verbatim": span_verbatim(d["value"], text)} for d in payload["dates"]],
        "amounts": [{**a, "in_source": number_in_source(a["value"], text)} for a in payload["amounts"]],
        "outcome": payload["outcome"], "backend": backend, "valid_json": valid_json,
    }


def failed(backend: str) -> dict:
    return {"parties": [], "parties_verbatim": [], "dates": [], "amounts": [], "outcome": None, "backend": backend, "valid_json": False}


def _dedupe(xs):
    return list(dict.fromkeys(x.strip() for x in xs if x and x.strip()))


def _need(backend: str) -> str:
    repo = REPOS[backend]
    if not _cached(repo):
        raise BackendUnavailable(f"{repo} weights are not in HF_HOME; download them first")
    return repo


def _ctx(text: str, value: str) -> str:
    i = text.find(value)
    return text[max(0, i - 60):i].strip() if i >= 0 else ""


# ---------- backends ----------
class GLiNER2Extractor:
    def __init__(self, *, device=None):
        repo = _need("gliner2")
        import torch
        from gliner2 import GLiNER2
        self.m = GLiNER2.from_pretrained(repo)
        if device or torch.cuda.is_available():
            self.m = self.m.to(device or "cuda")

    def extract(self, text):
        ents = self.m.extract_entities(text, ["party", "date", "money amount", "outcome or disposition phrase"], threshold=0.4)["entities"]
        g = lambda k: _dedupe(ents.get(k, []))  # noqa: E731
        out = g("outcome or disposition phrase")
        return check({"parties": g("party"), "dates": [{"value": v, "kind": None} for v in g("date")],
                      "amounts": [{"value": v, "context": _ctx(text, v)} for v in g("money amount")], "outcome": out[0] if out else None},
                     text, "gliner2")


_NUEXTRACT_TEMPLATE = json.dumps({
    "parties": ["verbatim-string"],
    "dates": [{"value": "verbatim-string", "kind": ["agreement date", "effective date", "decision date", "other"]}],
    "amounts": [{"value": "verbatim-string", "context": "string"}],
    "outcome": "string"})


class NuExtract2Extractor:
    def __init__(self):
        repo = _need("nuextract2")
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.proc = AutoProcessor.from_pretrained(repo, padding_side="left")  # no trust_remote_code
        self.m = AutoModelForImageTextToText.from_pretrained(repo, dtype=torch.bfloat16, device_map="cuda" if torch.cuda.is_available() else "cpu")

    def extract(self, text):
        import torch
        prompt = self.proc.tokenizer.apply_chat_template([{"role": "user", "content": text}], template=_NUEXTRACT_TEMPLATE,
                                                         tokenize=False, add_generation_prompt=True)
        inp = self.proc(text=[prompt], return_tensors="pt").to(self.m.device)
        with torch.no_grad():
            ids = self.m.generate(**inp, do_sample=False, num_beams=1, max_new_tokens=1024)
        reply = self.proc.batch_decode(ids[:, inp.input_ids.shape[1]:], skip_special_tokens=True, clean_up_tokenization_spaces=False)[0]
        p = _nuextract_payload(reply)
        return check(p, text, "nuextract2") if p else failed("nuextract2")


def _nuextract_payload(reply: str) -> dict | None:
    """NuExtract returns null / [] for empties; map them onto the strict shape, then validate."""
    m = re.search(r"\{.*\}", reply or "", re.S)
    try:
        o = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None
    if not isinstance(o, dict):
        return None
    for k in ("parties", "dates", "amounts"):
        if k in o and o[k] is None:
            o[k] = []
    o.setdefault("outcome", None)
    return validate_payload(o)


_QWEN_SYSTEM = ("Extract facts from the document. Copy parties, dates and money figures exactly as written in the document. "
                'Reply with one JSON object only: {"parties": [str], "dates": [{"value": str, "kind": "agreement date"|"effective date"|"decision date"|"other"}], '
                '"amounts": [{"value": str, "context": str}], "outcome": str|null}. If a field has nothing, use an empty list; never write N/A or unknown. outcome is the short disposition of a decision (e.g. "appeal denied"), or null.')


class Qwen3JsonExtractor:
    backend = "qwen3-1.7b-json"
    _parse = staticmethod(parse_json_reply)

    def __init__(self):
        repo = _need("qwen3-1.7b-json")
        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.tok = AutoTokenizer.from_pretrained(repo)
        self.m = AutoModelForCausalLM.from_pretrained(repo, dtype=torch.float16, device_map="cuda" if torch.cuda.is_available() else "cpu")

    def _reply(self, msgs) -> str:
        import torch
        ids = self.tok.apply_chat_template(msgs, add_generation_prompt=True, enable_thinking=False, return_tensors="pt", return_dict=True).to(self.m.device)
        with torch.no_grad():
            out = self.m.generate(**ids, do_sample=False, max_new_tokens=768)
        return self.tok.decode(out[0, ids["input_ids"].shape[1]:], skip_special_tokens=True)

    def extract(self, text):
        msgs = [{"role": "system", "content": _QWEN_SYSTEM}, {"role": "user", "content": text}]
        r = self._reply(msgs)
        p = self._parse(r)
        if p is None:  # one retry
            r2 = self._reply(msgs + [{"role": "assistant", "content": r}, {"role": "user", "content": "That was not valid JSON in the required shape. Reply with the JSON object only."}])
            p = self._parse(r2)
        return check(p, text, self.backend) if p else failed(self.backend)


_SCALEDOWN_SCHEMA = {
    "type": "object",
    "properties": {
        "parties": {"type": "array", "items": {"type": "string"}, "description": "Party names copied verbatim from the text."},
        "dates": {"type": "array", "items": {"type": "object", "properties": {"value": {"type": "string"}, "kind": {"type": "string"}}, "required": ["value"]}, "description": "Dates copied verbatim from the text."},
        "amounts": {"type": "array", "items": {"type": "object", "properties": {"value": {"type": "string"}, "context": {"type": "string"}}, "required": ["value"]}, "description": "Money amounts copied verbatim from the text."},
        "outcome": {"type": ["string", "null"], "description": "Short disposition of a decision (e.g. 'appeal denied'), or null."},
    },
    "required": ["parties", "dates", "amounts", "outcome"],
}


def _scaledown_payload(txt: str) -> dict | None:
    """ScaleDown extract wraps the schema object in {'structured_result': {...}, ...}; unwrap and validate."""
    m = re.search(r"\{.*\}", txt or "", re.S)
    try:
        o = json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None
    if not isinstance(o, dict):
        return None
    if "structured_result" in o:
        o = o["structured_result"]
        if not isinstance(o, dict):
            return None
    for k in ("parties", "dates", "amounts"):
        if k in o and o[k] is None:
            o[k] = []
    o.setdefault("outcome", None)
    return validate_payload(o)


class ScaleDownExtractor(Qwen3JsonExtractor):
    """ScaleDown's hosted extraction model over OpenRouter chat completions ($0.04/M input tokens; needs OPENROUTER_API_KEY).
    Sends response_format json_schema (without strict) and maps structured_result onto the common validated payload."""
    backend = "scaledown-extract"
    _parse = staticmethod(_scaledown_payload)

    def __init__(self, transport=None):
        from pipeline.models.systemone import HttpTransport
        self.t = transport or HttpTransport("scaledown-extract")

    def _reply(self, msgs) -> str:
        rf = {"type": "json_schema", "json_schema": {"name": "legal_extract", "schema": _SCALEDOWN_SCHEMA}}
        return self.t.post({"messages": msgs, "temperature": 0, "response_format": rf})["choices"][0]["message"]["content"] or ""


BACKENDS = {"gliner2": GLiNER2Extractor, "nuextract2": NuExtract2Extractor, "qwen3-1.7b-json": Qwen3JsonExtractor,
            "scaledown-extract": ScaleDownExtractor}


def get(backend: str):
    return BACKENDS[backend]()
