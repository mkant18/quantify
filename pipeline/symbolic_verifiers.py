"""Deterministic, offline pre-checks for the defect engine. Pure Python: no model, no network, no clock, no randomness.

`extract_symbolic_facts` turns contract wording and the brief into small structured facts (durations, dollar figures, fee-period
multipliers, drafting markers) that are handed to the model as `symbolic_checks`. They are hints the model must verify against the
clause text, never verdicts. `sanitize_untrusted_text` neutralises prompt-injection scaffolding in contract prose, and
`verify_evidence_offsets` confirms that a reported span really points at non-blank text.
"""
from __future__ import annotations

import re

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
    """Deterministic facts for `state["symbolic_checks"]`. Hints only: the model verifies them against the clause text."""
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
