"""Deterministic missing-record / missing-document detector over the structured inputs (brief + facts).

Used by DefectDetector to (a) route a rule x clause pair whose operative clause depends on an item the record itself says is
missing straight to insufficient_context, and (b) keep a borderline gate answer at insufficient_context only when something
other than the model's own hesitation supports it (see `pipeline.abstention`).

Zero model calls; pure functions over `brief` and `facts` (the contract text is never read for a signal, because contract
wording that mentions "missing" is the dispute itself, not a statement about the record). INV-9: nothing here switches on a
rule id; the only schema-free vocabulary is document nouns and generic absence phrasing.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

DOC_NOUNS = (r"schedules?|addend(?:um|a)|annex(?:es)?|appendi(?:x|ces)|exhibits?|order\s+forms?|rate\s+cards?|protocols?|ledgers?|"
             r"regist(?:ry|er)s?|tables?|matri(?:x|ces)|permits?|riders?|amendments?|attachments?|specifications?|"
             r"statements?\s+of\s+work|price\s+lists?|certificates?|cards?|exports?|logs?|archives?|version\s+history|"
             r"itemi[sz]ation|invoices?|records?|documents?|documentation|files?|agreements?|contracts?|poll?icy|policies|"
             r"purchase\s+orders?|work\s+orders?|dates?|identifiers?|determinations?")
_ABSENT = r"(?:missing|absent|unavailable|not\s+available|not\s+(?:been\s+)?(?:supplied|provided|included|recorded|executed|attached|produced|located))"

# 1. fact keys that announce a gap: missing_record, missing_document, missing_material, absent_schedule, ...
_KEY = re.compile(r"(?:^|[_\s-])(?:missing|absent|unavailable)(?:$|[_\s-])", re.I)
# 2. a document noun reported absent: "Schedule B is missing", "the annex and execution record were not supplied", "date unavailable"
_DOC_ABSENT = re.compile(rf"\b(?:{DOC_NOUNS})\b[^.;]{{0,60}}?\b(?:is|are|was|were|remains?|remain|has|have)?\s*(?:currently\s+|also\s+|still\s+)?{_ABSENT}\b", re.I)
_ABSENT_FROM = re.compile(rf"\b{_ABSENT}\s+from\s+(?:the\s+)?(?:supplied\s+|available\s+)?(?:record|file|brief|package|materials?|contract)\b|"
                          r"\bnot\s+in\s+(?:the\s+)?(?:supplied\s+|available\s+)?(?:record|file|package|materials?)\b|"
                          r"\bomitted\s+from\s+the\s+(?:brief|record|file)\b", re.I)
# 3. the brief or facts say a needed term/fact is not established
_NOT_ESTABLISHED = re.compile(r"\b(?:record|file|brief|facts?|summary)\s+(?:does|do|did)\s+not\s+(?:specify|identify|state|establish|record|show|include|contain)\b|"
                              r"\b(?:did|does|do)\s+not\s+(?:specify|identify)\b|"
                              r"\bnot\s+(?:recorded|identified|specified)\s+in\s+the\s+(?:available\s+)?(?:file|record|brief)\b|"
                              r"\bcannot\s+be\s+(?:determined|established|assessed)\b|"
                              r"\bpending\s+(?:\w+\s+){0,2}(?:determination|classification|ruling|confirmation|verification|approval|decision)\b", re.I)
# 4. a whole fact value that is itself a gap marker: "unknown", "not available", "Not recorded in the available file."
_VALUE_GAP = re.compile(rf"^\W*(?:unknown|n/?a|{_ABSENT}|missing\b.*|not\s+(?:recorded|identified|specified|stated)\b.*)\W*$", re.I)

# Facts keys that narrate what happened: "missing" there describes the dispute's subject (a missing bolt, an absent export), not a gap in the record.
_NARRATIVE_KEY = re.compile(r"(?:^|_)(?:event|events|cause|claim|transaction|activity|incident|actual_event|same_event)(?:$|_)", re.I)

_ITEM_RE = re.compile(rf"((?:[A-Z][\w\-]*\s+){{0,3}}(?:Schedule|Addendum|Annex|Appendix|Exhibit|Order\s+Form|Rate\s+Card|Protocol|Ledger|Registry|Register|"
                      rf"Table|Matrix|Permit|Rider|Amendment|Attachment|Specification|Statement\s+of\s+Work)(?:\s+[A-Z0-9][\w\-]*)?)")
_ITEM_LOWER = re.compile(rf"\b((?:[a-z][\w\-]*\s+){{0,2}}(?:schedule|addendum|annex|appendix|exhibit|rate\s+card|protocol|ledger|registry|register|"
                         rf"matrix|permit|rider|amendment|attachment|activation\s+card|certificate))\b")
_GENERIC = frozenset({"the", "a", "an", "of", "and", "or", "signed", "executed", "incorporated", "missing", "absent", "governing", "controlling",
                      "applicable", "relevant", "current", "any", "that", "this", "which", "its", "their", "main", "same"})


@dataclass(frozen=True)
class MissingSignal:
    kind: str                 # missing_record | missing_document | missing_brief_term | unresolved_fact
    source: str               # facts | brief
    evidence: str
    items: tuple[str, ...] = ()


def _strings(value) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, (list, tuple)):
        return [s for v in value for s in _strings(v)]
    return [] if value is None else [str(value)]


def _items(text: str) -> tuple[str, ...]:
    found = [m.group(1).strip() for m in _ITEM_RE.finditer(text)] + [m.group(1).strip() for m in _ITEM_LOWER.finditer(text)]
    return tuple(dict.fromkeys(x for x in found if x.split()[0].lower() not in {"whether", "if", "that", "which"}))


def _kind(text: str) -> str:
    low = text.lower()
    if "record" in low or "ledger" in low or "registry" in low or "log" in low:
        return "missing_record"
    return "missing_document"


def missing_context_signals(brief: str | None, facts: dict | None) -> list[MissingSignal]:
    """Every statement in the brief or facts that something needed to assess the matter is missing or unestablished."""
    out: list[MissingSignal] = []
    for key, value in (facts or {}).items():
        texts = _strings(value)
        if _KEY.search(str(key)):
            blob = " ".join(texts)
            out.append(MissingSignal(_kind(f"{key} {blob}"), "facts", f"{key}: {blob}"[:200], _items(blob)))
            continue
        narrative = bool(_NARRATIVE_KEY.search(str(key)))
        for text in texts:
            if not narrative and _VALUE_GAP.match(text.strip()):
                out.append(MissingSignal("unresolved_fact", "facts", f"{key}: {text}"[:200], _items(str(key).replace("_", " ").title())))
                continue
            for sentence in re.split(r"(?<=[.;])\s+", text):
                named = bool(_items(sentence))
                if ((_DOC_ABSENT.search(sentence) and (named or not narrative)) or _ABSENT_FROM.search(sentence)
                        or _NOT_ESTABLISHED.search(sentence)):
                    out.append(MissingSignal(_kind(sentence), "facts", sentence[:200], _items(sentence)))
    for sentence in re.split(r"(?<=[.;])\s+", brief or ""):
        if _DOC_ABSENT.search(sentence) or _ABSENT_FROM.search(sentence) or _NOT_ESTABLISHED.search(sentence):
            out.append(MissingSignal("missing_brief_term" if not _DOC_ABSENT.search(sentence) else _kind(sentence), "brief", sentence[:200],
                                     _items(sentence)))
    return out


def _tokens(item: str) -> tuple[str, str | None, list[str]]:
    words = re.findall(r"[A-Za-z0-9][\w\-]*", item)
    head = next((w.lower() for w in words if re.fullmatch(DOC_NOUNS, w.lower())), words[-1].lower() if words else "")
    ident = next((w for w in words if re.fullmatch(r"[A-Z]|[A-Z]?\d[\w\-]*|[A-Z]\-?\d+", w)), None)
    qual = [w.lower() for w in words if w.lower() not in _GENERIC and w.lower() != head and w != ident and not re.fullmatch(DOC_NOUNS, w.lower())]
    return head, ident, qual


def clause_references_item(clause_text: str, item: str) -> bool:
    """True when the clause names the missing item: same document noun plus its identifier, or one of its distinguishing words."""
    head, ident, qual = _tokens(item)
    low = clause_text.lower()
    if not head or not re.search(rf"\b{re.escape(head)}", low):
        return False
    if ident:
        return bool(re.search(rf"\b{re.escape(ident)}\b", clause_text))
    return any(re.search(rf"\b{re.escape(q)}", low) for q in qual) if qual else True


def affected_clauses(signals: list[MissingSignal], parts: list[dict]) -> dict[str, MissingSignal]:
    """clause id -> the signal whose missing item that clause references (items only; item-less signals affect no clause)."""
    out: dict[str, MissingSignal] = {}
    for s in signals:
        for item in s.items:
            for p in parts:
                if p["id"] not in out and clause_references_item(p["text"], item):
                    out[p["id"]] = s
    return out
