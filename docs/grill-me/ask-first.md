# Ask first: the ranked interview list

Written 2026-12-01 by the orchestrating session from the domain files' Top 3 lists, recommended defaults and the red-team summary. There are 25 questions, ordered so that every question comes after the ones it depends on. Within that constraint, the ones whose answer changes the most of the build come first.

Note: `question-bank.md` sometimes keeps a different id as the full entry for a cluster (for example QR.7 appears as a stub merged into Q2.3). Follow the stub to the full text. The question asked is the one written here.

How to use: ask in this order, one at a time, stating the recommended default and why. Full text, evidence and the merged duplicates for each id are in `question-bank.md`. Before the interview, run the "Research first" tasks in `answerable-by-research.md`. The landscape-research synthesis (`docs/research/00-synthesis.md`) arrived while this list was being written. Its findings are folded into items 4, 5, 12 and 25. Several defaults below assume their likely outcome, and each of those says so.

**Two conflicts between domains are resolved here.** Michael can overturn either.
1. *What the public-data demo may claim.* Domain 3 says never show a rate (Q3.3), domain 7 says only compare within one source (Q7.4) and proposes a rate by time horizon (Q7.1), and the red team says descriptive only (QR.10). The resolution: **no absolute rates from public data**. Item 4 asks this once.
2. *Where the flag shows.* Domain 1 recommends a pre-negotiation report (Q1.2), domain 2 a pasted-clause web page (Q2.5), and domain 9 a thin Word add-in (Q9.1). The resolution: **a web page for the first demo, the add-in later**. Items 14 and 15.

## Changes after phase 1 research (2026-12-01)
Source: `docs/research/08-*.md` and the addendum in `docs/research/00-synthesis.md`. No item was reordered.
- **Item 3:** default D stands, still provisional. A hand-picked sample (13 of 15 opinions usable) suggests clause-level pairs are workable, but the reachable total was not measured and none of the 15 opinions reproduced the full contract.
- **Item 4:** default A is hardened. No study gives the share of contracts that end in dispute, so public data cannot support an absolute rate.
- **Item 5:** CourtListener wording corrected. Its bulk opinions carry a Public Domain Mark; only the API needs a commercial agreement. The Stanford corpus is non-commercial (benchmark only). CanLII terms could not be read and the Caseway suit settled with no precedent, so treat it as out.
- **Item 20:** default C is supported. None of the primary rule texts reached mentions anonymisation, so cross-client use is unsettled. FLSC 3.3-2 is the strictest.
- **Items 21 to 25:** no change.

---

## Block A: who the demo is for and what it may claim

### 1. Q2.1: Who is the first demo audience, and what single belief must they hold afterwards?
- Why it's on the list: it is the root decision. Data, jurisdiction, surface and honesty limits all follow from who must be persuaded of what.
- Options: A) A firm's innovation/KM head (credible on method, gates pilots, doesn't buy). B) A managing or practice-group partner (budget, little patience for statistics). C) Investors or advisers (easy to reach, but they pull toward market claims).
- Recommended default: A, with the belief "our own history could produce flags like this, and they're honest about uncertainty", because innovation heads run pilots and judge method.
- Depends on: none.
- Covers: Q2.2 (follow-up: what test counts as success).

### 2. Q11.2: Where does the target audience practise, and must the demo match their governing law?
- Why it's on the list: it decides US versus Canadian versus UK data. Only Michael knows the answer, and it reorders the data work.
- Options: A) Match the audience's law (persuasive, may force thin data). B) Use US data and say plainly it demonstrates the method, with firm data to follow (easy, but needs a translation step). C) Two mini-slices, US and local (shows portability, doubles the labelling).
- Recommended default: B, unless research shows the audience's jurisdiction has enough linkable public disputes. An honest method demo beats a thin local one.
- Depends on: Q2.1.

### 3. QR.7: What does the first demo actually show, given public data rarely links a contract to the clause that caused its dispute? (also covers Q2.3)
- Why it's on the list: it decides most of the build. It sets the data pipeline, the labelling effort and whether any statistic can be shown. This is the overview's biggest gap.
- Options: A) A clearly labelled synthetic graph with realistic numbers (fast, proves nothing about data). B) A hand-labelled set of real public disputes, each with the contract clause and the court's stated reasoning (real, small, no meaningful statistics). C) A pilot on Law Firm X's own closed matters (most convincing, but triggers the confidentiality questions in items 19 to 22 immediately). D) A hybrid: B as the evidence, plus a visibly tagged synthetic layer only to show what the statistics would look like at scale.
- Recommended default: D. Real disputes carry every claim, and synthetic items never feed a headline number. It is honest and still shows the full flag shape. This assumes research task 1 finds at least a few dozen real contract-to-dispute pairs; if it finds far fewer, fall back to B.
- Depends on: Q2.1; research task 1 (count the linkable public pairs).
- Covers: Q2.3, Q3.1, Q5.3, Q11.4 (linking strategy follows from the answer).
- **Challenges settled decision 2.** "Public data is fine for the demo" is settled as permission, not as feasibility. This tests whether public data can carry the core edge at all.

### 4. QR.10: Does the demo show wording-versus-wording rates, or only describe past disputes tied to a pattern? (also covers Q3.3, Q7.4, Q7.12)
- Why it's on the list: it decides whether a statistics engine is in demo scope. With no honest denominator in public data, a rate like the hypothetical "8% (4% to 14%)" in `docs/00-project-overview.md` section 5 would overclaim.
- Options: A) Descriptive only: past disputes, the court's reasoning and the evidence grade; no rates. B) Stratified comparison within one source where counts allow. C) A full adjusted model.
- Recommended default: A, plus one honest statistic: relative over-representation ("this wording appears in X% of litigated efforts clauses against Y% of EDGAR efforts clauses"), worded as "associated with". Any absolute rate is confined to the synthetic layer from item 3. Real rates wait for a firm's complete matter file (item 25). Source: `docs/research/00-synthesis.md` §1.
- Depends on: QR.7.
- **Challenges settled decision 4 in part.** The approximation-plus-interval-plus-reasoning output stays the target, but the demo would not show an interval on real data.

### 5. Q11.1: Which governing law and practice-area pair does the demo cover?
- Why it's on the list: it fixes the corpus, the case-law sources, the clause families and whether governing law has to enter the pattern model.
- Options: A) US commercial (supply, licensing, services): contracts from EDGAR, disputes from Harvard CAP opinions that quote the clause (most open data; filer contracts only, often redacted; CourtListener's bulk opinions carry a Public Domain Mark but its API needs a Free Law Project commercial agreement, per `docs/research/08-licence-terms.md`). B) Canada, one practice area such as construction on CCDC forms (matches a Canadian firm; thin and licence-limited data). C) England and Wales commercial (BAILII; restrictive bulk terms).
- Recommended default: A, narrowed to commercial supply and services, which matches the overview's "best efforts" example. Revisit if item 2 says Canada.
- Depends on: Q11.2, QR.7; research task 2 (licence terms).
- Covers: Q2.12, Q3.8, Q10.3, Q11.3.

### 6. Q2.4: How narrow is the demo: one clause pattern, one clause family, or the whole contract?
- Why it's on the list: it sets the labelling load, the size of the taxonomy and whether "compare two wordings" can be shown.
- Options: A) One pattern ("best efforts" versus "commercially reasonable efforts"): deepest, but looks like a toy. B) Two or three well-litigated families (efforts, limitation of liability, indemnity). C) A full-contract scan (impressive, the most error-exposed).
- Recommended default: B, with efforts standards first, because efforts disputes are well litigated and the overview's example already uses them.
- Depends on: Q11.1.

### 7. Q2.14: What is the demo's time and effort budget?
- Why it's on the list: every later default assumes a small build, and only Michael can confirm that.
- Options: A) A few weeks: one clause family, a small hand-checked set. B) Two to three months, several families. C) Open-ended.
- Recommended default: A as the first milestone, shrinking data scope before cutting the working flag.
- Depends on: Q2.4.

## Block B: what a "wording" is and what a cause link means

### 8. Q4.1: Is the statistical unit a clause type, a lawyer-curated pattern, a data-derived cluster or exact text?
- Why it's on the list: every count, comparison and flag hangs on it (overview risk 4).
- Options: A) Lawyer-defined pattern families (explainable, labour-bound). B) Embedding clusters (scales, but hard to explain and drifts). C) Hybrid: the type comes from a taxonomy and the pattern is defined by a few lawyer-readable features extracted by a model, such as the efforts standard, the cap basis or the carve-outs.
- Recommended default: C, because a partner can argue with a feature ("carves out indemnity: yes") but not with a cluster id.
- Depends on: Q2.4.
- Covers: Q4.2 and Q5.6 (the taxonomy choice is a follow-up), Q6.5.

### 9. Q11.5: Is governing law part of a clause pattern's identity?
- Why it's on the list: "best efforts" means different things in different jurisdictions. Getting this wrong pools incompatible evidence, and the section 9 strawman puts governing law only on Deal context.
- Options: A) Law is part of the identity (correct, splits the sample). B) Law is a covariate (pools strength, needs a model). C) Wording only, plus a curated list of law-sensitive families where law is part of the identity.
- Recommended default: C, because most boilerplate is law-neutral and efforts standards, the most likely demo family, are on the sensitive list.
- Depends on: Q4.1, Q11.1.

### 10. Q5.1: What does a `triggered-by` edge assert: a court's finding, a party's allegation or a reviewer's judgment?
- Why it's on the list: every downstream number inherits this definition (overview risk 5).
- Options: A) One edge type, with the grade stored but all grades counted. B) Tiered grades: T1 court or tribunal finding, T2 pleaded by a party, T3 reviewer or model inference. Headlines use T1 only. C) Only T1 enters the graph.
- Recommended default: B, which keeps sparse data without letting weak links drive the headline.
- Depends on: Q4.1.
- Covers: Q4.6, Q5.12, Q5.14 (multi-clause causation is a follow-up; default: one edge per clause, with a "co-implicated clauses" tag).

### 11. QR.4: Who may assign a `triggered-by` edge, and who signs it off? (also covers Q5.2, Q6.4)
- Why it's on the list: it sets the labelling workflow, the cost and how credible every flag is.
- Options: A) A model proposes and one lawyer confirms (fast, single-reviewer error). B) Two lawyers label independently and a third adjudicates (rigorous, expensive). C) Model only, with human review only for what reaches a flag.
- Recommended default: A for the demo, with B on a 10 to 20% audit sample (an unsourced estimate) to measure disagreement, since no published agreement rate exists for causation labels.
- Depends on: Q5.1.

### 12. Q5.8: Who does the demo's human labelling, and how much?
- Why it's on the list: it is the real constraint on demo size and on any accuracy claim.
- Options: A) Michael or one lawyer labels a gold set of about 50 to 100 disputes. B) Hire law students or contract lawyers (CUAD route; money and training). C) No gold set; model only, with spot checks.
- Recommended default: A, starting with the research synthesis's pilot of about 20 disputes (estimated at about $5.5k if a paid lawyer does it; `docs/research/00-synthesis.md` §1, low reliability). Measure hours per dispute before committing to the 50 to 100 gold set (an unsourced estimate).
- Depends on: QR.4, Q2.14.

## Block C: the user and the surface

### 13. Q1.1: Who is the first named user the flags are designed for?
- Why it's on the list: it sets the flag's vocabulary, how much statistics to show and who reviews labels.
- Options: A) Drafting associate. B) Knowledge lawyer / PSL. C) Partner. D) In-house counsel.
- Recommended default: B configures and audits and A consumes flags, because PSLs own precedent and can judge an evidence grade.
- Depends on: Q2.1.

### 14. Q1.2: At which single moment must the demo flag land?
- Why it's on the list: it decides whether a live Word add-in is needed at all.
- Options: A) First draft from precedent (competes with DraftWise and Spellbook; needs instant, few flags). B) Review of an incoming redline (playbook territory). C) Pre-negotiation prep, as a document-level report (tolerates slow, caveated evidence). D) Post-signing or pre-renewal audit.
- Recommended default: C, because historical evidence with caveats fits a report better than a live typing assistant. This softly challenges workstream F's "moment of drafting" framing.
- Depends on: Q2.1, Q1.1.
- Covers: Q9.2.

### 15. Q9.1: What is the first demo's delivery surface?
- Why it's on the list: it is the largest single engineering cost in the demo.
- Options: A) Word add-in task pane. B) A web page where the user pastes a clause or uploads a draft and gets flags with provenance. C) A thin add-in that links to a web evidence view.
- Recommended default: B for the first demo, with C as the next step. This overrides domain 9's default because items 3 and 14 point to a small, report-style demo, and the audience can still test their own clause live (Q2.5, Q2.6).
- Depends on: Q1.2, Q2.14.
- Covers: Q2.5, Q2.11, Q10.11.

### 16. Q1.10: Is a flag computed for the user's side of the deal, or side-neutral?
- Why it's on the list: party role must then be labelled on every dispute and stored in the graph (Q4.10), which changes the labelling schema now.
- Options: A) Side-neutral. B) The user picks their client's role and the flag shows that side's experience. C) Both sides in one view.
- Recommended default: B, because a negotiator's first question is "is this good or bad for my client?".
- Depends on: Q5.1, Q5.8.

## Block D: the honesty rules for what a flag shows

### 17. QR.2: Does the graph carry non-clause drivers of disputes (counterparty, deal context, performance events), or stay clause-only?
- Why it's on the list: disputes are largely driven by events after signing. A clause-only graph builds confounding into every flag.
- Options: A) Clause-only. B) Add counterparty and deal-context covariates only. C) Add performance and market-event nodes.
- Recommended default: B, with every flag saying that performance and market events are not modelled.
- Depends on: Q4.1.
- **Challenges settled decision 3.** It extends "clause-level patterns and outcomes" rather than reversing it.

### 18. QR.1: What may the "cost" in a flag be built from?
- Why it's on the list: "Quantify" promises money, but most disputes settle with undisclosed amounts. This sets whether the demo shows dollars at all.
- Options: A) Dispute incidence only, no dollars. B) Dollars only from court awards and public settlements (biased toward big, fought cases). C) The firm's own internal figures (fees plus settlement) from its matters.
- Recommended default: A for the demo, with C as the production target, and every dollar figure labelled with its source and reliability.
- Depends on: QR.10.
- Covers: Q2.10, Q3.5, Q7.5.

### 19. Q7.8: What is the minimum evidence before a flag appears, and what shows below that line? (also covers QR.9)
- Why it's on the list: it is the main guard against overclaiming and decides how many flags the demo can show.
- Options: A) Fixed floors (for example at least 3 disputes and 30 contracts). B) An interval-width rule. C) Tiers: "pattern alert", "anecdote", "no evidence".
- Recommended default: C, with floors set after seeing real counts, and any documented dispute shown as a labelled anecdote even below the floor. Never show "low risk" for absence of evidence (Q1.5).
- Depends on: QR.10.

## Block E: the gate to real firm data

### 20. QR.5: On what legal basis does Quantify use one client's matters to inform advice to another? (also covers Q8.2)
- Why it's on the list: this is the gate to any pilot. Anonymization may not cure the problem, because the use itself may be the issue.
- Options: A) Client consent in engagement letters. B) A firm-level determination that aggregate patterns are firm know-how. C) Public material and the firm's own non-client work only, until a written ethics opinion is obtained.
- Recommended default: C until a written opinion exists, then A for new matters. This assumes research task 3 confirms that the rules are unsettled.
- Depends on: research task 3 (law-society rules).
- **Challenges settled decision 7** ("confidentiality can be worked out"). It doesn't stop the project, but it puts a hard gate before firm data.

### 21. QR.6: What can a lawyer see when they click a flag's "sources"?
- Why it's on the list: the section 5 click-through to source disputes can defeat anonymization by design. This decides the provenance UI and the permissions model.
- Options: A) Aggregates only, with a minimum cell size. B) Source detail only for lawyers already conflict-cleared on that matter. C) Full anonymized text of the source clauses.
- Recommended default: For public-data disputes, show everything, since they are public. For firm data, use A, with B added once permissions plumbing exists.
- Depends on: QR.5.
- Covers: Q8.5.
- **Challenges settled decision 3** ("anonymize when the graph is built"). It says anonymization has to hold at display time too.

### 22. Q8.9: Is the first product single-firm only, or does it pool across firms?
- Why it's on the list: it decides tenancy, the moat story and whether the statistics can ever be powered. The red team estimates about 550 contracts per wording to compare an 8% and a 4% dispute rate.
- Options: A) Single-firm graphs only. B) Single-firm graphs plus sharing of aggregate statistics under contract. C) Full pooling.
- Recommended default: A for the demo and first firm, with B on the roadmap, so pooling isn't designed in before an ethics review.
- Depends on: QR.5.
- Covers: Q9.6, Q10.2, Q10.4.

### 23. QR.12: Where may a language model read real client documents? (also covers Q6.1, Q8.10)
- Why it's on the list: it fixes hosting, model choice and cost for any pilot. The demo is unaffected.
- Options: A) Only firm-controlled or self-hosted models. B) A vendor API under zero retention plus client consent. C) Public documents only until the firm agrees otherwise.
- Recommended default: C for the demo. For a pilot, use a frontier model inside the firm's own cloud tenancy with zero retention (domain 6's option B), which sits between A and B.
- Depends on: QR.5.
- Covers: Q6.2, Q9.4.

### 24. QR.8: Who is the first paying customer: a law firm, or an in-house legal team? (also covers Q10.1)
- Why it's on the list: an in-house team owns its contracts and disputes, which removes the cross-client problem (items 20 to 22). That could reorder everything above, so it is asked last but must be asked.
- Options: A) A law firm's risk or KM function. B) Individual deal partners. C) In-house counsel at a client company.
- Recommended default: A, because the overview names a firm. Michael should hear the case for C explicitly, since it trades a smaller archive per buyer for clean data rights.
- Depends on: Q2.1, QR.5.
- **Challenges the overview's framing** ("Law Firm X"), not a settled decision.

### 25. Will the first firm's records include the contracts that never led to a dispute, with signing dates?
- Why it's on the list: without the undisputed contracts and how long each was observed, Quantify can show relative patterns but never a rate. This decides whether the section 5 flag is reachable even with real firm data. It comes from the research synthesis's open question 2.
- Options: A) Assume yes, and design ingestion to require a full contract book with dates. B) Assume only disputed matters are reliably kept, and design for relative patterns only. C) Make it a gating question for the first firm meeting, with both designs sketched.
- Recommended default: C, because only the firm can answer it and the answer flips the statistics design. Michael may already know for Law Firm X.
- Depends on: QR.10, QR.8.
- Covers: Q3.9, Q7.4 (firm half).

---

Deliberately left off the list (asked later, or once the above are settled): taxonomy choice (Q4.2), graph store (Q9.5), model families (Q6.3, Q6.7), interval method (Q7.2), display format (Q1.8, Q7.11), pricing (Q10.5), insurers and funders (Q10.9, Q10.10) and "not graph-RAG" wording (QR.11; handled as an overview edit in `00-prep-summary.md`).
