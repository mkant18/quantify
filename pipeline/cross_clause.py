"""Cross-clause conflict candidate engine (Phase 3). Pure Python: no model, no network, no clock, no randomness.

Stage A turns every clause into small assertion tuples (actor, modality, action/object, duration, condition, precedence
marker) with verbatim offsets. Stage B compares assertions pairwise and emits typed ConflictCandidate pairs whose
tuples are incompatible (same object, conflicting modality, actor, duration, forum, due date) together with the
precedence status of the pair. Candidates are keyed by schema families only (INV-9: never by a benchmark rule ID) and are
diagnostics plus prompt context: they never reach model_state() (INV-1) and never emit a verdict (INV-3). Every public
function fails closed: an unexpected input or internal error yields no candidates.
"""
from __future__ import annotations

import re
from typing import Literal

from pydantic import BaseModel

from pipeline.symbolic_verifiers import _DURATION, _UNIT_DAYS, _clean, _num, build_clause_graph

Modality = Literal["exclusive_right", "permission", "prohibition", "obligation", "none"]
MAX_ATOMS_PER_CLAUSE = 24
MAX_CANDIDATES = 24

# ---------------------------------------------------------------------------------------------------------------------
# Lexicons (generic contract vocabulary; nothing here names a benchmark rule or case).
# ---------------------------------------------------------------------------------------------------------------------
_ABBREV = {"inc", "corp", "co", "ltd", "llc", "no", "nos", "st", "mr", "ms", "dr", "u.s", "e.g", "i.e", "etc", "vs", "sec", "art"}
_BOUNDARY = re.compile(r"(?<=[.;])\s+(?=[A-Z0-9“\"(])|;\s+|\s+—\s+")
_LEAD = re.compile(r"^\s*(?:c\d+\s*[:.]\s*|\d+(?:\.\d+)*[.)]\s+|(?:section|article|clause)\s+[\dIVX.]+\s*[:.]?\s+)", re.I)
_STOP = frozenset("""a an and or the of to in on at by for with from as is are be been being was were it its this that those these such
any all each every either both neither no not nor than then there their they them his her him which who whom whose what when where while
if unless only also may shall must will can could would should has have had do does did upon under over into out per via within without
after before during other another same agreement party parties section clause article paragraph provision provisions applicable
including include includes included signed separate separately states state says say provides provide makes make set sets sets""".split())
_GENERIC = frozenset({"claim", "claims", "customer", "buyer", "seller", "vendor", "supplier", "provider", "client", "owner", "licensee",
                      "licensor", "company", "party", "service", "services", "term", "terms", "right", "rights", "duty", "duties",
                      "schedule", "rider", "exhibit", "appendix", "protocol", "addendum", "order", "master", "written", "notice"})
_ROLES = ("vendor", "buyer", "seller", "customer", "provider", "supplier", "employer", "agency", "carrier", "processor", "client",
          "licensor", "licensee", "distributor", "consultant", "publisher", "retailer", "owner", "company", "manufacturer", "operator",
          "contractor", "lessor", "lessee", "tenant", "landlord", "renter", "sponsor", "warehouse", "recipient", "discloser", "merchant",
          "committee", "panel", "counsel")
_ROLE_RX = re.compile(r"\b(" + "|".join(_ROLES) + r")\b", re.I)

_NEG_PRIORITY = re.compile(r"\b(?:neither|no|nor|not|without)\b[^.;]{0,80}?\b(?:priority|precedence|controls?|prevail\w*)\b", re.I)
_PRECEDENCE = re.compile(r"\bnotwithstanding\b|\bprevails?\s+over\b|\btakes?\s+(?:precedence|priority)\b|\bcontrols?\s+(?:over|otherwise)\b|"
                         r"\bgoverns?\s+over\b|\bsupersedes?\b|\boverrides?\b|\bin\s+(?:the\s+event|case)\s+of\s+(?:any\s+)?(?:conflict|inconsistency)\b|"
                         r"\bsubject\s+to\s+(?:section|clause|article|paragraph|the\s+(?:foregoing|above|following|terms)|the\s+provisions)\b|"
                         r"\bexcept\s+as\s+(?:provided|set\s+forth|otherwise|stated)\b|\bunless\s+otherwise\s+(?:provided|stated|agreed)\b", re.I)

_TERM = re.compile(r"\bterminat\w*|\bcancel\w*|\bends?\s+(?:the|this)\s+(?:\w+\s+){0,2}(?:agreement|service|contract|order|account|term)|"
                   r"\b(?:agreement|service|account|term|reservation|order|contract)\s+(?:ends|terminates|expires)\b", re.I)
_IMMEDIATE = re.compile(r"\bimmediate(?:ly)?\b|\bforthwith\b|\bwithout\s+(?:any\s+|further\s+|prior\s+|advance\s+|waiting\s+)*"
                        r"(?:notice|cure|opportunity|process|waiting|the\s+notice)|\bends?\s+automatically\b|\bautomatically\s+(?:ends|terminates)\b|"
                        r"\b(?:terminates?|ends|expires)\s+(?:automatically\s+)?(?:when|upon|if|on)\b|\bterminat\w*\s+effective\s+(?:when|upon|on)\b|"
                        r"\bterminat\w*\s+(?:effective\s+)?(?:upon|when)\b", re.I)
_CURE = re.compile(r"\bcur(?:e|ed|able|ing)\b|\bremed(?:y|ied)\s+(?:such\s+|the\s+)?(?:breach|failure|default)\b|\bopportunity\s+to\b|"
                   r"\bgrace\s+period\b|\brestoration\s+period\b|\b(?:only\s+if|only\s+after|unless)\b[^.;]{0,100}?\b(?:after|following)\b[^.;]{0,30}?\bnotice\b|"
                   r"\bhas\s+[\w\s-]{0,30}?(?:days?|hours?)\s+after\b[^.;]{0,40}?notice|\bbefore\b[^.;]{0,40}?\b(?:may|can)\s+terminate\b|\bbefore\s+terminat\w+|"
                   r"\bwithin\s+\S+(?:\s+\S+)?\s+(?:business\s+)?(?:days?|hours?|weeks?|months?)\s+(?:after|of|following)\s+(?:written\s+)?notice\b", re.I)
_FIX_VERBS = r"(?:restor|repair|install|transfer|deliver|pay|cur|remed|correct|reblend|replac|recalibrat|submit|upload|return|retest|adjust|verify|produce|replenish|renew|provide|supply|fix|resolve)\w*"
_FIX_WINDOW2 = re.compile(r"\b\d+\s*(?:business\s+|calendar\s+)?(?:days?|hours?|weeks?)\s+for\s+\w+(?:\s+\w+)?\s+to\s+" + _FIX_VERBS + r"|\ballow\w*\s+(?:\S+\s+){0,4}(?:days?|hours?)\b[^.;]{0,40}?\bto\s+" + _FIX_VERBS, re.I)
_FIX_WINDOW = re.compile(r"\b(?:restor|repair|install|transfer|deliver|pay|cur|remed|correct|reblend|replac|submit|upload|return|retest|adjust|"
                         r"verify|produce|replenish|renew|provide|supply|fix|resolve)\w*\b[^.;]{0,100}?\b(?:within|in)\s+\S+(?:\s+\S+)?\s+"
                         r"(?:business\s+|calendar\s+)?(?:days?|hours?|weeks?)\b", re.I)
_PERIOD_OPEN = re.compile(r"\b(?:even\s+(?:while|during|when|if)|including\s+(?:while|during|when))\b", re.I)

_PAYWORD = re.compile(r"\b(?:due|debit\w*|remit\w*|pay(?:able|ment|s)?|invoice\w*|installment|net\s*\d+|owes?)\b", re.I)
_DATE_LIT = re.compile(r"\b(?:on|by)\s+(?:the\s+)?(?:(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+\d{1,2}|\d{1,2}(?:st|nd|rd|th)\b|"
                       r"[a-z]+\s+anniversary)|\bon\s+(?:the\s+)?[\w\s]{0,20}anniversary\b|\bpayable\s+on\s+receipt\b|\bdue\s+(?:on|upon)\s+receipt\b", re.I)
_ANCHORS = (("receipt", re.compile(r"\breceiv\w*|\breceipt\b", re.I)), ("issue", re.compile(r"\bissu\w*|\binvoice\s+date\b|\bemails?\b|\bsent\b|\bdated?\b|\bmail\w*", re.I)),
            ("acceptance", re.compile(r"\baccept\w*|\bsigns?\s+(?:the\s+)?(?:test|acceptance|certificate)", re.I)),
            ("delivery", re.compile(r"\bdeliver\w*|\bdispatch\w*|\bshipment\b|\bships?\b|\bleaves?\b|\bweighed\b|\bscans?\b", re.I)),
            ("installation", re.compile(r"\binstall\w*", re.I)), ("termination", re.compile(r"\bterminat\w*", re.I)),
            ("return", re.compile(r"\breturn\w*", re.I)))

_FORUM = re.compile(r"((?:[A-Z][\w’'-]*\s+){0,4}(?:Superior\s+Court|Supreme\s+Court|Municipal\s+Court|Court|Tribunal|Panel|Board|Committee|Arbitration))|"
                    r"\b((?:expedited\s+|binding\s+|final\s+)?arbitra(?:tion|l\s+panel|l\s+tribunal)(?:\s+seated\s+in\s+[A-Z][\w]+)?)|\b((?:[a-z]+\s+){0,2}state\s+(?:trial\s+)?court)\b")
_FORUM_MANDATORY = re.compile(r"\b(?:must|shall|exclusive\w*|requires?|decided\s+(?:by|in)|resolved\s+(?:exclusively\s+)?(?:in|by)|selects?|assigns?|"
                              r"final|binding|conclusive|brought\s+(?:in|before)|authority\s+to\s+decide)\b", re.I)
_FORUM_NONMERITS = re.compile(r"\b(?:non[\s-]?binding|recommendation|advisory|temporary|preservation|interim|injunctive|emergency|provisional|"
                              r"equitable\s+relief|in\s+any\s+court|any\s+court|another\s+court)\b", re.I)

_CONTROL_OBJ = re.compile(r"\b(?:defen[cs]e|defend\w*|settle\w*|counsel|appeal\w*|tender\w*|strategy|pleading|stipulat\w*|admit\w*|"
                          r"carrier\s+claim|claim\s+response|response)\b", re.I)
_CONTROL_STRONG = re.compile(r"\b(?:exclusive\w*|sole\w*|alone|controls?|conducts?|directs?|direct\s+the|decides?|select\w*|appoint\w*|instruct\w*|"
                             r"authori[tz]\w*|rejects?|veto\w*|retains?|retain\s+and\s+direct|assume\w*|without\s+(?:\S+\s+){0,2}(?:approval|consent)|"
                             r"(?:approval|consent)\s+(?:is\s+)?required|must\s+approve|prior\s+written\s+(?:approval|consent))\b", re.I)
_CONTROL_PASSIVE = re.compile(r"\b(?:monitor\w*|participat\w*|observe\w*|attend\w*|be\s+informed|kept\s+informed)\b", re.I)
_CONTROL_SCOPED = re.compile(r"\bby\s+\w+ing\b|\bthat\s+(?:impos|admit|requir|includ)\w*|\bunless\b|\bexcept\b|\bwhich\s+(?:impos|admit)", re.I)

_REMEDY = (("repair", re.compile(r"\brepair\w*|\brecalibrat\w*|\bfield\s+adjust\w*|\badjust\w*|\bfix\w*|\breblend\w*", re.I)),
           ("replace", re.compile(r"\breplac\w+|\bexchange\b|\bsubstitut\w+", re.I)),
           ("refund", re.compile(r"\brefund\w*|\bcredit\w*|\bcharge\s*back\b|\breject\w*|\breturn\s+and\s+invoice|\bcash\b|\breimburse\w*", re.I)))
_REMEDY_RESTRICT = re.compile(r"\b(?:sole|exclusive\w*|only|instead|limits?\s+[\w\s’']{0,30}?to|bars?|no\s+(?:\w+\s+){0,3}(?:will|shall)\s+be|"
                              r"has\s+no\s+\w+(?:\s+or\s+\w+)?\s+(?:duty|obligation)|resolved\s+only|will\s+not|not\s+be\s+(?:furnished|supplied)|"
                              r"before\s+any|first)\b", re.I)
_REMEDY_ELECT = re.compile(r"\b(?:elect\w*|choos\w*|select\w*|at\s+its\s+option|right\s+to\s+(?:require|reject)|may\s+require|may\s+reject|lets?)\b", re.I)
_REMEDY_CTX = re.compile(r"\bremed(?:y|ies)|\bwarrant\w*|\bdefect\w*|\bfail\w*|\bcrack\w*|\bdrift\b|\bleak\b|\bnonconform\w*|\bclaim\b", re.I)

_ENDS = re.compile(r"\b(?:ends?|expires?|ceases?|terminates?|lapses?)\b(?:\s+\w+){0,4}?\s+(?:at|upon|with|on|when|immediately\s+(?:when|on|upon)|automatically\s+(?:when|on|upon))\b|"
                   r"\b(?:ends?|expires?|ceases?)\s+(?:immediately|automatically)\b|\bonly\s+during\b|\bduring\s+the\s+(?:term|agreement)\s+only\b|"
                   r"\bmay\s+not\s+(?:keep|retain)\b|\bmust\s+(?:delete|return|destroy)\b|\bno\s+post[\s-]termination\b|\bexpires?\s+(?:\w+\s+){0,3}after\s+termination\b|"
                   r"\bends?\s+(?:the\s+same\s+duty\s+)?(?:when|upon|at)\b|\bends?\s+if\b|\bimmediately\s+ends?\b|"
                   r"\bends?\s+(?:the\s+)?(?:\w+\s+){0,2}(?:restrictions?|duty|duties|obligations?)\b", re.I)
_SURVIVES = re.compile(r"\b(?:continu\w+|surviv\w+|remains?|retain\w*|keep|applies|stays)\b[^.;]{0,100}?\b(?:after|following|beyond|post[\s-]?)\s*(?:the\s+)?(?:termination|expiration|agreement\s+ends)|"
                       r"\bfor\s+[\w\s-]{0,25}?(?:years?|months?|days?)\s+(?:after|following)\s+termination\b|\bafter\s+termination\b|\bcontinues?\s+indefinitely\b|"
                       r"\bincluding\s+after\s+(?:this|the)\s+(?:\w+\s+)?agreement\b|\bsurvives?\b|\bpost[\s-]termination\b", re.I)
_SURV_OBJ = re.compile(r"\bconfidential\w*|\blicen[sc]\w*|\bduty|\bduties|\bobligation\w*|\brights?\b|\bdisplay\w*|\buse\b|\busing\b|\bretain\w*|\brestrictions?\b|"
                       r"\bcopy\b|\barchive\b|\bbrand\b|\btrademark\b|\bprotect\w*", re.I)

_IN_CAP = re.compile(r"\b(?:subject\s+to\s+(?:the|that)\b[^.;]{0,40}?(?:cap|limit|ceiling)|within\s+the\b[^.;]{0,30}?(?:cap|limit|ceiling)|"
                     r"(?:included\s+(?:in|within)|consumes?|count(?:s|ed)?\s+toward|capped\s+at|remain\s+subject|applies\s+the\s+cap|subject\s+to\s+it)\b|"
                     r"\bexceed\w*\b[^.;]{0,30}?\$)", re.I)
_OUT_CAP = re.compile(r"\b(?:not\s+subject\s+to|outside(?:\s+of)?|excluded\s+from|does\s+not\s+(?:reduce|count|erode)|uncapped|unlimited|"
                      r"in\s+addition\s+to|separate\s+from|(?:first\s+)?subtracts?|before\s+applying|(?:not|never)\s+(?:be\s+)?(?:counted|included))\b", re.I)
_CAP_ORD_A = re.compile(r"\bmeasured\s+before\b|\bbefore\s+applying\b|\bbefore\s+(?:any\s+)?(?:credits?|deductions?|offsets?)\b", re.I)
_CAP_ORD_B = re.compile(r"\bfirst\s+(?:subtract|deduct|appl|net)\w*|\bonly\s+to\s+the\s+remaining\b|\bnet\s+(?:loss|of)\b|\bafter\s+(?:subtract|deduct|applying)\w*", re.I)
_CAP_WORD = re.compile(r"\bcap\b|\bceiling\b|\baggregate\b|\blimit\w*\b|\bliabilit\w*", re.I)

_PROHIBIT = re.compile(r"\b(?:shall|may|must|will|can|is|are|agrees?\s+to)\s+not\b|\bcannot\b|\bno\s+(?:person|contractor|party|\w+)\s+(?:may|shall)\b|"
                       r"\brequires?\s+(?:\S+\s+){0,3}(?:written\s+|prior\s+)*(?:consent|approval)\b|\bis\s+prohibited\b|\bprohibit\w*|\bnot\s+permitted\b|\brefrain\b|\bbars?\b|\bforbids?\b", re.I)
_PERMIT = re.compile(r"\b(?:may|can)\s+(?!not\b)|\b(?:permits?|authori[sz]es?|allows?|entitled\s+to|is\s+permitted|are\s+permitted|continue\s+to)\b", re.I)
_EXCEPT_IN = re.compile(r"\b(?:except|other\s+than|unless|save\s+for|excluding)\b(.*)$", re.I)

_COC_DEF_BROAD = re.compile(r"\bchange\s+(?:of|in)\s+control\b[^.;]{0,40}?\b(?:includes?|include|occurs?|is\s+deemed|shall\s+include|means\s+any)\b", re.I)
_COC_DEF_MEANS = re.compile(r"\bchange\s+(?:of|in)\s+control\b[^.;]{0,20}?\bmeans\b", re.I)
_COC_EXEMPT = re.compile(r"\b(?:without\s+(?:\S+\s+)?consent|is\s+not\s+a\s+change\s+of\s+control|not\s+(?:a\s+|constitute\s+a\s+)?change\s+(?:of|in)\s+control|"
                         r"does\s+not\s+(?:permit|trigger|constitute|change)|do\s+not\s+(?:permit|trigger|change)|permitted\s+(?:financing\s+step|transfer|assign\w*)|"
                         r"is\s+permitted|may\s+(?:transfer|assign|merge|reorgani[sz]e|restructure|move|convert|consolidate))\b", re.I)

# The family each candidate kind speaks to (schema vocabulary, matching rules.json "families").
KIND_FAMILY = {
    "termination_window_conflict": "termination", "payment_timing_conflict": "payment", "forum_conflict": "disputes",
    "control_authority_conflict": "indemnity", "remedy_conflict": "warranty", "survival_conflict": "confidentiality_ip",
    "cap_scope_conflict": "liability", "prohibition_permission_conflict": "restrictions", "definition_exemption_conflict": "coc",
}


# ---------------------------------------------------------------------------------------------------------------------
# Stage A: per-clause assertion tuples
# ---------------------------------------------------------------------------------------------------------------------

class ClauseTuple(BaseModel):
    """One assertion: a sentence or semicolon segment of a clause, with absolute offsets into the contract text."""
    clause_id: str
    start: int
    end: int
    text: str
    actor: str | None
    modality: Modality
    action_object: list[str]
    duration_days: float | None
    condition: str | None
    precedence: str | None
    topics: list[str]


def _stem(word: str) -> str:
    w = word.lower().strip("-")
    for prefix in ("non", "mis", "un"):
        if w.startswith(prefix) and len(w) > len(prefix) + 3:
            w = w[len(prefix):]
    if re.match(r"defen[cs]e|defend", w):
        return "defend"
    if re.match(r"pay|paid", w):
        return "pay"
    if re.match(r"invoic", w):
        return "invoice"
    if re.match(r"settl", w):
        return "settle"
    if re.match(r"licen[cs]", w):
        return "license"
    if re.match(r"confiden", w):
        return "confid"
    if w.endswith("ies") and len(w) > 5:
        w = w[:-3] + "y"
    elif w.endswith("s") and not w.endswith("ss") and len(w) > 3:
        w = w[:-1]
    return w[:6]


def _tokens(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[A-Za-z0-9][A-Za-z0-9-]*", text):
        for part in {w, *w.split("-")}:
            if part and part.lower() not in _STOP and len(part) > 2:
                out.add(_stem(part))
    return out


def _content(text: str) -> set[str]:
    generic = {_stem(w) for w in _GENERIC}
    return {t for t in _tokens(text) if t not in generic and not t.isdigit()}


def _split_atoms(clause_text: str) -> list[tuple[int, int]]:
    """(start, end) offsets of each sentence/semicolon segment inside the clause text. Abbreviation periods never split."""
    spans, cursor = [], 0
    lead = _LEAD.match(clause_text)
    base = lead.end() if lead else 0
    cursor = base
    for m in _BOUNDARY.finditer(clause_text, base):
        before = clause_text[cursor:m.start() + 1]
        last = re.findall(r"[\w.]+", before)[-1].rstrip(".").lower() if re.findall(r"[\w.]+", before) else ""
        if last in _ABBREV and clause_text[m.start()] == ".":
            continue
        if clause_text[cursor:m.start() + 1].strip():
            spans.append((cursor, m.start() + 1 if clause_text[m.start()] in ".;" else m.start()))
        cursor = m.end()
    if clause_text[cursor:].strip():
        spans.append((cursor, len(clause_text)))
    return spans


def _modality(text: str) -> Modality:
    if _PROHIBIT.search(text):
        return "prohibition"
    if re.search(r"\b(?:sole|solely|exclusive\w*|alone)\b", text, re.I):
        return "exclusive_right"
    if _PERMIT.search(text):
        return "permission"
    if re.search(r"\b(?:shall|must|will|requires?|owes?|is\s+due|are\s+due|due|agrees?)\b", text, re.I):
        return "obligation"
    return "none"


def _duration_days(text: str) -> float | None:
    for m in _DURATION.finditer(text):
        value = _num(m.group(1))
        if value is None:
            continue
        unit = re.sub(r"\s+", " ", m.group(2).lower())
        base = "day" if "day" in unit else unit.rstrip("s")
        return float(_clean(value * _UNIT_DAYS.get(base, 1)))
    return None


def _actor(text: str) -> str | None:
    """The first party role named before the first verb-like modal; falls back to the first role in the segment."""
    modal = re.search(r"\b(?:may|shall|must|will|has|have|alone|can|owes?|selects?|controls?|requires?|authori[sz]es|gives?|lets?|retains?)\b", text, re.I)
    head = text[:modal.start()] if modal else text
    for scope in (head, text):
        m = _ROLE_RX.search(scope)
        if m:
            return m.group(1).lower()
    return None


def _topics(text: str) -> list[str]:
    out = []
    if _TERM.search(text):
        out.append("termination")
    if _PAYWORD.search(text) and (_DURATION.search(text) or _DATE_LIT.search(text)):
        out.append("payment_timing")
    if _FORUM.search(text):
        out.append("forum")
    if _CONTROL_OBJ.search(text) and _CONTROL_STRONG.search(text):
        out.append("control")
    if any(rx.search(text) for _, rx in _REMEDY):
        out.append("remedy")
    if (_ENDS.search(text) or _SURVIVES.search(text)) and (_SURV_OBJ.search(text) or re.search(r"\bterminat\w*|\bexpir\w*|\bagreement\b", text, re.I)):
        out.append("survival")
    if _CAP_WORD.search(text) and (_IN_CAP.search(text) or _OUT_CAP.search(text) or _CAP_ORD_A.search(text) or _CAP_ORD_B.search(text)):
        out.append("cap")
    if _PROHIBIT.search(text) or _PERMIT.search(text):
        out.append("restriction")
    if _COC_DEF_BROAD.search(text) or _COC_DEF_MEANS.search(text) or _COC_EXEMPT.search(text):
        out.append("coc")
    return out


def extract_clause_tuples(parts: list[dict]) -> list[ClauseTuple]:
    """Assertion tuples for every clause of `parts` (each needs id, start, text). Fail-closed: [] on any error."""
    try:
        out: list[ClauseTuple] = []
        for part in parts:
            text = str(part.get("text") or "")
            pid, base = str(part.get("id", "")), int(part.get("start", 0))
            if not pid or not text:
                continue
            for lo, hi in _split_atoms(text)[:MAX_ATOMS_PER_CLAUSE]:
                seg = text[lo:hi]
                if not seg.strip():
                    continue
                cond = re.search(r"\b(?:if|when|unless|provided\s+that|only\s+if|upon|where)\b\s+([^,.;]{3,120})", seg, re.I)
                marker = _PRECEDENCE.search(seg)
                out.append(ClauseTuple(
                    clause_id=pid, start=base + lo, end=base + hi, text=seg, actor=_actor(seg), modality=_modality(seg),
                    action_object=sorted(_content(seg))[:48], duration_days=_duration_days(seg),
                    condition=cond.group(1).strip() if cond else None, precedence=marker.group(0) if marker else None,
                    topics=_topics(seg)))
        return out
    except Exception:
        return []


# ---------------------------------------------------------------------------------------------------------------------
# Stage B: pairwise detectors
# ---------------------------------------------------------------------------------------------------------------------

class ConflictCandidate(BaseModel):
    kind: str
    family: str
    clause_a: str  # earlier clause (document order); equals clause_b for an intra-clause pair
    clause_b: str  # later clause: the operative override and the canonical anchor
    span_a: dict
    span_b: dict
    precedence_status: Literal["unresolved", "resolved"]
    precedence_by: str | None = None
    score: float
    detail: str

    @property
    def anchor(self) -> str:
        return self.clause_b


def _overlap(a: ClauseTuple, b: ClauseTuple) -> set[str]:
    return set(a.action_object) & set(b.action_object)


def _same(*atoms: ClauseTuple) -> bool:
    return any(re.search(r"\b(?:same|such|those|that\s+(?:\w+\s+){0,2}(?:claim|invoice|failure|duty|license|event|incident))\b", a.text, re.I) for a in atoms)


def _timing(atom: ClauseTuple) -> tuple[float | None, str] | None:
    text = atom.text
    if not _PAYWORD.search(text):
        return None
    m = _DURATION.search(text)
    if m and not re.search(r"\bliquidated|stipulated|calendar-day\s+return\b", text, re.I):
        days = _duration_days(text)
        tail = text[m.end(): m.end() + 90]
        anchors = [name for name, rx in _ANCHORS if rx.search(tail)]
        # the first anchor named after the duration decides the class
        first = min(((rx.search(tail).start(), name) for name, rx in _ANCHORS if rx.search(tail)), default=(0, "other"))[1] if anchors else "other"
        return (days, first)
    if _DATE_LIT.search(text):
        return (None, "date")
    if re.search(r"\bdebit\w*\b", text, re.I) and re.search(r"\b(?:when|upon|once)\b", text, re.I):
        return (None, "event")
    return None


def _timing_pair(a: ClauseTuple, b: ClauseTuple):
    ta, tb = _timing(a), _timing(b)
    if ta is None or tb is None or re.search(r"\bother(?:wise)?\b", a.text + " " + b.text, re.I):
        return None
    if ta == tb and ta[0] is not None:
        return None
    if ta[0] is not None and tb[0] is not None and ta[0] == tb[0] and (ta[1] == tb[1] or "other" in (ta[1], tb[1])):
        return None
    if ta[0] is None and tb[0] is None and ta[1] == tb[1]:
        return None
    ov = _overlap(a, b)
    if not (ov or _same(a, b) or (_PAYWORD.search(a.text) and re.search(r"\binvoice|installment|balance|payment", a.text + b.text, re.I))):
        return None
    return 0.7 + 0.1 * min(len(ov), 3) + (0.1 if _same(a, b) else 0.0), f"payment timing {ta} vs {tb}"


def _term_pair(a: ClauseTuple, b: ClauseTuple):
    for early, late in ((a, b), (b, a)):
        if "termination" not in late.topics and not _IMMEDIATE.search(late.text):
            continue
        imm_term = bool(_TERM.search(late.text) and _IMMEDIATE.search(late.text)) and not re.search(r"\belect(?:s|ed|ion)?\b", late.text, re.I)
        window = bool(_CURE.search(early.text) or _FIX_WINDOW.search(early.text) or _FIX_WINDOW2.search(early.text))
        if not (imm_term and window):
            continue
        if early is late:
            continue
        if _IMMEDIATE.search(early.text) and _TERM.search(early.text) and not _CURE.search(early.text):
            continue
        ov = _overlap(early, late)
        weak = not ov and not _same(early, late) and not _PERIOD_OPEN.search(late.text)
        return (0.55 if weak else 0.8 + 0.05 * min(len(ov), 3)), "cure/notice window paired with immediate termination" + (" (weak object match)" if weak else "")
    return None


def _forums(text: str) -> set[str]:
    out = set()
    for m in _FORUM.finditer(text):
        raw = next(g for g in m.groups() if g)
        words = [w for w in re.findall(r"[a-z]+", raw.lower()) if w not in {"the", "a", "an", "state", "trial", "final", "binding", "expedited", "seated", "in"}]
        if words:
            out.add(" ".join(words))
    return out


def _forum_kind(name: str) -> str:
    return "arb" if re.search(r"arbitra|panel|tribunal|board|committee", name) else "court"


def _forum_pair(a: ClauseTuple, b: ClauseTuple):
    if a is b or "forum" not in a.topics or "forum" not in b.topics:
        return None
    if _FORUM_NONMERITS.search(a.text) or _FORUM_NONMERITS.search(b.text):
        return None
    if not (_FORUM_MANDATORY.search(a.text) and _FORUM_MANDATORY.search(b.text)):
        return None
    fa, fb = _forums(a.text), _forums(b.text)
    if not fa or not fb:
        return None
    for x in fa:
        for y in fb:
            xs, ys = set(x.split()), set(y.split())
            if xs == ys or xs <= ys or ys <= xs:
                continue
            if _forum_kind(x) == _forum_kind(y) and len(xs & ys) >= max(2, min(len(xs), len(ys)) - 1):
                continue
            ov = _overlap(a, b)
            if ov or _same(a, b) or (re.search(r"\b(?:claims?|disputes?|actions?)\b", a.text, re.I) and re.search(r"\b(?:claims?|disputes?|actions?)\b", b.text, re.I)):
                return 0.65 + 0.05 * min(len(ov), 3), f"different mandatory forums ({x} / {y})"
    return None


def _holders(text: str) -> set[str]:
    """Parties holding control in an assertion: its subject, plus any approver whose approval gates it."""
    out = set()
    subj = _actor(text)
    verb = _CONTROL_STRONG.search(text) or re.search(r"\b(?:direct|control|conduct)\w*", text, re.I)
    if verb:  # the role nearest before the control verb holds it ("..., and Agency may direct counsel")
        near = [m for m in _ROLE_RX.finditer(text[:verb.start()])]
        if near:
            subj = near[-1].group(1).lower()
    approver = re.search(r"\b(" + "|".join(_ROLES) + r")['’]s\s+(?:\S+\s+){0,2}(?:approval|consent|committee|counsel)", text, re.I)
    approval_needed = re.search(r"\b(?:approval|consent)\s+(?:is\s+)?required\b|\bmust\s+approve\b", text, re.I)
    if approver and approval_needed:
        out.add(approver.group(1).lower())
    elif subj:
        out.add(subj)
    return out


def _control_pair(a: ClauseTuple, b: ClauseTuple):
    if a is b or "control" not in a.topics or "control" not in b.topics:
        return None
    for t in (a, b):
        if _CONTROL_PASSIVE.search(t.text) and not re.search(r"\b(?:direct|control|select|exclusive|sole|alone)\w*", t.text, re.I):
            return None
        if _CONTROL_SCOPED.search(t.text) and re.search(r"\b(?:consent|approval)\b", t.text, re.I) and not re.search(r"\bany\s+settlement|\bsame\s+claim", t.text, re.I):
            return None
    ha, hb = _holders(a.text), _holders(b.text)
    if not ha or not hb or ha == hb:
        return None
    ov = _overlap(a, b)
    exclusive = re.search(r"\b(?:sole\w*|exclusive\w*|alone)\b", a.text + " " + b.text, re.I)
    if not (ov or _same(a, b) or exclusive):
        return None
    return (0.8 if ov or _same(a, b) else 0.55) + 0.05 * min(len(ov), 3), f"control/authority held by {sorted(ha)} vs {sorted(hb)}"


def _remedies(text: str) -> set[str]:
    return {name for name, rx in _REMEDY if rx.search(text)}


def _remedy_pair(a: ClauseTuple, b: ClauseTuple):
    if a is b or "remedy" not in a.topics or "remedy" not in b.topics:
        return None
    ra, rb = _remedies(a.text), _remedies(b.text)
    scoped = re.compile(r"\b(?:exclusive|sole)\s+(?:remedy|recourse)\s+only\s+(?:for|when|if|where|in)\b", re.I)
    ra_r = bool(_REMEDY_RESTRICT.search(a.text)) and not scoped.search(a.text)
    rb_r = bool(_REMEDY_RESTRICT.search(b.text)) and not scoped.search(b.text)
    ov = _overlap(a, b)
    if not (ov or _same(a, b)) or not (_REMEDY_CTX.search(a.text) or _REMEDY_CTX.search(b.text)):
        return None
    if ra != rb and (ra_r or rb_r):
        return 0.8 + 0.05 * min(len(ov), 3), f"remedy {sorted(ra)} vs {sorted(rb)} with an exclusivity or limit"
    if ra == rb and ((_REMEDY_ELECT.search(a.text) and re.search(r"\bbefore\s+any|\bfirst\b", b.text, re.I)) or
                     (_REMEDY_ELECT.search(b.text) and re.search(r"\bbefore\s+any|\bfirst\b", a.text, re.I))):
        return 0.7 + 0.05 * min(len(ov), 3), "elected remedy sequenced behind another remedy"
    return None


def _survival_pair(a: ClauseTuple, b: ClauseTuple):
    if a is b or "survival" not in a.topics or "survival" not in b.topics:
        return None
    for ends, lives in ((a, b), (b, a)):
        if not _ENDS.search(ends.text) or not _SURVIVES.search(lives.text) or re.search(r"\bends?\s+if\b|\bexcept\b", ends.text, re.I):
            continue
        if _SURVIVES.search(ends.text) and not re.search(r"\bends?\b|\bexpires?\b", ends.text, re.I):
            continue
        ov = _overlap(ends, lives) - {"termin", "confid", "agreem", "year", "after"}
        blanket = re.search(r"\b(?:all|every|each)\b[^.;]{0,40}?(?:obligations?|dut(?:y|ies)|restrictions?)", ends.text, re.I) and re.search(r"\b(?:duty|duties|obligations?|protect\w*|confiden\w*)\b", lives.text, re.I)
        if ov or _same(ends, lives) or blanket:
            return 0.7 + 0.05 * min(len(ov), 4) + (0.05 if _same(ends, lives) else 0.0), "end-of-obligation or license versus post-termination continuation"
    da, db = a.duration_days, b.duration_days
    if da and db and da != db and _SURVIVES.search(a.text) and _SURVIVES.search(b.text) and len(_overlap(a, b)) >= 2:
        return 0.65, "different post-termination survival periods"
    return None


def _cap_pair(a: ClauseTuple, b: ClauseTuple):
    if a is b or "cap" not in a.topics or "cap" not in b.topics:
        return None
    for first, second in ((a, b), (b, a)):
        if _CAP_ORD_A.search(first.text) and _CAP_ORD_B.search(second.text) and _CAP_WORD.search(first.text + second.text) and (_overlap(first, second) or _same(first, second)):
            return 0.8, "cap measured before a credit or deduction versus after it"
    for inside, outside in ((a, b), (b, a)):
        if _IN_CAP.search(inside.text) and _OUT_CAP.search(outside.text) and not _OUT_CAP.search(inside.text):
            ov = _overlap(inside, outside)
            if ov or _same(inside, outside):
                return 0.8 + 0.05 * min(len(ov), 3), "inside the cap versus outside or not counted toward the cap"
    return None


def _restriction_pair(a: ClauseTuple, b: ClauseTuple):
    for pro, per in ((a, b), (b, a)):
        if a is b or pro.modality != "prohibition" or "restriction" not in per.topics:
            continue
        if _PROHIBIT.search(per.text) or not _PERMIT.search(per.text) or ("forum" in per.topics and _FORUM_NONMERITS.search(per.text)):
            continue
        ov = _overlap(pro, per)
        if pro.clause_id == per.clause_id and len(ov) < 3:
            continue
        exc = _EXCEPT_IN.search(pro.text)
        if exc and (_content(exc.group(1)) & _content(per.text)):
            continue  # the prohibition already carves this permission out itself
        weak_obj = pro.clause_id != per.clause_id and (_tokens(pro.text) & _tokens(per.text) & {_stem(g) for g in ("customer", "buyer", "seller", "licensee", "vendor", "supplier")})
        if ov or _same(pro, per) or weak_obj:
            return (0.65 if ov or _same(pro, per) else 0.5) + 0.05 * min(len(ov), 4), "prohibition and a permission over an overlapping object"
    return None


def _coc_pair(a: ClauseTuple, b: ClauseTuple):
    if a is b:
        return None
    for definition, exempt in ((a, b), (b, a)):
        broad = bool(_COC_DEF_BROAD.search(definition.text))
        means = bool(_COC_DEF_MEANS.search(definition.text))
        if not (broad or means) or not _COC_EXEMPT.search(exempt.text) or _COC_DEF_BROAD.search(exempt.text):
            continue
        ov = _overlap(definition, exempt) - {"chang", "contro"}
        need = 1 if broad else 3
        if len(ov) >= need or (broad and _same(definition, exempt)):
            return 0.7 + 0.05 * min(len(ov), 4), "change-of-control definition reaches a step another provision permits without consent"
    return None


_DETECTORS = (("termination_window_conflict", _term_pair), ("payment_timing_conflict", _timing_pair), ("forum_conflict", _forum_pair),
              ("control_authority_conflict", _control_pair), ("remedy_conflict", _remedy_pair), ("survival_conflict", _survival_pair),
              ("cap_scope_conflict", _cap_pair), ("prohibition_permission_conflict", _restriction_pair),
              ("definition_exemption_conflict", _coc_pair))


def _resolution(a: ClauseTuple, b: ClauseTuple, texts: dict[str, str], graph) -> tuple[str, str | None]:
    """('resolved', by) when a precedence marker covers the pair and no negation cancels it; else ('unresolved', None)."""
    scope = {a.clause_id: texts.get(a.clause_id, a.text), b.clause_id: texts.get(b.clause_id, b.text)}
    for cid, text in scope.items():
        if _NEG_PRIORITY.search(text):
            return "unresolved", None
    for cid, text in scope.items():
        m = _PRECEDENCE.search(text)
        if m:
            return "resolved", f"{cid}: {m.group(0)}"
    if graph is not None:
        for edge in graph.edges:
            if edge.kind == "precedence" and edge.target_id in scope and edge.source_id not in scope and not _NEG_PRIORITY.search(texts.get(edge.source_id, "")):
                return "resolved", f"{edge.source_id}: {edge.matched_text}"
    return "unresolved", None


def find_conflict_candidates(parts: list[dict]) -> list[ConflictCandidate]:
    """All incompatible assertion pairs across (and within) clauses, typed and with precedence status. Fail-closed: [] on error.
    Sorted by score, best first, capped at MAX_CANDIDATES; one candidate per (kind, clause pair)."""
    try:
        atoms = extract_clause_tuples(parts)
        if len(atoms) < 2:
            return []
        order = {str(p.get("id")): i for i, p in enumerate(parts)}
        texts = {str(p.get("id")): str(p.get("text") or "") for p in parts}
        graph = build_clause_graph(parts) if any(_PRECEDENCE.search(t) for t in texts.values()) else None
        best: dict[tuple[str, str, str], ConflictCandidate] = {}
        for i, x in enumerate(atoms):
            for y in atoms[i + 1:]:
                a, b = (x, y) if (order[x.clause_id], x.start) <= (order[y.clause_id], y.start) else (y, x)
                for kind, fn in _DETECTORS:
                    hit = fn(a, b)
                    if hit is None:
                        continue
                    score, detail = hit
                    status, by = _resolution(a, b, texts, graph)
                    cand = ConflictCandidate(
                        kind=kind, family=KIND_FAMILY[kind], clause_a=a.clause_id, clause_b=b.clause_id,
                        span_a={"clause_id": a.clause_id, "start": a.start, "end": a.end, "text": a.text},
                        span_b={"clause_id": b.clause_id, "start": b.start, "end": b.end, "text": b.text},
                        precedence_status=status, precedence_by=by, score=round(min(score, 1.0), 3), detail=detail)
                    key = (kind, a.clause_id, b.clause_id)
                    if key not in best or cand.score > best[key].score:
                        best[key] = cand
        return sorted(best.values(), key=lambda c: (-c.score, c.clause_a, c.clause_b, c.kind))[:MAX_CANDIDATES]
    except Exception:
        return []


def actionable(candidates: list[ConflictCandidate]) -> list[ConflictCandidate]:
    """Candidates no precedence clause resolves."""
    return [c for c in candidates if c.precedence_status == "unresolved"]


def candidates_for_families(candidates: list[ConflictCandidate], families) -> list[ConflictCandidate]:
    fams = set(families or [])
    return [c for c in candidates if c.family in fams]


def candidates_for_clause(candidates: list[ConflictCandidate], clause_id: str) -> list[ConflictCandidate]:
    return [c for c in candidates if clause_id in (c.clause_a, c.clause_b)]


def partner_clauses(candidates: list[ConflictCandidate]) -> set[str]:
    return {cid for c in candidates for cid in (c.clause_a, c.clause_b)}


def pair_prompt(candidate: ConflictCandidate, target: str, sanitize=lambda s: s) -> str:
    """Pairwise Stage-2 context for one candidate: both verbatim spans and the precedence status. Schema vocabulary only."""
    quote = lambda s: " ".join(sanitize(s["text"]).split())[:400]
    if candidate.clause_a == candidate.clause_b:
        where = f"two statements inside {candidate.clause_a}"
    else:
        where = f"{candidate.clause_a} and {candidate.clause_b}"
    if candidate.precedence_status == "resolved":
        status = f"a precedence marker may resolve it ({sanitize(candidate.precedence_by or '')}); check whether it really governs this pair"
    else:
        status = "no precedence or carve-out marker resolves it"
    anchor = ""
    if candidate.clause_a != candidate.clause_b and target == candidate.clause_a:
        anchor = (f" The later clause {candidate.clause_b} is the operative override and is where such a conflict is reported; "
                  f"answer true for {target} only if it conflicts with another provision in its own right.")
    return (f"A deterministic screen paired {where} as a possible {candidate.family} conflict ({candidate.detail}). "
            f"[{candidate.span_a['clause_id']}] \"{quote(candidate.span_a)}\" versus [{candidate.span_b['clause_id']}] "
            f"\"{quote(candidate.span_b)}\". Precedence status: {status}. The screen is a lead, not a finding: answer true only if "
            f"both provisions cannot be given effect for the same subject.{anchor}")
