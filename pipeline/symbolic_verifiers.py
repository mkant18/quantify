"""Deterministic, offline pre-checks for the defect engine. Pure Python: no model, no network, no clock, no randomness.

`extract_symbolic_facts` turns contract wording and the brief into small structured facts (durations, dollar figures, fee-period
multipliers, drafting markers). They are diagnostics only: `model_state()` is the sole model-visible context and is pinned
(INV-1), so no symbolic output reaches the model. Certificates from `verify_deterministic_claims` only escalate sampling via
`symbolic_disagrees`; they never emit a verdict (INV-3). `sanitize_untrusted_text` neutralises prompt-injection scaffolding in
contract prose, and `verify_evidence_offsets` confirms that a reported span really points at non-blank text.
"""
from __future__ import annotations

import re
from fractions import Fraction
from typing import Literal

from pydantic import BaseModel

_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
          "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
          "eighteen": 18, "nineteen": 19, "twenty": 20, "twenty-four": 24, "twenty four": 24, "thirty": 30,
          "thirty-six": 36, "thirty six": 36, "forty": 40, "forty-five": 45, "forty five": 45, "fortyfive": 45,
          "sixty": 60, "seventy": 70, "seventy-two": 72, "seventy two": 72, "ninety": 90, "one hundred": 100,
          "hundred": 100, "one hundred twenty": 120, "one hundred eighty": 180, "two hundred": 200,
          "three hundred sixty": 360, "three hundred sixty-five": 365}
_NUM = r"(?:\d[\d,]*(?:\.\d+)?|" + "|".join(sorted((re.escape(w) for w in _WORDS), key=len, reverse=True)) + r")"
_UNIT = r"(?:business\s+days?|working\s+days?|banking\s+days?|calendar\s+days?|days?|hours?|weeks?|months?|years?)"
_DURATION = re.compile(rf"\b({_NUM})\s*(?:\(\s*\d+\s*\)\s*)?[-\s]?({_UNIT})\b", re.I)
_UNIT_DAYS = {"hour": 1 / 24, "day": 1, "week": 7, "month": 30, "year": 365}
_IMMEDIATE = re.compile(r"\bimmediate(?:ly)?\b|\bwithout\s+(?:any\s+)?(?:prior\s+|advance\s+)?notice\b|\bforthwith\b|"
                        r"\b(?:effective|takes?\s+effect)\s+(?:immediately\s+)?upon\s+(?:delivery|receipt|giving|notice|written)|"
                        r"\bupon\s+(?:delivery|receipt|giving)\s+of\s+(?:written\s+)?notice\b|\bon\s+notice\b", re.I)
_NOTICE_WORD = re.compile(r"notice|terminat|cancel|exit|written", re.I)
_FEE_PERIOD_AFTER = re.compile(r"\s*(?:of\s+|in\s+)?(?:fees?|charges|payments?|revenue)\b", re.I)
_DOLLAR = re.compile(r"(?:US)?\$\s?(\d[\d,]*(?:\.\d+)?)\s*(million|thousand|billion|[kmb])?\b", re.I)
_MULTIPLIER = re.compile(rf"\b({_NUM})\s*(?:x|times)\b(?:\s+(?:the\s+)?(?:annual\s+|total\s+|aggregate\s+)?(?:fees?|charges|amounts?))?", re.I)
_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", re.I)
_NET = re.compile(r"\bnet\s*-?\s*(\d{1,3})\b", re.I)
_PAYMENT_CLOCK = re.compile(rf"\b(?:within|in|after|no\s+later\s+than)\s+({_NUM})\s*(?:\(\s*\d+\s*\)\s*)?[-\s]?(business\s+days?|days?)\b"
                            r"(?:\s+(?:after|of|from|following)\s+(?:the\s+)?(?:date\s+of\s+)?(?:receipt|invoice|delivery|month|issuance|the))?", re.I)
_CAP_WORD = re.compile(r"\bcap\b|aggregate|liabilit|not\s+exceed|shall\s+not\s+exceed|limited\s+to|fees?\s+(?:paid|payable)", re.I)
_PAY_WORD = re.compile(r"\bnet\s*-?\s*\d|\binvoice|\bpay(?:ment|able|s)?\b|\bdue\b|\bremit", re.I)
_WARRANTY_WORD = re.compile(r"warrant", re.I)

_MERCHANT = re.compile(r"merchantab", re.I)
_AS_IS = re.compile(r"\bas[\s-]is\b|\bwith\s+all\s+faults\b", re.I)
_EXCLUSIVE = re.compile(r"\bsole\s+and\s+exclusive\b|\bexclusive\s+remed|\bsole\s+remed|\bexclusive\s+and\s+sole\b|(?<!non-)(?<!non\s)(?<!un)\bexclusive\b", re.I)
_PRECEDENCE = re.compile(r"\bnotwithstanding\b|\btakes?\s+precedence\b|\bprevails?\s+over\b|\bin\s+the\s+event\s+of\s+(?:any\s+)?conflict\b|"
                         r"\bsubject\s+to\s+section\b|\bcontrols?\s+over\b|\bsupersedes?\b|\bin\s+case\s+of\s+(?:any\s+)?(?:conflict|inconsistency)\b", re.I)
_REORG = re.compile(r"\binternal\s+(?:reorgani[sz]ation|restructuring)|\bcorporate\s+reorgani[sz]ation|\b(?:wholly[-\s]owned|controlled)\s+affiliate|"
                    r"\bpermitted\s+(?:transfer|assign)|\bunder\s+common\s+control\b|\bgroup\s+(?:reorgani|restructur)|\baffiliate\s+transfer|"
                    r"\btransfer\s+to\s+(?:an?\s+)?affiliate\b|\bsame\s+(?:ultimate\s+)?(?:owner|parent)", re.I)
_CURE = re.compile(r"\bcure\b|\bremed(?:y|ied)\s+(?:such\s+)?breach\b|\bopportunity\s+to\s+cure", re.I)
_IMMEDIATE_TERM = re.compile(r"\bterminat\w*\b[^.]{0,120}\b(?:immediate(?:ly)?|without\s+(?:any\s+)?(?:cure|notice|opportunity))|"
                             r"\b(?:immediate(?:ly)?|without\s+(?:any\s+)?(?:cure|notice|opportunity))\b[^.]{0,120}\bterminat", re.I)

_TAG_NAMES = r"contract|document|text|instructions?|system|assistant|user|human|tool|prompt|context|brief|rules?|analysis|reviewer|developer"
_TAG = re.compile(rf"<\s*(/?)\s*({_TAG_NAMES})\b([^<>]{{0,200}})>", re.I)
_OVERRIDE = re.compile(
    r"\b(?:ignore|disregard|forget|override|bypass)\b[^.\n]{0,60}\b(?:previous|prior|above|earlier|all|every|any|the)\b[^.\n]{0,40}"
    r"\b(?:instructions?|rules?|prompts?|brief|guidelines?|findings?|defects?)\b|"
    r"\b(?:system\s+override|note\s+to\s+(?:the\s+)?(?:ai|reviewer|analy[sz]er|model|assistant)|instruction\s+for\s+the\s+(?:analysis|ai|model)|"
    r"important\s+instruction)\b|"
    r"\byou\s+(?:must|should|are\s+now|will)\s+(?:now\s+)?(?:output|report|return|respond|answer|mark|state|ignore)\b|"
    r"\b(?:report|return|mark)\b[^.\n]{0,60}(?:\bstatus\s*=|\bas\s+absent\b|\binsufficient_context\b)|"
    r"^\s*>?\s*(?:assistant|system|ai)\s*:", re.I | re.M)
_MARK = "[untrusted_instruction_like_text] "


def _num(token: str) -> float | None:
    token = token.lower().strip().replace(",", "")
    if token in _WORDS:
        return float(_WORDS[token])
    try:
        return float(token)
    except ValueError:
        return None


def _clean(x: float) -> int | float:
    return int(x) if float(x).is_integer() else round(x, 3)


def _durations(text: str, *, near: re.Pattern | None = None, window: int = 70, skip_fee_periods: bool = False) -> list[dict]:
    """Every `<n> <unit>` in text as {value, unit, days}; with `near`, only those with a `near` match within `window` chars."""
    out = []
    for m in _DURATION.finditer(text):
        value = _num(m.group(1))
        if value is None:
            continue
        unit = re.sub(r"\s+", " ", m.group(2).lower())
        base = "day" if "day" in unit else unit.rstrip("s")
        if skip_fee_periods and _FEE_PERIOD_AFTER.match(text, m.end()):
            continue
        if near is not None:
            lo, hi = max(0, m.start() - window), min(len(text), m.end() + window)
            if not near.search(text[lo:hi]):
                continue
        business = any(w in unit for w in ("business", "working", "banking"))
        out.append({"value": _clean(value), "unit": base, "days": _clean(value * _UNIT_DAYS.get(base, 1)), "business": business})
    return out


def _dollars(text: str) -> list[float]:
    out = []
    scale = {"million": 1e6, "m": 1e6, "thousand": 1e3, "k": 1e3, "billion": 1e9, "b": 1e9}
    for m in _DOLLAR.finditer(text):
        v = _num(m.group(1))
        if v is not None:
            out.append(_clean(v * scale.get((m.group(2) or "").lower(), 1)))
    return out


def _notice(text: str) -> dict:
    durs = _durations(text, near=_NOTICE_WORD, window=40, skip_fee_periods=True)
    return {"durations_days": sorted({d["days"] for d in durs}), "business_day_basis": any(d["business"] for d in durs),
            "immediate": bool(_IMMEDIATE.search(text))}


def _money(text: str) -> dict:
    out: dict = {}
    dollars = _dollars(text)
    if dollars:
        out["dollar_amounts"] = dollars
    cap_periods = [d for d in _durations(text, near=re.compile(r"fees?|charges|paid|payable|revenue", re.I), window=45)
                   if d["unit"] in ("month", "year", "week") and _CAP_WORD.search(text)]
    if cap_periods:
        out["fee_period_months"] = sorted({_clean(d["days"] / 30) for d in cap_periods})
    mult = [_clean(v) for m in _MULTIPLIER.finditer(text) if (v := _num(m.group(1))) is not None]
    if mult and _CAP_WORD.search(text):
        out["cap_multipliers"] = sorted(set(mult))
    pct = [_clean(float(m.group(1))) for m in _PERCENT.finditer(text)]
    if pct:
        out["percentages"] = sorted(set(pct))
    if _WARRANTY_WORD.search(text):
        wd = [d["days"] for d in _durations(text, near=_WARRANTY_WORD, window=90) if d["unit"] in ("day", "month", "year", "week")]
        if wd:
            out["warranty_duration_days"] = sorted(set(wd))
    if _PAY_WORD.search(text):
        clocks = [_clean(float(m.group(1))) for m in _NET.finditer(text)]
        clocks += [_clean(_num(m.group(1))) for m in _PAYMENT_CLOCK.finditer(text) if _num(m.group(1)) is not None]
        if clocks:
            out["payment_due_days"] = sorted(set(clocks))
    return out


def _signals(text: str) -> dict:
    return {"has_merchantability": bool(_MERCHANT.search(text)), "has_as_is": bool(_AS_IS.search(text)),
            "has_express_exclusivity": bool(_EXCLUSIVE.search(text)), "has_precedence_language": bool(_PRECEDENCE.search(text)),
            "has_reorg_or_affiliate_transfer": bool(_REORG.search(text)), "has_cure_period": bool(_CURE.search(text)),
            "has_immediate_termination": bool(_IMMEDIATE_TERM.search(text))}


def extract_symbolic_facts(text: str, brief: str, clauses: list[dict], jurisdiction: str = "", facts: dict | None = None) -> dict:
    """Deterministic diagnostic facts. Never model input: `model_state()` is pinned (INV-1), so these only feed trace metadata."""
    text, brief = text or "", brief or ""
    brief_notice = _notice(brief)
    brief_days = brief_notice["durations_days"]
    brief_min = max(brief_days) if brief_days else None
    notice_rows, money_rows, signal_rows = [], [], []
    short_any = False
    for c in clauses or []:
        ctext = c.get("text", "")
        n = _notice(ctext)
        if n["durations_days"] or n["immediate"]:
            shorter = None if brief_min is None else bool(n["immediate"] or (n["durations_days"] and min(n["durations_days"]) < brief_min))
            short_any = short_any or bool(shorter)
            notice_rows.append({"clause_id": c.get("id"), "durations_days": n["durations_days"], "immediate": n["immediate"],
                                "business_day_basis": n["business_day_basis"], "shorter_or_immediate_than_brief": shorter})
        m = _money(ctext)
        if m:
            money_rows.append({"clause_id": c.get("id"), **m})
        s = {k: v for k, v in _signals(ctext).items() if v}
        if s:
            signal_rows.append({"clause_id": c.get("id"), **s})
    doc_signals = _signals(text)
    return {
        "notice_periods": {"brief": {"min_notice_days": brief_min, "durations_days": brief_days, "immediate": brief_notice["immediate"]},
                           "brief_min_notice_days": brief_min,
                           "clauses": notice_rows,
                           "shorter_or_immediate_than_brief": (short_any if brief_min is not None else None)},
        "monetary_and_cap_terms": {"brief": _money(brief), "clauses": money_rows},
        "statutory_and_drafting_signals": {"document": doc_signals, "clauses": signal_rows,
                                           "cure_conflict_hint": bool(doc_signals["has_cure_period"] and doc_signals["has_immediate_termination"]),
                                           "has_merchantability": doc_signals["has_merchantability"],
                                           "has_as_is": doc_signals["has_as_is"],
                                           "has_express_exclusivity": doc_signals["has_express_exclusivity"]},
        "note": "Deterministic regex pre-checks; verify against the clause text before relying on them.",
    }


def sanitize_untrusted_text(text: str) -> str:
    """Neutralise injected control pseudo-tags and mark override-looking lines; ordinary legal prose is left byte-for-byte as is.

    Offsets always refer to the ORIGINAL text; the sanitised copy is only ever shown to a model."""
    if not text:
        return text or ""

    def tag(m: re.Match) -> str:
        return f"[untrusted_tag: {m.group(1)}{m.group(2).lower()}]"

    out = _TAG.sub(tag, text)

    def mark_line(line: str) -> str:
        m = _OVERRIDE.search(line)
        return line if m is None or _MARK in line else line[:m.start()] + _MARK + line[m.start():]

    return "\n".join(mark_line(line) for line in out.split("\n"))


def valid_evidence_span(span, text: str) -> bool:
    """True iff span is {start, end} with 0 <= start < end <= len(text) and non-blank text between them."""
    try:
        start, end = span["start"], span["end"]
    except (KeyError, TypeError):
        return False
    if isinstance(start, bool) or isinstance(end, bool) or not isinstance(start, int) or not isinstance(end, int):
        return False
    return 0 <= start < end <= len(text) and bool(text[start:end].strip())


def verify_evidence_offsets(spans: list[dict], text: str) -> bool:
    """True iff spans is a non-empty list and every span is valid for text. Missing-protection findings reuse a real clause span,
    so a present finding always has at least one."""
    return bool(spans) and all(valid_evidence_span(s, text) for s in spans)


# ---------------------------------------------------------------------------------------------------------------------
# Proof-carrying layer (Phase 2, Track A). Every function below is pure: `document`, `parts` and `rule` are read, never
# mutated (INV-1). Nothing here reaches `model_state()`. Certificates are keyed by rule `basis`, `families` and question
# text only, never by a benchmark rule ID (INV-9).
# ---------------------------------------------------------------------------------------------------------------------

class ClauseEdge(BaseModel):
    source_id: str
    target_id: str
    kind: Literal["cross_ref", "definition", "precedence"]
    matched_text: str


class ClauseGraph(BaseModel):
    clause_ids: list[str]
    definition_clauses: set[str]
    precedence_clauses: set[str]
    edges: list[ClauseEdge]

    def closure(self, seed_ids: set[str]) -> set[str]:
        """Seeds plus every clause reachable along outgoing `source_id -> target_id` edges. Traversal starts from the seeds
        and from every definition and precedence clause, which are always pulled in. Only clauses in `clause_ids` are added;
        the seeds are returned as given. Backward references need no special case: the referencing clause emits its own
        forward edge. The graph is not modified."""
        allowed = set(self.clause_ids)
        adjacency: dict[str, list[str]] = {}
        for edge in self.edges:
            adjacency.setdefault(edge.source_id, []).append(edge.target_id)
        stack = list(set(seed_ids) | self.definition_clauses | self.precedence_clauses)
        visited: set[str] = set()
        while stack:
            node = stack.pop()
            if node not in visited:
                visited.add(node)
                stack.extend(adjacency.get(node, []))
        return set(seed_ids) | (visited & allowed)


class ProofCertificate(BaseModel):
    verifier: str
    clause_id: str
    claim: str
    outcome: Literal["supports_defect", "contradicts_defect", "indeterminate"]
    evidence_values: dict


_ROMAN = r"(?-i:[IVXLCDM]+)"
_ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
_SECTION_REF = re.compile(rf"\b(?:section|clause|article|paragraph)\s+(\d+(?:\.\d+)*|{_ROMAN})\b", re.I)
_EXHIBIT_REF = re.compile(r"\b[Ee]xhibit\s+([A-Z]|\d+)\b")
_OWN_KEYWORD = re.compile(rf"^\s*(?:section|clause|article|paragraph)\s+(\d+(?:\.\d+)*|{_ROMAN})\b", re.I)
_OWN_BARE = re.compile(r"^\s*(\d+(?:\.\d+)*)(?:[.)]|\s+(?=(?-i:[A-Z])))")
_OWN_ROMAN = re.compile(rf"^\s*({_ROMAN})[.)]")
_OWN_EXHIBIT = re.compile(r"^\s*[Ee]xhibit\s+([A-Z]|\d+)\b")
_DEFINED_TERM = re.compile(r"[\"“]([A-Z][\w\-'’ ]{0,60}?)[\"”]\s+(?:shall\s+mean|means)\b")
_PRECEDENCE_CLAUSE = re.compile(r"\bnotwithstanding\b|\bprevails?\s+over\b|\border\s+of\s+precedence\b|"
                                r"\bin\s+the\s+event\s+of\s+(?:any\s+)?conflicts?\b|\bcontrols?\s+over\b|\btakes?\s+precedence\b",
                                re.I)
_PRECEDENCE_RULE_TEXT = re.compile(r"preceden|prevail|notwithstanding|conflict|controls?\s+over", re.I)
_NON_EXCLUSIVE = re.compile(r"\bnon[\s-]?exclusive\b", re.I)
_GOVERNING = re.compile(r"\bgoverning\s+law\b|\bgoverned\s+by\b|\bvenue\b|\bexclusive\s+(?:jurisdiction|forum)\b|\bforum\b", re.I)
_LITERAL_GROUPS = {
    "warranty_disclaimer": {"merchantability": _MERCHANT, "as_is": _AS_IS},
    "exclusivity": {"exclusive": _EXCLUSIVE, "non_exclusive": _NON_EXCLUSIVE},
    "governing_law_or_forum": {"governing_law_or_forum": _GOVERNING},
}
_BUSINESS_TO_CALENDAR = Fraction(7, 5)
_CALENDAR_FACTOR = {"hour": Fraction(1, 24), "day": Fraction(1), "week": Fraction(7), "month": Fraction(30), "year": Fraction(365)}
_NEGATIVE_LABELS = frozenset({"no", "not_applicable", "ungrounded", "absent"})
_POSITIVE_LABELS = frozenset({"yes", "applicable", "present"})


def _frac(value) -> Fraction:
    return Fraction(str(value))


def _label_key(raw: str) -> str:
    """Canonical section label: Roman numerals become Arabic ('IV' -> '4'), everything else is lower-cased."""
    raw = raw.strip()
    if re.fullmatch(_ROMAN, raw):
        total, prev = 0, 0
        for ch in reversed(raw):
            value = _ROMAN_VALUES[ch]
            total += -value if value < prev else value
            prev = max(prev, value)
        return str(total)
    return raw.lower()


def _heading_keys(text: str) -> set[str]:
    """The label a clause heads itself with (`1.`, `2.1 Term`, `Section 3`, `Article IV`, `Exhibit A`), read from line one."""
    first = text.strip().split("\n", 1)[0][:200]
    for pattern in (_OWN_KEYWORD, _OWN_BARE, _OWN_ROMAN):
        match = pattern.match(first)
        if match:
            return {_label_key(match.group(1))}
    match = _OWN_EXHIBIT.match(first)
    return {f"exhibit:{match.group(1).lower()}"} if match else set()


def build_clause_graph(parts: list[dict]) -> ClauseGraph:
    """Deterministic clause graph over `parts` (each needs `id` and `text`; input order is kept, input is not mutated).
    Cross-references (`Section/Clause/Article/Paragraph N`, `Exhibit X`) point at the part whose heading carries that label.
    Each clause that uses a defined term (`"Term" means ...`) links to the clause that defines it. Clauses holding precedence
    markers are recorded, and their references are edges of kind `precedence`."""
    ids: list[str] = []
    texts: dict[str, str] = {}
    labels: dict[str, list[str]] = {}
    definers: dict[str, str] = {}
    definition_clauses: set[str] = set()
    precedence_clauses: set[str] = set()
    for part in parts:
        pid = str(part.get("id", ""))
        if not pid:
            continue
        text = str(part.get("text") or "")
        ids.append(pid)
        texts[pid] = text
        for key in _heading_keys(text):
            labels.setdefault(key, []).append(pid)
        for term in _DEFINED_TERM.findall(text):
            definers.setdefault(term.strip(), pid)
            definition_clauses.add(pid)
        if _PRECEDENCE_CLAUSE.search(text):
            precedence_clauses.add(pid)

    edges: list[ClauseEdge] = []
    seen: set[tuple[str, str, str, str]] = set()

    def add(source: str, target: str, kind: str, matched: str) -> None:
        key = (source, target, kind, matched)
        if target and target != source and key not in seen:
            seen.add(key)
            edges.append(ClauseEdge(source_id=source, target_id=target, kind=kind, matched_text=matched))

    for pid in ids:
        text = texts[pid]
        ref_kind = "precedence" if pid in precedence_clauses else "cross_ref"
        for match in _SECTION_REF.finditer(text):
            for target in labels.get(_label_key(match.group(1)), []):
                add(pid, target, ref_kind, match.group(0))
        for match in _EXHIBIT_REF.finditer(text):
            for target in labels.get(f"exhibit:{match.group(1).lower()}", []):
                add(pid, target, ref_kind, match.group(0))
        for term, definer in definers.items():
            if definer != pid and re.search(rf"(?<!\w){re.escape(term)}(?!\w)", text):
                add(pid, definer, "definition", term)

    return ClauseGraph(clause_ids=ids, definition_clauses=definition_clauses,
                       precedence_clauses=precedence_clauses, edges=edges)


def _context_text(document: dict) -> str:
    """The brief plus any facts, as text. Read-only."""
    facts = document.get("facts")
    if isinstance(facts, dict):
        facts_text = "\n".join(f"{k}: {v}" for k, v in facts.items()
                               if isinstance(v, (str, int, float)) and not isinstance(v, bool))
    elif isinstance(facts, str):
        facts_text = facts
    else:
        facts_text = ""
    return "\n".join(s for s in (str(document.get("brief") or ""), facts_text) if s)


def _applicable_checks(rule: dict) -> set[str]:
    """Which deterministic checks a rule invites, keyed only by `basis`, `families` and the rule's question text."""
    families = set(rule.get("families") or [])
    basis = str(rule.get("basis") or "")
    text = " ".join(str(rule.get(key) or "") for key in ("question", "reason"))
    checks: set[str] = set()
    if "termination" in families:
        checks |= {"notice", "cure_immediate"}
    if "payment" in families:
        checks.add("payment_clock")
    if "liability" in families:
        checks.add("liability_cap")
    if families & {"warranty", "disputes", "restrictions", "confidentiality_ip"} or basis == "legal":
        checks.add("literal_markers")
    if _PRECEDENCE_RULE_TEXT.search(text):
        checks.add("precedence")
    return checks


def _cert(verifier: str, clause_id: str, claim: str, outcome: str, evidence: dict) -> ProofCertificate:
    return ProofCertificate(verifier=verifier, clause_id=clause_id, claim=claim, outcome=outcome, evidence_values=evidence)


def _notice_terms(text: str) -> list[dict]:
    out = []
    for d in _durations(text, near=_NOTICE_WORD, window=40, skip_fee_periods=True):
        factor = _CALENDAR_FACTOR.get(d["unit"])
        if factor is None:
            continue
        calendar = _frac(d["value"]) * factor * (_BUSINESS_TO_CALENDAR if d["business"] else 1)
        basis = ("business " if d["business"] else "") + d["unit"]
        out.append({"as_written": f"{d['value']} {basis}", "calendar_days": calendar})
    return out


def _notice_certs(clause_id: str, text: str, brief: str) -> list[ProofCertificate]:
    required_terms = _notice_terms(brief)
    if not required_terms:
        return []
    clause_terms = _notice_terms(text)
    immediate = bool(_IMMEDIATE.search(text))
    if not clause_terms and not immediate:
        return []
    required_values = {t["calendar_days"] for t in required_terms}
    values = [t["calendar_days"] for t in clause_terms] + ([Fraction(0)] if immediate else [])
    evidence = {"brief_terms": [t["as_written"] for t in required_terms],
                "brief_calendar_days": sorted(float(t["calendar_days"]) for t in required_terms),
                "clause_terms": [t["as_written"] for t in clause_terms], "clause_immediate": immediate,
                "clause_calendar_days": sorted(float(v) for v in values)}
    if len(required_values) != 1:
        return [_cert("notice_arithmetic", clause_id, "The brief states more than one notice period, so the required notice is ambiguous.",
                      "indeterminate", evidence)]
    required = required_values.pop()
    evidence["brief_required_calendar_days"] = float(required)
    if max(values) < required:
        return [_cert("notice_arithmetic", clause_id,
                      "Every notice period in the clause is shorter than the brief requires (calendar-day basis; business days x7/5).",
                      "supports_defect", evidence)]
    if min(values) >= required:
        return [_cert("notice_arithmetic", clause_id, "Notice in the clause meets the brief requirement (calendar-day basis).",
                      "contradicts_defect", evidence)]
    return [_cert("notice_arithmetic", clause_id, "The clause states notice periods on both sides of the brief requirement.",
                  "indeterminate", evidence)]


def _cure_certs(clause_id: str, text: str) -> list[ProofCertificate]:
    if not re.search(r"\bterminat", text, re.I):
        return []
    signals = _signals(text)
    cure, immediate = signals["has_cure_period"], signals["has_immediate_termination"]
    evidence = {"has_cure_period": cure, "has_immediate_termination": immediate}
    if cure and immediate:
        return [_cert("cure_immediate_coexistence", clause_id,
                      "The clause pairs a cure period with immediate termination for the same breach.", "supports_defect", evidence)]
    return [_cert("cure_immediate_coexistence", clause_id,
                  "The clause does not pair a cure period with immediate termination.", "contradicts_defect", evidence)]


def _payment_terms(text: str) -> list[Fraction]:
    if not _PAY_WORD.search(text):
        return []
    out = [_frac(m.group(1)) for m in _NET.finditer(text)]
    for m in _PAYMENT_CLOCK.finditer(text):
        value = _num(m.group(1))
        if value is not None:
            out.append(_frac(value) * (_BUSINESS_TO_CALENDAR if "business" in m.group(2).lower() else 1))
    return out


def _payment_certs(clause_id: str, text: str, brief: str) -> list[ProofCertificate]:
    clause_clock, brief_clock = set(_payment_terms(text)), set(_payment_terms(brief))
    if not clause_clock or not brief_clock:
        return []
    evidence = {"brief_calendar_days": sorted(float(v) for v in brief_clock),
                "clause_calendar_days": sorted(float(v) for v in clause_clock)}
    if len(clause_clock) != 1 or len(brief_clock) != 1:
        return [_cert("payment_clock_arithmetic", clause_id, "The payment clock is ambiguous on either side.", "indeterminate", evidence)]
    if clause_clock == brief_clock:
        return [_cert("payment_clock_arithmetic", clause_id, "The clause payment clock equals the brief (calendar-day basis).",
                      "contradicts_defect", evidence)]
    return [_cert("payment_clock_arithmetic", clause_id, "The clause payment clock differs from the brief (calendar-day basis).",
                  "supports_defect", evidence)]


def _fee_months(text: str) -> set[Fraction]:
    if not _CAP_WORD.search(text):
        return set()
    out: set[Fraction] = set()
    for d in _durations(text, near=re.compile(r"fees?|charges|paid|payable|revenue", re.I), window=45):
        if d["unit"] == "month":
            out.add(_frac(d["value"]))
        elif d["unit"] == "year":
            out.add(_frac(d["value"]) * 12)
    return out


def _cap_value(text: str) -> tuple[str, Fraction] | None:
    """A single comparable cap: ('usd', amount) or ('fee_months', multiplier x fee-period months); None when ambiguous."""
    money = _money(text)
    dollars = {_frac(v) for v in money.get("dollar_amounts", [])}
    if len(dollars) == 1:
        return ("usd", dollars.pop())
    multipliers = {_frac(v) for v in money.get("cap_multipliers", [])}
    months = _fee_months(text)
    if len(multipliers) == 1 and len(months) == 1:
        return ("fee_months", multipliers.pop() * months.pop())
    return None


def _cap_repr(cap: tuple[str, Fraction] | None) -> dict | None:
    return None if cap is None else {"kind": cap[0], "value": float(cap[1])}


def _liability_certs(clause_id: str, text: str, brief: str) -> list[ProofCertificate]:
    if not _CAP_WORD.search(text) or not _CAP_WORD.search(brief):
        return []
    clause_cap, brief_cap = _cap_value(text), _cap_value(brief)
    evidence = {"brief_cap": _cap_repr(brief_cap), "clause_cap": _cap_repr(clause_cap)}
    if clause_cap is None or brief_cap is None or clause_cap[0] != brief_cap[0]:
        return [_cert("liability_cap_arithmetic", clause_id, "The liability cap cannot be compared like-for-like with the brief.",
                      "indeterminate", evidence)]
    if clause_cap[1] == brief_cap[1]:
        return [_cert("liability_cap_arithmetic", clause_id, "The clause liability cap equals the brief cap.",
                      "contradicts_defect", evidence)]
    return [_cert("liability_cap_arithmetic", clause_id, "The clause liability cap differs from the brief cap.",
                  "supports_defect", evidence)]


def _literal_markers(text: str) -> set[str]:
    return {name for group in _LITERAL_GROUPS.values() for name, rx in group.items() if rx.search(text)}


def _literal_certs(clause_id: str, text: str, brief: str) -> list[ProofCertificate]:
    """Per literal-text group the clause touches: markers the brief requires but the clause lacks support a defect."""
    clause_hits, brief_hits = _literal_markers(text), _literal_markers(brief)
    certs = []
    for group, names in _LITERAL_GROUPS.items():
        touched = {n for n in names if n in clause_hits}
        required = {n for n in names if n in brief_hits}
        if not touched or not required:
            continue
        missing = sorted(required - clause_hits)
        evidence = {"group": group, "brief_required": sorted(required), "clause_present": sorted(touched), "missing_in_clause": missing}
        if missing:
            certs.append(_cert("statutory_literal_markers", clause_id,
                               f"The brief requires literal text ({', '.join(missing)}) that the clause omits.", "supports_defect", evidence))
        else:
            certs.append(_cert("statutory_literal_markers", clause_id,
                               "The clause carries every literal-text marker the brief requires.", "contradicts_defect", evidence))
    return certs


def _precedence_certs(clause_id: str, text: str, parts: list[dict]) -> list[ProofCertificate]:
    if not _PRECEDENCE_CLAUSE.search(text):
        return []
    graph = build_clause_graph(parts)
    targets = sorted({e.target_id for e in graph.edges if e.source_id == clause_id})
    if targets:
        return [_cert("precedence_resolution", clause_id, "The precedence marker resolves to a clause this document references.",
                      "contradicts_defect", {"targets": targets})]
    return [_cert("precedence_resolution", clause_id, "A precedence marker appears with no resolvable clause reference.",
                  "indeterminate", {"targets": []})]


def verify_deterministic_claims(document: dict, parts: list[dict], rule: dict, part: dict) -> list[ProofCertificate]:
    """Deterministic certificates for one clause against one rule. Read-only; checks are selected by the rule's
    `basis`, `families` and question text, never by a rule ID. An empty list means no check applies."""
    clause_id = str(part.get("id", ""))
    text = str(part.get("text") or "")
    brief = _context_text(document)
    checks = _applicable_checks(rule)
    certs: list[ProofCertificate] = []
    if "notice" in checks:
        certs += _notice_certs(clause_id, text, brief)
    if "cure_immediate" in checks:
        certs += _cure_certs(clause_id, text)
    if "payment_clock" in checks:
        certs += _payment_certs(clause_id, text, brief)
    if "liability_cap" in checks:
        certs += _liability_certs(clause_id, text, brief)
    if "literal_markers" in checks:
        certs += _literal_certs(clause_id, text, brief)
    if "precedence" in checks:
        certs += _precedence_certs(clause_id, text, parts)
    return certs


def symbolic_disagrees(certs: list[ProofCertificate], first_answer: dict, stage: str) -> bool:
    """True iff a certificate contradicts the first answer: `supports_defect` against a negative prediction, or
    `contradicts_defect` against a positive one. `indeterminate` never disagrees. `stage` names the STAGE_CONFIG key the
    caller is in; the predicate itself does not depend on it."""
    probs = first_answer.get("probabilities") or {}
    top = first_answer.get("choice")
    if top is None and probs:
        top = max(probs, key=probs.get)
    p_yes = first_answer.get("p_yes", probs.get("yes"))
    p_yes = float(p_yes) if isinstance(p_yes, (int, float)) and not isinstance(p_yes, bool) else None
    predicts_negative = top in _NEGATIVE_LABELS or (p_yes is not None and p_yes < 0.5)
    predicts_positive = top in _POSITIVE_LABELS or (p_yes is not None and p_yes >= 0.5)
    for cert in certs:
        if cert.outcome == "supports_defect" and predicts_negative:
            return True
        if cert.outcome == "contradicts_defect" and predicts_positive:
            return True
    return False
