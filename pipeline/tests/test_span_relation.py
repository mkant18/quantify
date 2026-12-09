import threading
import time

from pipeline.models import span_relation as sr
from pipeline.models import span_relation_config as cfg


FIELDS = {"D": "æ [Q]\n end", "Q": "quote", "B": "basis", "I": "issue", "M": "different"}


def links(text, origins):
    def endpoint(field):
        start, end = origins[field]
        return {"start": start, "end": end, "text": text[start:end]}

    draft, quote = endpoint("draft"), endpoint("quote")
    raw = {label: [] for label in cfg.NATIVE_PROMPTS.values()}
    for facet in cfg.FACETS:
        raw[cfg.NATIVE_PROMPTS[f"supports_{facet}"]].append({"head": draft, "tail": quote})
    return raw, endpoint


def test_native_key_and_offset_validation_preserves_conflicts():
    text, origins = sr.serialize(FIELDS)
    raw, endpoint = links(text, origins)
    assert sr.validate_result(raw, text, origins)["decision"] == "supported"
    raw[cfg.NATIVE_PROMPTS["supports_qualification"]] = [
        {"head": endpoint("draft"), "tail": endpoint("issue")},
        {"head": endpoint("quote"), "tail": endpoint("draft")},
    ]
    info = sr.validate_result(raw, text, origins)
    assert info["decision"] == "unknown" and info["ignored_links"] == 2
    raw[cfg.NATIVE_PROMPTS["conflicts_effect"]] = [{"head": endpoint("draft"), "tail": endpoint("differences")}]
    info = sr.validate_result(raw, text, origins)
    assert info["decision"] == "contradicted"
    effect = info["facets"][3]
    assert effect["support"] and effect["conflict"] == [{
        "head": {"field": "draft", "start": 0, "end": len(FIELDS["D"])},
        "tail": {"field": "differences", "start": 0, "end": len(FIELDS["M"])},
    }]
    raw[cfg.NATIVE_PROMPTS["conflicts_actor"]] = [
        {"head": endpoint("draft"), "tail": {**endpoint("quote"), "text": "incorrect"}}
    ]
    info = sr.validate_result(raw, text, origins)
    assert info["problem"] == sr.INVALID and "decision" not in info
    assert info["facets"][3]["conflict"] == effect["conflict"]


def test_rejects_missing_native_keys_and_crossed_fields():
    text, origins = sr.serialize(FIELDS)
    raw, endpoint = links(text, origins)
    prompt = cfg.NATIVE_PROMPTS["supports_actor"]
    line = raw.pop(prompt)
    assert sr.validate_result(raw, text, origins)["problem"] == sr.INVALID
    raw["supports_actor"] = line
    assert sr.validate_result(raw, text, origins)["problem"] == sr.INVALID
    del raw["supports_actor"]
    start, end = endpoint("quote")["start"], endpoint("basis")["end"]
    raw[prompt] = [{"head": endpoint("draft"), "tail": {"start": start, "end": end, "text": text[start:end]}}]
    assert sr.validate_result(raw, text, origins)["problem"] == sr.INVALID


class Engine:
    def __init__(self):
        self.calls = []

    def reset_batch(self):
        pass

    def inspect(self, text):
        return {"prompt_tokens": 44}, sr.CONTEXT if "x" in text else None

    def extract(self, texts, *, deadline):
        self.calls.append(texts)
        empty = {label: [] for label in cfg.NATIVE_PROMPTS.values()}
        return [empty for _ in texts]


def test_native_batches_keep_order_and_fail_closed_on_short_result():
    engine = Engine()
    pairs = [{**FIELDS, "D": value} for value in ("a", "b", "x", "d", "e", "f")]
    rows = sr.assess_batch(engine, pairs, time.monotonic() + 60)
    assert [len(batch) for batch in engine.calls] == [2, 2, 1]
    assert [data.get("decision") for _, data in rows] == ["unknown", "unknown", None, "unknown", "unknown", "unknown"]
    assert rows[2][1]["problem"] == sr.CONTEXT

    calls = []
    engine.extract = lambda batch, **kw: calls.append(batch) or []
    rows = sr.assess_batch(engine, pairs, time.monotonic() + 60)
    assert len(calls) == 1
    assert [data["problem"] for _, data in rows] == [sr.INVALID, sr.INVALID, sr.CONTEXT, sr.INVALID, sr.INVALID, sr.INVALID]


def test_timeout_preserves_owner_and_never_commits_late_outputs(monkeypatch):
    native_entered, finish = threading.Event(), threading.Event()

    class Slow(Engine):
        def extract(self, texts, *, deadline):
            native_entered.set()
            assert finish.wait(2)
            return super().extract(texts, deadline=deadline)

    monkeypatch.setattr(cfg, "DEADLINE_S", 0.15)
    assessor = sr.SpanRelationAssessor(lambda *args, **kwargs: Slow())
    first, second = {}, {}
    fields = {k: v for k, v in FIELDS.items() if k != "D"}
    try:
        assert assessor.assess("a", [(("key", 1), fields, first)]) == [sr.TIME_LIMIT]
        assert native_entered.is_set()
        assert assessor.assess("b", [(("key", 2), fields, second)]) == [sr.BUSY]
    finally:
        finish.set()
    assert assessor._lock.acquire(timeout=2)
    assessor._lock.release()
    assert not first["accepted"] and first["span_relation"]["problem"] == sr.NOT_ASSESSED
    assert not second["accepted"]
