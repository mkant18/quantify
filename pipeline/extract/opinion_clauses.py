"""Deterministic verbatim-quoted disputed clause extractor for court opinions & board decisions.

Mines full-text opinions (`dispute.decision_text`) for verbatim-quoted contract clauses
with byte-exact (start, end) offsets, maps each clause to one of 16 canonical clause types,
extracts procedural outcome & verbatim monetary figures, and writes idempotent graph rows:
  contract (contract_origin='opinion_excerpt') -> clause_instance -> dispute_contract
  + attribution (judge_type='court', evidence_grade='court_finding') + outcome.

Every extracted span satisfies `decision_text[start:end] == quote` strictly.
Zero LLM calls ($0.00).

Run:
    uv run python -m pipeline.extract.opinion_clauses --limit 2000
"""
from __future__ import annotations

import argparse
import re
from dataclasses import dataclass

from pipeline.ingest.loaders.common import text_hash, upsert_clauses, upsert_contract, upsert_source

# Smart-quoted verbatim contract passages (50..1800 chars). Directional, so a regex pair is safe.
SMART_QUOTE_RE = re.compile(r"“([^“”\x00]{50,1800})”")
# Straight quotes are NOT directional: a naive `"..."` regex pairs the CLOSING quote of one quotation
# with the OPENING quote of the next, capturing the narrative between them as a "clause".
# Straight quotes are therefore paired by flanking context (see _straight_quote_spans).
QUOTE_MIN, QUOTE_MAX = 50, 1800
_OPEN_PREV = frozenset("([{<-\u2013\u2014:;,/=")
_CLOSE_NEXT = frozenset(".,;:!?)]}>-\u2013\u2014/")


def _straight_quote_spans(text: str) -> list[tuple[int, int]]:
    """Return (start, end) content spans of properly paired straight-quoted passages.

    A quote char is an opener when preceded by start/whitespace/opening punctuation and followed by a
    non-space char; a closer when preceded by a non-space char and followed by end/whitespace/closing
    punctuation. Chars that are neither (mid-word, spaced both sides, inch marks) are ignored. A closer
    with no open quote is ignored; a second opener restarts the pairing (the earlier one is unmatched),
    so mispairing across quotations cannot happen.
    """
    spans: list[tuple[int, int]] = []
    open_at: int | None = None
    n = len(text)
    for i, ch in enumerate(text):
        if ch != '"':
            continue
        prev = text[i - 1] if i > 0 else " "
        nxt = text[i + 1] if i + 1 < n else " "
        is_open = (prev.isspace() or prev in _OPEN_PREV) and not nxt.isspace()
        is_close = not prev.isspace() and (nxt.isspace() or nxt in _CLOSE_NEXT)
        if is_open and is_close:
            # e.g. `("` ... `")`: decide by state
            is_open, is_close = (open_at is None), (open_at is not None)
        if is_open:
            open_at = i + 1
        elif is_close and open_at is not None:
            body = text[open_at:i]
            if QUOTE_MIN <= len(body) <= QUOTE_MAX and "\x00" not in body and body == body.strip():
                spans.append((open_at, i))
            open_at = None
    return spans


def _quote_spans(text: str) -> list[tuple[int, int]]:
    spans = _straight_quote_spans(text)
    spans.extend((m.start(1), m.end(1)) for m in SMART_QUOTE_RE.finditer(text))
    spans.sort()
    return spans

# Contract-context signal near a quote (within 260 chars before or inside the quote)
CONTEXT_RE = re.compile(
    r"\b(?:section|article|clause|paragraph|provision|agreement|contract|subcontract|lease|indenture|"
    r"stipulates?|provides?|states?|reads?|terms?|far\s+\d+\.\d+|art\.\s*\d+\s*(?:or|co)|vertrag|klausel)\b",
    re.I,
)

# 16 canonical clause-type classifiers (ordered most-specific first)
CLAUSE_TYPE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Uncapped Liability", re.compile(r"\b(?:nothing\s+in\s+this\s+agreement\s+shall\s+limit|shall\s+not\s+(?:limit|apply\s+to)|uncapped|unlimited\s+liability|gross\s+negligence|willful\s+misconduct)\b", re.I)),
    ("Cap On Liability", re.compile(r"\b(?:limitation\s+of\s+liability|in\s+no\s+event\s+shall|aggregate\s+liability|shall\s+not\s+exceed|consequential\s+damages|haftungsbeschränkung|limited\s+to\s+the\s+(?:fees|amount|price))\b", re.I)),
    ("Liquidated Damages", re.compile(r"\b(?:liquidated\s+damages|not\s+as\s+a\s+penalty|pre-?estimate\s+of\s+damages|konventionalstrafe|clause\s+pénale)\b", re.I)),
    ("Termination For Convenience", re.compile(r"\b(?:terminat\w*(?:\s+\w+){0,4}\s+(?:for\s+convenience|without\s+cause|at\s+any\s+time)|default\s+termination|kündigung|résiliation)\b", re.I)),
    ("Non-Compete", re.compile(r"\b(?:non-?compet\w*|not\s+(?:directly\s+or\s+indirectly\s+)?engage\s+in\s+any\s+competing|covenant\s+not\s+to\s+compete|konkurrenzverbot)\b", re.I)),
    ("Exclusivity", re.compile(r"\b(?:exclusiv(?:e|ity)|sole\s+(?:supplier|distributor|provider|remedy)|purchase\s+exclusively)\b", re.I)),
    ("Change Of Control", re.compile(r"\b(?:change\s+(?:of|in)\s+control|merger|consolidation|acquisition\s+of\s+(?:substantially\s+all|voting))\b", re.I)),
    ("Indemnification", re.compile(r"\b(?:indemnif\w*|hold\s+harmless|defend\s+and\s+indemnify|reimburse\w*\s+(?:counsel|attorney|legal)\s+fees)\b", re.I)),
    ("Best Efforts", re.compile(r"\b(?:best\s+efforts|commercially\s+reasonable\s+efforts|reasonable\s+best\s+efforts|good\s+faith\s+efforts)\b", re.I)),
    ("Force Majeure", re.compile(r"\b(?:force\s+majeure|act\s+of\s+god|beyond\s+(?:the\s+)?reasonable\s+control|excusable\s+delay|unforeseeable)\b", re.I)),
    ("Warranty", re.compile(r"\b(?:warrant(?:y|ies|s)|merchantab\w*|fitness\s+for\s+a\s+particular\s+purpose|as[-\s]is|defect\w*\s+workmanship)\b", re.I)),
    ("Arbitration", re.compile(r"\b(?:arbitrat\w*|dispute\s+resolution|american\s+arbitration|icc\s+rules|binding\s+arbitration)\b", re.I)),
    ("Governing Law", re.compile(r"\b(?:governed\s+by\s+(?:the\s+)?laws?\s+of|choice\s+of\s+law|jurisdiction\s+and\s+venue|exclusive\s+jurisdiction|gerichtsstand)\b", re.I)),
    ("Confidentiality", re.compile(r"\b(?:confidential(?:ity)?|non-?disclosure|proprietary\s+information|trade\s+secret)\b", re.I)),
    ("Anti-Assignment", re.compile(r"\b(?:assign(?:ment|able)?\s+(?:without\s+)?(?:prior\s+)?written\s+consent|anti-?assignment|may\s+not\s+assign|novat\w*)\b", re.I)),
    ("Payment Terms", re.compile(r"\b(?:equitable\s+adjustment|contract\s+price|invoice|net\s+\d+|payment\s+within|schadenersatz|kaufpreis|vergütung)\b", re.I)),
)

OUTCOME_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("settled", re.compile(r"\b(?:settled|settlement\s+agreement|stipulated\s+dismissal)\b", re.I)),
    ("award", re.compile(r"\b(?:appeal\s+is\s+(?:sustained|denied)|entitled\s+to\s+recover|arbitral\s+award|board\s+awards?)\b", re.I)),
    ("judgment", re.compile(r"\b(?:affirmed|reversed|remanded|summary\s+judgment|judgment\s+(?:is\s+)?(?:entered|for)|motion\s+to\s+dismiss|gutgeheissen|abgewiesen)\b", re.I)),
    ("withdrawn", re.compile(r"\b(?:withdrawn|voluntarily\s+dismissed)\b", re.I)),
)

AMOUNT_RE = re.compile(r"(?:US\$|\$)\s?(\d{1,3}(?:,\d{3})+(?:\.\d{1,2})?|\d+(?:\.\d{1,2})?\s*(?:million|billion|thousand))", re.I)


@dataclass(frozen=True, slots=True)
class ExtractedClause:
    clause_type: str
    quote: str
    start: int
    end: int
    role: str = "primary"
    confidence: float = 0.85


def classify_quote(quote: str, context: str = "") -> str | None:
    combined = f"{context}\n{quote}"
    for label, pat in CLAUSE_TYPE_RULES:
        if pat.search(quote):
            return label
    for label, pat in CLAUSE_TYPE_RULES:
        if pat.search(combined):
            return label
    return None


def extract_verbatim_clauses(decision_text: str, *, max_per_dispute: int = 4) -> list[ExtractedClause]:
    """Extract byte-exact verbatim-quoted contract clauses from a court/board opinion."""
    if not decision_text or len(decision_text) < 80:
        return []
    found: list[ExtractedClause] = []
    seen_hashes: set[str] = set()
    for start, end in _quote_spans(decision_text):
        quote = decision_text[start:end]
        if not quote.strip() or '"' in quote:
            continue
        # Verify exact round-trip invariant
        assert decision_text[start:end] == quote
        pre_ctx = decision_text[max(0, start - 260):start]
        if not CONTEXT_RE.search(pre_ctx) and not CONTEXT_RE.search(quote):
            continue
        ctype = classify_quote(quote, pre_ctx)
        if not ctype:
            continue
        qh = text_hash(quote)
        if qh in seen_hashes:
            continue
        seen_hashes.add(qh)
        found.append(ExtractedClause(clause_type=ctype, quote=quote, start=start, end=end))
        if len(found) >= max_per_dispute:
            break
    return found


def extract_outcome(decision_text: str) -> tuple[str, float | None, str]:
    """Return (mode, amount_or_None, amount_status)."""
    mode = "unknown"
    for label, pat in OUTCOME_RULES:
        if pat.search(decision_text):
            mode = label
            break
    amt = None
    for m in AMOUNT_RE.finditer(decision_text):
        raw = m.group(1).lower().replace(",", "").strip()
        try:
            if "billion" in raw:
                val = float(raw.replace("billion", "").strip()) * 1e9
            elif "million" in raw:
                val = float(raw.replace("million", "").strip()) * 1e6
            elif "thousand" in raw:
                val = float(raw.replace("thousand", "").strip()) * 1e3
            else:
                val = float(raw)
            if 100.0 <= val <= 1e11:
                amt = val
                break
        except ValueError:
            continue
    status = "disclosed" if amt is not None else "unknown"
    return mode, amt, status


def mine_disputes(conn, *, limit: int = 5000) -> dict[str, int]:
    """Mine all disputes with decision_text and write idempotent provenance-verified links."""
    rows = conn.execute(
        """SELECT id, forum, docket, filed_date, terminated_date, decision_text
           FROM dispute
           WHERE decision_text IS NOT NULL AND length(decision_text) >= 120
           ORDER BY id LIMIT %s""",
        (limit,),
    ).fetchall()

    sid = upsert_source(
        conn,
        "opinion_excerpt_extractor",
        "pipeline:extract.opinion_clauses:v1",
        licence="Derived from public-domain / open-licence court & board decisions",
    )
    stats = {"disputes_scanned": len(rows), "disputes_with_quotes": 0, "clauses_extracted": 0, "attributions_written": 0, "outcomes_written": 0}

    for did, forum, docket, filed_date, term_date, text in rows:
        extracted = extract_verbatim_clauses(text)
        if not extracted:
            continue
        stats["disputes_with_quotes"] += 1
        ext_id = f"opinion-excerpt:{forum}:{docket}"
        cid = upsert_contract(conn, sid, ext_id, title=f"Disputed Contract ({forum} {docket})", is_corpus=False)
        obs_date = filed_date or term_date
        conn.execute(
            """UPDATE contract
               SET contract_origin = 'opinion_excerpt',
                   observation_start = COALESCE(observation_start, %s),
                   observation_end = COALESCE(observation_end, %s),
                   history_known = 'yes'
               WHERE id = %s""",
            (obs_date, term_date or obs_date, cid),
        )
        conn.execute(
            "INSERT INTO dispute_contract (dispute_id, contract_id) VALUES (%s, %s) ON CONFLICT DO NOTHING",
            (did, cid),
        )
        clause_dicts = [
            {"position": i, "heading": f"Quoted {ex.clause_type}", "text": ex.quote,
             "start": ex.start, "end": ex.end, "clause_type": ex.clause_type}
            for i, ex in enumerate(extracted)
        ]
        upsert_clauses(conn, cid, clause_dicts)
        stats["clauses_extracted"] += len(clause_dicts)

        ci_rows = dict(
            conn.execute("SELECT position, id FROM clause_instance WHERE contract_id = %s", (cid,)).fetchall()
        )
        for i, ex in enumerate(extracted):
            ci_id = ci_rows[i]
            cur = conn.execute(
                """INSERT INTO attribution
                   (dispute_id, clause_instance_id, role, judge_type, evidence_grade,
                    evidence_text, evidence_start, evidence_end, confidence, created_by, status)
                   VALUES (%s,%s,%s,'court','court_finding',%s,%s,%s,%s,'opinion_clauses:v1','approved')
                   ON CONFLICT (dispute_id, clause_instance_id, role, created_by, COALESCE(evidence_start, -1), COALESCE(evidence_end, -1))
                   DO NOTHING""",
                (did, ci_id, ex.role, ex.quote, ex.start, ex.end, ex.confidence),
            )
            stats["attributions_written"] += cur.rowcount

        mode, amt, amt_status = extract_outcome(text)
        if mode != "unknown" or amt is not None:
            cur = conn.execute(
                """INSERT INTO outcome (dispute_id, mode, amount, amount_status, currency, basis)
                   VALUES (%s,%s,%s,%s,%s,'awarded')
                   ON CONFLICT (dispute_id, basis) DO UPDATE SET
                     mode = EXCLUDED.mode,
                     amount = COALESCE(EXCLUDED.amount, outcome.amount),
                     amount_status = CASE WHEN EXCLUDED.amount IS NOT NULL THEN 'disclosed' ELSE outcome.amount_status END""",
                (did, mode, amt, amt_status, "USD" if amt is not None else None),
            )
            stats["outcomes_written"] += cur.rowcount

    return stats


def main(argv: list[str] | None = None) -> int:
    import json
    from pipeline.db import connect

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--limit", type=int, default=5000)
    args = ap.parse_args(argv)
    with connect(register=False) as conn:
        stats = mine_disputes(conn, limit=args.limit)
        conn.commit()
    print(json.dumps(stats, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
