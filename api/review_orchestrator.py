"""One deterministic review pipeline for `POST /review`: split, wording / precedent checks, defects.

Hosted-API-only runtime (Decision 48). Synthetic outcome statistics stay OFF unless the caller opts in (Decision 47), and
then only with their caveats attached: a match without caveats loses its numbers (fail closed). A defect backend that is
unconfigured or failing never fails the review; it is reported in `defect_status` and everything else is still returned.
"""
from __future__ import annotations

import inspect
import logging
import os
import re
import time
from typing import Any, Callable

from pipeline import config, spend, trace
from pipeline.extract.parse import extract_definitions, split_clauses

from .repo import failure_reason, meaningful_segment

SCHEMA_VERSION = 1
RUNTIME_MODE = "hosted_api"
ROADMAP = {"local_only_edition": "planned", "word_addin": "planned"}
SYNTHETIC_NOTICE = ("SYNTHETIC PREVIEW: the rate and severity figures are drawn from invented demonstration data. They are "
                    "not outcome statistics for this contract and must not be relied on for any decision.")
_WORDING_KEYS = ("clause_type", "pattern_id", "pattern_label", "similarity", "unusual_wording", "exemplar", "explanation", "verification")
_MISSING_CONFIG_PREFIXES = ("Defect inference requires", "Invalid DEFECT_BUDGET")
STAGES = ("parse", "key_terms", "wording_match", "defects", "precedents")
_ASSESSMENT_FAILED = re.compile(r"^Assessment failed: ([A-Za-z_][A-Za-z0-9_.]{0,79})$")
_MAX_SCORED_STEPS = 100  # present/errored findings recorded one by one on the trace; the rest only as counts
# Fail-closed provenance (INV-10): Grade D with `synthetic=True` whenever real Postgres provenance is not available.
PROVENANCE_UNAVAILABLE = {"evidence_grade": "D", "grade_rationale": "provenance_unavailable", "pattern_id": None,
                          "similarity": None, "verified_disputes": 0, "precedents": [], "synthetic": True}
_GRADES = ("A", "B", "C", "D")
_PG_BACKED = ("conn", "pool")  # a repo attribute that can reach Postgres; MemoryRepo has neither


def clause_id(position: int) -> str:
    return f"clause-{position}"


def _wording_match(flag: dict, include_synthetic_risk: bool) -> dict | None:
    if not flag.get("matched"):
        return None
    match = {k: flag.get(k) for k in _WORDING_KEYS}
    if include_synthetic_risk and flag.get("caveats") and flag.get("rate") and flag.get("severity"):
        match.update(rate=flag["rate"], severity=flag["severity"], caveats=flag["caveats"], synthetic_preview=True)
    else:  # default, or fail closed: numbers never travel without their caveats
        match["synthetic_risk_omitted"] = True
    return match


def _defect_unavailable(reason: str, detail: str) -> dict:
    return {"status": "unavailable", "reason": reason, "detail": detail}


def defect_config_reason(detail: str) -> str:
    """Trace reason code for a defect detector that could not be built, from `main.defect_detector`'s fixed messages (no input echoed)."""
    if detail.startswith(_MISSING_CONFIG_PREFIXES):
        return "missing_budget_or_key"
    if detail.startswith("Defect backend unavailable"):
        return "missing_key" if not config.key("TYPESAFE_API_KEY") else "backend_error"
    return "backend_error"


def _configure_defects(factory: Callable[[], Any]):
    """The detector, or (None, status) when it is not configured; configuration failures are expected, not errors."""
    try:
        return factory(), None
    except Exception as exc:  # HTTPException from main.defect_detector, or anything a double raises
        detail = str(getattr(exc, "detail", None) or f"{type(exc).__name__}")
        code = defect_config_reason(detail)
        status = getattr(exc, "status_code", None)
        trace.diagnostic("defects", code, detail_class=type(exc).__name__, status_code=status, recoverable=False)
        if detail.startswith(_MISSING_CONFIG_PREFIXES) or (
                detail.startswith("Defect backend unavailable") and not config.key("TYPESAFE_API_KEY")):
            return None, _defect_unavailable("missing_budget_or_key", detail)
        return None, _defect_unavailable("backend_unavailable", detail)


def _failure_code(cls_name: str) -> str:
    """Reason code for the exception class named in a finding's `Assessment failed: <Class>` (a class name, never provider text)."""
    if cls_name == "BudgetExceeded":
        return "budget_exceeded"
    if cls_name == "AdmissionClosed":
        return "spend_cap"
    if "Timeout" in cls_name:
        return "timeout"
    if cls_name in {"BackendUnavailable", "UnknownBackend"}:
        return "missing_key"
    return "backend_error"


def trace_defect_result(result: dict) -> None:
    """Record a defect assessment on the current run: rule routing, scores and confirmations as counts, ids, statuses and
    probabilities only (never contract text, evidence or the model's reasons), plus a typed diagnostic for each failure class."""
    findings = [f for f in (result.get("findings") or []) if isinstance(f, dict)]
    clauses_by_rule: dict[Any, set] = {}
    for f in findings:
        clauses_by_rule.setdefault(f.get("rule_id"), set()).add(f.get("clause_id"))
    for rule_id, ids in clauses_by_rule.items():
        trace.defect_step("rule_routed", rule_id=rule_id if isinstance(rule_id, str) else None, clauses=len(ids))
    failures: set[str] = set()
    recorded = 0
    for f in findings:
        status = f.get("status")
        if status == "error":
            m = _ASSESSMENT_FAILED.match(str(f.get("reason") or ""))
            failures.add(m.group(1) if m else "BackendError")
        if status not in ("present", "error") or recorded >= _MAX_SCORED_STEPS:
            continue
        recorded += 1
        ids = dict(rule_id=f.get("rule_id") if isinstance(f.get("rule_id"), str) else None,
                   clause_id=f.get("clause_id") if isinstance(f.get("clause_id"), str) else None)
        trace.defect_step("defect_scored", status=status, probability=f.get("probability"), **ids)
        if status == "present":
            trace.defect_step("reason_confirmed", status="present", evidence_spans=len(f.get("evidence") or []), **ids)
    for cls_name in sorted(failures):
        trace.diagnostic("defects", _failure_code(cls_name), detail_class=cls_name, recoverable=True)
    if result.get("status", "completed") != "completed" and not failures:
        trace.diagnostic("defects", "backend_error", detail_class="IncompleteAssessment", recoverable=True)


def provenance_unavailable() -> dict:
    """Fresh Grade-D block: fail closed, never claiming verified provenance (INV-10)."""
    block = dict(PROVENANCE_UNAVAILABLE)
    block["precedents"] = []
    return block


def _pg_backed(repo) -> bool:
    return any(getattr(repo, attr, None) is not None for attr in _PG_BACKED)


def _accept_provenance(block, repo) -> dict:
    """A finding's provenance block, or the Grade-D fallback. Grades A/B need a real Postgres-backed repo and must not be
    flagged synthetic (INV-10): anything else is reported as `provenance_unavailable` rather than overclaimed."""
    if not isinstance(block, dict) or block.get("evidence_grade") not in _GRADES:
        return provenance_unavailable()
    if block["evidence_grade"] in ("A", "B") and (not _pg_backed(repo) or block.get("synthetic")):
        # an A/B claim with no Postgres behind it is a malformed answer, not a verified one
        trace.diagnostic("provenance", "malformed_response",
                         detail_class="UnverifiableGrade" if not _pg_backed(repo) else "Synthetic", recoverable=True)
        return provenance_unavailable()
    return block


def _provenance_key(finding: dict) -> tuple:
    """Stable identity for re-found findings when the enricher returns new dicts rather than mutating ours."""
    return tuple(str(finding.get(k)) for k in ("rule_id", "clause_id", "reason_code"))


def enrich_provenance(repo, text: str, defects: list[dict]) -> list[dict]:
    """Attach causal provenance to each `present` defect, strictly AFTER detection (never fed back into the detector or
    `model_state()`, INV-1). Postgres provenance is optional: an unavailable database, a missing bridge or any enricher
    error leaves every finding with fail-closed Grade `D` / `synthetic=True`, so `/review` never crashes and never invents Grades."""
    if not defects:
        return defects
    enriched: list | None = None
    try:
        from pipeline.link.provenance_bridge import ProvenanceEnricher
        enriched = ProvenanceEnricher(repo).enrich_findings(text, defects)
    except Exception as exc:  # missing module, no pgvector, connection lost, unexpected enricher failure
        logging.getLogger(__name__).warning("provenance enrichment unavailable: %s", type(exc).__name__)
        trace.diagnostic("provenance", failure_reason(exc)[0], detail_class=type(exc).__name__, recoverable=True)
    by_key = {}
    for f in enriched if isinstance(enriched, list) else []:
        if isinstance(f, dict):
            by_key[id(f)] = f
            by_key.setdefault(_provenance_key(f), f)
    out = []
    for f in defects:
        match = by_key.get(id(f)) or by_key.get(_provenance_key(f))
        block = _accept_provenance((match or {}).get("provenance", f.get("provenance")), repo)
        out.append({**f, "provenance": block})
    return out


def _overlap(a_start: int, a_end: int, b_start: int, b_end: int) -> int:
    return max(0, min(a_end, b_end) - max(a_start, b_start))


def _clause_at(clauses: list[dict], start: int, end: int) -> int | None:
    best, best_overlap = None, 0
    for c in clauses:
        o = _overlap(start, end, c["start"], c["end"])
        if o > best_overlap:
            best, best_overlap = c["position"], o
    return best


def _run_defects(detector, body, clauses: list[dict]) -> tuple[list[dict], dict]:
    from pipeline.defects import DefectInput
    try:
        payload = DefectInput(text=body.text, client_side=body.client_side, brief=body.brief,
                              jurisdiction=body.jurisdiction, facts=body.facts)
    except ValueError as exc:  # pydantic.ValidationError subclasses ValueError; the first message only, never the input
        errors = getattr(exc, "errors", lambda: [])()
        field = ".".join(str(p) for p in errors[0]["loc"]) if errors else "input"
        return [], _defect_unavailable("input_not_supported", f"Defect check skipped: {field} is outside the supported limits.")
    try:
        result = detector.analyze(payload)
    except ValueError as exc:
        return [], _defect_unavailable("input_not_supported", str(exc)[:200])
    except Exception as exc:
        code, status_code = failure_reason(exc)
        trace.diagnostic("defects", code, detail_class=type(exc).__name__, status_code=status_code)
        return [], _defect_unavailable("backend_error", f"Defect backend failed: {type(exc).__name__}")
    trace_defect_result(result)
    findings = [f for f in result.get("findings") or [] if f.get("status") == "present"]
    counts: dict[str, int] = {}
    for f in result.get("findings") or []:
        counts[f.get("status", "unknown")] = counts.get(f.get("status", "unknown"), 0) + 1
    defects = []
    for f in findings:
        spans = [{"start": s["start"], "end": s["end"], "text": body.text[s["start"]:s["end"]]} for s in f.get("evidence") or []]
        position = _clause_at(clauses, spans[0]["start"], spans[0]["end"]) if spans else None
        defects.append({"rule_id": f.get("rule_id"), "status": "present", "probability": f.get("probability"),
                        "reason": f.get("reason"), "reason_code": f.get("reason_code"), "evidence_kind": f.get("evidence_kind"),
                        "authority_ids": f.get("authority_ids") or [], "evidence": spans,
                        "clause_position": position, "clause_id": clause_id(position) if position is not None else None})
    status = {"status": result.get("status", "completed"), "backend": result.get("backend"), "rule_version": result.get("rule_version"),
              "counts": counts, "scope": result.get("scope")}
    if status["status"] != "completed":
        status.update(reason="backend_error", detail="The defect backend returned an incomplete assessment; present findings are shown.")
    return defects, status


def _accepts(fn, name: str) -> bool:
    try:
        params = inspect.signature(fn).parameters
    except (TypeError, ValueError):
        return False
    return name in params or any(p.kind is inspect.Parameter.VAR_KEYWORD for p in params.values())


class _Progress:
    """Typed stage events for `on_stage`: one dict per transition, `elapsed_ms` counted from the start of the review."""

    def __init__(self, on_stage, repo, warnings: list[str]):
        self.on_stage, self.repo, self.warnings = on_stage, repo, warnings
        self.t0 = time.perf_counter()
        self.total = 0

    def _model(self, stage: str) -> str | None:
        if stage == "key_terms":
            return "scaledown/extract" if config.key("OPENROUTER_API_KEY") else None
        if stage == "wording_match":
            try:
                models = self.repo.trace_context().get("models") or {}
            except Exception as exc:  # a repo double without trace_context: the event just omits the model
                logging.getLogger(__name__).debug("stage model unavailable: %s", type(exc).__name__)
                return None
            return models.get("embed") or models.get("type")
        if stage == "defects":
            return os.getenv("JEV_MODEL", "jev-1.14.0") if config.key("TYPESAFE_API_KEY") else None
        if stage == "precedents":
            return "cohere/rerank-5-fast" if getattr(self.repo, "_reference_policy", None) == "openrouter" else None
        return None

    def emit(self, stage: str, status: str, *, done: int | None = None) -> None:
        if self.on_stage is None:
            return
        run = spend._RUN.get()
        cost = run.summary().get("cost_usd", 0.0) if run is not None else 0.0
        event = {"stage": stage, "status": status, "elapsed_ms": int((time.perf_counter() - self.t0) * 1000),
                 "clauses_done": self.total if done is None else done, "clauses_total": self.total,
                 "active_model": self._model(stage), "cost_usd_so_far": cost, "warnings": list(self.warnings)}
        try:
            self.on_stage(event)
        except Exception as exc:  # a broken listener (a closed stream) must never fail the review
            logging.getLogger(__name__).warning("stage listener failed: %s", type(exc).__name__)


def run_review(body, repo, defect_factory: Callable[[], Any], on_stage: Callable[[dict], None] | None = None) -> dict:
    """Review `body.text` (a ReviewIn). Offsets address `body.text` exactly: text[start:end].strip() == clause["text"].

    `on_stage`, when given, receives one typed dict per stage transition (`stage`, `status` in started / completed / degraded /
    skipped, `elapsed_ms`, `clauses_done`, `clauses_total`, `active_model`, `cost_usd_so_far`, `warnings`) in the order parse,
    key_terms, wording_match, defects, precedents. `repo.analyze` does key terms, wording matching and precedent retrieval in one
    pass, so those three report started together and finish when the pass does; `POST /review` and `/review/stream` share this code."""
    text = body.text
    warnings: list[str] = []
    progress = _Progress(on_stage, repo, warnings)
    progress.emit("parse", "started")
    clauses = split_clauses(text)
    if not clauses:
        raise ValueError("Document contains no text")
    progress.total = len(clauses)
    progress.emit("parse", "completed")

    is_memory = "memory" in str(getattr(repo, "name", "")).lower()
    progress.emit("key_terms", "started", done=0)
    progress.emit("wording_match", "started", done=0)
    options = {"include_precedents": body.include_precedents} if _accepts(repo.analyze, "include_precedents") else {}
    analysis = repo.analyze(text, **options)  # same splitter, so its clause positions line up with ours
    by_position = {c["position"]: c for c in analysis.get("clauses") or []}
    terms = analysis.get("key_terms")
    progress.emit("key_terms", "skipped" if terms is None else "completed" if terms.get("ok") else "degraded")
    if is_memory:
        warnings.append("The wording library database is unavailable, so wording checks used the synthetic in-memory demo set.")
    progress.emit("wording_match", "degraded" if is_memory else "completed")

    defects: list[dict] = []
    if not body.include_defects:
        defect_status = {"status": "skipped", "reason": "not_requested"}
    else:
        progress.emit("defects", "started", done=0)
        detector, defect_status = _configure_defects(defect_factory)
        if detector is not None:
            defects, defect_status = _run_defects(detector, body, clauses)
    defects = enrich_provenance(repo, text, defects)  # post-detection only: never an input to the detector (INV-1)
    trace.run_step("defect_check", status=defect_status["status"], reason=defect_status.get("reason"), findings=len(defects))
    if defect_status["status"] in ("unavailable", "error"):
        warnings.append(f"Defect checks were not completed ({defect_status.get('reason')}); segmentation, wording and precedent checks are unaffected.")
    progress.emit("defects", {"completed": "completed", "skipped": "skipped"}.get(defect_status["status"], "degraded"))

    out_clauses = []
    for c in clauses:
        item = by_position.get(c["position"]) or {}
        flag = item.get("flag") or {}
        match = _wording_match(flag, body.include_synthetic_risk)
        mine = [d for d in defects if d["clause_position"] == c["position"]]
        precedents = list(item.get("precedents") or flag.get("precedents") or []) if body.include_precedents else []
        status = item.get("retrieval_status") or flag.get("retrieval_status") or {"result": "none", "coverage": "not_checked", "reasons": []}
        if not body.include_precedents:
            status = {"result": "none", "coverage": "not_requested", "reasons": []}
        out_clauses.append({
            "clause_id": clause_id(c["position"]), "position": c["position"], "heading": c["heading"],
            "section_number": c["section_number"], "start": c["start"], "end": c["end"], "text": c["text"],
            "defects": mine, "wording_match": match, "precedents": precedents, "retrieval_status": status,
            "actionable": bool(mine or (match and match.get("unusual_wording")) or precedents),
        })
    coverages = {c["retrieval_status"].get("coverage") for c in out_clauses}
    progress.emit("precedents", "skipped" if not body.include_precedents else "degraded" if "unavailable" in coverages else "completed")

    result = {
        "schema_version": SCHEMA_VERSION,
        "runtime_mode": RUNTIME_MODE,
        "roadmap": dict(ROADMAP),
        "context": {"filename": body.filename, "client_side": body.client_side, "jurisdiction": body.jurisdiction},
        "summary": {
            "clause_count": len(out_clauses),
            "checked_clause_count": sum(meaningful_segment(c["text"]) for c in clauses),
            "wording_match_count": sum(1 for c in out_clauses if c["wording_match"]),
            "unusual_wording_count": sum(1 for c in out_clauses if (c["wording_match"] or {}).get("unusual_wording")),
            "precedent_count": sum(len(c["precedents"]) for c in out_clauses),
            "defect_count": len(defects),
            "actionable_clause_count": sum(c["actionable"] for c in out_clauses),
            "defects_checked": defect_status["status"] == "completed",
        },
        "clauses": out_clauses,
        "defects": defects,
        "defect_status": defect_status,
        "key_terms": analysis.get("key_terms") or {"ok": False, "backend": None, "parties": [], "dates": [], "amounts": []},
        "definitions": extract_definitions(clauses),
        "warnings": warnings,
    }
    if body.include_synthetic_risk:
        result["synthetic_risk_notice"] = SYNTHETIC_NOTICE
        warnings.append(SYNTHETIC_NOTICE)
    return result
