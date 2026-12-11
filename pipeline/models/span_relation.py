"""Native GLiNER2 relation assessment with source-local offsets."""

from __future__ import annotations

import json
import os
import queue
import subprocess
import threading
import time
from pathlib import Path

from . import span_relation_config as cfg

INVALID = "reference_span_relation_invalid"
COVERAGE = "reference_span_relation_processor_coverage"
CONTEXT = "reference_span_relation_context_limit"
TIME_LIMIT = "reference_span_relation_time_limit"
UNAVAILABLE = "reference_span_relation_unavailable"
MEMORY = "reference_span_relation_memory_limit"
BUSY = "reference_span_relation_busy"
NOT_ASSESSED = "reference_span_relation_not_assessed"


def serialize(fields):
    """Build source bounds from lengths, never by parsing delimiter-like source text."""
    parts, origins = [], {}
    cursor = 0
    for key, field in cfg.FIELDS.items():
        value = fields[key]
        prefix, suffix = cfg.FIELD_FORMAT.format(key=key, text="{text}").split("{text}")
        start = cursor + len(prefix)
        origins[field] = (start, start + len(value))
        part = prefix + value + suffix
        parts.append(part)
        cursor += len(part)
    return "".join(parts) + cfg.SUFFIX, origins


def _endpoint(value, text, origins):
    if type(value) is not dict or value.keys() != {"start", "end", "text"}:
        raise ValueError(INVALID)
    start, end, surface = value["start"], value["end"], value["text"]
    if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
            or type(surface) is not str or not surface.strip() or text[start:end] != surface):
        raise ValueError(INVALID)
    matches = [(field, offset) for field, (offset, stop) in origins.items() if offset <= start < end <= stop]
    if len(matches) != 1:
        raise ValueError(INVALID)
    field, offset = matches[0]
    return {"field": field, "start": start - offset, "end": end - offset}


def validate_result(raw, text, origins):
    if type(raw) is not dict:
        return {"problem": INVALID}
    invalid = raw.keys() != set(cfg.NATIVE_PROMPTS.values())
    facets = []
    ignored = 0
    for facet in cfg.FACETS:
        support, conflict = [], []
        for disposition, links in (("supports", support), ("conflicts", conflict)):
            label = f"{disposition}_{facet}"
            proposals = raw.get(cfg.NATIVE_PROMPTS[label])
            if type(proposals) is not list:
                invalid = True
                continue
            for proposal in proposals:
                try:
                    if type(proposal) is not dict or proposal.keys() != {"head", "tail"}:
                        raise ValueError(INVALID)
                    head, tail = (_endpoint(proposal[side], text, origins) for side in ("head", "tail"))
                except ValueError:
                    invalid = True
                    continue
                if head["field"] != "draft" or tail["field"] == "draft" or (
                    disposition == "supports" and tail["field"] not in {"quote", "basis"}
                ):
                    ignored += 1
                    continue
                links.append({"head": head, "tail": tail})
        status = "contradicted" if conflict else "supported" if support else "unknown"
        facets.append({"facet": facet, "status": status, "support": support, "conflict": conflict})
    findings = {"problem": INVALID if invalid else None, "facets": facets, "ignored_links": ignored}
    if not invalid:
        statuses = {f["status"] for f in facets}
        findings["decision"] = (
            "contradicted" if "contradicted" in statuses else "unknown" if "unknown" in statuses else "supported"
        )
    return findings


def elapsed_since(started):
    """Seconds since a run's start, resolved on whichever clock produced the timestamp.

    Run-level `started` stamps are wall clock (time.time()), while internal deadlines here are
    monotonic. Elapsed time is clock-invariant, but the two clocks must never be differenced
    against each other, so the timestamp's own clock is selected before subtracting."""
    wall, mono = time.time(), time.monotonic()
    return wall - started if started > mono else mono - started


def batch_coverage_ok(processor, texts, starts, ends, prompts):
    """Every word the splitter sees must match the encoder offsets, with each task prompt present.
    The splitter runs once per text so repeated coverage checks cannot drift apart."""
    for text, start, end, prompt in zip(texts, starts, ends, prompts, strict=True):
        splits = processor.word_splitter(text, lower=True)
        if ([word_start for _, word_start, _ in splits] != start
                or [word_end for _, _, word_end in splits] != end
                or [item[2] for item in prompt] != list(cfg.NATIVE_PROMPTS.values())):
            return False
    return True


def analyze_tokens(processor, schema_dict, text, context_limit=cfg.CONTEXT_TOKENS):
    """Verify that every model word and all ten described tasks reached the encoder input."""
    record = processor.transform_record(text, schema_dict, max_len=cfg.WORD_CAP)
    tokens = len(record.input_ids)
    stats = {"prompt_tokens": tokens, "word_tokens": len(record.text_tokens)}
    expected_tasks = list(cfg.NATIVE_PROMPTS.values())
    task_prompts = [fragment[2] for fragment in record.schema_tokens_list]
    words = [(start, end) for _, start, end in processor.word_splitter(text, lower=True)]
    covered = set(position for kind, position, _ in record.mapped_indices if kind == "text")
    actual = list(zip(record.start_token_idx, record.end_token_idx))
    # A special-token alias or a word that produces no subwords must not silently shift offsets.
    if (record.text != text or task_prompts != expected_tasks or record.task_types != ["relations"] * len(expected_tasks)
            or not all(len(markers) == 3 for markers in record.schema_special_positions)
            or actual != words or len(covered) != len(words)
            or any(not (0 <= start < end <= len(text)) for start, end in actual)
            or any(text[previous_end:start].strip()
                   for (_, previous_end), (start, _) in zip([(0, 0), *actual], [*actual, (len(text), len(text))]))):
        return stats, COVERAGE
    return stats, CONTEXT if tokens > context_limit else None


class LocalEngine:
    def __init__(self, path, expected_sha, *, context_limit=cfg.CONTEXT_TOKENS, deadline=float("inf")):
        if not path or len(expected_sha or "") != 64:
            raise ValueError(UNAVAILABLE)
        snapshot = Path(path).resolve()
        if cfg.snapshot_identity(snapshot)["sha256"] != expected_sha:
            raise ValueError(UNAVAILABLE)
        if time.monotonic() >= deadline:
            raise ValueError(TIME_LIMIT)
        import torch
        from gliner2 import GLiNER2

        self.torch = torch
        self.memory = []
        self.mask_lengths = []
        self._prepared_stats = {}
        self.context_limit = context_limit
        self.fault = None
        self.model = None
        props = torch.cuda.get_device_properties(cfg.DEVICE)
        if (props.name != cfg.GPU_NAME or (props.major, props.minor) != cfg.GPU_CAPABILITY
                or props.total_memory != cfg.GPU_TOTAL_BYTES):
            raise ValueError(UNAVAILABLE)
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        torch.cuda.set_per_process_memory_fraction(cfg.ALLOCATOR_BYTES / props.total_memory, cfg.DEVICE)
        if not self.check_memory("before_load", require_allowance=True):
            raise ValueError(MEMORY)
        if time.monotonic() >= deadline:
            raise ValueError(TIME_LIMIT)

        class CheckedGLiNER2(GLiNER2):
            def _extract_from_batch(model, batch, *args, **kwargs):
                lengths = batch.attention_mask.sum(dim=1).tolist()
                expected = [self._prepared_stats[t]["prompt_tokens"] for t in batch.original_texts]
                if lengths != expected or not batch_coverage_ok(
                    model.processor, batch.original_texts, batch.start_mappings, batch.end_mappings,
                    batch.schema_tokens_list,
                ):
                    raise ValueError(COVERAGE)
                self.mask_lengths.append(lengths)
                return super()._extract_from_batch(batch, *args, **kwargs)

            def encode_tokens(model, batch, hidden_states=None):
                if time.monotonic() >= self._forward_deadline:
                    raise ValueError(TIME_LIMIT)
                states = super().encode_tokens(batch, hidden_states)
                if not bool(torch.isfinite(states).all()):
                    raise ValueError(INVALID)
                return states

        try:
            self.model = CheckedGLiNER2.from_pretrained(
                str(snapshot), local_files_only=True, map_location="cpu", compile=False,
                attention_backend=cfg.ATTENTION_BACKEND, word_splitter=cfg.WORD_SPLITTER,
            ).to(device=cfg.DEVICE, dtype=getattr(torch, cfg.DTYPE)).eval()
            self.synchronize()
        except torch.OutOfMemoryError:
            self.dispose(MEMORY)
            raise ValueError(MEMORY) from None
        if not self.check_memory("after_load"):
            self.dispose(MEMORY)
            raise ValueError(MEMORY)
        param = next(self.model.parameters())
        if (str(param.device) != cfg.DEVICE or param.dtype != getattr(torch, cfg.DTYPE)
                or self.model.max_width != cfg.MAX_WIDTH
                or self.model.encoder.config.max_position_embeddings != cfg.ENCODER_POSITIONS):
            raise ValueError(UNAVAILABLE)
        self.model.strict_extraction = True
        self.schema = self.model.create_schema().relations(cfg.RELATIONS)
        self.schema_dict = self.schema.build()

    def inspect(self, text):
        stats, problem = analyze_tokens(self.model.processor, self.schema_dict, text, self.context_limit)
        if not problem:
            self._prepared_stats[text] = stats
        return stats, problem

    def reset_batch(self):
        self._prepared_stats.clear()
        self.mask_lengths.clear()

    def extract(self, texts, *, deadline):
        if self.fault:
            raise ValueError(self.fault)
        if not self.check_memory("before_forward", require_allowance=True):
            raise ValueError(MEMORY)
        self._forward_deadline = deadline
        try:
            outputs = self.model.batch_extract(
                texts, self.schema, batch_size=cfg.BATCH, threshold=cfg.THRESHOLD,
                num_workers=cfg.NUM_WORKERS, include_spans=True, include_confidence=False,
                format_results=False, max_len=cfg.WORD_CAP,
            )
            self.synchronize()
        except self.torch.OutOfMemoryError:
            self.dispose(MEMORY)
            raise ValueError(MEMORY) from None
        if not self.check_memory("after_forward"):
            self.dispose(MEMORY)
            raise ValueError(MEMORY)
        return outputs

    def check_memory(self, phase, *, require_allowance=False):
        cuda = self.torch.cuda
        free, total = cuda.mem_get_info(cfg.DEVICE)
        # Under Windows WDDM, CUDA's available virtual memory can exceed NVSMI's physical reading.
        command = ["nvidia-smi", "-i", "0", "--query-gpu=name,uuid,memory.free", "--format=csv,noheader,nounits"]
        try:
            reading = subprocess.run(command, capture_output=True, text=True, check=True, timeout=1,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            name, uuid, amount = (part.strip() for part in reading.stdout.split(","))
            if name != cfg.GPU_NAME or uuid.lower().removeprefix("gpu-") != self._gpu_uuid():
                raise ValueError(MEMORY)
            physical_free = int(amount) * 1024 ** 2
        except (OSError, subprocess.SubprocessError, ValueError):
            self.memory.append({"phase": phase, "cuda_free_bytes": free, "total_bytes": total, "safe": False,
                                "problem": "nvsmi_missing_or_wrong_device"})
            return False
        reserved = cuda.memory_reserved(cfg.DEVICE)
        needed = cfg.HEADROOM_BYTES + (max(0, cfg.ALLOCATOR_BYTES - reserved) if require_allowance else 0)
        safe = min(free, physical_free) >= needed and reserved <= cfg.ALLOCATOR_BYTES
        self.memory.append({"phase": phase, "gpu_uuid": uuid, "cuda_free_bytes": free,
                            "nvsmi_free_bytes": physical_free, "effective_free_bytes": min(free, physical_free),
                            "total_bytes": total, "reserved_bytes": reserved, "required_free_bytes": needed,
                            "peak_allocated_bytes": cuda.max_memory_allocated(cfg.DEVICE),
                            "peak_reserved_bytes": cuda.max_memory_reserved(cfg.DEVICE), "safe": safe})
        return safe

    def _gpu_uuid(self):
        return str(self.torch.cuda.get_device_properties(cfg.DEVICE).uuid).lower().removeprefix("gpu-")

    def dispose(self, reason):
        self.fault = reason
        self.model = None
        self.torch.cuda.empty_cache()
        self.check_memory("after_disposal")

    def synchronize(self):
        self.torch.cuda.synchronize(cfg.DEVICE)


def _qualified_engine(path, expected_sha, *, deadline):
    receipt_path = os.getenv(cfg.QUALIFIED_ENV)
    if not receipt_path:
        raise ValueError(UNAVAILABLE)
    try:
        receipt = json.loads(Path(receipt_path).read_bytes())
        context_limit = cfg.qualification(receipt, expected_sha)
    except (OSError, TypeError, KeyError, ValueError) as exc:
        raise ValueError(UNAVAILABLE) from exc
    return LocalEngine(path, expected_sha, context_limit=context_limit, deadline=deadline)


def assess_batch(engine, pairs, deadline):
    engine.reset_batch()
    prepared = [serialize(fields) for fields in pairs]
    rows, pending = [], []
    for index, (text, _) in enumerate(prepared):
        if time.monotonic() >= deadline:
            rows.append((None, {"problem": TIME_LIMIT}))
            continue
        stats, problem = engine.inspect(text)
        rows.append((None, {**stats, "problem": problem}))
        if problem is None:
            pending.append(index)
    problem = None
    for first in range(0, len(pending), cfg.BATCH):
        indices = pending[first:first + cfg.BATCH]
        if time.monotonic() >= deadline:
            problem = TIME_LIMIT
        if problem is None:
            try:
                outputs = engine.extract([prepared[i][0] for i in indices], deadline=deadline)
                if type(outputs) is not list or len(outputs) != len(indices):
                    problem = INVALID
            except Exception as exc:
                known = {MEMORY, COVERAGE, TIME_LIMIT, INVALID}
                problem = str(exc) if isinstance(exc, ValueError) and str(exc) in known else UNAVAILABLE
        for position, index in enumerate(indices):
            data = rows[index][1]
            if time.monotonic() >= deadline:
                data["problem"] = TIME_LIMIT
            elif problem:
                data["problem"] = problem
            else:
                raw = outputs[position]
                data.update(validate_result(raw, *prepared[index]))
                rows[index] = (raw, data)
    return rows


class SpanRelationAssessor:
    """A single model owner that keeps its lock until work actually returns."""

    def __init__(self, engine_factory=_qualified_engine):
        self._factory = engine_factory
        self._engine = None
        self._lock = threading.Lock()

    def assess(self, text, candidates, *, request_started=None, diagnostics=None):
        for order, (_, _, evidence) in enumerate(candidates, 1):
            evidence["accepted"] = False
            evidence["span_relation"] = {"order": order, "problem": NOT_ASSESSED}
        if not candidates:
            return []
        if len(candidates) > cfg.MAX_CANDIDATES:
            return [INVALID]
        remaining = cfg.DEADLINE_S if request_started is None else cfg.DEADLINE_S - elapsed_since(request_started)
        deadline = time.monotonic() + remaining
        if remaining <= 0:
            return [TIME_LIMIT]
        if not self._lock.acquire(timeout=min(cfg.LOCK_WAIT_S, remaining)):
            return [BUSY]
        result = queue.Queue(maxsize=1)

        def work():
            try:
                if time.monotonic() >= deadline:
                    result.put((None, TIME_LIMIT, None))
                    return
                if self._engine is None:
                    self._engine = self._factory(os.getenv(cfg.SNAPSHOT_ENV), os.getenv(cfg.DIGEST_ENV), deadline=deadline)
                pairs = [{"D": text, **fields} for _, fields, _ in candidates]
                rows = assess_batch(self._engine, pairs, deadline)
                memory = getattr(self._engine, "memory", [])
                result.put((rows, None, memory.copy() if diagnostics is not None else None))
                memory.clear()
            except Exception as exc:
                reason = str(exc) if isinstance(exc, ValueError) and str(exc) in {MEMORY, TIME_LIMIT} else UNAVAILABLE
                result.put((None, reason, None))
            finally:
                self._lock.release()

        started = time.monotonic()
        try:
            threading.Thread(target=work, name="span-relation", daemon=True).start()
        except RuntimeError:
            self._lock.release()
            return [UNAVAILABLE]
        try:
            rows, fault, memory = result.get(timeout=max(0, deadline - time.monotonic()))
        except queue.Empty:
            return [TIME_LIMIT]
        if time.monotonic() >= deadline:
            return [TIME_LIMIT]
        if rows is None:
            return [fault]
        problems = []
        batch_ms = round((time.monotonic() - started) * 1000, 3)
        for order, ((key, _, evidence), (raw, result_data)) in enumerate(zip(candidates, rows, strict=True), 1):
            data = {"order": order, "batch_ms": batch_ms, **result_data}
            evidence["span_relation"] = data
            evidence["accepted"] = data.get("decision") == "supported"
            if diagnostics is not None:
                metrics = {"gpu_memory": memory} if order == 1 else {}
                diagnostics({"case_key": key[0], "clause_id": key[1], "raw_model_output": raw, **data, **metrics})
            if data["problem"]:
                problems.append(data["problem"])
        return list(dict.fromkeys(problems))


SPAN_RELATION_ASSESSOR = SpanRelationAssessor()
