"""Post-detection provenance bridge: attach graded, causal evidence to present defect findings.

Runs strictly AFTER ``DefectDetector.analyze`` has produced its findings. It never reads or writes ``model_state`` and
never changes a finding's ``score.py`` fields: it copies each ``present`` finding and adds a ``provenance`` block. Every
other finding is returned untouched.

INV-10 (Provenance Honesty, fail-closed): Grade ``A``/``B`` is only emitted for a real Postgres ``attribution`` row with
``judge_type`` ``court``/``lawyer`` and ``status='approved'``. No repo, a ``MemoryRepo`` fallback, a database error, an
unapproved row, a sub-threshold wording match, or a synthetic corpus is Grade ``D`` with ``synthetic=True`` and
``verified_disputes=0``.
"""
from __future__ import annotations

import re
from contextlib import contextmanager
from typing import Literal

from pydantic import BaseModel, Field

__all__ = ["DisputePrecedent", "ProvenanceAttachment", "ProvenanceEnricher", "domain_of", "domain_compatible",
           "query_domain", "COMMERCIAL", "FEDERAL", "UNKNOWN"]

# Procurement-domain guard. A commercial contract clause must never be linked to a federal procurement dispute (FAR/DFARS
# boards and claims courts) and vice versa: the legal regimes differ (the 18 legacy ASBCA attributions of commercial CUAD
# clauses were all rejected for this reason). Fail-closed: only two KNOWN, EQUAL domains may link; unknown excludes.
COMMERCIAL, FEDERAL, UNKNOWN = "commercial", "federal_procurement", "unknown"
_FEDERAL_FORUM = re.compile(r"^(?:[A-Z]+:)?\s*(?:ASBCA|CBCA|GAO|COFC|FED\.?\s*CL|U\.?S\.?\s*COURT OF FEDERAL CLAIMS|"
                            r"ARMED SERVICES BOARD|CIVILIAN BOARD)", re.I)
_FEDERAL_SOURCE_KINDS = frozenset({"asbca", "cbca", "gao", "cofc", "sam", "fpds", "usaspending"})
_FEDERAL_TEXT = re.compile(r"\b(?:FAR|DFARS)\s*(?:clause\s*)?(?:\d{2}\.\d|5[0-9]\.2\d{2}|252\.\d{3})|\b48\s*C\.?F\.?R\b|"
                           r"\bFederal Acquisition Regulation\b|\bContract Disputes Act\b", re.I)


def domain_of(forum: str | None = None, source_kind: str | None = None) -> str:
    """Domain of a dispute (forum) or a contract/dispute source kind: federal_procurement, commercial, or unknown.

    Federal wins if either signal says so. A non-empty forum or source kind that is not federal is commercial; both empty is
    unknown (no evidence either way).
    """
    forum = (forum or "").strip()
    kind = (source_kind or "").strip().lower()
    if (forum and _FEDERAL_FORUM.match(forum)) or kind in _FEDERAL_SOURCE_KINDS:
        return FEDERAL
    return COMMERCIAL if (forum or kind) else UNKNOWN


def query_domain(text: str | None, override: str | None = None) -> str:
    """Domain of the contract under review: an explicit override wins, else FAR/DFARS/CDA markers in the text mean federal."""
    if override in (COMMERCIAL, FEDERAL):
        return override
    if not (text or "").strip():
        return UNKNOWN
    return FEDERAL if _FEDERAL_TEXT.search(text) else COMMERCIAL


def domain_compatible(left: str, right: str) -> bool:
    """True only when both domains are known and equal (unknown fails closed)."""
    return left in (COMMERCIAL, FEDERAL) and left == right


class DisputePrecedent(BaseModel):
    dispute_id: int
    forum: str
    docket: str
    role: str
    judge_type: str
    outcome_mode: str | None = None
    severity_band: int | None = None
    evidence_excerpt: str


class ProvenanceAttachment(BaseModel):
    evidence_grade: Literal["A", "B", "C", "D"]
    grade_rationale: str
    pattern_id: int | None = None
    similarity: float | None = None
    verified_disputes: int = 0
    precedents: list[DisputePrecedent] = Field(default_factory=list)
    synthetic: bool = False


_PRECEDENT_SQL = """
SELECT a.dispute_id, a.role, a.judge_type, a.status, a.evidence_text,
       d.forum, d.docket, ds.kind AS dispute_source_kind,
       o.mode AS outcome_mode, s.band AS severity_band, ct.is_corpus
FROM attribution a
JOIN dispute d ON d.id = a.dispute_id
LEFT JOIN source ds ON ds.id = d.source_id
JOIN clause_instance ci ON ci.id = a.clause_instance_id
JOIN contract ct ON ct.id = ci.contract_id
JOIN clause_pattern_member m ON m.clause_instance_id = a.clause_instance_id AND m.pattern_version = %s
LEFT JOIN LATERAL (SELECT o.mode FROM outcome o WHERE o.dispute_id = a.dispute_id ORDER BY o.id LIMIT 1) o ON true
LEFT JOIN LATERAL (SELECT ds.band FROM dispute_severity ds WHERE ds.dispute_id = a.dispute_id
                   ORDER BY ds.id DESC LIMIT 1) s ON true
WHERE m.pattern_id = %s AND a.role <> 'none' AND a.status <> 'rejected'
ORDER BY a.id
"""


class ProvenanceEnricher:
    """Link grounded defect spans to the provenance graph, with explicit and honest evidence grades."""

    def __init__(self, repo=None, *, min_sim: float = 0.55):
        self.repo = repo
        self.min_sim = float(min_sim)

    # ---------------------------------------------------------------- public API

    def enrich_findings(self, text: str, findings: list[dict], *, clause_types: dict[str, str] | None = None,
                        domain: str | None = None) -> list[dict]:
        """Copy each ``present`` finding and add its ``provenance`` block; return every other finding untouched.

        ``clause_types`` maps finding clause_id to its clause type (a finding's own ``clause_type`` key wins); a finding
        with no known type is Grade D (``clause_type_unknown``). ``domain`` overrides the text-derived domain.
        """
        self._domain = query_domain(text, domain)
        self._clause_types = dict(clause_types or {})
        enriched: list[dict] = []
        for finding in findings:
            if not isinstance(finding, dict) or finding.get("status") != "present":
                enriched.append(finding)
                continue
            try:
                attachment = self._attachment(text or "", finding)
            except Exception:  # INV-10: any failure is Grade D, never a fabricated A/B/C
                attachment = self._fallback_attachment("provenance_unavailable")
            enriched.append({**finding, "provenance": attachment.model_dump()})
        return enriched

    # ---------------------------------------------------------------- internals

    def _is_postgres(self) -> bool:
        repo = self.repo
        if repo is None or getattr(repo, "name", None) != "postgres":
            return False
        return getattr(repo, "conn", None) is not None or getattr(repo, "pool", None) is not None

    @contextmanager
    def _connection(self):
        repo = self.repo
        conn = getattr(repo, "conn", None)
        if conn is not None:
            yield conn
            return
        pool = getattr(repo, "pool", None)
        if pool is None:
            raise RuntimeError("provenance_unavailable")
        with pool.connection() as pooled:
            yield pooled

    @staticmethod
    def _fallback_attachment(rationale: str) -> ProvenanceAttachment:
        return ProvenanceAttachment(evidence_grade="D", grade_rationale=rationale, synthetic=True,
                                    verified_disputes=0, precedents=[])

    @staticmethod
    def _span(text: str, finding: dict) -> str:
        for span in finding.get("evidence") or []:
            if not isinstance(span, dict):
                continue
            start, end = span.get("start"), span.get("end")
            if (isinstance(start, int) and isinstance(end, int) and not isinstance(start, bool)
                    and not isinstance(end, bool) and 0 <= start < end <= len(text)):
                return text[start:end]
        return text

    def _attachment(self, text: str, finding: dict) -> ProvenanceAttachment:
        if not self._is_postgres():
            if self.repo is None:
                return self._fallback_attachment("provenance_unavailable")
            if str(getattr(self.repo, "name", "")).startswith("memory"):
                return self._fallback_attachment("memory_repo_fallback")
            return self._fallback_attachment("provenance_unavailable")

        clause_type = self._clause_type(finding)
        if not clause_type:  # fail closed: an untyped nearest-centroid match bleeds across all clause types
            return ProvenanceAttachment(evidence_grade="D", grade_rationale="clause_type_unknown")
        if getattr(self, "_domain", UNKNOWN) not in (COMMERCIAL, FEDERAL):
            return ProvenanceAttachment(evidence_grade="D", grade_rationale="domain_unknown")
        span = self._span(text, finding)
        matched = self._match_pattern(span, clause_type)
        if not matched:
            return ProvenanceAttachment(evidence_grade="D", grade_rationale="no_pattern_match")
        pattern_id = int(matched["pattern_id"])
        similarity = float(matched.get("similarity") or 0.0)
        version = int(matched.get("pattern_version", getattr(self.repo, "version", 1)))
        if similarity < self.min_sim:
            return ProvenanceAttachment(evidence_grade="D", grade_rationale="similarity_below_min",
                                        pattern_id=pattern_id, similarity=similarity)
        rows = self._fetch_precedents(pattern_id, version)
        same_domain = [row for row in rows if domain_compatible(self._domain, domain_of(row.get("forum"), row.get("dispute_source_kind")))]
        if rows and not same_domain:
            return ProvenanceAttachment(evidence_grade="D", grade_rationale="domain_mismatch", pattern_id=pattern_id,
                                        similarity=similarity)
        rows = same_domain
        usable = [row for row in rows if not row.get("is_corpus")]
        if rows and not usable:
            return ProvenanceAttachment(evidence_grade="D", grade_rationale="synthetic_corpus", pattern_id=pattern_id,
                                        similarity=similarity, synthetic=True)
        return self._grade(usable, pattern_id, similarity)

    def _clause_type(self, finding: dict) -> str | None:
        value = finding.get("clause_type") or getattr(self, "_clause_types", {}).get(finding.get("clause_id"))
        return value.strip() if isinstance(value, str) and value.strip() else None

    def _match_pattern(self, span: str, clause_type: str) -> dict | None:
        """Embed the grounded span and match the nearest centroid among ``clause_pattern``s of ``clause_type`` only.

        The pgvector floor is the runtime FLOOR_SIM (not -1.0); the bridge's own ``min_sim`` still grades similarity.
        """
        import numpy as np

        from pipeline.link import patterns

        repo = self.repo
        getter = getattr(repo, "_paid_embedder", None)  # skip a hosted embedder once the monthly spend cap is reached
        if not callable(getter):
            getter = getattr(repo, "_get_embedder", None)
        embedder = getter() if callable(getter) else getattr(repo, "embedder", None)
        if embedder is None:
            raise RuntimeError("no_embedder")
        embed = getattr(repo, "_embed", None)
        if callable(embed):
            vec = embed(embedder, [patterns.normalise(span)])[0]
        else:
            vec = np.asarray(embedder.embed([patterns.normalise(span)]), dtype=np.float32)[0]
        vec = np.asarray(vec, dtype=np.float32)
        norm = float(np.linalg.norm(vec))
        if norm:
            vec = vec / norm
        with self._connection() as conn:
            return patterns.match(conn, vec, int(getattr(repo, "version", 1)), min_sim=patterns.FLOOR_SIM,
                                  clause_type=clause_type)

    def _fetch_precedents(self, pattern_id: int, pattern_version: int) -> list[dict]:
        with self._connection() as conn:
            rows = conn.execute(_PRECEDENT_SQL, (pattern_version, pattern_id)).fetchall()
        return [
            {
                "dispute_id": row[0],
                "role": row[1],
                "judge_type": row[2],
                "status": row[3],
                "evidence_excerpt": row[4] or "",
                "forum": row[5],
                "docket": row[6],
                "dispute_source_kind": row[7],
                "outcome_mode": row[8],
                "severity_band": None if row[9] is None else int(row[9]),
                "is_corpus": bool(row[10]),
            }
            for row in rows
        ]

    def _grade(self, rows: list[dict], pattern_id: int, similarity: float) -> ProvenanceAttachment:
        court = [r for r in rows if r.get("judge_type") == "court" and r.get("status") == "approved"]
        if court:
            return self._build("A", "court_approved_attribution", pattern_id, similarity, court, verified=True)
        lawyer = [r for r in rows if r.get("judge_type") == "lawyer" and r.get("status") == "approved"]
        if lawyer:
            return self._build("B", "lawyer_approved_attribution", pattern_id, similarity, lawyer, verified=True)
        model = [r for r in rows if r.get("judge_type") == "model"]
        if model:
            return self._build("C", "model_grounded_unapproved", pattern_id, similarity, model, verified=False)
        rationale = "only_proposed_unapproved" if any(r.get("status") == "proposed" for r in rows) else "no_approved_grounding"
        return ProvenanceAttachment(evidence_grade="D", grade_rationale=rationale, pattern_id=pattern_id,
                                    similarity=similarity)

    @staticmethod
    def _build(grade: Literal["A", "B", "C"], rationale: str, pattern_id: int, similarity: float,
               rows: list[dict], *, verified: bool) -> ProvenanceAttachment:
        precedents = [
            DisputePrecedent(
                dispute_id=int(row["dispute_id"]),
                forum=str(row.get("forum") or ""),
                docket=str(row.get("docket") or ""),
                role=str(row.get("role") or ""),
                judge_type=str(row.get("judge_type") or ""),
                outcome_mode=row.get("outcome_mode"),
                severity_band=row.get("severity_band"),
                evidence_excerpt=str(row.get("evidence_excerpt") or ""),
            )
            for row in rows
        ]
        verified_disputes = len({row["dispute_id"] for row in rows}) if verified else 0
        return ProvenanceAttachment(evidence_grade=grade, grade_rationale=rationale, pattern_id=pattern_id,
                                    similarity=similarity, verified_disputes=verified_disputes,
                                    precedents=precedents)
