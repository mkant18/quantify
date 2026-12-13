"""Deterministic verbatim-quoted disputed clause extractor for court opinions & board decisions.

Mines full-text opinions (`dispute.decision_text`) for verbatim-quoted contract clauses
with byte-exact (start, end) offsets, maps each clause to a canonical clause type (incl. FAR/DFARS clause cites),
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

# What a quotation is introduced as: the instrument noun nearest the opening mark must be a contract document, not a
# speaker (letter, testimony, an earlier opinion) or a legal authority.
INSTRUMENT_RE = re.compile(
    r"\b(?:the|this|that|its|their|such|said|his|her|[A-Za-z]+[’']s)\s+(?:[\w-]+\s+){0,3}"
    r"(?:contracts?|agreements?|subcontracts?|leases?|indentures?|polic(?:y|ies)|clauses?|provisions?|warrant(?:y|ies)|"
    r"task\s+orders?|modifications?|specifications?|solicitation|purchase\s+orders?|terms|covenants?|bylaws|charter|"
    r"licen[sc]es?|addend(?:um|a)|amendments?|exhibits?|schedules?|PWS|SOW|CLINs?)\b"
    r"|\b(?:sections?|articles?|paragraphs?|clauses?|subparagraphs?)\s+[\w.()-]+(?:\s+of\b|\s+(?:provides?|states?|reads?)\b)"
    r"|\b(?:dfars?|far)\s+(?:clause\s+)?\d|\b(?:52|252)\.\d{3}-\d{1,4}\b",
    re.I,
)
# A quotation that comes from a named decision ("In Winstar, for example, ...") is not this dispute's contract
OTHER_CASE_INTRO_RE = re.compile(r"\b(?:In|in|See|see)\s+(?!(?:Section|Article|Paragraph|Exhibit|Schedule|Clause|Addendum)\b)[A-Z][\w.&-]*(?:\s+[A-Z][\w.&-]*)*,")
# Introducing words that must close the sentence tail for an inline quotation to read as contract text
INTRODUCER_RE = re.compile(
    r"(?:must|shall|explain(?:s|ed)|grant(?:s|ed)|gives?|allow(?:s|ed)|reserv(?:es|ed)|call(?:s|ed)\s+for|provid(?:es|ed|ing)|stat(?:es|ed|ing)|reads?|say|says|requir(?:es|ed|ing)|specif(?:ies|ied|ying)|defin(?:es|ed)|"
    r"contains?|contained|includ(?:es|ed|ing)|set\s+forth|follow(?:s|ing)|stipulat\w+|prescrib\w+|agree\w*|:),?"
    r"(?:\s+[\w’'.,()-]+){0,12}(?:,\s+in\s+(?:(?:relevant|pertinent)\s+)?part)?,?\s*[\"“'\x60]*\s*$",
    re.I,
)
# Words that mark the introducing sentence as describing a letter, testimony or another tribunal, wherever they fall in it
DOCUMENT_SPEAKER_RE = re.compile(
    r"\b(?:e-?mails?|letters?|correspondence|testif\w+|testimony|memorand\w+|memo|complaint|brief|petition|counsel|court|"
    r"opinion|witness|declaration|affidavit|invoice|manual|handbook|wrote|said|found|notified|informed|paraphras\w+|"
    r"stating|noting|alleging|asserting|arguing|explaining|argu\w+|contend\w+|assert\w+|alleg\w+|maintain\w*|urg(?:es|ed)|Commission|Board)\b",
    re.I,
)
STATUTE_RE = re.compile(r"\bstatutes?\b|U\.S\.C|C\.F\.R", re.I)
_PARENTHETICAL_OPENER_RE = re.compile(r"\(\s*[\"“']?\s*$")
SPEAKER_RE = re.compile(
    r"\b(?:Commission|described|tester|explaining|because|noted\s+that|notes\s+that|e-?mails?|letters?|correspondence|testif\w+|testimony|memorand\w+|memo|reports?|audit\w*|response|repl(?:y|ied)|"
    r"responded|wrote|writes|said|says|told|asked|informed|notified|advised|directed|requested|request\s+for|argu\w+|"
    r"contend\w+|assert\w+|alleg\w+|claimed|claims?|complaint|brief|petition|submission|counsel|court|opinion|decision|jury|"
    r"witness|declaration|affidavit|proposal|invoice|manual|handbook|statute|regulation|concluded|observed|held|"
    r"saying|stating|noting|alleging|asserting|stated\s+that\s+it|Board|Government\s+(?:stated|argued|noted))\b",
    re.I,
)
CASE_CITE_RE = re.compile(
    r"\bv\.\s|\bId\.|\b\d+\s+(?:U\.S\.|F\.\s?(?:\dd|Supp)|Fed\.\s?Cl\.|S\.\s?Ct\.|Cal\.|N\.E\.|S\.W\.|A\.\dd|P\.\dd|So\.\s?\dd)|"
    r"\((?:Fed\.\s?Cir|Ct\.\s?Cl|[A-Z][a-z]+\.\s?\d{4})|\bASBCA\s+No|\bWL\b|\bslip\s+op\b|\bA\.?D\.?\dd\b|\bN\.Y\.\dd\b|\(D\.\s?[A-Z][a-z]+\.|\bat\s+\*\d"
)
AUTHORITY_RE = re.compile(
    r"\b(?:FAR|DFARS)\s+(?!52\.|252\.)\d|U\.S\.C|C\.F\.R|§|\b(?:Code|Annotated|Act|Rules?|Restatement|U\.?C\.?C\.?|FAA)\b|\b(?:model|sample|suggested|standard\s+form)\s+(?:clause|language|provision)|\bguide(?:lines?|book)?\b|\b(?:[Ss]tatutes?|regulations?|Regulations|Fed\.\s?Reg\.|Title\s+\d+)\b|\b(?:FAR|DFARS)\s+(?:Subpart|Part)\b|\bthe\s+FAR\s+(?!clause|52\.)"
)
# Words that make a quotation read as contract language rather than description
CONTRACT_LANGUAGE_RE = re.compile(
    r"\b(?:shall|will|must|may|agrees?|means|entitle\w*|obligat\w*|right|warrant\w*|represent\w*|indemnif\w*|liable|"
    r"liability|exclusive\w*|entire\s+agreement|provided\s+that|subject\s+to|in\s+the\s+event|notwithstanding|hereby|herein|hereof|"
    r"hereunder|thereof)\b",
    re.I,
)

MAX_QUOTE_CHARS = 1800
INTRO_WINDOW_CHARS = 140
INLINE_INSTRUMENT_REACH = 120
BLOCK_INSTRUMENT_REACH = 140
MIN_QUOTE_CHARS = 50
MIN_QUOTE_WORDS = 8

_PARAGRAPH_BREAK_RE = re.compile(r"\n[ \t]*\n")
_QUOTE_MARK_RE = re.compile(r"``|''|[“”\"]")
_OPENING_PREV = frozenset("([{—–-:;,/=‘'“")
_CLOSING_NEXT = frozenset(")]}.,;:!?—–-/'’”\"")
_SENTENCE_END_RE = re.compile(r"[.?!][\"”’']{0,2}\s+(?=[A-Z“\"(])")
_ABBREVIATIONS = frozenset({"Inc", "Co", "Corp", "No", "Nos", "v", "U.S", "Mr", "Ms", "Dr", "St", "Fed", "Cir", "Cl", "Ct", "Ltd", "Sec"})
_LEADING_JUNK_RE = re.compile(r"[\s,.;:)\]]")
_INDENTED_LINE_RE = re.compile(r"[ \t]{4,}\S")
_BLOCK_INTRO_RE = re.compile(r":[ \t]*\n(?:[ \t]*\n)?(?=[ \t]{4,}\S)")

# Spans that are the Board's or a party's narrative rather than contract text
NARRATIVE_RE = re.compile(
    r"\b(?:the\s+Board|this\s+Board|the\s+Court|this\s+Court|appellant|appellee|"
    r"we\s+(?:find|found|conclude|hold|held|agree|disagree|note|reject|decline)|"
    r"(?:argues?|argued|contends?|contended|asserts?|asserted|alleges?|alleged)\b)",
)
ORDER_TEXT_RE = re.compile(r"\b(?:AFFIRMED|REMANDED|REVERSED|VACATED)\b|IT\s+IS\s+(?:HEREBY\s+)?ORDERED|petition\s+for\s+(?:panel\s+)?rehearing")
EVENT_DATE_RE = re.compile(
    r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|"
    r"Dec(?:ember)?)\.?\s+\d{1,2},\s+\d{4}\b|\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|"
    r"November|December)\s+\d{4}\b"
)
RECORD_CITE_RE = re.compile(
    r"\(R4\b|\bR4,\s*tab|\btab\s+\d|\bSOF\b|\bBd\.\s*corr|\bGov['’]t\s+(?:br|ex)\b|\bapp\.\s*br\b|\bAF\s+¶|\bEx\.\s*\d",
)
# What follows the closing mark when a court is quoting another court or a statute
CITATION_AFTER_RE = re.compile(
    r"^[\s)\]\.,;:\"”'’]{0,6}(?:\(?\s*(?:citing|quoting|internal|emphasis|alteration|see\b|id\b|cf\b)|"
    r"[A-Z][\w.'’&, -]{2,60}\sv\.\s|\d+\s+(?:U\.S\.|F\.|S\.|N\.|P\.|A\.|Fed\.|Ct\.|So\.|Cal\.)|\d+\s+[A-Z][\w.]+\s+\d+)",
)

# Residue that the court's own text leaves inside a quotation (see span_residue_reason). A bare footnote number starts a
# sentence after a sentence end or a paragraph break, and a capitalised sentence follows it that does not open with a
# contract-party word (so "2 Buyer shall ..." inside a numbered clause is not footnote text).
_FOOTNOTE_BLEED_RE = re.compile(
    r"(?:[.?!][\"”’)\]]?\s+|\n[ \t]*\n\s*)\d{1,2}\s+(?!(?:Buyers?|Sellers?|Licen[sc]ees?|Licen[sc]ors?|Lessees?|Lessors?|"
    r"Landlords?|Tenants?|Contractors?|Subcontractors?|Owners?|Developers?|Employees?|Employers?|Insureds?|Insurers?|"
    r"Vendors?|Purchasers?|Borrowers?|Lenders?|Government|Consultants?)\b)"
    r"[A-Z][\w’'.,-]*(?:\s+[\w’'.,()-]+){2,}"
)
# A page number at the very end of a span: after a line break, or after a sentence end and a space
_TRAILING_PAGE_RE = re.compile(r"(?:\n[ \t]*|[.?!;:”\"’)\]][ \t]+)\d{1,3}[ \t]*\Z")
_CITATION_FRAGMENT_RE = re.compile(r"\b(?:[Ii]d\.|Ibid\b|Cf\.\s|J\.\s?A\.\s*\d)")
_CASE_PARENTHETICAL_RE = re.compile(
    r"\(\s*(?:quoting|citing|internal\s+quotations?\b|emphasis\s+(?:added|omitted|in\s+original)|alteration\s+in\s+original|"
    r"brackets?\s+omitted|cleaned\s+up)"
    r"|\b[A-Z][\w.&’'-]*(?:\s+[A-Z][\w.&’'-]*)*\s+v\.\s+[A-Z][\w.&’'-]*"
)
# Statutory or constitutional source wording. A single strong cue is enough; structural cues (a statute's own
# "this section", "hereby imposed", "Secretary of State") need two distinct ones. Either way a span that names a
# contract party is a clause, not a code section (see span_residue_reason).
_STATUTE_SOURCE_RE = re.compile(
    r"\bBe\s+it\s+enacted\b|\bConstitution\s+of\b|\bConstitution\b[^.]{0,30}\bart\.\s*\d|\bArt\.\s*\d+\s*§|\bLa\.\s*Const\b|"
    r"\bAct\s+No\.\s*\d|\bR\.\s?S\.\s*\d+:\d+|\bU\.\s?S\.\s?C\.|\bC\.\s?F\.\s?R\."
)
_STATUTE_STRUCTURE_RES: tuple[re.Pattern[str], ...] = tuple(
    re.compile(p, re.I) for p in (
        r"\bthis\s+(?:section|act|chapter)\b", r"\bhereby\s+imposed\b", r"\bas\s+herein\s+provided\b",
        r"\bSecretary\s+of\s+State\b", r"\bbond\s+issues?\b", r"\bthe\s+tax\b", r"\bperson\s+in\s+interest\b",
        r"\bshall\s+be\s+deemed\b",
    )
)
_CONTRACT_PARTY_RE = re.compile(
    r"\b(?:Buyers?|Sellers?|Licen[sc]ees?|Licen[sc]ors?|Lessees?|Lessors?|Landlords?|Tenants?|Contractors?|Subcontractors?|"
    r"Owners?|Developers?|Employees?|Employers?|Insureds?|Insurers?|Vendors?|Purchasers?|Borrowers?|Lenders?|Government|Consultants?)\b"
    r"|\b(?:the|this)\s+(?:Agreement|Contract|Lease|Policy)\b"
    r"|(?i:\bthe\s+parties\b|\bthis\s+(?:agreement|contract|lease|policy|subcontract|order)\b)"
)


def _is_statute_text(span_text: str) -> bool:
    if _CONTRACT_PARTY_RE.search(span_text):
        return False
    if _STATUTE_SOURCE_RE.search(span_text):
        return True
    return sum(1 for pat in _STATUTE_STRUCTURE_RES if pat.search(span_text)) >= 2


# Canonical clause-type classifiers (ordered most-specific first)
CLAUSE_TYPE_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Disputes", re.compile(r"\b(?:disputes\s+clause|(?:any\s+)?disputes?\s+concerning\s+a\s+question\s+of\s+fact|contract\s+disputes\s+act|(?:claims?|disputes?)\s+arising\s+(?:under|from|out\s+of)\s+(?:or\s+relating\s+to\s+)?th(?:is|e)\s+contract|contracting\s+officer['’]?s?\s+(?:final\s+)?decision\s+(?:shall|is)\s+final|reduce\s+his/her\s+decision\s+to\s+writing|pending\s+final\s+resolution\s+of\s+(?:a|any)\s+request\s+for\s+relief)\b", re.I)),
    ("Non-Compete", re.compile(r"\b(?:non-?compet\w*|restrictive\s+covenant|covenant\s+not\s+to\s+(?:compete|solicit)|non-?solicit\w*|(?:shall|will|agrees?)\s+not[^.]{0,120}\bcompet(?:e|ing)\b|not\s+(?:directly\s+or\s+indirectly\s+)?engage\s+in\s+any\s+competing|konkurrenzverbot)\b", re.I)),
    ("Arbitration", re.compile(r"\b(?:agree\w*\s+to\s+arbitrat\w*|(?:settled|resolved|decided|determined|submitted)\s+(?:\w+\s+){0,3}(?:by|to)\s+(?:binding\s+)?arbitrat\w*|arbitration\s+(?:clause|agreement|provision)|american\s+arbitration|icc\s+rules|binding\s+arbitration|arbitrators?)\b", re.I)),
    ("Governing Law", re.compile(r"\b(?:governed\s+by\s+(?:the\s+)?laws?\s+of|choice\s+of\s+law|jurisdiction\s+and\s+venue|exclusive\s+jurisdiction|gerichtsstand)\b", re.I)),
    ("Changes", re.compile(r"\b(?:changes\s+clause|make\s+changes\s+within\s+the\s+general\s+scope|by\s+written\s+order[^.]{0,80}changes?|constructive\s+change)\b", re.I)),
    ("Default", re.compile(r"\b(?:default\s+clause|events?\s+of\s+default|terminat\w*(?:\s+\w+){0,4}\s+for\s+default|fails?\s+(?:in\s+any\s+respect\s+)?to\s+(?:make\s+delivery|perform\s+the\s+services|deliver|prosecute)|show[-\s]cause\s+notice|cure\s+notice)\b", re.I)),
    ("Termination For Convenience", re.compile(r"\b(?:reserves\s+the\s+right\s+to\s+terminate|for\s+its\s+sole\s+convenience|terminat\w*(?:\s+\w+){0,4}\s+(?:for\s+(?:the\s+)?convenience|without\s+cause|at\s+any\s+time)|kündigung|résiliation)\b", re.I)),
    ("Liquidated Damages", re.compile(r"\b(?:liquidated\s+damages|not\s+as\s+a\s+penalty|pre-?estimate\s+of\s+damages|konventionalstrafe|clause\s+pénale)\b", re.I)),
    ("Force Majeure", re.compile(r"\b(?:force\s+majeure|act\s+of\s+god|beyond\s+(?:the\s+)?reasonable\s+control|excusable\s+delay)\b", re.I)),
    ("Exclusivity", re.compile(r"\b(?:exclusivity|exclusive\s+(?:right|license|dealer|supplier|distributor|remedy)|sole\s+(?:supplier|distributor|provider|remedy)|purchase\s+exclusively)\b", re.I)),
    ("Anti-Assignment", re.compile(r"\b(?:assign(?:ment|able)?\b[^.]{0,80}\bwritten\s+consent|anti-?assignment|may\s+not\s+assign|novat\w*)\b", re.I)),
    ("Confidentiality", re.compile(r"\b(?:confidential(?:ity)?|non-?disclosure|proprietary\s+information|trade\s+secret)\b", re.I)),
    ("Change Of Control", re.compile(r"\b(?:change\s+(?:of|in)\s+control|acquisition\s+of\s+(?:substantially\s+all|voting))\b", re.I)),
    ("Cap On Liability", re.compile(r"\b(?:limitation\s+(?:of|on)\s+liability|in\s+no\s+event[^.]{0,80}\b(?:liable|liability)|aggregate\s+liability|(?:liab\w+|damages)[^.]{0,80}shall\s+not\s+exceed|shall\s+not\s+exceed[^.]{0,80}(?:liab\w+|damages)|(?:total|aggregate|maximum)\s+\w+(?:\(s\))?[^.]{0,60}shall\s+not\s+exceed|(?:no|not\s+be)\s+liab\w+[^.]{0,40}(?:indirect|special|consequential|incidental)|consequential\s+damages|haftungsbeschränkung|limited\s+to\s+the\s+(?:fees|amount|price))\b", re.I)),
    ("Uncapped Liability", re.compile(r"\b(?:nothing\s+in\s+this\s+agreement\s+shall\s+limit|uncapped|unlimited\s+liability|gross\s+negligence|willful\s+misconduct)\b", re.I)),
    ("Indemnification", re.compile(r"\b(?:indemnif\w*|hold\s+harmless|defend\s+and\s+indemnify|reimburse\w*\s+(?:counsel|attorney|legal)\s+fees)\b", re.I)),
    ("Best Efforts", re.compile(r"\b(?:best\s+efforts|commercially\s+reasonable\s+efforts|reasonable\s+best\s+efforts|good\s+faith\s+efforts)\b", re.I)),
    ("Warranty", re.compile(r"\b(?:makes?\s+no\s+warrant\w*|(?:express|implied|limited|full)\s+warrant\w*|warrants?\s+(?:that|to)\b|warranty\s+(?:of|for|against|period|clause|provision)|parts\s+and\s+labor\s+warranty|(?:this|the)\s+warranty\s+shall|merchantab\w*|fitness\s+for\s+a\s+particular\s+purpose)\b", re.I)),
    ("Payment Terms", re.compile(r"\b(?:payment\s+(?:within|shall\s+be\s+made|will\s+be\s+made)|(?:submit\w*|prepare\w*|verify\w*)\W+(?:\w+\W+){0,3}invoices?|net\s+\d+\s+days|progress\s+payments?|prompt\s+payment|schadenersatz|kaufpreis|vergütung)\b", re.I)),
)


# Vocabulary that marks a quotation as clause text even when no rule above names its type; such a quote stays unlabelled.
CLAUSE_SUBJECT_RE = re.compile(
    r"\b(?:arbitrat\w*|dispute\s+resolution|change\s+order|contract\s+price|invoice\w*|equitable\s+adjustment|merger|consolidation|"
    r"exclusiv\w*|warrant\w*|unforeseeable|as[-\s]is|shall\s+not\s+apply\s+to|prior\s+to\s+the\s+date\s+of\s+termination|"
    r"confidential\w*)\b",
    re.I,
)


FAR_CLAUSE_TYPES: dict[str, str] = {
    **dict.fromkeys(("52.249-1", "52.249-2", "52.249-3", "52.249-4", "52.249-5", "52.249-6"), "Termination For Convenience"),
    **dict.fromkeys(("52.249-8", "52.249-9", "52.249-10"), "Default"),
    "52.249-14": "Force Majeure",
    **{f"52.243-{n}": "Changes" for n in range(1, 8)},
    "252.243-7001": "Changes",
    "252.243-7002": "Changes",
    "52.233-1": "Disputes",
    "52.233-3": "Disputes",
    "252.233-7001": "Governing Law",
    "52.211-11": "Liquidated Damages",
    "52.211-12": "Liquidated Damages",
    **{f"52.246-{n}": "Warranty" for n in range(17, 21)},
    "52.232-1": "Payment Terms",
    "52.232-25": "Payment Terms",
}
FAR_CONTEXT_CHARS = 120
FAR_CITE_RE = re.compile(r"\b((?:52|252)\.\d{3}-\d{1,4})\b")

# Outcomes are read only from the dispositive part of a decision (see dispositive_text).
DISPOSITIVE_TAIL_FRACTION = 0.15
SHORT_TEXT_CHARS = 4000
DISPOSITIVE_HEADING_RE = re.compile(
    r"^[ \t]*(?:conclusions?|decisions?|orders?|ordered|disposition|judgment)[ \t]*[.:]?[ \t]*$", re.I | re.M
)

# A sustained appeal means the contractor won at least in part; a denied or dismissed one means the Board ruled against it.
APPEAL_RESULT_RE = re.compile(
    r"\b(?:the\s+)?(?:appeals?|claims?)\s+(?:is|are)\s+(?:hereby\s+)?(?P<result>sustained|denied|dismissed)"
    r"|\b(?:we|the\s+board)\s+(?P<verb>sustain|deny|dismiss)\s+the\s+appeal",
    re.I,
)
_APPEAL_RESULT_MODE = {"sustained": "award", "sustain": "award", "denied": "judgment", "deny": "judgment",
                       "dismissed": "judgment", "dismiss": "judgment"}

SETTLED_RE = re.compile(
    r"\b(?:parties|appeals?|cases?|matters?|disputes?|claims?|actions?)\b[^.]{0,60}?\b(?:has|have|had|was|were|is|are|been)\s+"
    r"(?:fully\s+)?settled\b(?!\s+(?:law|principle|rule|doctrine|precedent|authority|that|beyond))"
    r"|\bstipulat\w*\s+(?:of\s+)?dismissal\b"
    r"|\bdismiss\w*\b[^.]{0,100}?\bsettle(?:d|ment)\b|\bsettle(?:d|ment)\b[^.]{0,100}?\bdismiss",
    re.I,
)

OUTCOME_RULES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("award", re.compile(r"\b(?:entitled\s+to\s+recover|arbitral\s+award|board\s+awards?|(?:is|are)\s+awarded)\b", re.I)),
    ("withdrawn", re.compile(
        r"\b(?:appeal|motion|claim)\s+(?:is|was|has\s+been)\s+(?:hereby\s+)?(?:withdrawn|voluntarily\s+dismissed)\b"
        r"|\bwithdr[ae]w\s+(?:its|the|his|her|their)\s+appeal\b|\bvoluntarily\s+dismissed\b",
        re.I)),
    ("judgment", re.compile(
        r"\b(?:affirmed|reversed|remanded|summary\s+judgment|judgment\s+(?:is\s+)?(?:entered|for)|motion\s+to\s+dismiss|"
        r"gutgeheissen|abgewiesen)\b",
        re.I)),
)

_AMOUNT_NUMBER = r"\d+(?:\.\d{1,2})?\s*(?:million|billion|thousand)|\d{1,3}(?:[,'’]\d{3})+(?:\.\d{1,2})?|\d{4,}(?:\.\d{1,2})?"
AMOUNT_RE = re.compile(
    rf"(?P<pre>US\$|USD|\$|£|GBP|€|EUR|CHF|SFr\.|Fr\.)\s?(?P<amount>{_AMOUNT_NUMBER})"
    rf"|(?P<amount_post>{_AMOUNT_NUMBER})\s?(?P<post>USD|GBP|EUR|CHF)\b",
    re.I,
)
_CURRENCY_BY_MARK = {"us$": "USD", "usd": "USD", "$": "USD", "£": "GBP", "gbp": "GBP", "€": "EUR", "eur": "EUR",
                     "chf": "CHF", "sfr.": "CHF", "fr.": "CHF"}
_AMOUNT_SCALE = {"thousand": 1e3, "million": 1e6, "billion": 1e9}


@dataclass(frozen=True, slots=True)
class ExtractedClause:
    clause_type: str | None
    quote: str
    start: int
    end: int
    role: str = "primary"
    confidence: float = 0.85


def _far_clause_type(text: str) -> str | None:
    return next((FAR_CLAUSE_TYPES[c] for c in FAR_CITE_RE.findall(text) if c in FAR_CLAUSE_TYPES), None)


def classify_quote(quote: str, context: str = "") -> str | None:
    if label := _far_clause_type(quote) or _far_clause_type(context[-FAR_CONTEXT_CHARS:]):
        return label
    return next((label for label, pat in CLAUSE_TYPE_RULES if pat.search(quote)), None)


def _mark_role(text: str, m: re.Match[str], inside_quote: bool) -> str | None:
    """Whether a quotation mark opens or closes a quotation; a closing mark is never read as an opener."""
    mark = m.group()
    if mark in ("“", "``"):
        return "open"
    if mark in ("”", "''"):
        return "close"
    prev = text[m.start() - 1] if m.start() else " "
    nxt = text[m.end()] if m.end() < len(text) else " "
    can_open = not nxt.isspace() and (prev.isspace() or prev in _OPENING_PREV)
    can_close = not prev.isspace() and (nxt.isspace() or nxt in _CLOSING_NEXT)
    if inside_quote and can_close:
        return "close"
    return "open" if can_open else None


def quoted_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of the text between each opening mark and its own closing mark.

    Handles curly pairs, straight pairs and typewriter pairs (``...'' or "...''). Parity is tracked across the document: a
    mark that can only close never opens a quotation, and an opening mark met while one is still open restarts it. A
    quotation is dropped when it crosses a paragraph break or grows beyond MAX_QUOTE_CHARS without a closer.
    """
    spans: list[tuple[int, int]] = []
    open_end: int | None = None
    for m in _QUOTE_MARK_RE.finditer(text):
        if open_end is not None and (
            m.start() - open_end > MAX_QUOTE_CHARS or _PARAGRAPH_BREAK_RE.search(text, open_end, m.start())
        ):
            open_end = None
        role = _mark_role(text, m, open_end is not None)
        if role == "open":
            open_end = m.end()
        elif role == "close" and open_end is not None:
            spans.append((open_end, m.start()))
            open_end = None
    return spans


def blockquote_spans(text: str) -> list[tuple[int, int]]:
    """(start, end) of indented blocks that follow a line ending in a colon (contract language set off from the prose)."""
    spans: list[tuple[int, int]] = []
    for intro in _BLOCK_INTRO_RE.finditer(text):
        cursor = intro.end()
        first = text[cursor:text.find("\n", cursor) if text.find("\n", cursor) != -1 else len(text)]
        start = cursor + len(first) - len(first.lstrip())
        end = None
        while cursor < len(text):
            nl = text.find("\n", cursor)
            line_end = len(text) if nl == -1 else nl
            line = text[cursor:line_end]
            if _INDENTED_LINE_RE.match(line):
                end = cursor + len(line.rstrip())
            elif line.strip():
                break
            cursor = line_end + 1
        if end is not None:
            spans.append((start, end))
    return spans


def span_residue_reason(span_text: str) -> str | None:
    """Why a quoted span is not a clean contract clause, or None when it is clean.

    Pure text rule (no DB or I/O) so that stored evidence_text can be audited with the same rules. Reasons:
    footnote_bleed, trailing_page_number, citation_fragment, case_citation_parenthetical, statute_text.
    A span that shows any reason is rejected whole; spans are never trimmed, because offsets must stay byte-exact.
    """
    if not span_text or not span_text.strip():
        return None
    if _FOOTNOTE_BLEED_RE.search(span_text):
        return "footnote_bleed"
    if _TRAILING_PAGE_RE.search(span_text):
        return "trailing_page_number"
    if _CITATION_FRAGMENT_RE.search(span_text):
        return "citation_fragment"
    if _CASE_PARENTHETICAL_RE.search(span_text):
        return "case_citation_parenthetical"
    if _is_statute_text(span_text):
        return "statute_text"
    return None


def _is_clause_span(text: str, start: int, end: int, *, allow_paragraphs: bool = False) -> bool:
    raw = text[start:end]
    if not MIN_QUOTE_CHARS <= len(raw.strip()) <= MAX_QUOTE_CHARS or _LEADING_JUNK_RE.match(raw):
        return False
    if span_residue_reason(raw) is not None:
        return False
    words = raw.split()
    if len(words) < MIN_QUOTE_WORDS or raw.isupper() or sum(w[0].isupper() for w in words) > 0.8 * len(words):
        return False
    if not allow_paragraphs and _PARAGRAPH_BREAK_RE.search(raw):
        return False
    if NARRATIVE_RE.search(raw) or RECORD_CITE_RE.search(raw) or EVENT_DATE_RE.search(raw) or ORDER_TEXT_RE.search(raw) or "§" in raw:
        return False
    return not (CITATION_AFTER_RE.match(text[end:end + 90]) or CASE_CITE_RE.search(text[end:end + 100]))


def _sentence_tail(intro: str) -> str:
    """The part of the introducing text after its last sentence boundary."""
    cut = 0
    for m in _SENTENCE_END_RE.finditer(intro):
        words = intro[:m.start() + 1].split()
        if not words or words[-1].rstrip(".") not in _ABBREVIATIONS:
            cut = m.end()
    return intro[cut:]


def _has_contract_context(text: str, start: int, quote: str, *, block: bool = False) -> bool:
    """True when the sentence introducing the quotation names a contract document nearer to it than any speaker."""
    if not CONTRACT_LANGUAGE_RE.search(quote):
        return False
    intro = _sentence_tail(text[max(0, start - INTRO_WINDOW_CHARS):start])
    if STATUTE_RE.search(text[max(0, start - 2 * INTRO_WINDOW_CHARS):start]):
        return False
    if OTHER_CASE_INTRO_RE.search(intro) or CASE_CITE_RE.search(intro) or AUTHORITY_RE.search(intro) or _PARENTHETICAL_OPENER_RE.search(intro):
        return False
    if not block and (DOCUMENT_SPEAKER_RE.search(intro) or _QUOTE_MARK_RE.search(intro.rstrip("\"“'` \t\r\n")) or not INTRODUCER_RE.search(intro)):
        return False
    nearest = len(intro) - (BLOCK_INSTRUMENT_REACH if block else INLINE_INSTRUMENT_REACH)
    instrument = max((m.start() for m in INSTRUMENT_RE.finditer(intro) if m.start() >= nearest), default=-1)
    speaker = max((m.start() for m in SPEAKER_RE.finditer(intro)), default=-1)
    return instrument > speaker


def extract_verbatim_clauses(decision_text: str, *, max_per_dispute: int = 8) -> list[ExtractedClause]:
    """Extract byte-exact verbatim-quoted contract clauses from a court/board opinion.

    Candidates are quoted spans (paired by parity, see quoted_spans) and indented blockquotes (blockquote_spans);
    narrative, record cites and quotations of other opinions are rejected before the contract-context gate.
    """
    if not decision_text or len(decision_text) < 80:
        return []
    blocks = [(s, e) for s, e in blockquote_spans(decision_text) if _is_clause_span(decision_text, s, e, allow_paragraphs=True)]
    block_spans = set(blocks)
    quotes = []
    for s, e in quoted_spans(decision_text):
        e = s + len(decision_text[s:e].rstrip())
        if not any(bs < e and s < be for bs, be in blocks) and _is_clause_span(decision_text, s, e):
            quotes.append((s, e))
    found: list[ExtractedClause] = []
    seen_hashes: set[str] = set()
    for start, end in sorted(blocks + quotes):
        quote = decision_text[start:end]
        if not _has_contract_context(decision_text, start, quote, block=(start, end) in block_spans):
            continue
        context = decision_text[max(0, start - FAR_CONTEXT_CHARS):start]
        ctype = classify_quote(quote, context)
        if not ctype and not CLAUSE_SUBJECT_RE.search(f"{context}\n{quote}"):
            continue
        qh = text_hash(quote)
        if qh in seen_hashes:
            continue
        seen_hashes.add(qh)
        found.append(ExtractedClause(clause_type=ctype, quote=quote, start=start, end=end))
        if len(found) >= max_per_dispute:
            break
    return found


def dispositive_text(decision_text: str) -> str:
    """The part of a decision that states its disposition: from a CONCLUSION/DECISION/ORDER heading in the second
    half, or else the final DISPOSITIVE_TAIL_FRACTION of the text (whichever starts earlier). Short texts are kept whole."""
    n = len(decision_text)
    if n < SHORT_TEXT_CHARS:
        return decision_text
    start = int(n * (1 - DISPOSITIVE_TAIL_FRACTION))
    heading = DISPOSITIVE_HEADING_RE.search(decision_text, n // 2)
    return decision_text[min(start, heading.start()) if heading else start:]


def _outcome_mode(decision_text: str, zone: str) -> str:
    if SETTLED_RE.search(zone):
        return "settled"
    result = None
    for result in APPEAL_RESULT_RE.finditer(decision_text):
        pass
    if result is not None:
        return _APPEAL_RESULT_MODE[(result.group("result") or result.group("verb")).lower()]
    for label, pat in OUTCOME_RULES:
        if pat.search(zone):
            return label
    return "unknown"


def _amount_value(raw: str) -> float | None:
    raw = raw.lower().replace(",", "").replace("'", "").replace("’", "").strip()
    scale = next((s for word, s in _AMOUNT_SCALE.items() if word in raw), 1.0)
    try:
        return float(re.sub(r"[a-z\s]", "", raw)) * scale
    except ValueError:
        return None


def extract_outcome(decision_text: str) -> tuple[str, float | None, str, str | None]:
    """Return (mode, amount_or_None, amount_status, currency_or_None), reading only the dispositive part of the text."""
    zone = dispositive_text(decision_text)
    mode = _outcome_mode(decision_text, zone)
    for m in AMOUNT_RE.finditer(zone):
        val = _amount_value(m.group("amount") or m.group("amount_post"))
        if val is not None and 100.0 <= val <= 1e11:
            return mode, val, "disclosed", _CURRENCY_BY_MARK[(m.group("pre") or m.group("post")).lower()]
    return mode, None, "unknown", None


_CREATED_BY = "opinion_clauses:v2"


def _reconcile_stale(conn, dispute_id: int, contract_id: int | None, desired: set[tuple[int, str, int, int]]) -> dict[str, int]:
    """Drop what an earlier extractor pass wrote for this dispute that the current pass no longer emits.

    `desired` is {(clause position, role, evidence_start, evidence_end)} for every span the current extractor
    produced. Mining is otherwise append-only, so a tightened extractor would leave its old, now-rejected spans in
    the graph and in every pattern and denominator built from them.
    Only this extractor's own rows go: attributions with created_by=_CREATED_BY that are not re-emitted, then
    clause_instances past the last kept position that have no attribution and no analyst feedback, then the
    opinion_excerpt contract itself once it has no clauses and nothing else references it.
    """
    out = {"stale_attributions_removed": 0, "stale_clauses_removed": 0, "stale_contracts_removed": 0}
    if contract_id is None:
        return out
    rows = conn.execute(
        """SELECT a.id, ci.position, a.role, a.evidence_start, a.evidence_end
           FROM attribution a JOIN clause_instance ci ON ci.id = a.clause_instance_id
           WHERE a.dispute_id = %s AND ci.contract_id = %s AND a.created_by = %s""",
        (dispute_id, contract_id, _CREATED_BY),
    ).fetchall()
    stale = [r[0] for r in rows if (r[1], r[2], r[3], r[4]) not in desired]
    if stale:
        conn.execute("DELETE FROM attribution WHERE id = ANY(%s)", (stale,))
        out["stale_attributions_removed"] = len(stale)

    n_keep = len({d[0] for d in desired})
    ids = [r[0] for r in conn.execute(
        """SELECT ci.id FROM clause_instance ci
           WHERE ci.contract_id = %s AND ci.position >= %s
             AND NOT EXISTS (SELECT 1 FROM attribution a WHERE a.clause_instance_id = ci.id)
             AND NOT EXISTS (SELECT 1 FROM defect_feedback f WHERE f.clause_instance_id = ci.id)""",
        (contract_id, n_keep),
    ).fetchall()]
    if ids:
        conn.execute("DELETE FROM clause_pattern_member WHERE clause_instance_id = ANY(%s)", (ids,))
        conn.execute("DELETE FROM analogous_litigation_evidence WHERE clause_id = ANY(%s)", (ids,))
        conn.execute("DELETE FROM clause_instance WHERE id = ANY(%s)", (ids,))
        out["stale_clauses_removed"] = len(ids)

    if not desired and conn.execute(
        "SELECT 1 FROM clause_instance WHERE contract_id = %s LIMIT 1", (contract_id,)
    ).fetchone() is None:
        conn.execute("DELETE FROM dispute_contract WHERE dispute_id = %s AND contract_id = %s", (dispute_id, contract_id))
        try:
            with conn.transaction():
                conn.execute("DELETE FROM contract WHERE id = %s AND contract_origin = 'opinion_excerpt'", (contract_id,))
            out["stale_contracts_removed"] = 1
        except Exception:  # still referenced elsewhere: leave the clause-less contract rather than force it
            pass
    return out


def mine_disputes(conn, *, limit: int = 5000, max_per_dispute: int = 8) -> dict[str, int]:
    """Mine all disputes with decision_text and write idempotent provenance-verified links.

    Outcomes are written for every dispute whose text states one, whether or not it quotes a contract clause.
    """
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
        "pipeline:extract.opinion_clauses:v2",
        licence="Derived from public-domain / open-licence court & board decisions",
    )
    stats = {"disputes_scanned": len(rows), "disputes_with_quotes": 0, "clauses_extracted": 0, "attributions_written": 0,
             "disputes_with_outcomes": 0, "outcomes_written": 0,
             "stale_attributions_removed": 0, "stale_clauses_removed": 0, "stale_contracts_removed": 0}

    for did, forum, docket, filed_date, term_date, text in rows:
        extracted = extract_verbatim_clauses(text, max_per_dispute=max_per_dispute)
        if not extracted:
            old = conn.execute(
                "SELECT id FROM contract WHERE source_id = %s AND external_id = %s",
                (sid, f"opinion-excerpt:{forum}:{docket}"),
            ).fetchone()
            for k, v in _reconcile_stale(conn, did, old[0] if old else None, set()).items():
                stats[k] += v
        if extracted:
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
                {"position": i, "heading": f"Quoted {ex.clause_type or 'clause'}", "text": ex.quote,
                 "start": ex.start, "end": ex.end, "clause_type": ex.clause_type}
                for i, ex in enumerate(extracted)
            ]
            upsert_clauses(conn, cid, clause_dicts)
            stats["clauses_extracted"] += len(clause_dicts)

            ci_rows = dict(
                conn.execute("SELECT position, id FROM clause_instance WHERE contract_id = %s", (cid,)).fetchall()
            )
            desired = {(i, ex.role, ex.start, ex.end) for i, ex in enumerate(extracted)}
            for k, v in _reconcile_stale(conn, did, cid, desired).items():
                stats[k] += v
            for i, ex in enumerate(extracted):
                ci_id = ci_rows[i]
                cur = conn.execute(
                    """INSERT INTO attribution
                       (dispute_id, clause_instance_id, role, judge_type, evidence_grade,
                        evidence_text, evidence_start, evidence_end, confidence, created_by, status)
                       VALUES (%s,%s,%s,'court','court_finding',%s,%s,%s,%s,%s,'approved')
                       ON CONFLICT (dispute_id, clause_instance_id, role, created_by, COALESCE(evidence_start, -1), COALESCE(evidence_end, -1))
                       DO NOTHING""",
                    (did, ci_id, ex.role, ex.quote, ex.start, ex.end, ex.confidence, _CREATED_BY),
                )
                stats["attributions_written"] += cur.rowcount

        mode, amt, amt_status, currency = extract_outcome(text)
        if mode != "unknown" or amt is not None:
            stats["disputes_with_outcomes"] += 1
            cur = conn.execute(
                """INSERT INTO outcome (dispute_id, mode, amount, amount_status, currency, basis)
                   VALUES (%s,%s,%s,%s,%s,'awarded')
                   ON CONFLICT (dispute_id, basis) DO UPDATE SET
                     mode = EXCLUDED.mode,
                     amount = COALESCE(EXCLUDED.amount, outcome.amount),
                     amount_status = CASE WHEN EXCLUDED.amount IS NOT NULL THEN 'disclosed' ELSE outcome.amount_status END,
                     currency = CASE WHEN EXCLUDED.amount IS NOT NULL THEN EXCLUDED.currency ELSE outcome.currency END""",
                (did, mode, amt, amt_status, currency),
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
