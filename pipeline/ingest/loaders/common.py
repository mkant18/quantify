import hashlib
import json
import logging
import re
from collections import Counter
from dataclasses import dataclass, field

log = logging.getLogger("loader")

REASON_CODE = re.compile(r"[a-z][a-z0-9]*(?:_[a-z0-9]+)*")


@dataclass
class LoadResult:
    """Record accounting for one source: every raw record is either loaded or rejected under a snake_case reason."""
    source_kind: str
    raw_count: int
    loaded_count: int
    rejected_reasons: dict[str, int] = field(default_factory=dict)

    @property
    def rejected_count(self) -> int:
        return sum(self.rejected_reasons.values())

    def check(self) -> None:
        bad = sorted(c for c, n in self.rejected_reasons.items() if not REASON_CODE.fullmatch(c) or n < 1)
        if bad:
            raise ValueError(f"{self.source_kind}: invalid rejection reasons {bad}")
        if self.raw_count != self.loaded_count + self.rejected_count:
            raise ValueError(f"{self.source_kind}: raw {self.raw_count} != loaded {self.loaded_count} + rejected {self.rejected_count}")

    @classmethod
    def checked(cls, source_kind: str, raw: int, loaded: int, rejected: Counter) -> "LoadResult":
        result = cls(source_kind, raw, loaded, dict(sorted(rejected.items())))
        result.check()
        return result


def record_audit(conn, run_id: str, result: LoadResult) -> None:
    result.check()
    conn.execute(
        """INSERT INTO ingest_audit (run_id, source_kind, raw_count, loaded_count, rejected_count, rejection_reasons)
           VALUES (%s,%s,%s,%s,%s,%s::jsonb)
           ON CONFLICT (run_id, source_kind) DO UPDATE SET raw_count = EXCLUDED.raw_count, loaded_count = EXCLUDED.loaded_count,
             rejected_count = EXCLUDED.rejected_count, rejection_reasons = EXCLUDED.rejection_reasons, recorded_at = now()""",
        (run_id, result.source_kind, result.raw_count, result.loaded_count, result.rejected_count,
         json.dumps(result.rejected_reasons, sort_keys=True)))


def text_hash(text: str) -> str:
    return hashlib.sha256(" ".join(text.split()).encode()).hexdigest()


def skip(name: str) -> LoadResult:
    log.warning("%s: skipped: no data", name)
    return LoadResult(name, 0, 0, {})


def upsert_source(conn, kind: str, ref: str, licence: str | None = None, reliability: str | None = None) -> int:
    return conn.execute(
        """INSERT INTO source (kind, ref, licence, reliability, retrieved_at) VALUES (%s,%s,%s,%s,now())
           ON CONFLICT (kind, ref) DO UPDATE SET licence = COALESCE(EXCLUDED.licence, source.licence),
             reliability = COALESCE(EXCLUDED.reliability, source.reliability) RETURNING id""",
        (kind, ref, licence, reliability)).fetchone()[0]


def upsert_contract(conn, source_id: int, external_id: str, title: str | None = None, is_corpus: bool | None = None, *,
                    contract_origin: str = "full_contract", history_known: str | None = None,
                    governing_law: str | None = None) -> int:
    """is_corpus is derived from contract_origin (the database enforces is_corpus = (contract_origin = 'clause_corpus'))."""
    corpus = contract_origin == "clause_corpus"
    if is_corpus is not None and is_corpus != corpus:
        raise ValueError(f"is_corpus={is_corpus} contradicts contract_origin={contract_origin!r}")
    return conn.execute(
        """INSERT INTO contract (source_id, external_id, title, is_corpus, contract_origin, history_known, governing_law)
           VALUES (%(sid)s,%(ext)s,%(title)s,%(corpus)s,%(origin)s,COALESCE(%(hk)s, 'unknown'),%(law)s)
           ON CONFLICT (source_id, external_id) DO UPDATE SET title = EXCLUDED.title, is_corpus = EXCLUDED.is_corpus,
             contract_origin = EXCLUDED.contract_origin, history_known = COALESCE(%(hk)s, contract.history_known),
             governing_law = COALESCE(EXCLUDED.governing_law, contract.governing_law) RETURNING id""",
        {"sid": source_id, "ext": external_id, "title": title, "corpus": corpus, "origin": contract_origin,
         "hk": history_known, "law": governing_law}).fetchone()[0]


def upsert_clauses(conn, contract_id: int, clauses: list[dict]) -> int:
    """clauses: dicts with position, text, optional heading/start/end/clause_type. Idempotent on (contract_id, position)."""
    rows = [(contract_id, c["position"], c.get("heading"), c["text"], text_hash(c["text"]),
             c.get("start"), c.get("end"), c.get("clause_type")) for c in clauses]
    with conn.cursor() as cur:
        cur.executemany(
            """INSERT INTO clause_instance (contract_id, position, heading, text, text_hash, span_start, span_end, clause_type)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
               ON CONFLICT (contract_id, position) DO UPDATE SET heading = EXCLUDED.heading, text = EXCLUDED.text,
                 text_hash = EXCLUDED.text_hash, span_start = EXCLUDED.span_start, span_end = EXCLUDED.span_end,
                 clause_type = EXCLUDED.clause_type""", rows)
    return len(rows)


def upsert_dispute(conn, source_id: int, forum: str, docket: str, *, filed_date=None, terminated_date=None,
                   nature_of_suit: str | None = None, decision_text: str | None = None, docket_aliases: list[str] | None = None) -> int:
    """One dispute per (forum, docket). A later load fills gaps but never blanks a date or text an earlier load set."""
    return conn.execute(
        """INSERT INTO dispute (source_id, forum, docket, filed_date, terminated_date, nature_of_suit, decision_text, docket_aliases)
           VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
           ON CONFLICT (forum, docket) DO UPDATE SET source_id = EXCLUDED.source_id,
             filed_date = COALESCE(EXCLUDED.filed_date, dispute.filed_date),
             terminated_date = COALESCE(EXCLUDED.terminated_date, dispute.terminated_date),
             nature_of_suit = COALESCE(EXCLUDED.nature_of_suit, dispute.nature_of_suit),
             decision_text = COALESCE(EXCLUDED.decision_text, dispute.decision_text),
             docket_aliases = EXCLUDED.docket_aliases RETURNING id""",
        (source_id, forum, docket, filed_date, terminated_date, nature_of_suit, decision_text, list(docket_aliases or []))).fetchone()[0]


# ---- deterministic clause_type tagging: heading rules first, then the opening words of the body ----
_NUMBERING = re.compile(r"^\W*(?:(?:section|article)\s+)?(?:\d+(?:\.\d+)*|[ivx]+)(?:[.):\-\u2013]\s*|\s+)", re.I)

HEADING_RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple((t, re.compile(p, re.I)) for t, p in (
    ("Governing Law", r"governing law|choice of law|applicable law|(?:jurisdiction|venue)(?: and |; ?)(?:jurisdiction|venue)"),
    ("Arbitration", r"(?:binding )?arbitration|dispute resolution"),
    ("Confidentiality", r"confidential|non-?disclosure"),
    ("Indemnification", r"indemnif"),
    ("Cap On Liability", r"limitations? (?:of|on) liability|liability limit"),
    ("Liquidated Damages", r"liquidated damages"),
    ("Force Majeure", r"force majeure"),
    ("Insurance", r"insurance"),
    ("Anti-Assignment", r"assign(?:ment|ability)"),
    ("Termination For Convenience", r"terminat\w* (?:for|without) (?:convenience|cause)"),
    ("Non-Compete", r"non-?compet"),
    ("Exclusivity", r"exclusiv(?:e|ity)(?! remed)"),
    ("Change Of Control", r"change (?:of|in) control"),
    ("Audit Rights", r"audit|inspection rights|books and records"),
    ("License Grant", r"(?:grant of )?licen[sc]es?(?: grants?)?$|grant of licen"),
    ("Warranty", r"(?:limited |disclaimer of )?warrant(?:y|ies)$|disclaimer of warrant"),
    ("Best Efforts", r"(?:reasonable )?best efforts|commercially reasonable efforts"),
    ("Third Party Beneficiary", r"third[- ]party beneficiar"),
    ("Payment Terms", r"payments?(?: terms)?$"),
    ("Non-Disparagement", r"non-?disparagement"),
    ("No-Solicit Of Employees", r"(?:non-?solicit\w*|no-?hire)(?: of| and no-?hire)? (?:employees|personnel)|employee non-?solicit"),
    ("No-Solicit Of Customers", r"non-?solicit\w* of (?:customers|clients)"),
    ("Most Favored Nation", r"most[- ]favou?red"),
    ("Minimum Commitment", r"minimum (?:purchase|commitment)"),
))

BODY_RULES: tuple[tuple[str, re.Pattern[str]], ...] = tuple((t, re.compile(p, re.I)) for t, p in (
    ("Governing Law", r"(?:governed by|construed (?:and enforced )?in accordance with|governed under)[^.]{0,60}\blaws?\b"),
    ("Liquidated Damages", r"liquidated damages"),
    ("Force Majeure", r"force majeure"),
    ("Indemnification", r"(?:shall|will|agrees? to) (?:defend, )?indemnify|hold harmless"),
    ("Non-Compete", r"non-?compet"),
    ("Arbitration", r"(?:binding|final) arbitration|resolved by arbitration|submitted to arbitration"),
    ("Termination For Convenience", r"may terminate this agreement (?:at any time )?(?:for convenience|without cause)"),
))
BODY_WINDOW = 300


def tag_clause_type(heading: str | None, text: str) -> str | None:
    """Canonical clause type from the heading, else from the first BODY_WINDOW characters; None when no rule fires."""
    head = _NUMBERING.sub("", (heading or "").strip()).strip()
    if head:
        for ctype, pat in HEADING_RULES:
            if pat.match(head):
                return ctype
    opening = text[:BODY_WINDOW]
    return next((ctype for ctype, pat in BODY_RULES if pat.search(opening)), None)
