"""Repository layer: in-memory (synthetic seed) fallback and a Postgres implementation."""
import json
import logging
import os
from copy import deepcopy

from pipeline import config

_SAMPLE_FLAG = {  # SYNTHETIC: invented numbers, used only if SYNTHETIC_flags.json is absent
    "pattern_id": "efforts_0", "clause_type": "efforts", "n_contracts": 337, "n_disputes": 104,
    "exposure_years": 1373.6, "rate_per_contract_year": 0.044,
    "rate_interval_90": [0.035, 0.053], "rate_interval_95": [0.033, 0.056],
    "severity_median": 67250.0, "severity_interval_90": [43980.0, 102873.0],
    "n_amounts_disclosed": 16, "n_amounts_missing": 70,
    "caveats": ["SYNTHETIC sample, not real data.", "Association, not causation; unmeasured confounders remain."],
    "covariates_adjusted": ["deal_size_band", "governing_law", "industry"],
    "sources": {"disputes": 104, "contracts": 337},
}
_SAMPLE_REVIEW = [  # SYNTHETIC attributions
    {"id": 1, "dispute": "SYNTHETIC-0001", "role": "primary", "status": "proposed", "confidence": 0.72,
     "clause_text": "Supplier shall use best efforts to deliver the Goods by the Delivery Date.",
     "evidence_text": "best efforts to deliver", "evidence_start": 23, "evidence_end": 46},
    {"id": 2, "dispute": "SYNTHETIC-0002", "role": "contributing", "status": "proposed", "confidence": 0.55,
     "clause_text": "Each party shall indemnify the other against third-party claims.",
     "evidence_text": "indemnify the other", "evidence_start": 18, "evidence_end": 37},
]


def _load_flags() -> list[dict]:
    p = config.DATA_DIR / "derived" / "stats" / "SYNTHETIC_flags.json"
    return json.loads(p.read_text()) if p.exists() else [_SAMPLE_FLAG]


_KEYWORDS = {"efforts": ("best efforts", "reasonable efforts", "reasonable endeavours"),
             "indemnity": ("indemnif", "hold harmless"),
             "termination": ("terminat",)}


class MemoryRepo:
    name = "memory (SYNTHETIC seed)"

    def __init__(self):
        self._flags = _load_flags()
        self._review = deepcopy(_SAMPLE_REVIEW)

    def flags(self) -> list[dict]:
        return self._flags

    def match(self, text: str) -> dict | None:
        """No-DB fallback: keyword match to the first SYNTHETIC flag of the type. The Postgres repo matches by embedding."""
        t = text.lower()
        for ctype, words in _KEYWORDS.items():
            if any(w in t for w in words):
                return next((f for f in self._flags if f["clause_type"] == ctype), None)
        return None

    def review(self, status: str = "proposed") -> list[dict]:
        return [r for r in self._review if r["status"] == status]

    def update(self, id: int, status: str, edit: dict | None = None) -> dict | None:
        for r in self._review:
            if r["id"] == id:
                r.update(status=status, **(edit or {}))
                return r
        return None


class PgRepo(MemoryRepo):
    """Review queue from `attribution`; patterns and estimates from Postgres once pipeline.link.patterns and
    pipeline.stats.estimates have run (until then, the SYNTHETIC seed flags and keyword match)."""
    name = "postgres"

    def __init__(self, conn, embedder=None):
        super().__init__()
        self.conn, self._embedder = conn, embedder
        self.version = int(os.getenv("PATTERN_VERSION", "1"))
        self._est = None

    def _estimates(self) -> dict[int, dict]:
        from pipeline.stats import estimates
        if self._est is None:
            self._est = estimates.read(self.conn, self.version)
        return self._est

    def flags(self):
        return list(self._estimates().values()) or super().flags()

    def match(self, text):
        if not self._estimates():
            return super().match(text)
        from pipeline.link import patterns
        from pipeline.models.embed import get_embedder
        from pipeline.models.explain import TemplateExplainer
        self._embedder = self._embedder or get_embedder(os.getenv("LOCAL_EMBED_MODEL", "qwen3-0.6b"))
        m = patterns.match(self.conn, self._embedder.embed([patterns.normalise(text)])[0], self.version,
                           min_sim=float(os.getenv("MATCH_MIN_SIM", patterns.MIN_SIM)))
        f = m and self._estimates().get(m["pattern_id"])
        if not f:
            return None
        return {**f, "pattern_label": m["label"], "similarity": round(m["similarity"], 3), "exemplar": m["exemplar"],
                "explanation": TemplateExplainer().explain(text, m["exemplar"] or "")["text"]}

    _SEL = """SELECT a.id, d.docket, a.role, a.status, a.confidence, c.text, a.evidence_text, a.evidence_start, a.evidence_end,
                     s.band, s.confidence, s.model
              FROM attribution a JOIN dispute d ON d.id = a.dispute_id
              LEFT JOIN clause_instance c ON c.id = a.clause_instance_id
              LEFT JOIN LATERAL (SELECT band, confidence, model FROM dispute_severity WHERE dispute_id = a.dispute_id
                                 ORDER BY id DESC LIMIT 1) s ON true"""
    _KEYS = ("id", "dispute", "role", "status", "confidence", "clause_text", "evidence_text", "evidence_start", "evidence_end")

    def review(self, status="proposed"):
        from pipeline.link.severity import LABELS, MIN_CONF
        rows = self.conn.execute(self._SEL + " WHERE a.status = %s ORDER BY a.id", (status,)).fetchall()
        return [{**dict(zip(self._KEYS, r)), "severity_band": None if r[9] is None else LABELS[r[9]],
                 "severity_confidence": r[10], "severity_model": r[11],
                 "severity_uncertain": r[10] is not None and r[10] < MIN_CONF} for r in rows]

    def update(self, id, status, edit=None):
        edit = edit or {}
        row = self.conn.execute(
            "UPDATE attribution SET status=%s, role=coalesce(%s, role), evidence_text=coalesce(%s, evidence_text),"
            " evidence_start=coalesce(%s, evidence_start), evidence_end=coalesce(%s, evidence_end) WHERE id=%s RETURNING id",
            (status, edit.get("role"), edit.get("evidence_text"), edit.get("evidence_start"), edit.get("evidence_end"), id)).fetchone()
        # no commit: get_repo's connection is autocommit, and tests own their transaction
        return next((r for r in self.review(status) if r["id"] == id), None) if row else None


def get_repo():
    try:
        import psycopg
        return PgRepo(psycopg.connect(config.DATABASE_URL, connect_timeout=2, autocommit=True))  # reads never hold a transaction open
    except Exception as e:  # no DB: run on SYNTHETIC seed; /health reports which repo is live
        logging.getLogger(__name__).warning("Postgres unavailable (%s); using in-memory SYNTHETIC repo", e)
        return MemoryRepo()
