"""One deterministic review pipeline for `POST /review`: split, wording / precedent checks, defects.

Hosted-API-only runtime (Decision 48). Synthetic outcome statistics stay OFF unless the caller opts in (Decision 47), and
then only with their caveats attached: a match without caveats loses its numbers (fail closed). A defect backend that is
unconfigured or failing never fails the review; it is reported in `defect_status` and everything else is still returned.
"""
from __future__ import annotations

import os
from typing import Any, Callable

from pipeline.extract.parse import extract_definitions, split_clauses

from .repo import meaningful_segment

SCHEMA_VERSION = 1
RUNTIME_MODE = "hosted_api"
ROADMAP = {"local_only_edition": "planned", "word_addin": "planned"}
SYNTHETIC_NOTICE = ("SYNTHETIC PREVIEW: the rate and severity figures are drawn from invented demonstration data. They are "
                    "not outcome statistics for this contract and must not be relied on for any decision.")
_WORDING_KEYS = ("clause_type", "pattern_id", "pattern_label", "similarity", "unusual_wording", "exemplar", "explanation", "verification")
_MISSING_CONFIG_PREFIXES = ("Defect inference requires", "Invalid DEFECT_BUDGET")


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


def _configure_defects(factory: Callable[[], Any]):
    """The detector, or (None, status) when it is not configured; configuration failures are expected, not errors."""
    try:
        return factory(), None
    except Exception as exc:  # HTTPException from main.defect_detector, or anything a double raises
        detail = str(getattr(exc, "detail", None) or f"{type(exc).__name__}")
        if detail.startswith(_MISSING_CONFIG_PREFIXES) or (
                detail.startswith("Defect backend unavailable") and not os.getenv("TYPESAFE_API_KEY")):
            return None, _defect_unavailable("missing_budget_or_key", detail)
        return None, _defect_unavailable("backend_unavailable", detail)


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
        return [], _defect_unavailable("backend_error", f"Defect backend failed: {type(exc).__name__}")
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


def run_review(body, repo, defect_factory: Callable[[], Any]) -> dict:
    """Review `body.text` (a ReviewIn). Offsets address `body.text` exactly: text[start:end].strip() == clause["text"]."""
    text = body.text
    clauses = split_clauses(text)
    warnings: list[str] = []
    if not clauses:
        raise ValueError("Document contains no text")
    analysis = repo.analyze(text)  # same splitter, so its clause positions line up with ours
    by_position = {c["position"]: c for c in analysis.get("clauses") or []}
    if "memory" in str(getattr(repo, "name", "")).lower():
        warnings.append("The wording library database is unavailable, so wording checks used the synthetic in-memory demo set.")

    defects: list[dict] = []
    if not body.include_defects:
        defect_status = {"status": "skipped", "reason": "not_requested"}
    else:
        detector, defect_status = _configure_defects(defect_factory)
        if detector is not None:
            defects, defect_status = _run_defects(detector, body, clauses)
    if defect_status["status"] in ("unavailable", "error"):
        warnings.append(f"Defect checks were not completed ({defect_status.get('reason')}); segmentation, wording and precedent checks are unaffected.")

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
