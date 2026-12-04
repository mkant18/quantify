"""Local cross-type retrieval over published comparisons. Index data never contains draft queries."""
from __future__ import annotations

import hashlib
import json
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

import numpy as np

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
    def __init__(self):
        self.lock = threading.Lock()
        self.identity = None
        self.value = None

    def get(self, path, expected_digest, rows, source):
        if not path or len(expected_digest or "") != 64:
            raise ValueError("reference_index_unconfigured")
        identity = (path, expected_digest, source)
        with self.lock:
            if identity == self.identity:
                return self.value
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
            self.value, self.identity = LoadedIndex(metadata, vectors), identity
            return self.value


class ReferenceReranker:
    """Serialize one resident CPU model. Missing or truncated pairs cannot qualify a reference."""
    def __init__(self):
        self.lock = threading.Lock()
        self.model = None

    def assess(self, query, candidates, run):
        documents = []
        pairs = []
        for _, _, item, evidence in candidates:
            support = reviewed_fields(item)[0]
            differences = item["material_differences"]
            documents.extend((support, differences))
            pairs.append((evidence, support, differences))
            evidence.update(accepted=False, bge_support=None, bge_differences=None, bge_gap=None)
        unique = list(dict.fromkeys(documents))
        if not unique:
            return []
        if not self.lock.acquire(timeout=0.5):
            return ["reference_reranker_busy"]
        try:
            # A single model batch is nonpreemptible. Reserve the host's remaining time for reporting.
            if run and time.time() - run.started >= 65:
                return ["reference_reranker_time_limit"]
            if self.model is None:
                from pipeline.models.rerank import BGEReranker
                self.model = BGEReranker("bge-reranker-v2-m3", max_len=BGE_MAX_TOKENS, batch=BGE_BATCH,
                                         device="cpu", revision=BGE_REVISION)
            lengths = dict(zip(unique, self.model.pair_lengths(query, unique), strict=True))
            complete = [doc for doc in unique if lengths[doc] <= BGE_MAX_TOKENS]
            problems = ["reference_reranker_truncated"] if len(complete) < len(unique) else []
            scores = {}
            for start in range(0, len(complete), BGE_BATCH):
                if run and time.time() - run.started >= 65:
                    problems.append("reference_reranker_time_limit")
                    break
                batch = complete[start:start + BGE_BATCH]
                values = self.model.logits(query, batch)
                if len(values) != len(batch) or not np.isfinite(values).all():
                    return ["reference_reranker_invalid"]
                scores.update(zip(batch, map(float, values)))
            for evidence, support, differences in pairs:
                score, difference = scores.get(support), scores.get(differences)
                evidence.update(bge_support=score, bge_differences=difference,
                                support_tokens_capped=lengths[support], difference_tokens_capped=lengths[differences])
                if score is not None and difference is not None:
                    gap = score - difference
                    evidence.update(bge_gap=gap, accepted=score >= BGE_MIN_LOGIT and gap > BGE_MIN_DIFFERENCE)
            return problems
        finally:
            self.lock.release()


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
