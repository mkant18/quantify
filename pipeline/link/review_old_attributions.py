"""Model review of the old hosted graph's attributions before any of them enters the rebuilt graph.

The 18 hosted attributions were proposed by a model (jev, status 'proposed'), never reviewed by a person. Each one is first
resolved deterministically against the rebuilt graph (dispute by source kind + docket, clause by text_hash, evidence equal to
the decision_text span byte for byte). A resolved row then goes to one review model with the clause, the evidence span and
its surrounding opinion text, which answers in strict JSON whether the dispute turns on a clause like this one and in what
role. Only an approved row whose evidence also passes quote hygiene is merged (rebuild_graph.merge_old_attributions), still
as judge_type 'model', evidence_grade 'model_inferred', status 'proposed': a model review is not a human approval, and
model_inferred links never count as disputed in the denominators.

Verdicts are cached in data/derived/old_attribution_reviews.json by (row content hash, model, prompt version), so a rebuild
reruns with 0 paid calls. Every request is metered through spend.http_attempt and capped.

    uv run python -m pipeline.link.review_old_attributions            # review uncached rows (paid, capped)
    uv run python -m pipeline.link.review_old_attributions --offline  # cached verdicts only
"""
from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
from pathlib import Path
from typing import Any

import httpx

from pipeline import config, spend

log = logging.getLogger(__name__)

REVIEW_MODEL = "anthropic/claude-sonnet-5.5"  # claude-opus-5.5 answers 429 "no access" on this gateway account (2026-12-12)
PROMPT_VERSION = "old-attribution-review-v1"
PROVIDER = "vercel-ai-gateway"
REVIEWS_PATH = config.DATA_DIR / "derived" / "old_attribution_reviews.json"
CONTEXT_CHARS = 2500
MAX_OUTPUT_TOKENS = 700
TIMEOUT_S = 120.0
MAX_ATTEMPTS = 7  # 429 "no access at this time" throttling clears within minutes: 2, 4, ... 64 s
BACKOFF_S = 2.0
ROLES = ("primary", "contributing", "mentioned", "none")
TOKEN_ENV_NAMES = ("AI_GATEWAY_API_KEY", "VERCEL_API_GATEWAY_KEY", "VERCEL_OIDC_TOKEN")

SYSTEM = """You review proposed links between a US contract clause and a US contract dispute for a research graph.
A link is correct only if the dispute described in the decision turns on a clause of the same kind and substantially the same
operative wording as CLAUSE: the tribunal interprets, applies or relies on such a clause in deciding the dispute. Shared
vocabulary, a generic recital, a clause of a different kind, or a passage about another case's contract is not enough.
Roles: primary = the clause's meaning or application decides the outcome; contributing = it matters to the outcome but is not
the main issue; mentioned = quoted or mentioned without affecting the outcome; none = the decision is not about such a clause.
Be strict: approve only when EVIDENCE (read with its CONTEXT) itself shows the link. Answer with one JSON object and nothing else:
{"verdict": "approve" | "reject", "role": "primary" | "contributing" | "mentioned" | "none",
 "evidence_supports_link": true | false, "confidence": <0..1>, "reason": "<one or two sentences>"}"""


def content_hash(row: dict[str, Any]) -> str:
    """Same identity as rebuild_graph.attribution_content_hash."""
    parts = (row["dispute_ref"], row["clause_text_hash"], row["role"], row["evidence_text"])
    return hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()


def review_key(row: dict[str, Any], model: str = REVIEW_MODEL, prompt_version: str = PROMPT_VERSION) -> str:
    return hashlib.sha256(f"{content_hash(row)}|{model}|{prompt_version}".encode("utf-8")).hexdigest()


def resolve(conn, row: dict[str, Any]) -> dict[str, Any]:
    """Deterministic match against the rebuilt graph: {"ok": True, dispute_id, clause_id, decision_text, clause_text,
    clause_type} or {"ok": False, "reason": ...}. Never calls a model."""
    kind, _, docket = row["dispute_ref"].partition(":")
    if not docket:
        return {"ok": False, "reason": "malformed_dispute_ref"}
    disputes = conn.execute(
        """SELECT d.id, d.decision_text FROM dispute d JOIN source s ON s.id = d.source_id
           WHERE s.kind = %s AND (d.docket = %s OR %s = ANY(d.docket_aliases))
             AND (%s::text IS NULL OR d.forum = %s)""",
        (kind, docket, docket, row.get("forum"), row.get("forum")),
    ).fetchall()
    if len(disputes) != 1:
        return {"ok": False, "reason": "dispute_not_found" if not disputes else "ambiguous_dispute"}
    dispute_id, decision_text = disputes[0]
    clauses = conn.execute(
        """SELECT ci.id, ci.clause_type, ci.text FROM clause_instance ci JOIN contract c ON c.id = ci.contract_id
           WHERE ci.text_hash = %s AND NOT c.is_corpus ORDER BY ci.id""",
        (row["clause_text_hash"],),
    ).fetchall()
    if row.get("clause_type") and len(clauses) > 1:
        clauses = [c for c in clauses if c[1] == row["clause_type"]] or clauses
    if len(clauses) != 1:
        return {"ok": False, "reason": "clause_not_found" if not clauses else "ambiguous_clause"}
    start, end, text = row.get("evidence_start"), row.get("evidence_end"), row["evidence_text"]
    if decision_text is None or start is None or end is None or decision_text[start:end] != text:
        return {"ok": False, "reason": "evidence_span_mismatch"}
    clause_id, clause_type, clause_text = clauses[0]
    return {"ok": True, "dispute_id": dispute_id, "clause_id": clause_id, "decision_text": decision_text,
            "clause_text": clause_text, "clause_type": clause_type or row.get("clause_type")}


def build_messages(row: dict[str, Any], resolved: dict[str, Any]) -> list[dict[str, str]]:
    text, start, end = resolved["decision_text"], row["evidence_start"], row["evidence_end"]
    before = text[max(0, start - CONTEXT_CHARS):start]
    after = text[end:end + CONTEXT_CHARS]
    user = (f"CLAUSE TYPE: {resolved['clause_type'] or 'unknown'}\n"
            f"CLAUSE:\n{resolved['clause_text']}\n\n"
            f"DECISION: {row['dispute_ref']} ({row.get('forum') or 'forum unknown'})\n"
            f"PROPOSED ROLE: {row['role']}\n\n"
            f"CONTEXT BEFORE:\n{before}\n\nEVIDENCE:\n{row['evidence_text']}\n\nCONTEXT AFTER:\n{after}")
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": user}]


def parse_verdict(content: str) -> dict[str, Any]:
    """The model's JSON object, validated; raises ValueError on anything malformed (never guessed into an approval)."""
    match = re.search(r"\{.*\}", content or "", re.S)
    if not match:
        raise ValueError("no JSON object in review response")
    v = json.loads(match.group(0))
    if v.get("verdict") not in ("approve", "reject") or v.get("role") not in ROLES:
        raise ValueError(f"invalid verdict/role: {v.get('verdict')!r}/{v.get('role')!r}")
    if not isinstance(v.get("evidence_supports_link"), bool):
        raise ValueError("evidence_supports_link must be a boolean")
    conf = v.get("confidence")  # optional: approval never depends on it, but a stated one must be a probability
    if conf is not None and (isinstance(conf, bool) or not isinstance(conf, (int, float)) or not 0 <= conf <= 1):
        raise ValueError("confidence must be in [0, 1]")
    return {"verdict": v["verdict"], "role": v["role"], "evidence_supports_link": v["evidence_supports_link"],
            "confidence": None if conf is None else float(conf), "reason": str(v.get("reason", ""))[:1000]}


def approved(review: dict[str, Any] | None) -> bool:
    return bool(review) and review.get("verdict") == "approve" and review.get("role") in ("primary", "contributing", "mentioned") \
        and review.get("evidence_supports_link") is True


def _post(url: str, *, json: dict, headers: dict, timeout: float):
    return httpx.post(url, json=json, headers=headers, timeout=timeout)


class GatewayReviewer:
    """One chat-completions call per row through the Vercel AI Gateway, metered by spend.http_attempt and capped."""

    def __init__(self, *, model: str = REVIEW_MODEL, cap_usd: float = 1.0, transport=None):
        self.model, self.cap_usd, self.transport = model, cap_usd, transport or _post
        self.stats = {"paid_calls": 0, "input_tokens": 0, "output_tokens": 0, "usd": 0.0}

    def _endpoint(self) -> tuple[str, dict]:
        url = os.getenv("EMBED_API_URL")  # the gateway's OpenAI-compatible base URL
        token = next((os.getenv(n) for n in TOKEN_ENV_NAMES if os.getenv(n)), None)
        if not url or not token:
            raise RuntimeError("EMBED_API_URL and a gateway key are required for the review model")
        return f"{url.rstrip('/')}/chat/completions", {"Authorization": f"Bearer {token}"}

    def review(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        price_in, price_out = spend.PRICES[(PROVIDER, self.model)]
        if self.stats["usd"] >= self.cap_usd:
            raise spend.AdmissionClosed(f"review cap ${self.cap_usd:.2f} reached")
        url, headers = self._endpoint()
        payload = {"model": self.model, "messages": messages, "max_tokens": MAX_OUTPUT_TOKENS, "temperature": 0}
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response, body = spend.http_attempt(
                    PROVIDER, self.model, lambda: self.transport(url, json=payload, headers=headers, timeout=TIMEOUT_S),
                    stage="old_attribution_review")
            except (httpx.TimeoutException, httpx.NetworkError):
                if attempt == MAX_ATTEMPTS or not spend.retry_wait(BACKOFF_S * 2 ** (attempt - 1)):
                    raise
                continue
            self.stats["paid_calls"] += 1
            usage = (body or {}).get("usage") or {}
            tin, tout = spend.usage_tokens(usage)
            self.stats["input_tokens"] += tin or 0
            self.stats["output_tokens"] += tout or 0
            self.stats["usd"] += ((tin or 0) * price_in + (tout or 0) * price_out) / 1_000_000
            if response.status_code == 429 or response.status_code >= 500:
                if attempt == MAX_ATTEMPTS or not spend.retry_wait(BACKOFF_S * 2 ** (attempt - 1)):
                    raise RuntimeError(f"review model HTTP {response.status_code}")
                continue
            if not response.is_success or body is None:
                raise RuntimeError(f"review model HTTP {response.status_code}")
            content = _content(body)
            try:
                return parse_verdict(content)
            except ValueError as e:  # an unparseable answer is retried, never guessed into a verdict
                log.warning("review answer unparseable (%s, attempt %d/%d): %r", e, attempt, MAX_ATTEMPTS, (content or "")[:300])
                self.stats["unparseable"] = self.stats.get("unparseable", 0) + 1
                if attempt == MAX_ATTEMPTS:
                    raise
        raise AssertionError("unreachable")


def _content(body: dict[str, Any]) -> str:
    """The answer text; some providers return content as a list of typed parts."""
    msg = (body.get("choices") or [{}])[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        content = "".join(p.get("text", "") for p in content if isinstance(p, dict))
    return content or ""


def _save(cache: dict[str, Any], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(cache, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    tmp.replace(path)


def load_cache(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def review_old_attributions(conn, rows: list[dict[str, Any]], *, reviewer: GatewayReviewer | None,
                            cache_path: Path = REVIEWS_PATH) -> dict[str, Any]:
    """Resolve every row, review each resolvable one (cache first; reviewer None means cached verdicts only).
    Returns {"verdicts": {content_hash: review}, "rows": [...per-row outcome...], "counts": {...}, "paid_calls": n}."""
    model = reviewer.model if reviewer else REVIEW_MODEL
    cache = load_cache(cache_path)
    out_rows, verdicts = [], {}
    for row in rows:
        digest = content_hash(row)
        res = resolve(conn, row)
        entry = {"attribution_id": row.get("attribution_id"), "dispute_ref": row["dispute_ref"], "content_hash": digest,
                 "proposed_role": row["role"], "clause_type": row.get("clause_type")}
        if not res["ok"]:
            out_rows.append({**entry, "outcome": "unresolvable", "reason": res["reason"]})
            continue
        key = review_key(row, model)
        review = cache.get(key)
        if review is None and reviewer is not None:
            review = {**reviewer.review(build_messages(row, res)), "model": model, "prompt_version": PROMPT_VERSION}
            cache[key] = review
            _save(cache, cache_path)  # every paid verdict is kept, even if a later row halts the run
        if review is None:
            out_rows.append({**entry, "outcome": "pending_review"})
            continue
        verdicts[digest] = review
        out_rows.append({**entry, "outcome": "model_approved" if approved(review) else "model_rejected", "review": review})
    counts: dict[str, int] = {}
    for r in out_rows:
        counts[r["outcome"]] = counts.get(r["outcome"], 0) + 1
    return {"model": model, "prompt_version": PROMPT_VERSION, "verdicts": verdicts, "rows": out_rows, "counts": counts,
            "paid_calls": reviewer.stats["paid_calls"] if reviewer else 0,
            "usd": round(reviewer.stats["usd"], 6) if reviewer else 0.0}


def main(argv: list[str] | None = None) -> int:
    from pipeline.db import connect
    from pipeline.rebuild_graph import OLD_ATTRIBUTIONS_PATH, load_old_attributions

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true", help="cached verdicts only; no paid call")
    ap.add_argument("--cap-usd", type=float, default=1.0)
    ap.add_argument("--model", default=REVIEW_MODEL, help="gateway model id; must have a spend.PRICES entry")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    rows = load_old_attributions(OLD_ATTRIBUTIONS_PATH)
    with connect() as conn:
        if args.offline:
            report = review_old_attributions(conn, rows, reviewer=None)
        else:
            with spend.run("review_old_attributions", spend.Ledger.postgres(config.DATABASE_URL)):
                report = review_old_attributions(conn, rows, reviewer=GatewayReviewer(model=args.model, cap_usd=args.cap_usd))
    text = json.dumps(report, indent=2, default=str)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(text + "\n", encoding="utf-8")
    print(json.dumps({k: report[k] for k in ("model", "counts", "paid_calls", "usd")}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
