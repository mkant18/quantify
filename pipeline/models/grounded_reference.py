"""Exact span attribution and deadline-bounded local compatibility checks."""

from __future__ import annotations

import json
import os
import queue
import re
import threading
import time
from pathlib import Path

from . import grounded_reference_config as cfg

INVALID = "reference_grounded_invalid"
TRUNCATED = "reference_grounded_truncated"
TIME_LIMIT = "reference_grounded_time_limit"
UNAVAILABLE = "reference_grounded_unavailable"
BUSY = "reference_grounded_busy"
NOT_ASSESSED = "reference_grounded_not_assessed"
_BOUNDARY = re.compile(r"[.!?;](?=\s|$)|[\r\n]+")


def indexed_spans(fields):
    """Keep sequential labels, exact Python offsets and all source characters."""
    payload, spans = {}, {}
    for field, text in fields.items():
        offsets = []
        start = 0
        for boundary in _BOUNDARY.finditer(text):
            end = boundary.end()
            if text[start:end].strip():
                offsets.append((start, end))
                start = end
        if text[start:].strip():
            offsets.append((start, len(text)))
        elif offsets:
            offsets[-1] = (offsets[-1][0], len(text))
        field_spans = []
        for i, (start, end) in enumerate(offsets, 1):
            label = f"{field}{i}"
            field_spans.append((label, text[start:end]))
            spans[label] = {"field": cfg.FIELDS[field], "start": start, "end": end}
        payload[cfg.FIELDS[field]] = field_spans
    return payload, spans


def _selectors(labels, spans, draft):
    if type(labels) is not list or not 1 <= len(labels) <= 2:
        raise ValueError(INVALID)
    if any(type(label) is not str or label not in spans or label.startswith("D") != draft for label in labels):
        raise ValueError(INVALID)
    if len(set(labels)) != len(labels):
        raise ValueError(INVALID)
    return [spans[label] for label in labels]


def validate_reply(text, spans):
    payload = json.loads(text)
    if type(payload) is not list or len(payload) != len(cfg.FACETS):
        raise ValueError(INVALID)
    facets = []
    for index, (facet, row) in enumerate(zip(cfg.FACETS, payload, strict=True)):
        if type(row) is not list or not row or type(row[0]) is not str:
            raise ValueError(INVALID)
        status = row[0]
        if status == "U" and len(row) == 1:
            facets.append({"facet": facet, "status": "unknown", "essential": True})
            continue
        if not ((status in {"S", "C"} and len(row) == 3)
                or (status == "N" and len(row) == 4 and index in {0, 4})):
            raise ValueError(INVALID)
        draft, reference = _selectors(row[1], spans, True), _selectors(row[2], spans, False)
        if status in {"S", "N"} and not any(s["field"] in {"quote", "basis"} for s in reference):
            raise ValueError(INVALID)
        if status == "N" and (type(row[3]) is not str or not 1 <= len(row[3].strip()) <= 200):
            raise ValueError(INVALID)
        facets.append({"facet": facet, "status": {"S": "supported", "C": "contradicted", "N": "nonmaterial"}[status],
                       "essential": status != "N", "draft": draft, "reference": reference})
    statuses = {row["status"] for row in facets}
    decision = "contradicted" if "contradicted" in statuses else "unknown" if "unknown" in statuses else "supported"
    return {"decision": decision, "facets": facets}


class _LocalEngine:
    def __init__(self):
        snapshot = os.getenv(cfg.SNAPSHOT_ENV)
        expected_sha = os.getenv(cfg.DIGEST_ENV)
        if not snapshot or len(expected_sha or "") != 64:
            raise ValueError(UNAVAILABLE)
        path = Path(snapshot).resolve()
        if cfg.snapshot_identity(path)["sha256"] != expected_sha:
            raise ValueError(UNAVAILABLE)

        import torch
        from transformers import AutoModelForCausalLM, AutoTokenizer

        options = {"local_files_only": True, "trust_remote_code": False}
        self.tokenizer = AutoTokenizer.from_pretrained(path, **options)
        self.model = AutoModelForCausalLM.from_pretrained(
            path, **options, device_map=cfg.DEVICE, dtype=getattr(torch, cfg.DTYPE), use_safetensors=True,
        ).eval()

    def reply(self, payload, deadline):
        import torch
        from transformers import StoppingCriteria, StoppingCriteriaList

        class EndAtDeadline(StoppingCriteria):
            def __call__(self, input_ids, scores, **kwargs):
                return time.monotonic() >= deadline

        serialized = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
        messages = [{"role": "system", "content": cfg.SYSTEM + cfg.GRAMMAR},
                    {"role": "user", "content": cfg.USER_FORMAT.format(serialized)}]
        inputs = self.tokenizer.apply_chat_template(messages, enable_thinking=False, tokenize=True, truncation=False,
                                                     add_generation_prompt=True, return_tensors="pt", return_dict=True)
        tokens = int(inputs["input_ids"].shape[1])
        if tokens > cfg.CONTEXT_TOKENS - cfg.OUTPUT_TOKENS:
            return None, tokens, TRUNCATED
        if time.monotonic() >= deadline:
            return None, tokens, TIME_LIMIT
        with torch.inference_mode():
            output = self.model.generate(**inputs, do_sample=False, num_beams=1, use_cache=True,
                                         max_new_tokens=cfg.OUTPUT_TOKENS,
                                         stopping_criteria=StoppingCriteriaList([EndAtDeadline()]))
        suffix = output[0, tokens:]
        raw = self.tokenizer.decode(suffix, skip_special_tokens=False, clean_up_tokenization_spaces=False)
        last = int(suffix[-1]) if len(suffix) else None
        eos = self.model.generation_config.eos_token_id
        ended = last in (eos if isinstance(eos, list) else [eos])
        reply = self.tokenizer.decode(suffix[:-1], skip_special_tokens=False,
                                      clean_up_tokenization_spaces=False) if ended else None
        problem = TIME_LIMIT if time.monotonic() >= deadline else None if ended else TRUNCATED
        return (raw, reply), tokens, problem


class GroundedAssessor:
    """One model owner across requests, including after a deadline expires."""

    def __init__(self, engine_factory=_LocalEngine):
        self._factory = engine_factory
        self._engine = None
        self._lock = threading.Lock()

    def assess(self, text, candidates, *, request_started=None, diagnostics=None):
        for order, (_, _, evidence) in enumerate(candidates, 1):
            evidence["accepted"] = False
            evidence["grounded"] = {"order": order, "problem": NOT_ASSESSED}
        remaining = cfg.DEADLINE_S if request_started is None else cfg.DEADLINE_S - (time.time() - request_started)
        deadline = time.monotonic() + max(0, remaining)
        if remaining <= 0:
            return [TIME_LIMIT]
        if not self._lock.acquire(timeout=min(cfg.LOCK_WAIT_S, remaining)):
            return [BUSY]

        results = queue.Queue()

        def work():
            try:
                if self._engine is None:
                    self._engine = self._factory()
                for order, (key, fields, _) in enumerate(candidates, 1):
                    if time.monotonic() >= deadline:
                        break
                    started = time.monotonic()
                    payload, spans = indexed_spans({"D": text, **fields})
                    replies, tokens, problem = self._engine.reply(payload, deadline)
                    if time.monotonic() >= deadline:
                        problem = TIME_LIMIT
                    data = {"order": order, "prompt_tokens": tokens}
                    raw, parsed = replies if replies is not None else (None, None)
                    if problem is None:
                        try:
                            data.update(validate_reply(parsed, spans))
                        except (ValueError, TypeError, RecursionError):
                            problem = INVALID
                    data.update(problem=problem, ms=round((time.monotonic() - started) * 1000, 3))
                    if diagnostics is not None:
                        diagnostics({"case_key": key[0], "clause_id": key[1], "raw_model_output": raw, **data})
                    results.put((key, data))
            except Exception as exc:
                results.put((None, {"problem": UNAVAILABLE, "error_class": type(exc).__name__}))
            finally:
                self._lock.release()
                results.put((None, None))

        worker = threading.Thread(target=work, name="grounded-reference", daemon=True)
        try:
            worker.start()
        except RuntimeError:
            self._lock.release()
            return [UNAVAILABLE]
        problems = []
        processed = 0
        evidence_by_key = {key: evidence for key, _, evidence in candidates}
        while True:
            try:
                key, data = results.get(timeout=max(0, deadline - time.monotonic()))
            except queue.Empty:
                return list(dict.fromkeys([*problems, TIME_LIMIT]))
            if time.monotonic() >= deadline:
                return list(dict.fromkeys([*problems, TIME_LIMIT]))
            if data is None:
                if processed != len(candidates) and not problems:
                    problems.append(UNAVAILABLE)
                return list(dict.fromkeys(problems))
            if data["problem"]:
                problems.append(data["problem"])
            if key is not None:
                processed += 1
                evidence = evidence_by_key[key]
                evidence["grounded"] = data
                evidence["accepted"] = data.get("decision") == "supported"


GROUNDED_ASSESSOR = GroundedAssessor()
