"""Deterministic, offline pre-checks for the defect engine. Pure Python: no model, no network, no clock, no randomness.

`extract_symbolic_facts` turns contract wording and the brief into small structured facts (durations, dollar figures, fee-period
multipliers, drafting markers). Those are diagnostics only: `model_state()` is the sole model-visible context and is pinned
(INV-1), so no symbolic hint reaches the model. The one controlled relaxation (Phase 2) is `compute_facts`: verified deterministic
arithmetic (dates, windows, caps, authority-text bounds) whose every input is a verbatim span of the brief, a clause or a facts value,
rendered as a neutral `computed_facts` block only when non-empty. Facts fail closed on any ambiguity and never state a verdict
(INV-3). Certificates from `verify_deterministic_claims` only escalate sampling via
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


# ======================================================================================================================
# Phase 2: verified computed_facts (deterministic dates, windows, caps, statutory bounds)
#
# This is the ONE controlled relaxation of INV-1: facts computed here from verbatim input spans may enter model_state()
# under the key "computed_facts". INV-3 is untouched: a fact is arithmetic ("Elapsed from A to B: ..."), it carries no
# verdict, and nothing here can create, change or suppress a finding. Everything fails closed: a pattern that does not
# parse unambiguously yields no fact. Authority bounds are read from the supplied authority text, never hard-coded, and
# relevance to a rule is decided by schema fields (basis, families, question/title text), never by a rule ID (INV-9).
# ======================================================================================================================
import calendar
import datetime as _dt
from collections import defaultdict


class FactInput(BaseModel):
    """One verbatim span a computed fact rests on: source[start:end] == text. Sources are 'brief', 'clause:<id>' and
    'facts.<dotted key>' (the string form of that facts value)."""
    source: str
    text: str
    start: int
    end: int


class ComputedFact(BaseModel):
    id: str = ""
    kind: str
    topic: str
    clause_id: str | None = None
    inputs: list[FactInput]
    result: dict
    statement: str


COMPUTED_FACTS_NOTE = ("Deterministic arithmetic computed by code from the quoted inputs. Each statement covers only its own inputs: "
                       "other clauses, exceptions or definitions may change the effective result, and no statement says whether any "
                       "defect exists.")
_UNITS_ONES = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
               "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
               "seventeen": 17, "eighteen": 18, "nineteen": 19}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}
_CNT_WORD = "(?:" + "|".join(sorted([*_UNITS_ONES, *_TENS, "hundred"], key=len, reverse=True)) + ")"
_CNT = rf"(?:\d[\d,]*(?:\.\d+)?|\b{_CNT_WORD}(?:[\s-]+(?:and\s+)?{_CNT_WORD})*\b)"
_ORDINALS = {"first": 1, "second": 2, "third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9,
             "tenth": 10, "eleventh": 11, "twelfth": 12}
_MONTH_NUM = {n.lower(): i for i, n in enumerate(calendar.month_name) if n}
_MONTH_NUM.update({n.lower(): i for i, n in enumerate(calendar.month_abbr) if n})
_MONTH_NUM["sept"] = 9
_MONTH_ALT = "|".join(sorted(_MONTH_NUM, key=len, reverse=True))
_ISO_DATE = re.compile(r"(?<![\d-])(\d{4})-(\d{2})-(\d{2})(?![\d-])")
_MDY_DATE = re.compile(rf"\b({_MONTH_ALT})\.?\s+(\d{{1,2}})(?:st|nd|rd|th)?,?\s+(\d{{4}})\b", re.I)
_DMY_DATE = re.compile(rf"\b(\d{{1,2}})(?:st|nd|rd|th)?\s+(?:of\s+)?({_MONTH_ALT})\.?,?\s+(\d{{4}})\b", re.I)
_WINDOW_RX = re.compile(
    rf"(?P<n>{_CNT})\s*(?:\(\s*\d+\s*\)\s*)?[-\s]?(?P<unit>(?:business|working|calendar)\s+days?|days?|weeks?|months?|years?)\b"
    rf"(?:\s+(?P<conn>after|following|from|since|before|prior\s+to)\s+(?:the\s+|that\s+|its\s+|such\s+|each\s+)?"
    rf"(?P<anchor>[^,.;:()\n]{{2,90}}))?", re.I)
_ANNIVERSARY_RX = re.compile(rf"\b(?P<ord>{'|'.join(_ORDINALS)}|\d+(?:st|nd|rd|th))\s+anniversary\s+(?:of|after)\s+(?:the\s+)?"
                             rf"(?P<anchor>[^,.;:()\n]{{2,90}})", re.I)
_ANCHOR_STOP = re.compile(r"\s+(?:and|but|whether|regardless|even|unless|if|or|provided|which|that|so\s+that)\b", re.I)
_LIMIT_NOUN = re.compile(r"\b(?:action|suit|claim|proceeding|lawsuit|litigation)s?\b", re.I)
_LIMIT_VERB = re.compile(r"\b(?:commenc\w+|fil(?:e|ed|ing)|brought|bring|institut\w+|sue)\b", re.I)
_ACCRUAL_ANCHOR = re.compile(r"^(?:the\s+)?(?:accrual(?:\s+of\s+(?:the|such|any|that)?\s*(?:cause\s+of\s+action|claim|breach))?|"
                             r"(?:breach|claim|cause\s+of\s+action)\s+accrues?)$", re.I)
_TENDER_ANCHOR = re.compile(r"^(?:the\s+)?(?:date\s+of\s+)?(?:tender(?:\s+of\s+delivery)?|delivery(?:\s+of\s+the\s+goods)?)$", re.I)
_NEGATION = re.compile(r"\b(?:no|not|without|nor|none|never)\b|n't", re.I)
_MONEY_RX = re.compile(r"(?:USD\s?|US\$\s?|\$\s?)(\d[\d,]*(?:\.\d+)?)(?:\s*(million|thousand|billion)\b|(?<=\d)([kKmM])\b)?")
_EURO_RX = re.compile(r"€\s?(\d[\d,]*(?:\.\d+)?)")
_MULT_RX = re.compile(rf"(?P<m>{_CNT}|\d+(?:\.\d+)?)\s*(?:x|×|times)\s+(?:the\s+|its\s+|an?\s+)?(?P<base>(?:(?<=\d),(?=\d{{3}})|(?<=\d)\.(?=\d)|[^,.;:()\n]){{3,80}})", re.I)
_PCT_OF_RX = re.compile(r"(?P<p>\d+(?:\.\d+)?)\s*(?:%|percent)\s+of\s+(?:the\s+|its\s+)?(?P<base>(?:(?<=\d),(?=\d{3})|(?<=\d)\.(?=\d)|[^,.;:()\n]){3,80})", re.I)
_CAP_CTX = re.compile(r"\bcap(?:ped|s)?\b|not\s+exceed|limited\s+to|limit(?:ed|s)?\b|aggregate|total\s+(?:liability|recovery|exposure)", re.I)
_CAP_OPERATIVE = re.compile(r"(?:\bcap(?:ped)?\s+(?:at|of)|limited\s+to|not\s+(?:to\s+)?exceed|limit\s+of|aggregate(?:\s+\w+){0,3}\s+(?:of|at))\s*(?:the\s+|an?\s+)?(?:\w+\s+){0,2}$", re.I)
_CAP_SUBLIMIT = re.compile(r"\badditional\b|\bfurther\b|\bplus\b|\bin\s+excess\b|\|\s*(?:per|each|for\s+each|\/)\b", re.I)
_NOTICE_CTX = re.compile(r"notice|terminat|cancel|renew|exit", re.I)
_WARRANTY_CTX = re.compile(r"warrant|coverage|covered|expir", re.I)
_NOT_NOTICE_CTX = re.compile(r"\bcure\b|replenish|restore|remed", re.I)
_LAG_RX = re.compile(r"dispatch|\bsent\b|mailed|mailing|posted|sending", re.I)
_RECEIPT_RX = re.compile(r"\b(?:receipt|received|delivery|delivered)\b", re.I)
_STOPWORDS = frozenset("a an the of to in on at by for and or as is are was be its it their his her that this such any each all usd "
                       "date day days from after before within with shall may will".split())
_FUTURE_PERF = re.compile(r"future[\s-]+(?:\w+\s+){0,2}performance|discover", re.I)


def _count(token: str) -> Fraction | None:
    token = token.strip().lower().replace(",", "")
    if re.fullmatch(r"\d+(?:\.\d+)?", token):
        return Fraction(token)
    total = current = 0
    seen = False
    for word in re.split(r"[\s-]+", token):
        if word in ("", "and"):
            continue
        if word in _UNITS_ONES:
            current += _UNITS_ONES[word]
        elif word in _TENS:
            current += _TENS[word]
        elif word == "hundred":
            current = max(current, 1) * 100
        else:
            return None
        seen = True
    return Fraction(total + current) if seen else None


def _find_dates(text: str) -> list[dict]:
    """Every unambiguous calendar date (ISO, 'Month D, YYYY', 'D Month YYYY'). Invalid dates and bare month/year are skipped."""
    out: list[dict] = []
    for m in _ISO_DATE.finditer(text):
        y, mo, d = (int(g) for g in m.groups())
        out.append((m.start(), m.end(), y, mo, d))
    for m in _MDY_DATE.finditer(text):
        out.append((m.start(), m.end(), int(m.group(3)), _MONTH_NUM[m.group(1).lower()], int(m.group(2))))
    for m in _DMY_DATE.finditer(text):
        out.append((m.start(), m.end(), int(m.group(3)), _MONTH_NUM[m.group(2).lower()], int(m.group(1))))
    res = []
    for s, e, y, mo, d in sorted(out):
        try:
            res.append({"start": s, "end": e, "text": text[s:e], "date": _dt.date(y, mo, d)})
        except ValueError:
            continue
    return res


def add_months(d: _dt.date, n: int) -> _dt.date:
    """Calendar-month addition; a missing day clamps to the last day of the target month (documented, deterministic)."""
    carry, month0 = divmod(d.month - 1 + n, 12)
    year, month = d.year + carry, month0 + 1
    return _dt.date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def elapsed_ymd(a: _dt.date, b: _dt.date) -> tuple[int, int, int, int]:
    """(years, months, days, total_days) from a to b, a <= b: whole calendar months first, then the remaining days."""
    months = (b.year - a.year) * 12 + b.month - a.month
    if add_months(a, months) > b:
        months -= 1
    return months // 12, months % 12, (b - add_months(a, months)).days, (b - a).days


def _plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def _fmt_elapsed(a: _dt.date, b: _dt.date) -> str:
    y, m, d, total = elapsed_ymd(a, b)
    parts = [p for p in (_plural(y, "year") if y else "", _plural(m, "month") if m else "", _plural(d, "day") if d else "") if p]
    return f"{' '.join(parts) or '0 days'} ({total} days)"


def _shift(d: _dt.date, n: Fraction, unit: str) -> _dt.date | None:
    if n.denominator != 1 or n < 0 or n > 1200:
        return None
    n = int(n)
    return {"day": lambda: d + _dt.timedelta(days=n), "week": lambda: d + _dt.timedelta(days=7 * n),
            "month": lambda: add_months(d, n), "year": lambda: add_months(d, 12 * n)}.get(unit, lambda: None)()


def _money_fmt(x: Fraction) -> str:
    return f"${int(x):,}" if x.denominator == 1 else f"${float(x):,.2f}"


def _money_spans(text: str) -> list[dict]:
    out = []
    scale = {"million": 10 ** 6, "thousand": 10 ** 3, "billion": 10 ** 9, "k": 10 ** 3, "m": 10 ** 6}
    for m in _MONEY_RX.finditer(text):
        v = _count(m.group(1))
        if v is not None:
            v *= scale.get((m.group(2) or m.group(3) or "").lower(), 1)
            out.append({"start": m.start(), "end": m.end(), "text": m.group(0), "value": v})
    return out


def _toks(text: str) -> set[str]:
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    text = re.sub(r"[’']s\b", "", text.lower())
    return {w[:4] for w in re.findall(r"[a-z]+|\d+", text) if w not in _STOPWORDS}


def _sources(document: dict, parts: list[dict]) -> dict[str, str]:
    """Every text the model sees, keyed by source name. A source that sanitising would alter is dropped (fail closed)."""
    out: dict[str, str] = {}
    brief = str(document.get("brief") or "")
    if brief:
        out["brief"] = brief

    def walk(value, path: str) -> None:
        if isinstance(value, dict):
            for k, v in value.items():
                walk(v, f"{path}.{k}")
        elif isinstance(value, bool):
            out[path] = "true" if value else "false"
        elif isinstance(value, (int, float)):
            out[path] = str(value)
        elif isinstance(value, str) and value:
            out[path] = value

    facts = document.get("facts")
    if isinstance(facts, dict):
        walk(facts, "facts")
    for p in parts:
        out[f"clause:{p['id']}"] = str(p.get("text") or "")
    return {k: v for k, v in out.items() if v and sanitize_untrusted_text(v) == v}


def _inp(srcs: dict[str, str], source: str, start: int, end: int) -> FactInput:
    return FactInput(source=source, text=srcs[source][start:end], start=start, end=end)


def _entries(srcs: dict[str, str]) -> list[dict]:
    return [{"name": n, "key": n[len("facts."):], "text": t, "dates": _find_dates(t)} for n, t in srcs.items() if n.startswith("facts.")]


def _single_date(entry: dict) -> dict | None:
    dates = entry["dates"]
    if len(dates) == 1:
        return dates[0]
    on = [d for d in dates if re.search(r"\bon\s+$", entry["text"][:d["start"]], re.I)]
    return on[0] if len(on) == 1 else None


def _resolve_event(phrase: str, entries: list[dict]) -> tuple[dict, dict] | None:
    """The dated facts entry a clause phrase names: every content token of the entry key must occur in the phrase, no other
    dated entry may match tokens the winner does not, and ties or weak matches yield None."""
    a = _toks(phrase)
    if not a:
        return None
    cands = []
    for e in entries:
        if e["dates"]:
            k = _toks(e["key"].replace(".", " "))
            if k & a:
                cands.append((e, k, k & a))
    full = [c for c in cands if c[1] <= a]
    if not full:
        return None
    top = max(len(c[1]) for c in full)
    best = [c for c in full if len(c[1]) == top]
    if len(best) != 1 or (top < 2 and len(a) > 3):
        return None
    entry, _k, matched = best[0]
    if any(c[0] is not entry and not c[2] <= matched for c in cands):
        return None
    date = _single_date(entry)
    return (entry, date) if date else None


def _accrual_event(entries: list[dict]) -> tuple[dict, dict] | None:
    c = [e for e in entries if e["dates"] and _toks(e["key"]) & {"tend", "deli", "accr"} and not _toks(e["key"]) & {"lag", "dela"}]
    if len(c) != 1:
        return None
    d = _single_date(c[0])
    return (c[0], d) if d else None


def _label(key: str) -> str:
    return key.split(".")[-1].replace("_", " ")


def _trim_anchor(text: str, start: int) -> tuple[str, int, int]:
    cut = _ANCHOR_STOP.search(text)
    t = text[:cut.start()] if cut else text
    t = t.rstrip()
    return t, start, start + len(t)


def _future_performance(srcs: dict[str, str]) -> bool:
    """True when the record signals a future-performance or discovery-based accrual: bounds from tender would then be wrong."""
    for name, text in srcs.items():
        if name.startswith("facts.") and _toks(name) >= {"futu", "perf"} and text.strip().lower() in ("true", "yes", "1"):
            return True
        if name == "brief" or name.startswith("clause:") or name.startswith("facts."):
            for m in _FUTURE_PERF.finditer(text):
                if not _NEGATION.search(text[max(0, m.start() - 30):m.start()]) or m.group(0).lower() == "discover":
                    return True
    return False


def _limitation_bounds(authorities: list[dict]) -> tuple[dict, int, int] | None:
    found = set()
    for a in authorities:
        s = str(a.get("rule_summary") or "")
        mx = re.search(rf"\bperiod\b[^.]*?\bis\s+(?P<n>{_CNT})\s+years?", s, re.I)
        mn = re.search(rf"(?:shorten|reduce)[^.]*?at\s+least\s+(?P<n>{_CNT})\s+years?", s, re.I)
        if mx and mn and _count(mx.group("n")) and _count(mn.group("n")):
            found.add((a.get("id"), int(_count(mn.group("n"))), int(_count(mx.group("n")))))
    if len({(lo, hi) for _i, lo, hi in found}) != 1:
        return None
    auth_id, lo, hi = sorted(found)[0]
    return {"id": auth_id}, lo, hi


def _limitation_facts(document: dict, parts: list[dict], authorities: list[dict], srcs: dict[str, str]) -> list[ComputedFact]:
    out: list[ComputedFact] = []
    bounds = _limitation_bounds(authorities)
    entries = _entries(srcs)
    suppress_bounds = _future_performance(srcs)
    accrual = _accrual_event(entries)
    for p in parts:
        cid, text = str(p["id"]), srcs.get(f"clause:{p['id']}", "")
        if not text or not (_LIMIT_NOUN.search(text) and _LIMIT_VERB.search(text)):
            continue
        windows = []
        for m in _WINDOW_RX.finditer(text):
            if m.group("anchor") and m.group("conn") and m.group("conn").lower() in ("after", "following", "from", "since"):
                n = _count(m.group("n"))
                unit = re.sub(r"\s+", " ", m.group("unit").lower())
                if n is not None and not re.match(r"(?:business|working|calendar)", unit):
                    a_text, a_s, a_e = _trim_anchor(m.group("anchor"), m.start("anchor"))
                    windows.append((n, unit.rstrip("s"), m.start(), m.end("unit"), a_text, a_s, a_e, text[m.start():m.end("unit")]))
        for m in _ANNIVERSARY_RX.finditer(text):
            o = m.group("ord").lower()
            n = Fraction(_ORDINALS[o]) if o in _ORDINALS else Fraction(int(re.sub(r"\D", "", o)))
            a_text, a_s, a_e = _trim_anchor(m.group("anchor"), m.start("anchor"))
            windows.append((n, "year", m.start(), m.end("ord") + len(" anniversary"), a_text, a_s, a_e, ""))
        resolved = []
        for w in windows:
            n_, unit_, ps_, pe_, anchor_, as_, ae_, _w = w
            if n_.denominator != 1 or anchor_ == "":
                continue
            if _ACCRUAL_ANCHOR.match(anchor_):
                resolved.append((w, "accrual", None))
            elif _TENDER_ANCHOR.match(anchor_):
                resolved.append((w, "tender", None))
            else:
                inline = _find_dates(anchor_)
                if len(inline) == 1:
                    ev = ({"name": f"clause:{cid}", "key": f"clause {cid}"},
                          {**inline[0], "start": as_ + inline[0]["start"], "end": as_ + inline[0]["end"]})
                else:
                    ev = _resolve_event(anchor_, entries)
                if ev is not None:
                    resolved.append((w, "event", ev))
        if len(resolved) != 1:
            continue  # none, or several resolvable competing periods: fail closed
        # a clause with a second stated period (an exception or alternative branch) cannot be summarised by one bounds comparison
        multi_period = len(re.findall(rf"(?:{_CNT}|\d+)\s*(?:\(\d+\)\s*)?[-\s]?(?:years?|months?|weeks?|days?)\b", text, re.I)) > 1
        (n, unit, ps, pe, anchor, a_s, a_e, _w), kind_anchor, event = resolved[0]
        period_in = _inp(srcs, f"clause:{cid}", ps, pe)
        anchor_in = _inp(srcs, f"clause:{cid}", a_s, a_e)
        period_txt = f"{int(n)} {unit}{'' if n == 1 else 's'}"
        tender_like = kind_anchor == "tender" or (event is not None and _toks(event[0]["key"]) & {"tend", "deli", "accr"})
        base = None  # (entry, date) the window is measured from
        if kind_anchor == "tender":
            base = accrual
        elif event is not None:
            base = event
        t_event = accrual if kind_anchor == "tender" else (event if tender_like else accrual)
        facts: list[ComputedFact] = []
        end_date = None
        if base is not None:
            ent, dt_ = base
            src = ent["name"]
            end_date = _shift(dt_["date"], n, unit)
            if end_date is None:
                continue
            date_in = _inp(srcs, src, dt_["start"], dt_["end"])
            label = _label(ent["key"])
            facts.append(ComputedFact(
                kind="date_offset", topic="limitation", clause_id=cid, inputs=[period_in, anchor_in, date_in],
                result={"anchor_date": dt_["date"].isoformat(), "period": period_txt, "end_date": end_date.isoformat()},
                statement=f"Clause {cid} window: {period_txt} after {label} ({dt_['date'].isoformat()}) ends {end_date.isoformat()}."))
        if bounds is not None and not suppress_bounds and not multi_period:
            auth, lo, hi = bounds
            if end_date is not None and t_event is not None:
                t_ent, t_dt = t_event
                if t_dt["date"] <= end_date:
                    t_in = _inp(srcs, t_ent["name"], t_dt["start"], t_dt["end"])
                    floor_d, ceil_d = add_months(t_dt["date"], 12 * lo), add_months(t_dt["date"], 12 * hi)
                    rel = "below_minimum" if end_date < floor_d else ("above_maximum" if end_date > ceil_d else "within_range")
                    phrase = {"below_minimum": f"shorter than the {lo}-year minimum", "above_maximum": f"longer than the {hi}-year maximum",
                              "within_range": f"within the {lo}-year to {hi}-year range"}[rel]
                    if base is not None and base[1] is not t_dt:
                        facts.append(ComputedFact(
                            kind="date_elapsed", topic="limitation", clause_id=cid, inputs=[t_in, anchor_in, _inp(srcs, base[0]["name"], base[1]["start"], base[1]["end"])],
                            result={"from": t_dt["date"].isoformat(), "to": base[1]["date"].isoformat(), "elapsed": _fmt_elapsed(t_dt["date"], base[1]["date"])},
                            statement=f"Elapsed from {_label(t_ent['key'])} ({t_dt['date'].isoformat()}) to {_label(base[0]['key'])} "
                                      f"({base[1]['date'].isoformat()}): {_fmt_elapsed(t_dt['date'], base[1]['date'])}."))
                    facts.append(ComputedFact(
                        kind="limitation_bounds", topic="limitation", clause_id=cid, inputs=[period_in, anchor_in, t_in],
                        result={"measured_from": t_dt["date"].isoformat(), "window_end": end_date.isoformat(), "relation": rel,
                                "authority_id": auth["id"], "minimum_years": lo, "maximum_years": hi},
                        statement=f"Clause {cid} window ends {end_date.isoformat()}, {_fmt_elapsed(t_dt['date'], end_date)} after "
                                  f"{_label(t_ent['key'])} ({t_dt['date'].isoformat()}). Supplied authority {auth['id']}: the agreed period may be "
                                  f"shortened to at least {_plural(lo, 'year')} and not extended beyond {hi} years "
                                  f"({floor_d.isoformat()} to {ceil_d.isoformat()}). The window end is {phrase}."))
            elif kind_anchor in ("accrual", "tender") and unit in ("month", "year"):
                months = int(n) * (12 if unit == "year" else 1)
                rel = "below_minimum" if months < 12 * lo else ("above_maximum" if months > 12 * hi else "within_range")
                phrase = {"below_minimum": f"shorter than the {lo}-year minimum", "above_maximum": f"longer than the {hi}-year maximum",
                          "within_range": f"within the {lo}-year to {hi}-year range"}[rel]
                facts.append(ComputedFact(
                    kind="limitation_bounds", topic="limitation", clause_id=cid, inputs=[period_in, anchor_in],
                    result={"period_months": months, "relation": rel, "authority_id": auth["id"], "minimum_years": lo, "maximum_years": hi},
                    statement=f"Clause {cid} states a period of {period_txt} measured from {kind_anchor}. Supplied authority {auth['id']}: the agreed "
                              f"period may be shortened to at least {_plural(lo, 'year')} and not extended beyond {hi} years. "
                              f"{period_txt[:1].upper()}{period_txt[1:]} is {phrase}."))
        out += facts
    return out


def _statutory_threshold_facts(document: dict, authorities: list[dict], srcs: dict[str, str]) -> list[ComputedFact]:
    """A written-contract-value threshold stated by a supplied authority (e.g. 'at least USD 100,000'), compared with a contract
    value the facts or brief state. Both numbers come from supplied text; nothing is hard-coded."""
    out = []
    for a in authorities:
        s = str(a.get("rule_summary") or "")
        m = re.search(r"limitation[^.]*?written\s+contract\s+involving\s+at\s+least\s+USD\s*(\d[\d,]*)", s, re.I)
        thr = _count(m.group(1)) if m else None
        if thr is None:
            continue
        for name, text in srcs.items():
            val = None
            tokens = _toks(name.replace(".", " "))
            if name.startswith("facts.") and {"cont", "valu"} <= tokens and re.fullmatch(r"\d+(?:\.\d+)?", text.strip()):
                v = Fraction(text.strip())
                val = ("less_than" if {"less", "than"} <= tokens else "equals", v, 0, len(text))
            elif name == "brief" or name.startswith("clause:"):
                bm = re.search(r"(?:total|contract)[^.]{0,40}?\b(?:below|under|less\s+than)\s+(?:USD\s?|US\$\s?|\$\s?)(\d[\d,]*)", text, re.I)
                if bm and _count(bm.group(1)) is not None:
                    val = ("less_than", _count(bm.group(1)), bm.start(1), bm.end(1))
            if val is None:
                continue
            rel_kind, v, s0, e0 = val
            if rel_kind == "less_than":
                if v > thr:
                    continue
                rel, phrase = "below_threshold", f"is stated to be less than {srcs[name][s0:e0]}, which is not above USD {int(thr):,}"
            else:
                rel = "below_threshold" if v < thr else "at_or_above_threshold"
                phrase = f"({srcs[name][s0:e0]}) {'is below' if v < thr else 'is at or above'} USD {int(thr):,}"
            inp = [_inp(srcs, name, s0, e0)]
            out.append(ComputedFact(
                kind="statutory_threshold", topic="limitation", clause_id=None, inputs=inp,
                result={"authority_id": a.get("id"), "threshold_usd": int(thr), "stated_value": float(v), "relation": rel},
                statement=f"Supplied authority {a.get('id')} applies to written contracts involving at least USD {int(thr):,}. The stated total "
                          f"written contract value {phrase}."))
            break
    return out


def _norm_window(n: Fraction, unit: str) -> tuple[str, Fraction, bool] | None:
    business = bool(re.match(r"(?:business|working)", unit))
    u = unit.split()[-1].rstrip("s")
    if u == "day":
        return "days", n, business
    if u == "week":
        return "days", n * 7, business
    if u == "month":
        return "months", n, False
    if u == "year":
        return "months", n * 12, False
    return None


def _windows_in(text: str, ctx: re.Pattern, span: int = 60) -> list[dict]:
    out = []
    for m in _WINDOW_RX.finditer(text):
        n = _count(m.group("n"))
        if n is None:
            continue
        unit = re.sub(r"\s+", " ", m.group("unit").lower())
        norm = _norm_window(n, unit)
        near = text[max(0, m.start() - span):m.end("unit") + span]
        if norm is None or not ctx.search(near) or (ctx is _NOTICE_CTX and _NOT_NOTICE_CTX.search(near)):
            continue
        anchor = None
        if m.group("anchor"):
            a_text, a_s, a_e = _trim_anchor(m.group("anchor"), m.start("anchor"))
            anchor = (a_text, a_s, a_e)
        out.append({"start": m.start(), "end": m.end("unit"), "norm": norm, "text": text[m.start():m.end("unit")], "anchor": anchor,
                    "conn": (m.group("conn") or "").lower()})
    return out


def _distinct(ws: list[dict]) -> list[dict]:
    seen: dict = {}
    for w in ws:
        seen.setdefault(w["norm"], w)
    return list(seen.values())


def _window_compare_facts(srcs: dict[str, str], parts: list[dict], topic: str, ctx: re.Pattern) -> list[ComputedFact]:
    brief = srcs.get("brief", "")
    bws = _distinct(_windows_in(brief, ctx)) if brief else []
    if len(bws) != 1:
        return []
    bw = bws[0]
    out = []
    for p in parts:
        cid = str(p["id"])
        text = srcs.get(f"clause:{cid}", "")
        if not text:
            continue
        cws = _distinct(_windows_in(text, ctx))
        immediate = bool(_IMMEDIATE.search(text)) and topic == "notice"
        if len(cws) > 1 or (len(cws) == 1 and immediate):
            continue
        if not cws and not immediate:
            continue
        b_family, b_val, b_bus = bw["norm"]
        b_in = _inp(srcs, "brief", bw["start"], bw["end"])
        if immediate:
            c_family, c_val, c_bus, c_text = b_family, Fraction(0), b_bus, "effective immediately"
            m = _IMMEDIATE.search(text)
            c_in = _inp(srcs, f"clause:{cid}", m.start(), m.end())
            anchors, cw_anchor = "", None
        else:
            cw = cws[0]
            c_family, c_val, c_bus = cw["norm"]
            if c_family != b_family or c_bus != b_bus:
                continue
            c_text = cw["text"]
            c_in = _inp(srcs, f"clause:{cid}", cw["start"], cw["end"])
            anchors, cw_anchor = "", cw["anchor"]
            if bw["anchor"] and cw["anchor"]:
                anchors = f" (brief counts {bw['conn']} '{bw['anchor'][0]}'; clause counts {cw['conn']} '{cw['anchor'][0]}')"
            elif cw["anchor"]:
                anchors = f" (clause counts {cw['conn']} '{cw['anchor'][0]}')"
            if topic == "notice" and _LAG_RX.search(cw["anchor"][0] if cw["anchor"] else "") and \
                    bw["anchor"] and _RECEIPT_RX.search(bw["anchor"][0]):
                continue  # the dispatch-vs-receipt lag fact below owns this comparison
        diff = c_val - b_val
        if diff == 0:
            continue  # an equal length confirms nothing the model could get wrong, and it can mask a differing start event
        rel = "shorter" if diff < 0 else "longer"
        unit_name = "business days" if b_bus else b_family
        mag = abs(diff)
        mag_txt = f"{int(mag) if mag.denominator == 1 else float(mag)} {unit_name}"
        sentence = f"{mag_txt} {rel} than"
        differ = bool(bw["anchor"] and cw_anchor and not (_toks(bw["anchor"][0]) <= _toks(cw_anchor[0]) or _toks(cw_anchor[0]) <= _toks(bw["anchor"][0])))
        out.append(ComputedFact(
            kind="window_compare", topic=topic, clause_id=cid, inputs=[b_in, c_in],
            result={"anchors_differ": differ, "brief": f"{float(b_val):g} {unit_name}", "clause": f"{float(c_val):g} {unit_name}", "relation": rel,
                    "difference": f"{float(diff):g} {unit_name}"},
            statement=f"Brief window: {srcs['brief'][bw['start']:bw['end']]}. Clause {cid} window: {c_text}{anchors}. "
                      f"The clause window is {sentence} the brief window; units are compared as written"
                      f"{' (business days, not converted to calendar days)' if b_bus else ''}"
                      f"{'; the two windows are counted from different events as written' if differ else ''}."))
        # dispatch vs receipt lag
    for p in parts:
        cid = str(p["id"])
        text = srcs.get(f"clause:{cid}", "")
        if topic != "notice" or not text or not bw["anchor"] or not _RECEIPT_RX.search(bw["anchor"][0]):
            continue
        cws = _distinct(_windows_in(text, ctx))
        if len(cws) != 1 or not cws[0]["anchor"] or not _LAG_RX.search(cws[0]["anchor"][0]):
            continue
        lags = [(n, t) for n, t in srcs.items() if n.startswith("facts.") and _toks(n) & {"lag", "dela"} and re.fullmatch(r"\d+", t.strip())]
        cw = cws[0]
        if len(lags) != 1 or cw["norm"][0] != "days" or bw["norm"][0] != "days" or cw["norm"][2] or bw["norm"][2]:
            continue
        lag = Fraction(lags[0][1].strip())
        counted = cw["norm"][1] - lag
        out.append(ComputedFact(
            kind="notice_receipt_adjustment", topic="notice", clause_id=cid,
            inputs=[_inp(srcs, "brief", bw["start"], bw["end"]), _inp(srcs, f"clause:{cid}", cw["start"], cw["end"]),
                    _inp(srcs, lags[0][0], 0, len(lags[0][1]))],
            result={"brief_days": float(bw["norm"][1]), "clause_days_from_dispatch": float(cw["norm"][1]), "lag_days": float(lag),
                    "clause_days_from_receipt": float(counted)},
            statement=f"Brief window: {srcs['brief'][bw['start']:bw['end']]} counted from receipt. Clause {cid} window: {cw['text']} counted from "
                      f"dispatch; the facts report delivery {int(lag)} days after dispatch ({_label(lags[0][0])}). Counted from receipt the clause "
                      f"period is {int(cw['norm'][1])} - {int(lag)} = {int(counted)} days, against {int(bw['norm'][1])} days in the brief."))
    return out


def _numeric_fact(srcs: dict[str, str], phrase: str) -> tuple[str, Fraction] | None:
    """The single numeric facts value whose key names the phrase (all key tokens inside the phrase, no rival match)."""
    a = _toks(phrase)
    cands = []
    for name, text in srcs.items():
        if not name.startswith("facts."):
            continue
        k = _toks(name[len("facts."):].replace(".", " "))
        if k & a:
            cands.append((name, k, text))
    full = [c for c in cands if c[1] <= a and c[1]]
    if not full:
        return None
    top = max(len(c[1]) for c in full)
    best = [c for c in full if len(c[1]) == top]
    if len(best) != 1 or (top < 2 and len(a) > 3):
        return None
    name, _k, text = best[0]
    if any(c[0] != name and not (c[1] & a) <= (best[0][1] & a) for c in cands):
        return None
    t = text.strip()
    if re.fullmatch(r"\d+(?:\.\d+)?", t):
        return name, Fraction(t)
    spans = _money_spans(t)
    return (name, spans[0]["value"]) if len(spans) == 1 and spans[0]["text"] == t else None


def _brief_cap(srcs: dict[str, str]) -> dict | None:
    brief = srcs.get("brief", "")
    spans = [s for s in _money_spans(brief) if _CAP_CTX.search(brief[max(0, s["start"] - 90):s["end"] + 90])]
    return spans[0] if spans and len({s["value"] for s in spans}) == 1 else None


def _cmp_phrase(value: Fraction, limit: Fraction) -> tuple[str, str]:
    if value == limit:
        return "equal", f"equal to the brief's limit of {_money_fmt(limit)}"
    rel = "above" if value > limit else "below"
    return rel, f"{_money_fmt(abs(value - limit))} {rel} the brief's limit of {_money_fmt(limit)}"


def _cap_facts(srcs: dict[str, str], parts: list[dict]) -> list[ComputedFact]:
    out = []
    bcap = _brief_cap(srcs)
    fx = [(n, t) for n, t in srcs.items() if n.startswith("facts.") and re.fullmatch(r"\d+(?:\.\d+)?", t.strip())
          and (("fx" in n.lower() or {"exch", "rate"} <= _toks(n)) and "eur" in n.lower())]
    for p in parts:
        cid = str(p["id"])
        text = srcs.get(f"clause:{cid}", "")
        if not text or not _CAP_CTX.search(text):
            continue
        forms = []
        for m in _MULT_RX.finditer(text):
            mult = _count(m.group("m"))
            base_txt, b_s, b_e = _trim_anchor(m.group("base"), m.start("base"))
            if mult is not None:
                forms.append(("mult", mult, base_txt, b_s, b_e, m.start(), m.end("m")))
        for m in _PCT_OF_RX.finditer(text):
            base_txt, b_s, b_e = _trim_anchor(m.group("base"), m.start("base"))
            forms.append(("pct", Fraction(m.group("p")) / 100, base_txt, b_s, b_e, m.start(), m.end("p") + 1))
        if len(forms) > 1:
            continue
        if forms:
            kind, factor, base_txt, b_s, b_e, f_s, f_e = forms[0]
            inline = _money_spans(base_txt)
            if len(inline) == 1:
                base_val, base_in, base_label = inline[0]["value"], _inp(srcs, f"clause:{cid}", b_s + inline[0]["start"], b_s + inline[0]["end"]), \
                    inline[0]["text"]
            else:
                res = _numeric_fact(srcs, base_txt)
                if res is None:
                    continue
                name, base_val = res
                base_in, base_label = _inp(srcs, name, 0, len(srcs[name])), _label(name[len("facts."):])
            total = factor * base_val
            f_in = _inp(srcs, f"clause:{cid}", f_s, f_e)
            fac_txt = f"{int(factor) if factor.denominator == 1 else float(factor)} x" if kind == "mult" else \
                f"{float(factor * 100):g}% of"
            stmt = f"Clause {cid} figure: {fac_txt} {_money_fmt(base_val)} ({base_label}) = {_money_fmt(total)}."
            result = {"factor": float(factor), "base": float(base_val), "product": float(total)}
            if bcap is not None:
                rel, phr = _cmp_phrase(total, bcap["value"])
                stmt += f" The computed figure is {phr}."
                result.update({"brief_limit": float(bcap["value"]), "relation": rel})
                ins = [f_in, base_in, _inp(srcs, "brief", bcap["start"], bcap["end"])]
            else:
                ins = [f_in, base_in]
            out.append(ComputedFact(kind="cap_arithmetic", topic="cap", clause_id=cid, inputs=ins, result=result, statement=stmt))
            continue
        euros = list(_EURO_RX.finditer(text))
        spans = _money_spans(text)
        if len(euros) == 1 and not spans and len(fx) == 1 and bcap is not None:
            e_val = _count(euros[0].group(1))
            rate = Fraction(fx[0][1].strip())
            total = e_val * rate
            rel, phr = _cmp_phrase(total, bcap["value"])
            out.append(ComputedFact(
                kind="cap_arithmetic", topic="cap", clause_id=cid,
                inputs=[_inp(srcs, f"clause:{cid}", euros[0].start(), euros[0].end()), _inp(srcs, fx[0][0], 0, len(fx[0][1])),
                        _inp(srcs, "brief", bcap["start"], bcap["end"])],
                result={"amount_eur": float(e_val), "usd_per_eur": float(rate), "product": float(total), "brief_limit": float(bcap["value"]),
                        "relation": rel},
                statement=f"Clause {cid} figure: {euros[0].group(0)} x {float(rate):g} USD per EUR = {_money_fmt(total)}. The converted figure is {phr}."))
            continue
        if len(spans) == 1 and not euros and bcap is not None and _CAP_OPERATIVE.search(text[max(0, spans[0]["start"] - 60):spans[0]["start"]]) \
                and not _CAP_SUBLIMIT.search(text[max(0, spans[0]["start"] - 45):spans[0]["start"]] + "|" + text[spans[0]["end"]:spans[0]["end"] + 20]):
            rel, phr = _cmp_phrase(spans[0]["value"], bcap["value"])
            if rel == "equal":
                continue  # agreement with the brief figure is not informative and can mask a different scope or trigger
            out.append(ComputedFact(
                kind="cap_arithmetic", topic="cap", clause_id=cid,
                inputs=[_inp(srcs, f"clause:{cid}", spans[0]["start"], spans[0]["end"]), _inp(srcs, "brief", bcap["start"], bcap["end"])],
                result={"clause_figure": float(spans[0]["value"]), "brief_limit": float(bcap["value"]), "relation": rel},
                statement=f"Clause {cid} states {_money_fmt(spans[0]['value'])}, which is {phr}."))
    return out


def _prorata_facts(srcs: dict[str, str]) -> list[ComputedFact]:
    """amount x remaining/total when ONE source states one amount, a total period and a 'remaining/unused' period in the same unit."""
    out = []
    rem_rx = re.compile(rf"(?:remaining|unused)\s+(?P<a>{_CNT})\s*[-\s]?(?P<ua>months?|days?|weeks?|years?)\b|"
                        rf"(?P<b>{_CNT})\s*[-\s]?(?P<ub>months?|days?|weeks?|years?)\s+(?:remain\w*|unused)\b", re.I)
    for name, text in srcs.items():
        if not re.search(r"pro[\s-]?rat", text, re.I):
            continue
        money = _money_spans(text)
        rems = list(rem_rx.finditer(text))
        if len(money) != 1 or len(rems) != 1:
            continue
        r = rems[0]
        rn = _count(r.group("a") or r.group("b"))
        ru = (r.group("ua") or r.group("ub")).lower().rstrip("s")
        totals = []
        for m in _WINDOW_RX.finditer(text):
            if m.start() == r.start() or (r.start() <= m.start() < r.end()):
                continue
            n = _count(m.group("n"))
            if n is not None and m.group("unit").lower().rstrip("s") == ru and not m.group("anchor"):
                totals.append((n, m))
        if rn is None or len(totals) != 1 or totals[0][0] == 0 or rn > totals[0][0]:
            continue
        tn, tm = totals[0]
        amt = money[0]["value"] * rn / tn
        out.append(ComputedFact(
            kind="prorata", topic="refund", clause_id=name[len("clause:"):] if name.startswith("clause:") else None,
            inputs=[_inp(srcs, name, money[0]["start"], money[0]["end"]), _inp(srcs, name, tm.start(), tm.end("unit")),
                    _inp(srcs, name, r.start(), r.end())],
            result={"amount": float(money[0]["value"]), "remaining": float(rn), "total": float(tn), "prorated": float(amt)},
            statement=f"Pro-rata arithmetic: {_money_fmt(money[0]['value'])} x {int(rn)}/{int(tn)} {ru}s = {_money_fmt(amt)}."))
    return out


def compute_facts(document: dict, parts: list[dict], authorities: list[dict] | None = None) -> list[ComputedFact]:
    """Verified deterministic facts for one document. Pure; an evaluator that raises contributes nothing; every fact's input
    spans are re-checked against its source text and a mismatching fact is dropped. Ids F1..Fn follow clause order."""
    authorities = authorities or []
    try:
        srcs = _sources(document, parts)
    except Exception:
        return []
    facts: list[ComputedFact] = []
    for run in (lambda: _limitation_facts(document, parts, authorities, srcs),
                lambda: _statutory_threshold_facts(document, authorities, srcs),
                lambda: _window_compare_facts(srcs, parts, "notice", _NOTICE_CTX),
                lambda: _window_compare_facts(srcs, parts, "warranty", _WARRANTY_CTX),
                lambda: _cap_facts(srcs, parts),
                lambda: _prorata_facts(srcs)):
        try:
            facts += run()
        except Exception:
            continue
    order = {str(p["id"]): i for i, p in enumerate(parts)}
    kept = [f for f in facts if verify_computed_fact(f, srcs)]
    kept.sort(key=lambda f: (order.get(f.clause_id, -1), f.topic, f.kind, f.statement))
    seen, out = set(), []
    for f in kept:
        if f.statement not in seen:
            seen.add(f.statement)
            out.append(f.model_copy(update={"id": f"F{len(out) + 1}"}))
    return out


def verify_computed_fact(fact: ComputedFact, srcs: dict[str, str]) -> bool:
    """Every input must be the verbatim slice of its source, and a fact needs at least one input."""
    return bool(fact.inputs) and all(i.source in srcs and 0 <= i.start < i.end <= len(srcs[i.source]) and srcs[i.source][i.start:i.end] == i.text
                                     for i in fact.inputs)


def verify_computed_facts(facts: list[ComputedFact], document: dict, parts: list[dict]) -> bool:
    srcs = _sources(document, parts)
    return all(verify_computed_fact(f, srcs) for f in facts)


def arithmetic_topics(rule: dict) -> set[str]:
    """Which computed-fact topics bear on a rule, from schema fields only (basis, families, title/question/applicability text)."""
    if str(rule.get("basis") or "") == "drafting":
        return set()  # cross-clause priority conflicts are judged on precedence, not arithmetic
    families = set(rule.get("families") or [])
    text = " ".join(str(rule.get(k) or "") for k in ("title", "question", "applicability", "reason"))
    topics: set[str] = set()
    if re.search(r"limitation|period\s+for\s+an?\s+[\w\s-]{0,30}action|time[\s-]bar|filing\s+period", text, re.I):
        topics.add("limitation")
    if str(rule.get("basis")) == "brief" and re.search(r"\bnotice\b", text, re.I):
        topics.add("notice")
    if "liability" in families and str(rule.get("basis")) == "brief" and re.search(r"\bcap\b|quantitative|guardrail|limit", text, re.I):
        topics.add("cap")
    if "warranty" in families and str(rule.get("basis")) == "brief" and re.search(r"expire|duration|coverage|period|month", text, re.I):
        topics.add("warranty")
    if re.search(r"refund|pro[\s-]?rat", text, re.I):
        topics.add("refund")
    return topics


def facts_for(rule: dict, part_id: str, facts: list[ComputedFact]) -> list[ComputedFact]:
    topics = arithmetic_topics(rule)
    return [f for f in facts if f.topic in topics and f.clause_id in (None, part_id)]


def render_computed_facts(facts: list[ComputedFact]) -> dict:
    """The model-visible form: ids, kind, clause and statement plus the verbatim quoted inputs (no offsets, no verdict field)."""
    return {"note": COMPUTED_FACTS_NOTE,
            "facts": [{"id": f.id, "kind": f.kind, "clause_id": f.clause_id, "statement": f.statement,
                       "inputs": [{"source": i.source, "text": i.text} for i in f.inputs]} for f in facts]}
