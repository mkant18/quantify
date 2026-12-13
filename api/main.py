"""Quantify demo API. Starts without a DB (in-memory SYNTHETIC seed); uses Postgres when DATABASE_URL connects."""
import contextlib
import functools
import hashlib
import hmac
import logging
import json
import os
import queue
import re
import threading
import traceback
import types
import uuid
from pathlib import PurePath
from typing import Literal

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator
from starlette.concurrency import run_in_threadpool

from pipeline import config, spend, trace
from pipeline.defects import DefectDetector, DefectInput

from . import feedback, plain, review_orchestrator
from .repo import (AnalyzeAdmissionError, ModelUnavailable, _format_flag, _reference_result, failure_reason, get_repo,
                   meaningful_segment, openrouter_embed_model)

_extra_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
@contextlib.asynccontextmanager
async def _lifespan(_app):
    logging.getLogger("uvicorn.error").info(feedback.STARTUP_LINE)  # one visible line in the server console
    yield


app = FastAPI(title="Quantify demo API", description=feedback.DESCRIPTION, lifespan=_lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://localhost:3000", *_extra_origins],
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$",
    allow_methods=["*"],
    allow_headers=["*"],
)


class _QuietServerErrors:
    """Answer an unhandled error with the same plain 500, logging the class and frames only.

    Otherwise the server would print the exception text, which can hold a provider body or a database error.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = False

        async def tracking_send(message):
            nonlocal started
            started = started or message["type"] == "http.response.start"
            await send(message)

        try:
            await self.app(scope, receive, tracking_send)
        except Exception as exc:
            logging.getLogger(__name__).error(
                "Unhandled %s\n%s", type(exc).__name__, "".join(traceback.format_tb(exc.__traceback__)))
            if not started:
                run_id = getattr(exc, "quantify_run_id", None)
                headers = {"X-Run-Id": run_id} if run_id else None
                await PlainTextResponse("Internal Server Error", status_code=500, headers=headers)(scope, receive, send)


app.add_middleware(_QuietServerErrors)


@app.exception_handler(ModelUnavailable)
def _model_unavailable(request: Request, exc: ModelUnavailable):
    content = {"detail": "A clause-type model is unavailable, so no type was guessed. Please try again later."}
    content.update({k: getattr(exc, k) for k in ("run_id", "plain", "spend", "retrieval_status") if hasattr(exc, k)})
    return JSONResponse(status_code=503, content=content)


_DB_ERRORS = (psycopg.OperationalError, psycopg.InterfaceError)


@app.exception_handler(psycopg.OperationalError)
@app.exception_handler(psycopg.InterfaceError)
def _db_offline(request: Request, exc: Exception):
    """A Postgres connection lost mid-request: a structured 503 naming the reason, never a DSN, credential or traceback."""
    run_id = getattr(exc, "quantify_run_id", None)
    logging.getLogger(__name__).warning("database unavailable (%s) on %s (run %s)", type(exc).__name__, request.url.path, run_id)
    content = {"detail": "The database is temporarily unavailable.", "reason": "db_offline", "run_id": run_id,
               "plain": plain.render_diagnostic({"reason": "db_offline"})}
    for key in ("spend", "trace"):
        value = getattr(exc, f"quantify_{key}", None)
        if value is not None:
            content[key] = value
    return JSONResponse(status_code=503, content=content, headers={"X-Run-Id": run_id} if run_id else None)


_repo = None
_defect_detector = None


def defect_detector():
    """Keyed inference is opt-in and uses a persistent $5-or-less budget ledger."""
    global _defect_detector
    if _defect_detector is None:
        import os
        from pathlib import Path
        from pipeline.eval.budget import make_client
        try:
            limit = float(os.getenv("DEFECT_BUDGET_USD", "0"))
        except ValueError as exc:
            raise HTTPException(503, "Invalid DEFECT_BUDGET_USD configuration.") from exc
        if not 0 < limit <= 5:
            raise HTTPException(503, "Defect inference requires DEFECT_BUDGET_USD greater than 0 and at most 5.")
        try:
            client = make_client(limit, Path(os.getenv("DEFECT_BUDGET_LEDGER", ".cache/contract-eval/budget.sqlite")))
            _defect_detector = DefectDetector(client)
        except Exception as exc:
            raise HTTPException(503, f"Defect backend unavailable: {type(exc).__name__}") from exc
    return _defect_detector


def repo():
    global _repo
    _repo = _repo or get_repo()
    return _repo


def current_user():
    # TODO(Entra ID): validate the bearer token; demo accepts everyone.
    return "demo-user"


def require_write_auth(
    x_review_token: str | None = Header(default=None, alias="X-Review-Token"),
    authorization: str | None = Header(default=None),
):
    expected = os.getenv("REVIEW_WRITE_TOKEN")
    if not expected:
        if os.getenv("VERCEL"):
            raise HTTPException(503, "Review writes are disabled until REVIEW_WRITE_TOKEN is configured")
        return "demo-user"
    supplied = x_review_token
    if not supplied and authorization and authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    if not supplied or not hmac.compare_digest(supplied.encode(), expected.encode()):
        raise HTTPException(401, "Valid X-Review-Token or Bearer token required for review mutations")
    return "authenticated-reviewer"


class ScoreIn(BaseModel):
    text: str = Field(min_length=1, max_length=100_000)  # spend guardrail: about 25k tokens per request at most
    contract_id: uuid.UUID | None = None
    part: int | None = Field(default=None, ge=1)
    parts: int | None = Field(default=None, ge=1)


class EditIn(BaseModel):
    evidence_text: str | None = None
    evidence_start: int | None = Field(default=None, ge=0)
    evidence_end: int | None = Field(default=None, ge=0)
    role: Literal["primary", "contributing", "mentioned", "none"] | None = None

    @model_validator(mode="after")
    def validate_evidence(self):
        if self.evidence_text is not None and not self.evidence_text.strip() and self.role != "none":
            raise ValueError("Evidence must not be blank unless the role is none")
        if self.evidence_start is not None and self.evidence_end is not None and self.evidence_end < self.evidence_start:
            raise ValueError("Evidence end must not precede its start")
        return self


def _db_health(r) -> dict:
    """Database status for /health: never raises, never carries a DSN or exception text."""
    out = {"connected": False, "repo": r.name, "counts": {}}
    conn = getattr(r, "conn", None)
    if conn is None:
        return out
    try:
        conn.execute("SELECT 1").fetchone()
        out["connected"] = True
        stats = (r._corpus_stats().get("counts") or {})
        patterns, traces = conn.execute("SELECT (SELECT count(*) FROM clause_pattern WHERE version = %s), (SELECT count(*) FROM run_trace)",
                                        (r.version,)).fetchone()
        out["counts"] = {"contracts": stats.get("contracts"), "clauses": stats.get("clauses"), "disputes": stats.get("disputes"),
                         "patterns": patterns, "run_traces": traces}
    except psycopg.Error as exc:
        logging.getLogger(__name__).warning("health database check failed: %s", type(exc).__name__)
        out["error"] = "db_offline" if not out["connected"] else "counts_unavailable"
    return out


@app.get("/feedback")
def beta_feedback():
    """Where beta testers report problems (public pointer; nothing is collected here)."""
    return feedback.feedback_info()


@app.get("/health")
def health():
    from pipeline.link import patterns
    r = repo()
    embed_api = bool(os.getenv("EMBED_API_URL"))
    selected = openrouter_embed_model()  # Decision 51: the key alone does not select the OpenRouter embedder
    hosted = bool(embed_api or (selected and config.key("OPENROUTER_API_KEY")))
    declared = os.getenv("EMBED_MODEL", "alibaba/qwen3-embedding-0.6b") if embed_api else (selected if hosted else None)
    embeddings = f"hosted ({declared})" if hosted and declared else "hosted" if hosted else "local or keyword fallback"
    if declared and not patterns.corpus_compatible_model(declared):
        embeddings += f"; not compatible with the stored vectors ({patterns.corpus_model()})"
    return {"status": "ok", "repo": r.name, "write_gated": bool(os.getenv("REVIEW_WRITE_TOKEN") or os.getenv("VERCEL")),
            "type_model": _type_model_check(),
            "embeddings": embeddings,
            "runtime_mode": review_orchestrator.RUNTIME_MODE,
            "roadmap": dict(review_orchestrator.ROADMAP),
            "providers": {
                "openrouter": {"configured": bool(config.key("OPENROUTER_API_KEY")), "embed_model": selected,
                               "rerank_model": "cohere/rerank-5-fast"},
                "typesafe": {"configured": bool(config.key("TYPESAFE_API_KEY")), "model": os.getenv("JEV_MODEL", "jev-1.14.0")}},
            "db": _db_health(r),
            "spend": spend.budget_headroom(getattr(r, "spend_ledger", None)),
            "feedback": feedback.feedback_info()}


_CANARY = "In no event shall either party's aggregate liability exceed the fees paid in the twelve months preceding the claim."


@functools.lru_cache(maxsize=1)  # /health is public: loading ~110 MB per call would let a few requests exhaust memory; failed loads raise, so are not cached
def _canary_classifier(model_dir):
    from pipeline.models.encoder_onnx import OnnxEncoderClassifier
    return OnnxEncoderClassifier(model_dir)


def _type_model_check() -> dict:
    """Run the bundled type model on a known cap clause, so a model that loads but computes nonsense is visible."""
    from .repo import _ONNX_DIR
    if not (_ONNX_DIR / "model.onnx").exists():
        return {"bundled": False}
    try:
        r = _canary_classifier(_ONNX_DIR).classify(_CANARY)
        return {"bundled": True, "canary_ok": r["label"] == "Cap On Liability", "canary": r["label"], "score": round(r["score"], 3)}
    except Exception as e:
        return {"bundled": True, "canary_ok": False, "error": type(e).__name__}


@app.get("/overview")
def overview(user=Depends(current_user)):
    return repo().overview()


@app.get("/graph")
def graph(user=Depends(current_user)):
    return repo().graph()


@app.get("/flags")
def flags(user=Depends(current_user)):
    return repo().flags()


def _render(record) -> dict:
    try:
        return plain.render(record)
    except Exception:  # the plain text must never fail a request or mask a 503
        return {"run": None, "clauses": []}


class _DefectRunLedger(spend.Ledger):
    """Run-level pass-through ledger for `/defects` and `/review` when Postgres accounting is absent.

    Paid defect calls remain hard-capped by BudgetTransport's persistent SQLite ledger; any non-defect
    paid call is still refused cleanly without a Postgres ledger."""

    def __init__(self):
        super().__init__(connect=lambda: None)

    def over_limit(self) -> bool:
        return False

    def has_unconfirmed(self) -> bool:
        return False

    def reserve(self, attempt: spend.Attempt) -> bool:
        return attempt.stage in ("jev", "kev", "kev-local")

    def settle(self, attempt: spend.Attempt, receipt: spend.Receipt) -> spend.Receipt:
        return receipt


def _metered(route: str, fn, body):
    """Run fn inside a spend run, log its paid calls and its trace (even when fn fails) and attach cost, trace and plain text.

    The finished trace goes to the repo (`run_trace`) and always to the in-memory `RECENT_RUNS`, so `/runs/{id}` finds it for
    every outcome. A lost database is recorded as a `db_offline` diagnostic and its run id, spend and trace travel on the
    exception to the 503 handler; an unconfigured defect backend becomes a structured 503 here."""
    r = repo()
    record = None
    summary = None
    model_unavailable = None
    db_error = None
    rejection = None
    unavailable = None
    outcome = "ok"
    ledger = getattr(r, "spend_ledger", None)
    if ledger is None and route in ("/defects", "/review", "/review/stream"):
        ledger = _DefectRunLedger()
    with spend.run(route, ledger=ledger) as run:
        try:
            try:
                ctx = r.trace_context()
            except Exception as exc:  # the trace header must never fail a request
                trace.diagnostic("trace_context", failure_reason(exc)[0], detail_class=type(exc).__name__)
                ctx = {}
            trace.set_run(input={"chars": len(body.text), "sha256": hashlib.sha256(body.text.encode("utf-8")).hexdigest()},
                          contract={"id": str(getattr(body, "contract_id", None)) if getattr(body, "contract_id", None) else None,
                                    "part": getattr(body, "part", None), "parts": getattr(body, "parts", None)}, **ctx)
            out = fn()
            try:
                trace.set_run(**r.trace_context())  # include models and estimates loaded by this cold run
            except Exception as exc:
                trace.diagnostic("trace_context", failure_reason(exc)[0], detail_class=type(exc).__name__)
        except AnalyzeAdmissionError as exc:
            outcome = "error"
            rejection = {"reason": exc.reason, "meaningful_clauses": exc.count, "limit": exc.limit, "clauses_checked": 0}
            trace.run_step("analyze_admission", **rejection)
            status = {"result": "none", "coverage": "not_checked", "reasons": [exc.reason]}
            trace.run_step("retrieval_status", **status)
            rejection["retrieval_status"] = status
        except ModelUnavailable as exc:
            if run.trace.error is None:
                trace.fail("unknown", exc)  # class names only, never the message
            model_unavailable = exc
            raise
        except _DB_ERRORS as exc:
            outcome = "error"
            trace.diagnostic("db", "db_offline", detail_class=type(exc).__name__)
            if run.trace.error is None:
                trace.fail("db", exc)
            exc.quantify_run_id = run.id
            db_error = exc
            raise
        except HTTPException as exc:
            outcome = "error"
            if route == "/defects" and exc.status_code == 503:  # defect backend unconfigured: a structured 503 with the run attached
                code = review_orchestrator.defect_config_reason(str(exc.detail))
                trace.diagnostic("defects", code, detail_class=type(exc).__name__, status_code=503, recoverable=False)
                unavailable = (code, exc.detail)
            else:
                exc.quantify_run_id = run.id
                raise
        except BaseException as exc:
            exc.quantify_run_id = run.id
            outcome = "error"
            raise
        finally:
            summary = run.close()
            record = run.trace.finish(run, outcome, summary)
            if model_unavailable:
                model_unavailable.run_id, model_unavailable.plain = record["run_id"], _render(record)["run"]
                model_unavailable.spend = summary
                if route in ("/score", "/analyze"):
                    model_unavailable.retrieval_status = {
                        "result": "none", "coverage": "unavailable", "reasons": ["model_unavailable"],
                    }
            if db_error is not None:
                db_error.quantify_spend, db_error.quantify_trace = summary, record
            try:
                r.log_trace(record)
            except Exception as exc:  # a repo double without log_trace, or a failed write: the answer still goes out
                logging.getLogger(__name__).warning("trace write failed (run %s): %s", record["run_id"], type(exc).__name__)
            try:
                trace.RECENT_RUNS.record(record)  # one entry per run id: PgRepo.log_trace's write recorded it already
            except Exception as exc:
                logging.getLogger(__name__).warning("recent-runs record failed (run %s): %s", record["run_id"], type(exc).__name__)
    if rejection is not None:
        return JSONResponse(status_code=413, content={
            "detail": "This request has too many clauses to check.",
            **rejection,
            "run_id": record["run_id"],
            "plain": _render(record)["run"],
            "spend": summary,
            "trace": record,
        })
    if unavailable is not None:
        code, detail = unavailable
        return JSONResponse(status_code=503, headers={"X-Run-Id": record["run_id"]}, content={
            "detail": detail, "reason": code, "run_id": record["run_id"], "plain": plain.render_diagnostic({"reason": code}),
            "spend": summary, "trace": record,
        })
    if isinstance(out, dict):
        if route == "/score":
            out.setdefault("precedents", [])
        elif route == "/analyze":
            for item in out.get("clauses") or []:
                item.setdefault("precedents", (item.get("flag") or {}).get("precedents", []))
                if isinstance(item.get("flag"), dict):
                    item["flag"].setdefault("precedents", [])
        out["spend"] = summary
        rendered = _render(record)
        out["trace"], out["plain_run"] = record, rendered["run"]
        if route in ("/review", "/review/stream", "/defects"):
            out["run_id"] = record["run_id"]
        by_pos = {c["position"]: p for c, p in zip(record["clauses"], rendered["clauses"])}
        if route == "/score":
            out["plain"] = rendered["clauses"][0] if rendered["clauses"] else None
        elif route == "/analyze":
            for i, item in enumerate(out.get("clauses") or []):
                item["plain"] = by_pos.get(i)
                if isinstance(item.get("flag"), dict):
                    item["flag"] = {**item["flag"], "plain": item["plain"]}  # copy: the flag may be shared repo state
    return out


@app.post("/score")
def score(body: ScoreIn, user=Depends(current_user)):
    return _metered("/score", lambda: _score(body.text), body)


def _score(text: str):
    trace.meta(0, text)
    with trace.clause(0):
        if not meaningful_segment(text):
            trace.step("segment", result="abstain", why="too_short")
            trace.outcome(0, None, abstain_reason="too_short")
            return {"matched": False, "message": "This segment is too short to check.",
                    **_reference_result([], "not_checked", ["too_short"])}
        r = repo()
        f = r.match(text)
        trace.outcome(0, f)
        flag = _format_flag(f) if f else {
            "matched": False, "message": "No known clause pattern matched this text closely enough."}
        if "retrieval_status" not in flag:
            # `match` already typed the clause (a missing label means it abstained): do not run Legal-BERT a second time.
            flag.update(r.search_precedents(text, clause_type=((f or {}).get("encoder_classification") or {}).get("label"),
                                            clause_type_resolved=f is not None))
        return flag


@app.get("/contracts/{contract_id}/litigation")
def contract_litigation(contract_id: int, user=Depends(current_user)):
    return repo().contract_litigation_summary(contract_id)


@app.post("/analyze")
def analyze(body: ScoreIn, user=Depends(current_user)):
    return _metered("/analyze", lambda: repo().analyze(body.text), body)


@app.post("/specialists")
def specialists(body: ScoreIn, user=Depends(current_user)):
    return _metered("/specialists", lambda: repo().specialists(body.text), body)


def _defects(body: DefectInput) -> dict:
    try:
        result = defect_detector().analyze(body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    review_orchestrator.trace_defect_result(result)  # ids, counts and statuses only: no contract text
    out = {k: v for k, v in result.items() if k != "raw"}  # raw typed answers remain in evaluation artifacts, not the product response
    out["defect_budget"] = spend.sqlite_budget_status()
    return out


@app.post("/defects")
def defects(body: DefectInput, user=Depends(current_user)):
    return _metered("/defects", lambda: _defects(body), body)


@app.get("/patterns")
def patterns(clause_type: str | None = None, user=Depends(current_user)):
    return repo().patterns(clause_type=clause_type)


@app.get("/patterns/{pattern_id}")
def pattern_detail(pattern_id: str, user=Depends(current_user)):
    detail = repo().pattern_detail(pattern_id)
    if detail is None:
        raise HTTPException(404, "pattern not found")
    return detail


MAX_UPLOAD_BYTES = 10 * 1024 * 1024
_MULTIPART_OVERHEAD = 64 * 1024  # boundaries and part headers around the file


class ParseJsonIn(BaseModel):
    text: str
    filename: str | None = None


class ReviewIn(BaseModel):
    text: str = Field(min_length=1, max_length=200_000)
    filename: str | None = None
    brief: str = ""
    client_side: Literal["buyer", "seller", "customer", "vendor", "licensor", "licensee", "neutral"] | str = "buyer"
    jurisdiction: str = "NY"
    facts: dict = Field(default_factory=dict)
    include_synthetic_risk: bool = False  # Decision 47: invented outcome statistics are opt-in
    include_precedents: bool = True
    include_defects: bool = True


class DefectFeedbackRequest(BaseModel):
    """A human override of a defect verdict: the Workbench flywheel's write path into `defect_feedback`."""
    run_id: str | None = None
    clause_instance_id: int | None = Field(default=None, ge=1)
    rule_id: str = Field(min_length=1)
    verdict_before: str = Field(min_length=1)
    verdict_after: Literal["accepted", "false_positive", "missed_defect", "wrong_span"]
    reviewer: str = Field(min_length=1)
    notes: str | None = None

    @model_validator(mode="after")
    def validate_not_blank(self):
        for name in ("rule_id", "verdict_before", "reviewer"):
            if not getattr(self, name).strip():
                raise ValueError(f"{name} must not be blank")
        return self


# Fallback store used when Postgres (or the `defect_feedback` table) is unavailable; never a claim of durable storage.
FEEDBACK_MEMORY: list[dict] = []
_FEEDBACK_LOCK = threading.Lock()


def _write_defect_feedback(conn, row: dict) -> int:
    """Insert one validated override into `defect_feedback` and return its id."""
    with conn.cursor() as cur:
        cur.execute("INSERT INTO defect_feedback (run_id, clause_instance_id, rule_id, verdict_before, verdict_after, "
                    "reviewer, notes) VALUES (%s, %s, %s, %s, %s, %s, %s) RETURNING id",
                    (row["run_id"], row["clause_instance_id"], row["rule_id"], row["verdict_before"],
                     row["verdict_after"], row["reviewer"], row["notes"]))
        return int(cur.fetchone()[0])


@app.post("/api/defect-feedback", status_code=201)
def defect_feedback(body: DefectFeedbackRequest, user=Depends(current_user)):
    """Record a reviewed defect verdict. `verdict_after` is one of accepted / false_positive / missed_defect / wrong_span;
    an invalid value is a 422. With Postgres the row goes to `defect_feedback` (`persisted: postgres`); otherwise it is held in
    memory for this instance (`persisted: memory`), so the endpoint never fails because the database is offline."""
    row = body.model_dump()
    r = repo()
    conn, pool = getattr(r, "conn", None), getattr(r, "pool", None)
    if conn is not None or pool is not None:
        try:
            if conn is not None:
                new_id = _write_defect_feedback(conn, row)
            else:
                with pool.connection() as pooled:  # psycopg_pool-backed repo
                    new_id = _write_defect_feedback(pooled, row)
            return {"id": new_id, "rule_id": row["rule_id"], "verdict_after": row["verdict_after"],
                    "persisted": "postgres"}
        except psycopg.errors.ForeignKeyViolation as exc:
            raise HTTPException(422, "clause_instance_id does not exist") from exc
        except psycopg.Error as exc:  # offline, migration 0012 not applied, write rejected: fall back, never 500
            logging.getLogger(__name__).warning("defect feedback insert unavailable: %s", type(exc).__name__)
    with _FEEDBACK_LOCK:
        FEEDBACK_MEMORY.append(row)
        new_id = len(FEEDBACK_MEMORY)
    return {"id": new_id, "rule_id": row["rule_id"], "verdict_after": row["verdict_after"], "persisted": "memory"}


async def _read_capped(request: Request, limit: int) -> bytes:
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > limit:
        raise HTTPException(413, "File exceeds 10 MiB limit")
    chunks, size = [], 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(413, "File exceeds 10 MiB limit")
        chunks.append(chunk)
    return b"".join(chunks)


def _multipart_file(body: bytes, content_type: str) -> tuple[str, bytes] | None:
    """The `file` part of a multipart/form-data body as (filename, bytes); None when absent. python-multipart is not installed."""
    m = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type, re.I)
    if not m:
        raise HTTPException(422, "multipart body has no boundary")
    delimiter = b"--" + (m.group(1) or m.group(2)).encode("latin-1")
    for part in body.split(delimiter)[1:]:
        if part.startswith(b"--"):
            break  # closing delimiter
        head, sep, payload = part.lstrip(b"\r\n").partition(b"\r\n\r\n")
        if not sep:
            continue
        headers = head.decode("utf-8", "replace")
        name = re.search(r'\bname="([^"]*)"', headers)
        if not name or name.group(1) != "file":
            continue
        filename = re.search(r'\bfilename="([^"]*)"', headers)
        return PurePath((filename.group(1) if filename else "").replace("\\", "/")).name, payload.removesuffix(b"\r\n")
    return None


@app.post("/parse")
async def parse_document(request: Request, user=Depends(current_user)):
    """Parse a contract (.docx, .pdf, .txt, .md, .html) into text, clauses and definitions. Multipart `file` or JSON {text, filename}."""
    from pipeline.extract.parse import SUPPORTED_EXTENSIONS, parse_bytes
    content_type = request.headers.get("content-type", "")
    body = await _read_capped(request, MAX_UPLOAD_BYTES + _MULTIPART_OVERHEAD)
    if content_type.lower().startswith("multipart/form-data"):
        found = _multipart_file(body, content_type)
        if found is None:
            raise HTTPException(422, "multipart body needs a `file` part")
        filename, data = found
    elif content_type.lower().startswith("application/json"):
        try:
            payload = ParseJsonIn.model_validate(json.loads(body or b"null"))
        except (ValueError, UnicodeDecodeError) as exc:
            raise HTTPException(422, "JSON body needs {\"text\": str, \"filename\": str?}") from exc
        filename, data = payload.filename or "document.txt", payload.text.encode("utf-8")
    else:
        raise HTTPException(415, "Unsupported content type: send multipart/form-data with a file, or JSON {text, filename}")
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "File exceeds 10 MiB limit")
    if PurePath(filename).suffix.lower() not in SUPPORTED_EXTENSIONS:
        raise HTTPException(415, "Unsupported file extension")
    try:
        parsed = await run_in_threadpool(parse_bytes, data, filename)
    except Exception as exc:  # unreadable or corrupt file: class name only, never document text
        raise HTTPException(422, f"Could not read document ({type(exc).__name__})") from exc
    if not parsed["text"].strip() or not parsed["clauses"]:
        raise HTTPException(422, "Document contains no text")
    return {**{k: parsed[k] for k in ("text", "clauses", "definitions", "parser", "warnings")}, "clause_count": len(parsed["clauses"])}


def _review_meter(body: ReviewIn):
    return types.SimpleNamespace(text=body.text, contract_id=None, part=None, parts=None)


@app.post("/review")
def review_document(body: ReviewIn, user=Depends(current_user)):
    """Deterministic one-shot review: clauses, wording diagnostics, precedents and (when configured) defects."""
    if not body.text.strip():
        raise HTTPException(422, "Document contains no text")
    return _metered("/review", lambda: review_orchestrator.run_review(body, repo(), defect_detector), _review_meter(body))


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'), default=str)}\n\n"


_STREAM_ERRORS = {ModelUnavailable: "A clause-type model is unavailable, so no type was guessed. Please try again later.",
                  psycopg.OperationalError: "The database is temporarily unavailable.",
                  psycopg.InterfaceError: "The database is temporarily unavailable."}


def _stream_error(exc: BaseException) -> dict:
    """The `error` event for a failure inside the stream: a reason code, a fixed message and run facts, never text from the exception."""
    reason, _ = failure_reason(exc)
    if isinstance(exc, _DB_ERRORS):
        reason = "db_offline"
    elif isinstance(exc, ValueError):
        pass
    else:
        logging.getLogger(__name__).error("Unhandled %s in review stream\n%s", type(exc).__name__, "".join(traceback.format_tb(exc.__traceback__)))
    detail = next((msg for cls, msg in _STREAM_ERRORS.items() if isinstance(exc, cls)),
                  "Document contains no text" if isinstance(exc, ValueError) else "The review could not be completed.")
    run_id = getattr(exc, "quantify_run_id", None) or getattr(exc, "run_id", None)
    return {"reason": reason, "detail": detail, "run_id": run_id, "plain": plain.render_diagnostic({"reason": reason}),
            "spend": getattr(exc, "quantify_spend", None) or getattr(exc, "spend", None)}


@app.post("/review/stream")
def review_stream(body: ReviewIn, user=Depends(current_user)):
    """The same review as `POST /review`, as server-sent events: `stage` per transition, `warning` per new warning, then `complete`
    (the review result plus run_id, spend, trace and plain_run) or `error`. The review runs in one worker thread inside `_metered`,
    which closes the run and stores the trace in a `finally`, so `GET /runs/{id}` finds the run whether it finished or failed and
    even when the client has gone away. The generator only drains a queue (each `next()` of a sync generator may run in a different
    thread context, so the spend run cannot live there)."""
    if not body.text.strip():
        raise HTTPException(422, "Document contains no text")
    events: queue.Queue = queue.Queue()

    def work():
        try:
            out = _metered("/review/stream", lambda: review_orchestrator.run_review(
                body, repo(), defect_detector, on_stage=lambda event: events.put(("stage", event))), _review_meter(body))
            if isinstance(out, JSONResponse):  # admission rejection: a structured answer, not a result
                events.put(("error", {**json.loads(out.body), "status": out.status_code}))
            else:
                events.put(("complete", out))
        except BaseException as exc:  # reported as an error event; the run itself is already finalized by _metered
            events.put(("error", _stream_error(exc)))
        finally:
            events.put(None)

    threading.Thread(target=work, name="review-stream", daemon=True).start()

    def frames():
        sent = 0
        while True:
            try:
                item = events.get(timeout=15)
            except queue.Empty:
                yield ": keepalive\n\n"  # keeps proxies from closing a quiet connection during a slow stage
                continue
            if item is None:
                return
            kind, data = item
            warnings = (data.get("warnings") if isinstance(data, dict) else None) or []
            for message in warnings[sent:]:
                yield _sse("warning", {"stage": data.get("stage") if kind == "stage" else "complete", "message": message})
            sent = max(sent, len(warnings))
            yield _sse(kind, data)

    return StreamingResponse(frames(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})


@app.get("/review")
def review(
    status: Literal["proposed", "approved", "rejected", "edited", "all"] = Query("proposed"),
    user=Depends(current_user),
):
    return repo().review(status)


@app.get("/review/summary")
def review_summary(user=Depends(current_user)):
    return repo().review_summary()


@app.get("/runs")
def runs(limit: int = Query(50, ge=1, le=50), user=Depends(current_user)):
    """Newest finished runs (compact rows, no contract text): stored traces merged with this instance's recent runs."""
    r = repo()
    recent = trace.RECENT_RUNS.list_recent(limit)
    stored, source = [], "memory"
    if hasattr(r, "conn"):
        try:
            stored, source = trace.read_recent(r.conn, limit), "postgres"
        except psycopg.Error as exc:  # offline or no run_trace table: the in-memory runs still answer
            logging.getLogger(__name__).warning("run history unavailable: %s", type(exc).__name__)
    merged = {row["run_id"]: row for row in [*recent, *stored]}  # stored rows win: they carry the database timestamp
    rows = sorted(merged.values(), key=lambda row: row.get("timestamp") or "", reverse=True)[:limit]
    return {"runs": rows, "source": source, "count": len(rows)}


@app.get("/runs/{run_id}")
def run_detail(run_id: str, user=Depends(current_user)):
    r = repo()
    rec = None
    if hasattr(r, "conn"):
        try:
            rec = trace.read_run(r.conn, run_id)
        except psycopg.Error as exc:
            logging.getLogger(__name__).warning("run lookup unavailable: %s", type(exc).__name__)
    rec = rec or trace.RECENT_RUNS.get(run_id)
    if rec is None:
        raise HTTPException(404, "run not found")
    return {"run_id": run_id, "trace": rec, "plain": _render(rec), "spend": rec.get("spend"), "diagnostics": rec.get("diagnostics") or []}


def _act(id: int, status: str, edit: dict | None = None):
    r = repo().update(id, status, edit)
    if r is None:
        raise HTTPException(404, "attribution not found")
    return r


@app.post("/review/{id}/approve")
def approve(id: int, user=Depends(require_write_auth)):
    return _act(id, "approved")


@app.post("/review/{id}/reject")
def reject(id: int, user=Depends(require_write_auth)):
    return _act(id, "rejected")


@app.post("/review/{id}/edit")
def edit(id: int, body: EditIn, user=Depends(require_write_auth)):
    return _act(id, "edited", body.model_dump(exclude_none=True))


@app.post("/review/{id}/reopen")
def reopen(id: int, user=Depends(require_write_auth)):
    return _act(id, "proposed")
