"""Quantify demo API. Starts without a DB (in-memory SYNTHETIC seed); uses Postgres when DATABASE_URL connects."""
import functools
import hashlib
import hmac
import logging
import json
import os
import re
import traceback
import types
import uuid
from pathlib import PurePath
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import JSONResponse, PlainTextResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator
from starlette.concurrency import run_in_threadpool

from pipeline import spend, trace
from pipeline.defects import DefectDetector, DefectInput

from . import plain, review_orchestrator
from .repo import AnalyzeAdmissionError, ModelUnavailable, _format_flag, _reference_result, get_repo, meaningful_segment

_extra_origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "").split(",") if o.strip()]
app = FastAPI(title="Quantify demo API")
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


@app.get("/health")
def health():
    return {"status": "ok", "repo": repo().name, "write_gated": bool(os.getenv("REVIEW_WRITE_TOKEN") or os.getenv("VERCEL")),
            "type_model": _type_model_check(),
            "embeddings": "hosted" if os.getenv("EMBED_API_URL") else "local or keyword fallback"}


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


def _metered(route: str, fn, body: ScoreIn):
    """Run fn inside a spend run, log its paid calls and its trace (even when fn fails) and attach cost, trace and plain text."""
    r = repo()
    record = None
    summary = None
    model_unavailable = None
    rejection = None
    outcome = "ok"
    with spend.run(route, ledger=getattr(r, "spend_ledger", None)) as run:
        try:
            try:
                ctx = r.trace_context()
            except Exception:  # the trace header must never fail a request
                ctx = {}
            trace.set_run(input={"chars": len(body.text), "sha256": hashlib.sha256(body.text.encode("utf-8")).hexdigest()},
                          contract={"id": str(body.contract_id) if body.contract_id else None, "part": body.part, "parts": body.parts}, **ctx)
            out = fn()
            try:
                trace.set_run(**r.trace_context())  # include models and estimates loaded by this cold run
            except Exception:
                pass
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
            try:
                r.log_trace(record)
            except Exception:  # a repo double without log_trace, or a failed write: the answer still goes out
                pass
    if rejection is not None:
        return JSONResponse(status_code=413, content={
            "detail": "This request has too many clauses to check.",
            **rejection,
            "run_id": record["run_id"],
            "plain": _render(record)["run"],
            "spend": summary,
            "trace": record,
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


@app.post("/defects")
def defects(body: DefectInput, user=Depends(current_user)):
    try:
        result = defect_detector().analyze(body)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    # Raw typed answers remain in evaluation artifacts, not the product response.
    return {k: v for k, v in result.items() if k != "raw"}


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


@app.post("/review")
def review_document(body: ReviewIn, user=Depends(current_user)):
    """Deterministic one-shot review: clauses, wording diagnostics, precedents and (when configured) defects."""
    if not body.text.strip():
        raise HTTPException(422, "Document contains no text")
    meter = types.SimpleNamespace(text=body.text, contract_id=None, part=None, parts=None)
    return _metered("/review", lambda: review_orchestrator.run_review(body, repo(), defect_detector), meter)


@app.get("/review")
def review(
    status: Literal["proposed", "approved", "rejected", "edited", "all"] = Query("proposed"),
    user=Depends(current_user),
):
    return repo().review(status)


@app.get("/review/summary")
def review_summary(user=Depends(current_user)):
    return repo().review_summary()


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
