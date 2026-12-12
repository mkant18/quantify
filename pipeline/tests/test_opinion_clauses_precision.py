"""Precision-first behaviour of the opinion-clause extractor: quote pairing, narrative rejection, outcomes, currencies."""
from __future__ import annotations

import pytest

from pipeline.extract.opinion_clauses import (
    _is_clause_span,
    blockquote_spans,
    classify_quote,
    dispositive_text,
    extract_outcome,
    extract_verbatim_clauses,
    quoted_spans,
    span_residue_reason,
)

BT = chr(96)


def _quotes(text: str) -> list[str]:
    return [c.quote for c in extract_verbatim_clauses(text)]


# (text copied from the raw ASBCA / CBCA / CourtListener decisions, expected clause type, fragment of the quote)
REAL_CLAUSE_QUOTES = [
    (
        "Although the Agreement states that\nthe Egyptian Defendants must “indemnify [Loomis] and hold\n"
        "it harmless against loss, damages, and expense, including\nattorneys’ fees,” the court did not rule.",
        "Indemnification", "indemnify [Loomis]",
    ),
    (
        "4 The Warranty of Construction Clause stated in subparagraph (b) that “[t]his warranty \nshall continue for a "
        "period of 1 year from the date of final acceptance of the \nwork. If the Government takes possession of any "
        "part of the work before final \nacceptance, this warranty shall continue for a period of 1 year.”",
        "Warranty", "[t]his warranty",
    ),
    (
        "the contract specifically bars the contracting officer's \nrepresentative from taking such action, and provides "
        "that \"the Contracting Officer shall \nhave the right to designate a contracting officers \nrepresentative (COR) "
        ".... COR may \nnot approve any work that would add cost to the original contract price or change the \nterms "
        "of the contract.\"",
        None, "COR may",
    ),
    (
        "Regulation Supplement (DFARS) 252.233-7001, CHOICE OF LAW (OVERSEAS) \n(JUNE 1997), which explained that the "
        "“contract shall be construed and interpreted in \naccordance with the substantive laws of the United "
        "States of America” for all purposes.",
        "Governing Law", "contract shall be construed",
    ),
    (
        "4. The lease contained a Disputes clause: \"All disputes, including matters \nrelating to eviction, arising out "
        "of or in connection with this Agreement shall be \ngoverned by the laws of the State of New York and shall "
        "be brought in the New York \nSupreme Court for Albany County\"",
        "Governing Law", "All disputes",
    ),
    (
        "The lease agreement provided that the “Landlord shall not be liable for any damage or injury of or to the\n"
        "Tenant or the Tenant’s family . . . and Tenant hereby agrees to\nindemnify, defend and hold Landlord "
        "harmless from any and all claims or assertions of every kind and nature.”",
        "Indemnification", "Landlord shall not be liable",
    ),
    (
        "In this regard, FAR 52.212-4(f) states that the contractor “shall be liable for default \nunless "
        "nonperformance is caused by an occurrence beyond the reasonable control of the \nContractor and without its "
        "fault or negligence. . . .”",
        "Force Majeure", "shall be liable for default",
    ),
    (
        "the clause which states, in relevant\r\npart, that “all disputes arising under or\r\nrelating to this contract shall be resolved under this clause.”",
        "Disputes", "all disputes arising under",
    ),
    (
        "Acquisition Regulation (FAR) \n52.211-12, LIQUIDATED DAMAGES – CONSTRUCTION (SEP 2000), which \nstated, in "
        "part, “(a) [i]f the Contractor fails to complete the work within the time \nspecified in the contract, the "
        "Contractor shall pay liquidated damages to the \nGovernment in the amount of $860 for each calendar day of "
        "delay”",
        "Liquidated Damages", "(a) [i]f the Contractor fails",
    ),
    (
        "We conclude that the total fee paid to ATS is limited by the \npart of the clause which states, “Total "
        "fee(s) paid to the Contractor shall not exceed the \nfee amount(s) set forth in this contract.”",
        "Cap On Liability", "Total fee(s) paid",
    ),
    (
        "FAR 52.243-4, Changes, states in \nrelevant part that the CO \"may, at any time, without notice to the "
        "sureties, if any, by \nwritten order designated or indicated to be a change order, make changes in the work "
        "\nwithin the general scope of the contract\"",
        "Changes", "may, at any time",
    ),
]


@pytest.mark.parametrize(("text", "clause_type", "fragment"), REAL_CLAUSE_QUOTES)
def test_real_contract_quotes_are_extracted_byte_exact(text, clause_type, fragment):
    found = extract_verbatim_clauses(text)
    assert len(found) == 1
    assert found[0].clause_type == clause_type
    assert fragment in found[0].quote
    assert text[found[0].start:found[0].end] == found[0].quote


def test_typewriter_pairs_are_paired_with_their_own_closer():
    text = (
        f"Section 5 of the agreement provides: {BT}{BT}The Contractor shall indemnify the Government and hold it "
        "harmless from any and all claims arising out of performance.'' The lease also provided that "
        "\"Tenant shall indemnify Landlord and hold Landlord harmless from every claim arising from the premises.''"
    )
    quotes = _quotes(text)
    assert len(quotes) == 2
    assert quotes[0].startswith("The Contractor shall indemnify")
    assert quotes[0].endswith("arising out of performance.")
    assert quotes[1].startswith("Tenant shall indemnify")


def test_closing_mark_is_never_an_opener():
    text = 'The Board said "excusable" and later wrote that the clause "was waived", but the Contractor shall pay "damages".'
    assert quoted_spans(text) == [
        (text.index("excusable"), text.index("excusable") + len("excusable")),
        (text.index("was waived"), text.index("was waived") + len("was waived")),
        (text.index("damages"), text.index("damages") + len("damages")),
    ]


def test_text_between_two_separate_quotations_is_not_a_clause():
    text = (
        'The appellant described the delay as "excusable" under the contract provision and described the '
        "government's cure notice and its demand for payment under the agreement as \"unfair\" in its claim."
    )
    assert extract_verbatim_clauses(text) == []


def test_record_cite_span_is_rejected():
    text = (
        'Section 4 of the contract provides "the Contractor shall deliver the item" (R4, tab 1 at 15) and the Board '
        'then held "the delivery schedule shall govern (R4, tab 2 at 7) as agreed by the parties to the contract".'
    )
    assert extract_verbatim_clauses(text) == []


@pytest.mark.parametrize("inner", [
    ", and the Contractor shall also reimburse every expense of the Government under the agreement",
    " the Contractor shall also reimburse every expense of the Government under the agreement as provided",
    ") the Contractor shall also reimburse every expense of the Government under the agreement as agreed",
])
def test_span_starting_with_punctuation_or_space_is_rejected(inner):
    assert _is_clause_span(inner, 0, len(inner)) is False


def test_paragraph_break_inside_quotation_discards_it():
    text = 'Section 2 of the agreement provides "the Contractor shall pay all sums due\n\nunder this agreement when invoiced" in full.'
    assert quoted_spans(text) == []


def test_narrative_and_case_quotations_are_rejected():
    court = (
        'The policy provides coverage only where "the occurrence took place during the policy period and that the '
        'injury is covered by the policy." Taylor v. Bar Plan Mut. Ins. Co., 457 S.W.3d 340, 344 (Mo. banc 2015).'
    )
    dated = (
        'The Settlement Agreement is "voidable" because the government "knowingly made false representations in its '
        'May 5, 2015 termination for default letter [which] induc[ed] S&P to sign" the agreement.'
    )
    assert extract_verbatim_clauses(court) == []
    assert extract_verbatim_clauses(dated) == []


def test_statute_blockquote_is_rejected():
    text = (
        "Tennessee Code Annotated section 48-240-102 provides, in pertinent part, as follows:\n\n"
        "        (a) Fiduciary Duty of Members of Member-Managed LLC. Except\n"
        "        as provided in the articles or operating agreement, every member of a\n"
        "        member-managed LLC must account to the LLC for any benefit.\n"
    )
    assert extract_verbatim_clauses(text) == []


def test_indented_blockquote_is_extracted():
    text = (
        "the contract's forum\nselection clause, which states:\n\n"
        "      This Agreement will be governed by and construed\n"
        "      in accordance with the laws of the State of Delaware,\n"
        "      USA. Jurisdiction and venue of any dispute shall lie\n"
        "      exclusively in the courts of Delaware.\n\n"
        "The court agreed."
    )
    assert len(blockquote_spans(text)) == 1
    found = extract_verbatim_clauses(text)
    assert [c.clause_type for c in found] == ["Governing Law"]
    assert found[0].quote.startswith("This Agreement will be governed")
    assert found[0].quote.endswith("courts of Delaware.")
    assert text[found[0].start:found[0].end] == found[0].quote


def test_far_cite_maps_to_canonical_type():
    text = (
        'The contract incorporated FAR 52.249-2 which provides: "The Government may terminate performance of work '
        "under this contract in whole or in part if the Contracting Officer determines that a termination is in the "
        "Government's interest.\""
    )
    assert [c.clause_type for c in extract_verbatim_clauses(text)] == ["Termination For Convenience"]
    assert classify_quote("The Contractor shall stop work on receipt.", "FAR 52.243-1") == "Changes"
    assert classify_quote("Disputes shall be resolved by the contracting officer.", "FAR 52.233-1") == "Disputes"
    assert classify_quote("The government may terminate for default if the contractor fails to make delivery.") == "Default"


def test_max_per_dispute_defaults_to_eight():
    clause = 'Section {n} of the agreement provides: "The Contractor shall indemnify the Government number {n} and hold it harmless from claims."\n'
    text = "".join(clause.format(n=i) for i in range(12))
    assert len(extract_verbatim_clauses(text)) == 8
    assert len(extract_verbatim_clauses(text, max_per_dispute=3)) == 3


def test_well_settled_is_not_a_settlement():
    text = "It is well-settled that a contractor must give notice. The appeal is denied."
    assert extract_outcome(text)[0] == "judgment"
    assert extract_outcome("The rule is well settled law in this Circuit. Judgment affirmed.")[0] == "judgment"
    assert extract_outcome("The parties have settled the appeal and a stipulated dismissal was filed.")[0] == "settled"


def test_sustained_is_contractor_win_and_denied_is_not():
    assert extract_outcome("For the reasons stated, the appeal is sustained.")[0] == "award"
    assert extract_outcome("The appeal is sustained in part and denied in part.")[0] == "award"
    assert extract_outcome("The appeal is denied.")[0] == "judgment"
    assert extract_outcome("We sustain the appeal and remand to the parties for quantum.")[0] == "award"


def test_outcome_is_read_from_dispositive_section_only():
    body = "The parties had a well-settled dispute. " + "The Board reviewed the record. " * 400
    text = body + "\nCONCLUSION\nThe appeal is denied.\n"
    zone = dispositive_text(text)
    assert "CONCLUSION" in zone and "well-settled" not in zone and len(zone) < len(text) // 2
    assert extract_outcome(text)[0] == "judgment"
    early = "The appeal was settled in 2010 by the predecessor. " + "Analysis continues here. " * 400 + "The appeal is denied."
    assert extract_outcome(early)[0] == "judgment"


@pytest.mark.parametrize(("text", "amount", "currency"), [
    ("The Board awards $1,250,000.50 to the contractor.", 1250000.50, "USD"),
    ("The claim is allowed in the amount of £12,500.", 12500.0, "GBP"),
    ("The tribunal ordered payment of CHF 45'000.50 plus interest.", 45000.50, "CHF"),
    ("Das Gericht sprach Fr. 1’200 zu.", 1200.0, "CHF"),
    ("The award is EUR 3,400,000 in damages.", 3400000.0, "EUR"),
    ("Damages of €1.5 million were awarded.", 1500000.0, "EUR"),
    ("Total of 98,000 USD payable on demand.", 98000.0, "USD"),
])
def test_amounts_carry_their_currency(text, amount, currency):
    mode, amt, status, cur = extract_outcome(text)
    assert (amt, cur) == (amount, currency)
    assert status == ("disclosed" if amount is not None else "unknown")


def test_outcome_without_any_quoted_clause_is_still_reported():
    text = "The appeal is sustained and the Board awards $48,000 to appellant for the delay costs. " * 3
    assert extract_verbatim_clauses(text) == []
    assert extract_outcome(text) == ("award", 48000.0, "disclosed", "USD")


DISPUTES_TEXT = (
    "any dispute concerning a question of fact arising under or related to this Contract which is not disposed of by "
    "agreement shall be decided by the Contracting Officer, who shall reduce the decision to writing, and shall be final "
    "unless the Contractor appeals; liquidated damages continue to accrue pending appeal"
)


WEAK_MATCH_QUOTES = [
    ("promptly notify the Contracting Officer of all matters relating to taxes or duties that reasonably may be expected to result in an increase in the contract price.", "FAR 52.229-6(j) requires the contractor to"),
    ("The words Insured Contract, whenever used in this Policy, shall mean any written or oral contract or agreement entered into by the Insured.", "The Policies define Insured Contract as follows:"),
    ("It is agreed this policy shall not apply to any claim of liability for property damage caused by the subsidence of land.", "The subsidence of earth exclusion reads:"),
    ("In no event shall the owners of all or a portion of the Residential Land be entitled to act or enforce their rights other than through the Designated Representative.", "relies on section 13.2 of the Agreement:"),
    ("In respect of the perils hereby insured against, this Policy is subject to the same warranties, terms and conditions as are contained in the Primary Policy.", "the Incorporating Clause, which provides:"),
    ("All royalties shall be determined and paid to Owners after deducting the following costs, which shall not exceed the Marketing Costs of Producer.", "Section 7(b) of the Agreement provides as follows:"),
    ("Builder will provide to Developer complete and accurate information related to the contract amount and draw status to verify the amounts due.", "Paragraph 11 of the contract provides:"),
    ("The Trustees shall devise a policy to govern the settlement of claims against a Hospital for Coverage Losses.", "section 6.21 of that agreement, which states in relevant part:"),
]


@pytest.mark.parametrize(("quote", "context"), WEAK_MATCH_QUOTES)
def test_weak_matches_abstain_instead_of_guessing_a_label(quote, context):
    assert classify_quote(quote, context) is None


def test_payment_subparagraph_is_not_labelled_from_a_nearby_termination_mention():
    quote = "Payment shall be made for items accepted by the Government that have been delivered to the destinations set forth in the contract."
    assert classify_quote(quote, "terminations for convenience. The FAR 52.212-4 payments subparagraph states that") == "Payment Terms"


@pytest.mark.parametrize(
    ("quote", "context", "expected"),
    [
        (DISPUTES_TEXT, "", "Disputes"),
        (
            "3.05 Restrictive Covenant: Upon termination of this Agreement EMPLOYEE agrees that he will not, for two years, "
            "engage in the practice of medicine within 25 miles; the parties agree that liquidated damages of $5,000 apply.",
            "", "Non-Compete",
        ),
        (
            "(e) Failure to agree to any adjustment shall be a dispute under the Disputes clause, and the Contractor shall "
            "proceed with the work as changed.",
            "The contract contained FAR 52.243-1, CHANGES-FIXED-PRICE (AUG 1987), which stated in relevant part: ", "Changes",
        ),
        (
            "Diversified could not assign or delegate its General Agency rights hereunder without the written consent of CRM, "
            "and shall keep all information confidential.",
            "The Agreement kept all information confidential. ", "Anti-Assignment",
        ),
    ],
)
def test_label_comes_from_the_quotes_own_most_specific_rule(quote, context, expected):
    assert classify_quote(quote, context) == expected


@pytest.mark.parametrize(
    "text",
    [
        'The model clause in the AAA guide reads: "Any controversy arising out of or relating to this contract shall be settled by arbitration."',
        'Colorado\'s stacking statute, section 10-4-609, provides that "Any policy shall be construed so that coverage shall not be reduced by the insurer."',
        'In Winstar, for example, a Supervisory Assistance Agreement provided: "This Agreement constitutes the entire agreement between the parties."',
        'The plaintiff argues that the contract provides that "the Contractor shall be paid for all work performed under this agreement."',
        'On rehearing the court amended its opinion to state that "the judgment is AFFIRMED in part and REMANDED in part with instructions."',
        'The relevant rule, 48 C.F.R. § 49.603, states that "the contracting officer shall issue a notice of termination to the contractor."',
    ],
)
def test_authority_other_case_and_party_assertions_are_not_contract_quotes(text):
    assert extract_verbatim_clauses(text) == []


# Residue inside a stored span: each reason has a positive case and a near-miss that must stay clean.
RESIDUE_POSITIVE = [
    # (a) footnote text glued into a quoted clause after a sentence end or line break
    ("footnote_bleed", "The Executive shall not compete for one year within the territory.\n        13 Unjust enrichment is an equitable remedy sounding in quasi-contract, and its elements are pleaded."),
    ("footnote_bleed", "The Seller shall keep the records for seven years. 1 Texas Classic Homes LP is erroneously identified in the contract as the builder."),
    ("footnote_bleed", "The Executive shall not solicit the Customers during the term\n\n        1\n        Dr. Anapoell styles this case as a class action, but as the district court held."),
    # (b) a page number at the end of the span
    ("trailing_page_number", "The Contractor shall maintain the work area in a clean condition at all times.\n                                    14"),
    ("trailing_page_number", "The Buyer shall take delivery of the goods at the Seller's plant under the terms of this agreement. 17"),
    # (c) citation text inside the span
    ("citation_fragment", "The Buyer shall pay the fee within thirty days of invoice. Id. at 2255."),
    ("citation_fragment", "The Seller shall deliver the goods as ordered. See id. at 31 and J.A. 898 for the terms."),
    # (d) statutory or constitutional source wording with no contract party named
    ("statute_text", "Be it enacted by the Legislature of the State of Louisiana, that Constitution of Louisiana art. 14 §14(n) provides that every employee be paid each month."),
    ("statute_text", "Act No. 32 of 1932, Section 4, provides that every employer of labor shall pay wages in full each month."),
    # legislative text quoted in a tax case: structural cues only, two or more, no contract party
    ("statute_text", "Eor a period of sixty (60) days from the date of promulgation of the result of any election held under the provisions of' this section any person in interest shall have the right to contest the legality of such election, the bond issue provided for, or the tax authorized, for any cause; after which time no one shall have any cause or right of action to contest the regularity, formality, or legality of said election"),
    ("statute_text", "For the purpose of ascertaining the tax hereby imposed, capital stock having no nominal or par value shall be deemed to have such value as is fixed therefor by the said corporation or by the Secretary of State from the information contained in the report filed by said corporation, as herein provided for, and from any other information obtained by the Secretary of State; but in no event shall the value of such stock"),
    # (e) the court quoting another case or citing an authority inside the quotation
    ("case_citation_parenthetical", "the Tenant shall keep the premises in good repair at all times (quoting David v. Abergel, 123 F.3d 45, 50)."),
    ("case_citation_parenthetical", "the Tenant shall keep the premises clean and pay all rent when due (internal quotation marks omitted)."),
]

RESIDUE_NEAR_MISS = [
    # numbers inside a genuine clause
    "The Contractor shall pay $1,000,000 within thirty (30) days after Section 14.2 becomes effective and shall notify the Buyer in writing under Section 5.",
    "The Seller shall deliver the goods to the Buyer at a price of $1,000,000 and shall comply with the obligations set out in Article 14",
    "The Seller shall maintain valid insurance coverage for the full term of the contract.",
    # statute wording that names a contract party is a clause, not a code section
    "The Buyer shall comply with 41 U.S.C. chapter 71 and pay the Seller within thirty (30) days of invoice.",
    # the word Act without a statutory citation cue
    "Under the Act the Seller may terminate this Agreement upon thirty days written notice to the Buyer.",
    # parenthetical that is an ordinary clause qualifier
    "the Tenant shall pay rent of $500 (five hundred dollars) monthly under this Lease and keep the premises clean.",
    # structural statute-like cues that sit inside a genuine contract clause naming its parties
    "The Seller shall pay the fee under this section of the Agreement, and the fee shall be deemed earned when the Buyer accepts the goods.",
    "The Buyer shall pay the tax hereby imposed on the Premises.",
    # a numbered sub-clause inside a clause does not open with a footnote; its sentence starts with a party word
    "The Seller shall deliver the goods on time.\n        2 Buyer shall inspect the goods within ten days of delivery and notify the Seller.",
    "(2) Buyer shall pay the Seller within thirty (30) days of invoice, and the Seller shall deliver the goods on time.",
]


@pytest.mark.parametrize(("reason", "span"), RESIDUE_POSITIVE)
def test_residue_span_is_flagged_with_its_reason(reason, span):
    assert span_residue_reason(span) == reason


@pytest.mark.parametrize("span", RESIDUE_NEAR_MISS)
def test_clean_clause_with_numbers_or_citation_like_words_is_not_flagged(span):
    assert span_residue_reason(span) is None


def test_residue_check_is_pure_and_empty_input_is_clean():
    assert span_residue_reason("") is None
    assert span_residue_reason("   \n  ") is None


def test_contaminated_quotes_are_rejected_and_clean_clause_is_kept():
    clean = (
        'Section 5 of the agreement provides: "The Contractor shall indemnify the Government and hold it harmless '
        'from any and all claims arising out of performance."'
    )
    contaminated = (
        'Section 9 of the agreement provides: "The Contractor shall pay liquidated damages of $500 for each day of '
        "delay in completing the work.\n        13 Unjust enrichment is an equitable remedy sounding in "
        'quasi-contract, and its elements are pleaded here."'
    )
    text = f"{clean}\n\n{contaminated}\n"
    contaminated_quote = contaminated[contaminated.index('"') + 1:-1]
    assert span_residue_reason(contaminated_quote) == "footnote_bleed"
    found = extract_verbatim_clauses(text)
    assert [c.quote for c in found] == [
        "The Contractor shall indemnify the Government and hold it harmless from any and all claims arising out of performance."
    ]
    assert text[found[0].start:found[0].end] == found[0].quote


def test_blockquote_ending_in_a_page_footer_is_rejected():
    text = (
        "the contract's forum\nselection clause, which states:\n\n"
        "      This Agreement will be governed by and construed\n"
        "      in accordance with the laws of the State of Delaware,\n"
        "      USA. Jurisdiction and venue of any dispute shall lie\n"
        "      exclusively in the courts of Delaware.\n"
        "      14\n\n"
        "The court agreed."
    )
    assert len(blockquote_spans(text)) == 1
    assert extract_verbatim_clauses(text) == []
