"""Deadline-bounded CUDA grounded assessment using native causal cache chunks."""

from __future__ import annotations

import json
import os
from pathlib import Path
import queue
import subprocess
import threading
import time

from . import grounded_reference as grounded
from .grounded_constraint_protocol import Cursor, Protocol, hash_json

REPO = grounded.cfg.REPO
DEVICE = "cuda:0"
DTYPE = "bfloat16"
ATTENTION = "sdpa"
CONTEXT_TOKENS = grounded.cfg.CONTEXT_TOKENS
OUTPUT_TOKENS = grounded.cfg.OUTPUT_TOKENS
MAX_CLAUSES = grounded.cfg.MAX_CLAUSES
DEADLINE_S = grounded.cfg.DEADLINE_S
LOCK_WAIT_S = grounded.cfg.LOCK_WAIT_S
BATCH = 12
MAX_PAIRS = 12
GIB = 1024 ** 3
ALLOCATOR = 11 * GIB // 2
HEADROOM = 2 * GIB
PHYSICAL_INTERVAL_S = 0.5
GPU_NAME = "NVIDIA GeForce RTX 4080 SUPER"
GPU_BYTES = 17170956288
SNAPSHOT_ENV = "QUANTIFY_CONSTRAINED_SNAPSHOT"
RECEIPT_ENV = "QUANTIFY_CONSTRAINED_STRUCTURAL_RECEIPT"
DIGEST_ENV = "QUANTIFY_CONSTRAINED_IDENTITY"
MEMORY = "reference_grounded_constrained_memory"
INVALID = "reference_grounded_constrained_invalid"
CONTEXT = "reference_grounded_constrained_context"
TIME_LIMIT = "reference_grounded_constrained_time_limit"
UNAVAILABLE = "reference_grounded_constrained_unavailable"
BUSY = "reference_grounded_constrained_busy"
NOT_ASSESSED = "reference_grounded_constrained_not_assessed"


def settings():
    return {"device": DEVICE, "dtype": DTYPE, "attention": ATTENTION, "max_clauses": MAX_CLAUSES,
            "context_tokens": CONTEXT_TOKENS, "output_tokens_including_eos": OUTPUT_TOKENS,
            "deadline_s": DEADLINE_S, "owner_lock_s": LOCK_WAIT_S, "batch": BATCH, "max_pairs": MAX_PAIRS,
            "allocator_bytes": ALLOCATOR, "headroom_bytes": HEADROOM, "hardware": GPU_NAME,
            "gpu_bytes": GPU_BYTES, "capability": [8, 9], "tf32": False, "sampling": False,
            "physical_memory_cadence_s": PHYSICAL_INTERVAL_S, "native_use_cache": True, "retries": 0}


def prompt(tokenizer, fields):
    payload, spans = grounded.indexed_spans({key: fields[key] for key in grounded.cfg.FIELDS})
    cfg = grounded.cfg
    serialized = json.dumps(payload, ensure_ascii=False).replace("<", r"\u003c")
    messages = [{"role": "system", "content": cfg.SYSTEM + cfg.GRAMMAR},
                {"role": "user", "content": cfg.USER_FORMAT.format(serialized)}]
    ids = tokenizer.apply_chat_template(messages, enable_thinking=False, tokenize=True, truncation=False,
                                        add_generation_prompt=True, return_dict=True)["input_ids"]
    return ids, spans


def pad_rows(rows, pad):
    width = max(map(len, rows))
    return ([[pad] * (width - len(row)) + row for row in rows],
            [[0] * (width - len(row)) + [1] * len(row) for row in rows])


def require_time(deadline):
    if time.monotonic() >= deadline:
        raise ValueError(TIME_LIMIT)


def elapsed_since(started):
    """Seconds since a run's start, resolved on whichever clock produced the timestamp.

    Run-level `started` stamps are wall clock (time.time()), while internal deadlines here are
    monotonic. Elapsed time is clock-invariant, but the two clocks must never be differenced
    against each other, so the timestamp's own clock is selected before subtracting."""
    wall, mono = time.time(), time.monotonic()
    return wall - started if started > mono else mono - started


class Memory:
    def __init__(self, torch):
        self.cuda = torch.cuda
        self.samples = []
        p = self.cuda.get_device_properties(DEVICE)
        if (p.name != GPU_NAME or (p.major, p.minor) != (8, 9) or p.total_memory != GPU_BYTES
                or not self.cuda.is_bf16_supported(including_emulation=False)):
            raise ValueError(UNAVAILABLE)
        self.uuid = str(p.uuid).lower().removeprefix("gpu-")
        self.cuda.set_per_process_memory_fraction(ALLOCATOR / p.total_memory, DEVICE)
        self.last_physical = float("-inf")

    def check(self, phase, *, physical=False, admit=False):
        free, total = self.cuda.mem_get_info(DEVICE)
        reserved = self.cuda.memory_reserved(DEVICE)
        required = HEADROOM + (max(0, ALLOCATOR - reserved) if admit else 0)
        if not (physical or time.monotonic() - self.last_physical >= PHYSICAL_INTERVAL_S):
            if free < required or reserved > ALLOCATOR:
                raise ValueError(MEMORY)
            return
        data = {"phase": phase, "cuda_free_bytes": free, "total_bytes": total, "gpu_uuid": self.uuid,
                "peak_allocated_bytes": self.cuda.max_memory_allocated(DEVICE),
                "peak_reserved_bytes": self.cuda.max_memory_reserved(DEVICE), "reserved_bytes": reserved,
                "required_free_bytes": required}
        self.samples.append(data)
        try:
            cmd = ["nvidia-smi", "-i", "0", "--query-gpu=name,uuid,memory.free", "--format=csv,noheader,nounits"]
            reading = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=1,
                                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            name, uuid, amount = (value.strip() for value in reading.stdout.split(","))
            if name != GPU_NAME or uuid.lower().removeprefix("gpu-") != self.uuid:
                raise ValueError(MEMORY)
            nvidia_free = int(amount) * 1024 ** 2
        except (OSError, subprocess.SubprocessError, ValueError):
            data["safe"] = False
            raise ValueError(MEMORY) from None
        self.last_physical = time.monotonic()
        effective = min(free, nvidia_free)
        data.update(nvsmi_free_bytes=nvidia_free, effective_free_bytes=effective,
                    safe=effective >= required and reserved <= ALLOCATOR)
        if not data["safe"]:
            raise ValueError(MEMORY)


def tokenizer_and_protocol(snapshot):
    from transformers import AutoTokenizer

    tokenizer = AutoTokenizer.from_pretrained(snapshot, local_files_only=True, trust_remote_code=False)
    eos = tokenizer.convert_tokens_to_ids("<|im_end|>")
    return tokenizer, Protocol(tokenizer, eos)


class LocalEngine:
    def __init__(self, snapshot, tokenizer, protocol, deadline, *, max_prompt_tokens=CONTEXT_TOKENS - OUTPUT_TOKENS):
        require_time(deadline)
        import torch
        from transformers import AutoModelForCausalLM

        self.torch = torch
        self.tokenizer, self.protocol = tokenizer, protocol
        self.max_prompt_tokens = max_prompt_tokens
        self.options_on_device = {}
        torch.backends.cuda.matmul.allow_tf32 = False
        torch.backends.cudnn.allow_tf32 = False
        self.memory = Memory(torch)
        self.model = None
        self.fault = None
        self.memory.check("before_load", physical=True, admit=True)
        require_time(deadline)
        try:
            self.model = AutoModelForCausalLM.from_pretrained(
                snapshot, local_files_only=True, trust_remote_code=False, use_safetensors=True,
                device_map=DEVICE, dtype=torch.bfloat16, attn_implementation=ATTENTION,
            ).eval()
            self.synchronize()
            self.memory.check("after_load", physical=True)
        except (ValueError, torch.OutOfMemoryError):
            self.dispose()
            raise
        if (self.model.config._attn_implementation != ATTENTION
                or any(str(p.device) != DEVICE or p.dtype != torch.bfloat16 for p in self.model.parameters())):
            self.dispose()
            raise ValueError(UNAVAILABLE)

    def synchronize(self):
        self.torch.cuda.synchronize(DEVICE)

    def dispose(self):
        self.model = None
        self.options_on_device.clear()
        self.torch.cuda.empty_cache()
        try:
            self.memory.check("after_disposal", physical=True)
        except ValueError:
            pass

    def select(self, logits, choices):
        torch = self.torch
        selected, valid = [], []
        for row, choice in enumerate(choices):
            if choice is None:
                continue
            options = choice.tokens
            if choice.teacher is None:
                indices = self.options_on_device.get(options) if len(options) > 100 else None
                if indices is None:
                    indices = torch.tensor(options, dtype=torch.long, device=DEVICE)
                    if len(options) > 100:
                        self.options_on_device[options] = indices
                values = logits[row].index_select(0, indices)
                valid.append(torch.isfinite(values).all())
                # Choices are sorted by token ID and torch.argmax selects the first exact tie.
                selected.append(indices[values.argmax(dim=0)])
            else:
                valid.append(torch.isfinite(logits[row, choice.teacher]))
                selected.append(torch.tensor(choice.teacher, dtype=torch.long, device=DEVICE))
        if not bool(torch.stack(valid).all()):
            raise ValueError(INVALID)
        tokens = iter(torch.stack(selected).tolist())
        return [next(tokens) if choice is not None else None for choice in choices]

    def dispatch(self, rows, mask, cache, deadline, *, admitted=False):
        require_time(deadline)
        if not admitted:
            self.memory.check("cached_dispatch")
        require_time(deadline)
        tokens, chunk_mask = pad_rows(rows, self.tokenizer.pad_token_id)
        ids = self.torch.tensor(tokens, dtype=self.torch.long, device=DEVICE)
        current = self.torch.tensor(chunk_mask, dtype=self.torch.long, device=DEVICE)
        mask = current if mask is None else self.torch.cat((mask, current), dim=1)
        if mask.shape[1] > CONTEXT_TOKENS:
            raise ValueError(CONTEXT)
        positions = (mask.cumsum(dim=1) - 1).masked_fill(mask == 0, 1)[:, -ids.shape[1]:]
        output = self.model(input_ids=ids, attention_mask=mask, position_ids=positions, cache=cache,
                            use_cache=True, logits_to_keep=1)
        require_time(deadline)
        if (output.logits.shape[:2] != (len(rows), 1) or output.cache is None
                or output.cache.get_seq_length() != mask.shape[1]):
            raise ValueError(INVALID)
        return output.logits[:, 0], mask, output.cache

    def decode(self, prepared, deadline, *, forced=False):
        if self.fault:
            raise ValueError(self.fault)
        require_time(deadline)
        try:
            self.memory.check("before_microbatch", physical=True, admit=True)
            outputs = self._decode(prepared, deadline, forced)
            self.synchronize()
            self.memory.check("after_microbatch", physical=True)
            require_time(deadline)
            return outputs
        except self.torch.OutOfMemoryError:
            self.fault = MEMORY
            self.dispose()
            raise ValueError(MEMORY) from None
        except ValueError as exc:
            if str(exc) == MEMORY:
                self.fault = MEMORY
                self.dispose()
            raise

    def _decode(self, prepared, deadline, forced):
        rows = [ids for ids, _ in prepared]
        cursors = [Cursor(self.protocol, spans, forced) for _, spans in prepared]
        calls = 1
        with self.torch.inference_mode():
            logits, mask, cache = self.dispatch(rows, None, None, deadline, admitted=True)
            chunks = [cursor.deterministic() for cursor in cursors]
            while any(chunks) or any(cursor.choice is not None for cursor in cursors):
                if any(chunks):
                    logits, mask, cache = self.dispatch(chunks, mask, cache, deadline)
                    calls += 1
                choices = [cursor.choice for cursor in cursors]
                if not any(choices):
                    break
                selected = self.select(logits, choices)
                chunks = []
                for cursor, token in zip(cursors, selected, strict=True):
                    chunk = []
                    if token is not None:
                        cursor.selected(token)
                        chunk = [token, *cursor.deterministic()]
                    chunks.append(chunk)
            expected = [len(row) + len(cursor.tokens) for row, cursor in zip(rows, cursors, strict=True)]
            if mask.sum(dim=1).tolist() != expected:
                raise ValueError(INVALID)
        return [(cursor.reply(), {"output_tokens": len(cursor.tokens), "native_calls": calls,
                                  "model_choices": cursor.scored - cursor.taught, "teacher_choices": cursor.taught,
                                  "deterministic_tokens": len(cursor.tokens) - cursor.scored})
                for cursor in cursors]


def assess_batch(engine, fields, deadline, *, forced=False):
    rows, pending = [], []
    for values in fields:
        if time.monotonic() >= deadline:
            rows.append((None, {"problem": TIME_LIMIT}))
            continue
        ids, spans = prompt(engine.tokenizer, values)
        limit = getattr(engine, "max_prompt_tokens", CONTEXT_TOKENS - OUTPUT_TOKENS)
        if not ids or len(ids) > limit:
            rows.append((None, {"problem": CONTEXT, "prompt_tokens": len(ids)}))
            continue
        pending.append((len(rows), ids, spans))
        rows.append((None, {"problem": NOT_ASSESSED, "prompt_tokens": len(ids)}))
    failure = None
    for first in range(0, len(pending), BATCH):
        group = pending[first:first + BATCH]
        outputs = {}
        if failure is None:
            try:
                decoded = engine.decode([(ids, spans) for _, ids, spans in group], deadline, forced=forced)
                if len(decoded) != len(group):
                    failure = INVALID
                else:
                    outputs = dict(zip([index for index, _, _ in group], decoded, strict=True))
            except ValueError as exc:
                reason = str(exc) if str(exc) in {MEMORY, CONTEXT, TIME_LIMIT, INVALID} else INVALID
                if reason != CONTEXT:
                    failure = reason
                else:
                    # Context overflow belongs to one row, not the microbatch: retry the group row by
                    # row so valid rows still decode and only the oversized row is marked CONTEXT.
                    for index, ids, spans in group:
                        try:
                            outputs[index] = engine.decode([(ids, spans)], deadline, forced=forced)[0]
                        except Exception as row_exc:
                            outputs[index] = (str(row_exc) if isinstance(row_exc, ValueError)
                                              and str(row_exc) in {MEMORY, CONTEXT, TIME_LIMIT, INVALID}
                                              else UNAVAILABLE)
            except Exception:
                failure = UNAVAILABLE
        for index, _, spans in group:
            data = rows[index][1]
            outcome = failure if failure is not None else outputs[index]
            if isinstance(outcome, str):
                data["problem"] = outcome
                continue
            raw, stats = outcome
            data.update(stats)
            try:
                data.update(grounded.validate_reply(raw, spans))
                data["problem"] = None
            except (ValueError, TypeError, RecursionError):
                data["problem"] = INVALID
            rows[index] = (raw, data)
    return rows


def qualified_engine(*, deadline):
    path = os.getenv(SNAPSHOT_ENV)
    expected = os.getenv(DIGEST_ENV)
    receipt = os.getenv(RECEIPT_ENV)
    if not path or not expected or not receipt:
        raise ValueError(UNAVAILABLE)
    proof = json.loads(Path(receipt).read_bytes())
    if proof.get("state") != "passed" or proof.get("runtime_sha256") != expected:
        raise ValueError(UNAVAILABLE)
    snapshot = Path(path).resolve()
    tok, protocol = tokenizer_and_protocol(snapshot)
    identity = {"checkpoint": grounded.cfg.snapshot_identity(snapshot), "runtime": settings(),
                "protocol": protocol.fingerprint()}
    if hash_json(identity) != expected:
        raise ValueError(UNAVAILABLE)
    limit = proof.get("qualified_prompt_tokens")
    if type(limit) is not int or not 1 <= limit <= CONTEXT_TOKENS - OUTPUT_TOKENS:
        raise ValueError(UNAVAILABLE)
    return LocalEngine(snapshot, tok, protocol, deadline, max_prompt_tokens=limit)


class ConstrainedAssessor:
    def __init__(self, engine_factory=qualified_engine):
        self.factory = engine_factory
        self.engine = None
        self.owner = threading.Lock()

    def assess(self, text, candidates, *, request_started=None, diagnostics=None):
        for order, (_, _, evidence) in enumerate(candidates, 1):
            evidence.update(accepted=False, grounded_constrained={"order": order, "problem": NOT_ASSESSED})
        if len(candidates) > MAX_PAIRS:
            return [INVALID]
        if not candidates:
            return []
        remaining = DEADLINE_S if request_started is None else DEADLINE_S - elapsed_since(request_started)
        if remaining <= 0:
            return [TIME_LIMIT]
        deadline = time.monotonic() + remaining
        if not self.owner.acquire(timeout=min(LOCK_WAIT_S, remaining)):
            return [BUSY]
        result = queue.Queue(maxsize=1)

        def work():
            try:
                require_time(deadline)
                if self.engine is None:
                    self.engine = self.factory(deadline=deadline)
                fields = [{"D": text, **source} for _, source, _ in candidates]
                rows = assess_batch(self.engine, fields, deadline)
                result.put((rows, None))
            except Exception as exc:
                reason = str(exc) if str(exc) in {MEMORY, TIME_LIMIT} else UNAVAILABLE
                result.put((None, reason))
            finally:
                memory = getattr(getattr(self.engine, "memory", None), "samples", None)
                if memory is not None:
                    memory.clear()
                self.owner.release()

        try:
            threading.Thread(target=work, name="grounded-constrained", daemon=True).start()
        except RuntimeError:
            self.owner.release()
            return [UNAVAILABLE]
        try:
            rows, fault = result.get(timeout=max(0, deadline - time.monotonic()))
        except queue.Empty:
            return [TIME_LIMIT]
        if time.monotonic() >= deadline:
            return [TIME_LIMIT]
        if fault:
            return [fault]
        problems = []
        for order, ((key, _, evidence), (raw, data)) in enumerate(zip(candidates, rows, strict=True), 1):
            data["order"] = order
            evidence["grounded_constrained"] = data
            evidence["accepted"] = data.get("decision") == "supported" and data["problem"] is None
            if diagnostics is not None:
                diagnostics({"case_key": key[0], "clause_id": key[1], "raw_model_output": raw, **data})
            if data["problem"]:
                problems.append(data["problem"])
        return list(dict.fromkeys(problems))


ASSESSOR = ConstrainedAssessor()
