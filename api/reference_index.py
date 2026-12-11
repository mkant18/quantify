"""Local cross-type retrieval over published comparisons. Index data never contains draft queries."""
from __future__ import annotations

import hashlib
import json
import os
import threading
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

from pipeline import spend, trace
from pipeline.models import qwen_reranker_config as qc

MODEL = "Qwen/Qwen3-Embedding-0.6B"
SCHEMA = "reviewed-reference-fields-v1-doc-1024-unit"
FIELDS = ("composite", "issue", "basis", "quote", "differences")
DEPTH = 6
MAX_ROWS = 128
MAX_CLAUSES = 32
BGE_REVISION = "953dc6f6f85a1b2dbfca4c34a2796e7dde08d41e"
BGE_MAX_TOKENS = 512
BGE_BATCH = 2
BGE_MAX_CLAUSES = 4
BGE_MIN_LOGIT = 0.0
BGE_MIN_DIFFERENCE = 0.0
RERANKER_MAX_CLAUSES = BGE_MAX_CLAUSES
RERANKER_LOCK_WAIT_S = 0.5
RERANKER_DEADLINE_S = 65
RERANKER_REMOTE_WAIT_S = 20  # how long a hosted rerank may hold the request; the POST's per-operation budget is rerank.OPENROUTER_RERANK_TIMEOUT_S
OPENROUTER_RERANK_MODEL = "cohere/rerank-5-fast"  # .env override: OPENROUTER_RERANK_MODEL
INDEX_CACHE_SLOTS = 4  # bounded multi-slot cache: a few live (path, digest, source) identities stay resident
QWEN_JOINT_MARGIN = "qwen_joint_margin"


def admit_clause(run, maximum=MAX_CLAUSES):
    if run is None:
        return True
    contract = run.trace.contract or {}
    part, parts = contract.get("part") or 1, contract.get("parts") or 1
    if not 1 <= part <= parts:
        return False
    quotient, extra = divmod(maximum, parts)
    allowance = quotient + int(part <= extra)
    used = getattr(run, "_reference_clauses", 0)
    if used >= allowance:
        return False
    run._reference_clauses = used + 1
    return True


def digest(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(data).hexdigest()


def reference_key(item):
    return item["case_key"], int(item["clause_id"])


def reviewed_fields(item):
    reference = item.get("reference_clause") or {}
    quote = item.get("clause_quote")
    values = (item.get("issue"), item.get("similarity_basis"), quote, item.get("material_differences"))
    if not all(isinstance(v, str) and v.strip() for v in values):
        return None
    if (not isinstance(item.get("case_key"), str) or not item["case_key"]
            or not isinstance(item.get("clause_id"), int) or reference.get("clause_id") != item["clause_id"]
            or reference.get("text") != quote):
        return None
    url = item.get("reviewed_source_url")
    review_hash = item.get("reviewed_record_sha256")
    if not isinstance(url, str) or not isinstance(review_hash, str) or len(review_hash) != 64:
        return None
    parsed = urlsplit(url)
    if parsed.scheme not in ("https", "http") or not parsed.hostname or parsed.username or parsed.password:
        return None
    if not any(s.get("kind") in ("opinion", "court_order") and s.get("url") == url
               for s in item.get("sources") or [] if isinstance(s, dict)):
        return None
    issue, basis, quote, differences = values
    composite = f"Issue: {issue}\nReviewed similarity basis: {basis}\nReference clause: {quote}"
    return composite, issue, basis, quote, differences


def inventory(items):
    if len(items) > MAX_ROWS:
        raise ValueError("reference_inventory_over_limit")
    eligible = []
    for item in items:
        fields = reviewed_fields(item)
        if fields:
            eligible.append((reference_key(item), fields, item))
    eligible.sort(key=lambda row: row[0])
    if len({r[0] for r in eligible}) != len(eligible):
        raise ValueError("reference_identity_conflict")
    # Bind every stored field consumed by ranking AND every returned source. Mutable caches and
    # the stored legacy clause vector have their own identities; the dense fields below are rebuilt.
    fingerprint = digest([(key, fields, {k: v for k, v in item.items() if not k.startswith("_") and k != "embedding"})
                          for key, fields, item in eligible])
    return eligible, fingerprint


def request_inventory(items, run):
    cached = getattr(run, "_reviewed_reference_rows", None)
    if cached is not None and cached[0] is items:
        return cached[1]
    rows, source = inventory(items)
    value = rows, source, {key for key, _, _ in rows}
    if run is not None:
        run._reviewed_reference_rows = items, value
    return value


def model_revision():
    from huggingface_hub import try_to_load_from_cache
    config = try_to_load_from_cache(MODEL, "config.json")
    if not isinstance(config, str):
        raise ValueError("reference_model_unavailable")
    return Path(config).parent.name  # snapshot revision, before dereferencing any blob link


def validate_vectors(vectors, shape):
    values = np.asarray(vectors, dtype=np.float32)
    if values.shape != shape or not np.isfinite(values).all() or not np.allclose(
            np.linalg.norm(values, axis=-1), 1, atol=0.005):
        raise ValueError("reference_vectors_invalid")
    return values


def build(items, embedder, path):
    from pipeline.link.patterns import normalise
    from pipeline.models.embed import Local
    if not isinstance(embedder, Local) or embedder.name != "qwen3-0.6b":
        raise ValueError("local_qwen3_embedder_required")
    rows, source = inventory(items)
    if not rows:
        raise ValueError("no_eligible_references")
    texts = [normalise(field) for _, fields, _ in rows for field in fields]
    unique = list(dict.fromkeys(texts))
    encoded = validate_vectors(embedder.embed(unique, kind="doc"), (len(unique), 1024))
    lookup = dict(zip(unique, encoded))
    vectors = np.stack([lookup[t] for t in texts]).reshape(len(rows), len(FIELDS), 1024)
    metadata = {"schema": SCHEMA, "model": MODEL, "revision": model_revision(),
                "inventory": source, "rows": len(rows), "fields": list(FIELDS)}
    # A failed write retains this attempt's output path. A retry must choose a fresh path.
    with path.open("xb") as f:
        np.savez_compressed(f, metadata=json.dumps(metadata), vectors=vectors)
    return metadata


@dataclass
class LoadedIndex:
    metadata: dict
    vectors: np.ndarray


class IndexCache:
    """Bounded multi-slot cache of loaded indexes. The lock guards only dict lookup/insertion: the SHA-256
    verification and np.load run outside it, so a cold read never blocks a warm one (and concurrent readers
    may redo the same load rather than queue behind it)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.slots: OrderedDict = OrderedDict()  # identity -> LoadedIndex, least recently used first

    def get(self, path, expected_digest, rows, source):
        if not path or len(expected_digest or "") != 64:
            raise ValueError("reference_index_unconfigured")
        identity = (path, expected_digest, source)
        # The lock guards only the cheap hit check and the final swap; the slow file read, digest, np.load and
        # validation run unlocked so a cold load never blocks concurrent hits. Two racing cold loads of the same
        # identity both validate the same bytes, so the duplicate work is harmless and the last store wins.
        with self.lock:
            if identity in self.slots:
                self.slots.move_to_end(identity)
                return self.slots[identity]
        with Path(path).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected_digest:
                raise ValueError("reference_index_digest_mismatch")
            f.seek(0)
            with np.load(f, allow_pickle=False) as index:
                metadata = json.loads(str(index["metadata"]))
                expected = {"schema": SCHEMA, "model": MODEL, "revision": model_revision(),
                            "inventory": source, "rows": len(rows), "fields": list(FIELDS)}
                if metadata != expected:
                    raise ValueError("reference_index_identity_mismatch")
                vectors = validate_vectors(index["vectors"], (len(rows), len(FIELDS), 1024))
        value = LoadedIndex(metadata, vectors)
        with self.lock:
            self.slots[identity] = value
            while len(self.slots) > INDEX_CACHE_SLOTS:
                self.slots.popitem(last=False)
            return self.slots[identity]


class ReferenceReranker:
    """Serialize one resident CPU model. Missing or truncated prompts cannot qualify a reference.

    The "openrouter" policy is the exception: a hosted reranker has no resident model to serialize, so it
    scores remotely under spend accounting (run admission, the monthly cap and spend.submit) instead of the lock."""
    def __init__(self, policy="bge", spend_check=None):
        self.lock = threading.Lock()
        self.load_lock = threading.Lock()  # cold weight loading: serialized, but never held with the scoring lock
        self.model = None
        self.policy = policy
        self.is_joint = policy == "qwen_joint"
        self.is_qwen = policy in {"qwen_pair", "qwen_joint"}
        self.is_remote = policy == "openrouter"
        self.spend_check = spend_check
        prefix = "openrouter" if self.is_remote else ("qwen" if self.is_qwen else "bge")
        self.support_key, self.differences_key, self.gap_key = (f"{prefix}_{p}" for p in ("support", "differences", "gap"))
        if self.is_joint:
            self.support_key = QWEN_JOINT_MARGIN
        if self.is_remote:
            self.name = os.getenv("OPENROUTER_RERANK_MODEL") or OPENROUTER_RERANK_MODEL
        else:
            self.name = "qwen3-reranker-0.6b" if self.is_qwen else "bge-reranker-v2-m3"
        self.max_tokens = None if self.is_remote else (qc.MAX_PAIR_TOKENS if self.is_qwen else BGE_MAX_TOKENS)
        self.batch = BGE_BATCH
        self.device = "hosted" if self.is_remote else "cpu"
        self.activation = "relevance" if self.is_remote else ("yes_minus_no" if self.is_qwen else "identity")

    def _load(self):
        if self.is_remote:
            from pipeline.models.rerank import OpenRouterReranker

            return OpenRouterReranker(model=os.getenv("OPENROUTER_RERANK_MODEL") or None)
        if self.is_qwen:
            from pipeline.models.rerank import QwenReranker

            path = Path(os.getenv(qc.SNAPSHOT_ENV, ""))
            identity = qc.snapshot_identity(path, joint=self.is_joint)
            if identity["sha256"] != os.getenv(qc.DIGEST_ENV):
                raise ValueError("Qwen reranker snapshot or prompt digest mismatch")
            return QwenReranker(self.name, max_len=self.max_tokens, batch=self.batch, device="cpu", snapshot=path)
        from pipeline.models.rerank import BGEReranker

        return BGEReranker(self.name, max_len=self.max_tokens, batch=self.batch, device="cpu", revision=BGE_REVISION)

    def _get_model(self):
        """Double-checked cold load: heavy weight I/O happens under load_lock, so concurrent requests never
        hold (or wait on) the scoring lock during the load."""
        if self.model is not None:
            return self.model
        with self.load_lock:
            if self.model is None:
                self.model = self._load()
            return self.model

    def assess(self, query, candidates, run, timing=None):
        if self.is_remote:
            return self._assess_remote(query, candidates, run, timing)
        documents = []
        pairs = []
        for _, _, item, evidence in candidates:
            composite, issue, basis, quote, differences = reviewed_fields(item)
            if self.is_joint:
                document = qc.JOINT_DOCUMENT.format(issue=issue, quote=quote, basis=basis, differences=differences)
                documents.append(document)
                pairs.append((evidence, document, None))
                evidence.update({"accepted": False, self.support_key: None, "joint_prompt_tokens": None})
            else:
                documents.extend((composite, differences))
                pairs.append((evidence, composite, differences))
                evidence.update({"accepted": False, self.support_key: None, self.differences_key: None, self.gap_key: None})
        unique = list(dict.fromkeys(documents))
        if timing is not None:
            timing.update(pairs=len(unique), scored_pairs=0)
        if not unique:
            return []
        # A single model batch is nonpreemptible. Reserve the host's remaining time for reporting.
        if run and time.time() - run.started >= RERANKER_DEADLINE_S:
            return ["reference_reranker_time_limit"]
        if self.model is None:
            started = time.perf_counter()
            self._get_model()
            if timing is not None:
                timing["load_ms"] = round((time.perf_counter() - started) * 1000)
        if not self.lock.acquire(timeout=RERANKER_LOCK_WAIT_S):
            return ["reference_reranker_busy"]
        lengths, scores = {}, {}
        joint_complete = False
        try:
            prepared = {}
            if self.is_qwen:
                prompt_options = {"instruction": qc.JOINT_INSTRUCTION} if self.is_joint else {}
                for doc, ids in zip(unique, self.model.pair_inputs(query, unique, **prompt_options), strict=True):
                    lengths[doc] = len(ids)
                    if len(ids) <= self.max_tokens:
                        prepared[doc] = ids
                if timing is not None:
                    timing.update(device=self.model.device, dtype=self.model.dtype)
            else:
                lengths = dict(zip(unique, self.model.pair_lengths(query, unique), strict=True))
            complete = [doc for doc in unique if lengths[doc] <= self.max_tokens]
            if timing is not None:
                timing.update(oversize_pairs=len(unique) - len(complete), longest_pair_tokens=max(lengths.values()))
            problems = ["reference_reranker_truncated"] if len(complete) < len(unique) else []
            for start in range(0, len(complete), self.batch):
                if run and time.time() - run.started >= RERANKER_DEADLINE_S:
                    problems.append("reference_reranker_time_limit")
                    break
                batch = complete[start:start + self.batch]
                values = self.model.pair_logits([prepared[doc] for doc in batch]) if self.is_qwen else self.model.logits(query, batch)
                invalid_shape = np.shape(values) != (len(batch),) if self.is_joint else len(values) != len(batch)
                if invalid_shape or not np.isfinite(values).all():
                    return [*(problems if self.is_joint else []), "reference_reranker_invalid"]
                scores.update(zip(batch, map(float, values)))
                if timing is not None:
                    timing["scored_pairs"] = len(scores)
            if self.is_joint:
                if run and time.time() - run.started >= RERANKER_DEADLINE_S:
                    if "reference_reranker_time_limit" not in problems:
                        problems.append("reference_reranker_time_limit")
                joint_complete = "reference_reranker_time_limit" not in problems
                return problems
            length_suffix = "_tokens" if self.is_qwen else "_tokens_capped"
            for evidence, support, differences in pairs:
                score, difference = scores.get(support), scores.get(differences)
                evidence.update({self.support_key: score, self.differences_key: difference,
                                 "support" + length_suffix: lengths[support],
                                 "difference" + length_suffix: lengths[differences]})
                if score is not None and difference is not None:
                    gap = score - difference
                    evidence.update({self.gap_key: gap, "accepted": score >= BGE_MIN_LOGIT and gap > BGE_MIN_DIFFERENCE})
            return problems
        finally:
            if self.is_joint:
                for evidence, document, _ in pairs:
                    margin = scores.get(document)
                    evidence.update({self.support_key: margin, "joint_prompt_tokens": lengths.get(document),
                                     "accepted": joint_complete and margin is not None and margin > 0.0})
            self.lock.release()

    def _assess_remote(self, query, candidates, run, timing=None):
        """Hosted scoring: no resident model, but every paid call still passes run admission (admit_clause),
        the monthly spend cap, and spend.submit accounting."""
        documents, pairs = [], []
        for _, _, item, evidence in candidates:
            composite, issue, basis, quote, differences = reviewed_fields(item)
            documents.extend((composite, differences))
            pairs.append((evidence, composite, differences))
            evidence.update({"accepted": False, self.support_key: None, self.differences_key: None, self.gap_key: None})
        unique = list(dict.fromkeys(documents))
        if timing is not None:
            timing.update(pairs=len(unique), scored_pairs=0, device=self.device)
        if not unique:
            return []
        if run and time.time() - run.started >= RERANKER_DEADLINE_S:
            return ["reference_reranker_time_limit"]
        if not admit_clause(run, RERANKER_MAX_CLAUSES):
            return ["reference_budget_exhausted"]
        if self.spend_check is not None and self.spend_check():
            return ["reference_reranker_spend_cap"]
        try:
            model = self._get_model()
        except Exception:
            return ["reference_reranker_unavailable"]
        pool = ThreadPoolExecutor(max_workers=1)
        stage = None
        try:
            stage, future = spend.submit(pool, "reference_reranker", model.score, query, unique)
            done, _ = wait([future], timeout=RERANKER_REMOTE_WAIT_S)
            if future not in done:
                stage.stop()
                return ["reference_reranker_time_limit"]
            values = np.asarray(future.result(), dtype=np.float64).reshape(-1)
        except Exception as exc:
            trace.step("reference_reranker_failure", error_class=type(exc).__name__, hosted=True)
            return ["reference_reranker_unavailable"]
        finally:
            if stage is not None:
                stage.stop()  # idempotent; the timeout branch above has already closed it
            # The wait above, not the POST's per-operation timeout, is what stops the caller. A worker still
            # inside send() keeps its thread until the request ends and then settles its own attempt; the run
            # reports that stage as pending in the meantime.
            pool.shutdown(wait=False, cancel_futures=True)
        if values.shape != (len(unique),) or not np.isfinite(values).all():
            return ["reference_reranker_invalid"]
        scores = dict(zip(unique, map(float, values)))
        for evidence, support, differences in pairs:
            support_score, difference = scores.get(support), scores.get(differences)
            evidence.update({self.support_key: support_score, self.differences_key: difference})
            if support_score is not None and difference is not None:
                gap = support_score - difference
                evidence.update({self.gap_key: gap,
                                 "accepted": support_score >= BGE_MIN_LOGIT and gap > BGE_MIN_DIFFERENCE})
        if timing is not None:
            timing["scored_pairs"] = len(scores)
        return []


QWEN_PAIR_RERANKER = ReferenceReranker("qwen_pair")
QWEN_JOINT_RERANKER = ReferenceReranker("qwen_joint")


def rank(rows, index, query, clause_type=None, depth=DEPTH):
    vector = validate_vectors(query, (1024,))
    scores = index.vectors @ vector
    ranked = []
    typed = []
    for row, (composite, issue, basis, quote, difference) in zip(rows, scores.tolist()):
        key, _, item = row
        # Require positive evidence from each independent field; a close differences-only
        # match is ambiguous. Keep full precision until after eligibility and tie-breaking.
        support = min(issue, basis, quote)
        if item.get("clause_type") == clause_type and item.get("embedding") is not None:
            typed.append((float(np.asarray(item["embedding"], dtype=np.float32) @ vector), key))
        ranked.append((composite, key, item, {
            "composite": composite, "issue": issue, "basis": basis, "quote": quote,
            "differences": difference, "support": support,
            "accepted": composite >= 0.50 and support >= 0.40 and basis > difference,
        }))
    typed.sort(key=lambda row: (-row[0], row[1]))
    raw = {key: (position, score) for position, (score, key) in enumerate(typed, start=1)}
    ranked.sort(key=lambda r: (-r[0], r[1]))
    for _, key, _, evidence in ranked:
        evidence["typed_rank"], evidence["typed_similarity"] = raw.get(key, (None, None))
    candidates = [r for position, r in enumerate(ranked, start=1)
                  if position <= depth or (r[3]["typed_rank"] or depth + 1) <= depth]
    return candidates, ranked
