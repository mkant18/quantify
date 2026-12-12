"""Bulk hosted embedder: alibaba/qwen3-embedding-0.6b through the Vercel AI Gateway (EMBED_API_URL), 1024-d unit vectors.

Every request goes through spend.http_attempt (provider "vercel-ai-gateway") and is refused locally once the run's spend
would pass the cap (SPEND_CAP_USD). Vectors are cached by (embed_model, text_hash) in embed_cache, so a second run, or a
run resumed after a halt, pays for nothing it already embedded.

Oversized input: a text over MAX_TOKENS is truncated to its first MAX_TOKENS estimated tokens, not chunked and averaged.
Clause openings carry the operative wording, one request per text keeps cost and cache keys predictable, and the
oversized rows (a 1.2M-token EX-10, an 88K-token MAUD segment) are whole agreements, not clauses.

    uv run python -m pipeline.models.embed_gateway --dry-run-cost
    uv run python -m pipeline.models.embed_gateway --embed
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import math
import os

import httpx
import numpy as np
from pgvector.psycopg import register_vector

from pipeline import spend
from pipeline.link.patterns import normalise, us_source_kinds
from pipeline.models.embed import _HTTP_REASONS, ProviderRequestError, _ordered_vectors, _unit
from pipeline.models.interfaces import BackendUnavailable

EMBED_MODEL = "alibaba/qwen3-embedding-0.6b"
EMBED_DIM = 1024
BATCH_SIZE = 64
MAX_TOKENS = 8192
PROVIDER = "vercel-ai-gateway"
TIMEOUT_S = 60.0
MAX_ATTEMPTS = 6  # transient gateway failures (429, 5xx, timeout) back off 2, 4, 8, 16, 32 s before giving up
BACKOFF_S = 2.0

log = logging.getLogger(__name__)


def _as_array(v) -> np.ndarray:
    """A stored vector as float32: pgvector returns a Vector (binary protocol), a numpy array or a list depending on the cursor."""
    return np.asarray(v.to_numpy() if hasattr(v, "to_numpy") else v, dtype=np.float32)
CHUNK_ROWS = 1024
TOKEN_ENV_NAMES = ("AI_GATEWAY_API_KEY", "VERCEL_API_GATEWAY_KEY", "VERCEL_OIDC_TOKEN")


def estimate_tokens(text: str) -> int:
    """Conservative token count: characters / 4 rounded up, plus one EOS token."""
    return math.ceil(len(text) / 4) + 1


def truncate_to_tokens(text: str, max_tokens: int = MAX_TOKENS) -> str:
    """The longest prefix whose estimate_tokens is at most max_tokens."""
    if estimate_tokens(text) <= max_tokens:
        return text
    return text[:(max_tokens - 1) * 4]


def _key(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _price_per_million() -> float:
    return spend.PRICES[(PROVIDER, EMBED_MODEL)][0]


def _usd(tokens: int) -> float:
    return tokens * _price_per_million() / 1_000_000


def _post(url: str, *, json: dict, headers: dict, timeout: float):
    return httpx.post(url, json=json, headers=headers, timeout=timeout)


class GatewayEmbedder:
    """Cache-first, batched, cap-aware embedder. `transport(url, json=, headers=, timeout=)` returns an httpx response;
    tests inject a fake. Without a connection nothing is persisted and only an in-process memo is kept."""

    def __init__(self, conn=None, *, model: str = EMBED_MODEL, batch_size: int = BATCH_SIZE,
                 cap_usd: float | None = None, transport=None):
        self.conn, self.name, self.batch_size = conn, model, batch_size
        self.cap_usd = spend.CAP_USD if cap_usd is None else cap_usd
        self.transport = transport or _post
        self.stats = {"cache_hits": 0, "cache_misses": 0, "paid_calls": 0, "tokens": 0, "usd": 0.0, "truncated": 0}
        self._memo: dict[str, np.ndarray] = {}
        if conn is not None:
            register_vector(conn)

    def _endpoint(self) -> tuple[str, dict]:
        url = os.getenv("EMBED_API_URL")
        if not url:
            raise BackendUnavailable("EMBED_API_URL is not set")
        token = next((os.getenv(n) for n in TOKEN_ENV_NAMES if os.getenv(n)), None)
        if not token:
            raise BackendUnavailable(f"none of {', '.join(TOKEN_ENV_NAMES)} is set")
        return f"{url.rstrip('/')}/embeddings", {"Authorization": f"Bearer {token}"}

    def _cached(self, keys: list[str]) -> dict[str, np.ndarray]:
        if self.conn is None or not keys:
            return {}
        rows = self.conn.execute("SELECT text_hash, embedding FROM embed_cache WHERE embed_model = %s AND text_hash = ANY(%s)",
                                 (self.name, keys)).fetchall()
        return {h: _as_array(v) for h, v in rows}

    def _store(self, rows: list[tuple[str, np.ndarray, int]]) -> None:
        if self.conn is None:
            return
        with self.conn.cursor() as cur:
            cur.executemany("""INSERT INTO embed_cache (embed_model, text_hash, dim, embedding, n_tokens) VALUES (%s,%s,%s,%s,%s)
                               ON CONFLICT (embed_model, text_hash) DO NOTHING""",
                            [(self.name, k, EMBED_DIM, v, n) for k, v, n in rows])
        self.conn.commit()  # a batch that is paid for is kept even if a later batch halts the run

    def _request(self, batch: list[str]) -> tuple[list[np.ndarray], int, float]:
        """One batch, retried with exponential backoff on transient failures (429, 5xx, timeout, network); every attempt is
        metered and cap-checked. Permanent failures (auth, 4xx, malformed responses) raise at once."""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                return self._attempt(batch)
            except ProviderRequestError as e:
                retryable = e.reason in ("timeout", "network_error") or (e.status_code is not None and (e.status_code == 429 or e.status_code >= 500))
                if not retryable or attempt == MAX_ATTEMPTS:
                    raise
                log.warning("gateway embeddings %s (attempt %d/%d); retrying", e.reason, attempt, MAX_ATTEMPTS)
                if not spend.retry_wait(BACKOFF_S * 2 ** (attempt - 1)):
                    raise
        raise AssertionError("unreachable")

    def _attempt(self, batch: list[str]) -> tuple[list[np.ndarray], int, float]:
        projected = sum(estimate_tokens(t) for t in batch)
        if self.stats["usd"] >= self.cap_usd:
            raise spend.AdmissionClosed(f"embedding cap ${self.cap_usd:.2f} reached: settled cost ${self.stats['usd']:.4f}")
        if self.stats["usd"] + _usd(projected) > self.cap_usd:
            raise spend.AdmissionClosed(
                f"embedding cap ${self.cap_usd:.2f} would be exceeded: ${self.stats['usd']:.4f} spent, "
                f"next batch of {len(batch)} is estimated at ${_usd(projected):.4f}")
        url, headers = self._endpoint()
        try:
            r, body = spend.http_attempt(
                PROVIDER, self.name,
                lambda: self.transport(url, json={"model": self.name, "input": batch}, headers=headers, timeout=TIMEOUT_S),
                stage="embedding")
        except httpx.TimeoutException:
            raise ProviderRequestError("timeout", None, f"gateway embeddings timed out after {TIMEOUT_S}s") from None
        except httpx.HTTPError as e:
            raise ProviderRequestError("network_error", None, f"gateway embeddings failed ({type(e).__name__})") from None
        self.stats["paid_calls"] += 1
        code = r.status_code
        if code >= 400:
            reason = _HTTP_REASONS.get(code) or (f"auth_{code}" if code in (401, 403) else f"http_{code}")
            raise ProviderRequestError(reason, code, f"gateway embeddings returned HTTP {code}", response=r)
        if body is None:
            raise ProviderRequestError("malformed_response", code, "gateway embeddings returned a non-object body", response=r)
        vecs = _ordered_vectors(body.get("data"), len(batch), "gateway embeddings", EMBED_DIM)
        usage = body.get("usage") if isinstance(body.get("usage"), dict) else {}
        tokens, _ = spend.usage_tokens(usage)
        tokens = projected if tokens is None else tokens
        cost = usage.get("cost")
        usd = float(cost) if isinstance(cost, (int, float)) and not isinstance(cost, bool) and math.isfinite(cost) else _usd(tokens)
        return vecs, tokens, usd

    def embed(self, texts: list[str], kind: str = "doc") -> np.ndarray:
        """Unit-norm (n, 1024) float32 vectors in input order. Documents and queries are embedded alike (no instruction prompt)."""
        texts = list(texts)
        if any(not t.strip() for t in texts):
            raise ValueError("cannot embed an empty text")
        sent = [truncate_to_tokens(t) for t in texts]
        self.stats["truncated"] += sum(s != t for s, t in zip(sent, texts))
        keys = [_key(s) for s in sent]
        unique = dict(zip(keys, sent))
        missing = [k for k in unique if k not in self._memo]
        self._memo.update(self._cached(missing))
        todo = [k for k in missing if k not in self._memo]
        self.stats["cache_hits"] += len(unique) - len(todo)
        self.stats["cache_misses"] += len(todo)
        for i in range(0, len(todo), self.batch_size):
            batch_keys = todo[i:i + self.batch_size]
            vecs, tokens, usd = self._request([unique[k] for k in batch_keys])
            self.stats["tokens"] += tokens
            self.stats["usd"] += usd
            units = _unit(vecs)
            self._memo.update(zip(batch_keys, units))
            per_text = tokens // len(batch_keys)
            self._store([(k, v, per_text) for k, v in zip(batch_keys, units)])
        if not keys:
            return np.zeros((0, EMBED_DIM), dtype=np.float32)
        return np.stack([self._memo[k] for k in keys])


def scope_b_plus_query() -> str:
    """(id, text, text_hash) of the clause_instance rows in Scope b+: every clause of a non-corpus contract from an allowlisted
    US source kind (`patterns.us_source_kinds`), plus ALEA clauses that carry a canonical clause_type. A source kind that is not
    on the allowlist (UK, Swiss, ICAT, anything new) is out, as are untyped ALEA rows and the ACORD corpus."""
    kinds = ", ".join(f"'{k}'" for k in us_source_kinds())
    return f"""SELECT ci.id, ci.text, ci.text_hash
               FROM clause_instance ci
               JOIN contract c ON c.id = ci.contract_id
               JOIN source s ON s.id = c.source_id
               WHERE ci.text IS NOT NULL AND btrim(ci.text) <> '' AND s.kind IN ({kinds})
                 AND (NOT c.is_corpus OR (s.kind = 'alea' AND ci.clause_type IS NOT NULL))"""


def _pending(conn, model: str) -> list[tuple[int, str]]:
    """Scope clauses with no vector from `model`, as (id, the exact text that is embedded)."""
    rows = conn.execute(f"""SELECT s.id, s.text FROM ({scope_b_plus_query()}) s JOIN clause_instance ci ON ci.id = s.id
                            WHERE ci.embedding IS NULL OR ci.embed_model IS DISTINCT FROM %s ORDER BY s.id""", (model,)).fetchall()
    return [(i, normalise(t)) for i, t in rows if normalise(t)]


def dry_run_cost(conn, *, model: str = EMBED_MODEL, cap_usd: float | None = None) -> dict:
    """What embed_clauses would spend. Reads the database only; makes no network call."""
    cap = spend.CAP_USD if cap_usd is None else cap_usd
    total = conn.execute(f"SELECT count(*) FROM ({scope_b_plus_query()}) s").fetchone()[0]
    unique = {}
    for _, text in _pending(conn, model):
        sent = truncate_to_tokens(text)
        unique[_key(sent)] = estimate_tokens(sent)
    keys = list(unique)
    cached = {h for (h,) in conn.execute("SELECT text_hash FROM embed_cache WHERE embed_model = %s AND text_hash = ANY(%s)",
                                         (model, keys)).fetchall()} if keys else set()
    uncached = [k for k in keys if k not in cached]
    tokens = sum(unique[k] for k in uncached)
    usd = _usd(tokens)
    return {"clauses": total, "uncached": len(uncached), "tokens": tokens, "usd": round(usd, 6),
            "batches": math.ceil(len(uncached) / BATCH_SIZE), "cap_usd": cap, "under_cap": usd <= cap}


def embed_clauses(conn, embedder: GatewayEmbedder) -> dict:
    """Fill clause_instance.embedding and embed_model for Scope b+. Idempotent: a clause already embedded by this model is skipped."""
    register_vector(conn)
    pending = _pending(conn, embedder.name)
    for i in range(0, len(pending), CHUNK_ROWS):
        chunk = pending[i:i + CHUNK_ROWS]
        vecs = embedder.embed([t for _, t in chunk])
        with conn.cursor() as cur:
            cur.executemany("UPDATE clause_instance SET embedding = %s, embed_model = %s WHERE id = %s",
                            [(v, embedder.name, cid) for (cid, _), v in zip(chunk, vecs)])
        conn.commit()
    total = conn.execute(f"SELECT count(*) FROM ({scope_b_plus_query()}) s").fetchone()[0]
    return {"clauses": total, "embedded": len(pending), **embedder.stats}


def main(argv: list[str] | None = None) -> int:
    from pipeline.db import connect

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run-cost", action="store_true", help="count and price the uncached Scope b+ clauses; no network")
    mode.add_argument("--embed", action="store_true", help="embed Scope b+ clauses; refuses when the estimate is over the cap")
    args = ap.parse_args(argv)
    with connect() as conn:
        plan = dry_run_cost(conn)
        print(json.dumps(plan, indent=2))
        if args.dry_run_cost:
            return 0
        if not plan["under_cap"]:
            print(f"refusing: estimated ${plan['usd']} exceeds the ${plan['cap_usd']} cap")
            return 1
        print(json.dumps(embed_clauses(conn, GatewayEmbedder(conn)), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
