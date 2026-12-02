# Quantify interview answers

Interview date: 2026-12-01
Interviewer session: Claude Sonnet 5.5, Claude Code session on branch grill-me-prep
Research status at start: task 1: partly answered (15-opinion sample, reachable total not measured); task 2: answered for CAP, CourtListener, CUAD, MCC, EDGAR, CanLII (several pages unreadable); task 3: partly answered (FLSC, SRA, state ABA copies; ABA 512 and LSO rules unverified); task 4: answered (no base rate exists)
Resume point: none (interview complete; all 25 items reached, overview edits 1 to 11 approved and applied)

### 1. Q2.1: Who is the first demo audience, and what single belief must they hold afterwards?
- Decision: accepted default (A)
- Michael's words: paraphrase: chose "Innovation/KM head (Recommended)" (paraphrase)
- Consequence for the build: demo is judged on method and honesty about uncertainty, not on market size; success belief is "our own history could produce flags like this".
- Status: decided

### 2. Q11.2: Where does the target audience practise, and must the demo match their governing law?
- Decision: custom: two demos, one for Swiss firms and one for US firms
- Michael's words: "Give us two demos, one for Swiss firms, one for US" (quote)
- Consequence for the build: US slice follows item 5's default (EDGAR plus Harvard CAP opinions). A Swiss slice is added as a second demo, which roughly doubles the data and labelling work and may add German/French/Italian text. Swiss public contract and case-law sources and their licences are unchecked.
- Status: provisional (Swiss research done 2026-12-01, see below; still provisional because the reuse licence is unresolved and Swiss contracts can't be linked to decisions)

### 3. QR.7: What does the first demo actually show, given public data rarely links a contract to the clause that caused its dispute?
- Decision: accepted default (D, hybrid)
- Michael's words: paraphrase: chose "D: Hybrid (Recommended)" (paraphrase)
- Consequence for the build: hand-labelled real public disputes carry every claim; a visibly tagged synthetic layer only illustrates scale and never feeds a headline number. Rests on research task 1; if the reachable pair count is far lower than the sample suggests, fall back to B.
- Status: provisional (reachable total unmeasured)

### 4. QR.10: Does the demo show wording-versus-wording rates, or only describe past disputes?
- Decision: accepted default (A)
- Michael's words: paraphrase: chose "A: Descriptive + one relative stat (Recommended)" (paraphrase)
- Consequence for the build: real data shows past disputes, the court's reasoning, evidence grade and one relative over-representation figure worded "associated with"; absolute rates only on the tagged synthetic layer. Partly narrows settled decision 4 (no interval on real data).
- Status: decided

### 5. Q11.1: Which governing law and practice-area pair does the demo cover?
- Decision: accepted default (A) for the US demo; sources named by Michael: Harvard CAP, CourtListener bulk opinions, Stanford Material Contracts Corpus, EDGAR contracts, plus a search for every other corpus
- Michael's words: "give me Harvard CAP, give me CourtListener bulk opinions, give me Stanford corpus, and search for every other corpus we can find, plus Edgar contracts" (quote); confirmed US commercial supply/services at follow-up (paraphrase)
- Consequence for the build: US slice is commercial supply, licensing and services. Stanford corpus is non-commercial, so it stays in non-commercial demo use unless its author agrees otherwise. Swiss slice (item 2) waits on research.
- Status: decided (corpus search sent to research)

### 6. Q2.4: How narrow is the demo?
- Decision: accepted default (B)
- Michael's words: paraphrase: chose "B: Two or three families (Recommended)" (paraphrase)
- Consequence for the build: efforts clauses first, then limitation of liability and indemnity; taxonomy and labelling cover these families only.
- Status: decided

### 7. Q2.14: What is the demo's time and effort budget?
- Decision: chose option B (two to three months)
- Michael's words: paraphrase: chose "B: Two to three months" over the recommended few weeks (paraphrase)
- Consequence for the build: room for several families and both the US and Swiss slices; a gold set of 50 to 100 disputes (item 12) fits the budget. Still shrink data scope before cutting the working flag.
- Status: decided

### 8. Q4.1: Is the statistical unit a clause type, a lawyer-curated pattern, a data-derived cluster or exact text?
- Decision: accepted default (C, hybrid)
- Michael's words: paraphrase: chose "C: Hybrid (Recommended)" (paraphrase)
- Consequence for the build: clause type from a taxonomy, pattern defined by a few lawyer-readable features extracted by a model; features must work across English and the Swiss slice's language(s).
- Status: decided

### 9. Q11.5: Is governing law part of a clause pattern's identity?
- Decision: chose option B (law is a covariate), not the recommended C
- Michael's words: paraphrase: chose "B: Pool, record law as a side factor" after a plain-language re-ask (paraphrase)
- Consequence for the build: patterns are wording-only; governing law is recorded on Deal context and adjusted for in a model. Needs enough volume per law to estimate the adjustment; with a US and a Swiss slice, expect weak pooling across them, so say so in flags. Revisit if efforts-clause meaning diverges sharply by law.
- Status: decided

### 10. Q5.1: What does a triggered-by edge assert?
- Decision: accepted default (B, tiered grades)
- Michael's words: paraphrase: chose "B: Tiered grades (Recommended)" (paraphrase)
- Consequence for the build: edges carry T1 (court or tribunal finding), T2 (pleaded by a party) or T3 (reviewer or model inference); headline counts use T1 only.
- Status: decided

### 11. QR.4: Who may assign a triggered-by edge, and who signs it off?
- Decision: accepted default (A)
- Michael's words: paraphrase: chose "A: Model proposes, one lawyer confirms (Recommended)" (paraphrase)
- Consequence for the build: model proposes links, one lawyer confirms, plus a double-labelled audit sample (10 to 20% is an unsourced estimate) to measure disagreement.
- Status: decided

### 12. Q5.8: Who does the demo's human labelling, and how much?
- Decision: custom, close to default A: Michael (law student) labels together with a fully trained attorney
- Michael's words: "I am a law student, and I am working together with a fully trained attorney, so we will do it." (quote)
- Consequence for the build: no paid labelling budget needed; run the roughly 20-dispute pilot first to measure hours per dispute, then size the gold set (50 to 100 fits the two-to-three-month budget). The attorney is the signing-off lawyer for item 11. Not yet stated: whether either can read Swiss decisions (language and Swiss law), which the Swiss slice needs.
- Status: provisional (Swiss-reading capacity not confirmed)

### 13. Q1.1: Who is the first named user the flags are designed for?
- Decision: custom: no single named user; any attorney, with the drafting associate as the main reader who takes the flag and its reasoning to the partner; in-house counsel ideally supported later
- Michael's words: "it would be the drafting associate who then brings it to the partner with the reasoning in the flags, and it would also ideally be usable for in-house counsel." and "we're intending for it to be sort of accessible for all lawyers." (quote)
- Consequence for the build: each flag must carry its own reasoning, evidence grade and sources so a partner can review it without help; no knowledge-lawyer-only configuration role in the demo; oversight is the firm's own professional-responsibility process, not a Quantify feature. Re-check at item 24 (in-house).
- Status: decided

### 14. Q1.2: At which single moment must the demo flag land?
- Decision: custom: all four moments (first draft, reviewing the other side's changes, pre-negotiation, post-signing or renewal audit)
- Michael's words: "We're thinking it can be used on all four of those spots." (quote)
- Consequence for the build: the demo is moment-agnostic: the user supplies a clause or draft and gets flags with sources, which serves all four moments without a live editor hook. The flag content must stay the same across moments; only the surrounding report framing changes. This drops the single-moment framing in the overview's workstream F.
- Status: decided

### 15. Q9.1: What is the first demo's delivery surface?
- Decision: accepted default (B), with a Word add-in as a stated later goal
- Michael's words: "I want it to be a web page first, but I eventually want to turn it into a Word add-in, theoretically. The demo will be a web page." (quote)
- Consequence for the build: demo is a web page (paste a clause or upload a draft, get flags with sources). Keep the flag logic behind an API so a Word add-in can reuse it later; no add-in work in the demo.
- Status: decided

### 16. Q1.10: Is a flag computed for the user's side of the deal, or side-neutral?
- Decision: default B (user picks their client's side) plus an optional both-sides view (C) showing what each side might argue
- Michael's words: "ideally, it allows them to pick their side, but I would love for it to have an option where it also shows, essentially, a view that allows you to see what each side might argue about." (quote)
- Consequence for the build: every labelled dispute records each party's role and which side lost; the flag view filters by the chosen side, with a second view that sets out each side's likely arguments from past reasoning. Adds labelling fields now.
- Status: decided

### 17. QR.2: Does the graph carry non-clause drivers of disputes, or stay clause-only?
- Decision: chose option C (also model events after signing), not the recommended B
- Michael's words: paraphrase: chose "C: Also model events after signing" (paraphrase)
- Consequence for the build: graph gets counterparty and deal-context nodes plus performance and market-event nodes. Labelling grows a lot: each disputed case needs a second judgement on what actually happened after signing. Watch the two-to-three-month budget and the Swiss slice; a staged plan (context first, events on the US slice) is the likely fallback if it doesn't fit. Extends settled decision 3.
- Status: decided

### 18. QR.1: What may the cost in a flag be built from?
- Decision: accepted default (A)
- Michael's words: paraphrase: chose "A: No dollars in the demo (Recommended)" (paraphrase)
- Consequence for the build: demo shows dispute incidence and reasoning only, no dollar figures. Dollars return later from a firm's own figures, each labelled with source and reliability.
- Status: decided

### 19. Q7.8: What is the minimum evidence before a flag appears, and what shows below that line?
- Decision: accepted default (C, three tiers)
- Michael's words: paraphrase: chose "C: Three tiers (Recommended)" (paraphrase)
- Consequence for the build: tiers are "pattern alert", "anecdote" (a documented dispute below the floor, labelled as a one-off) and "no evidence"; floors are set after real counts; never show "low risk" for absence of evidence.
- Status: decided

### 20. QR.5: On what legal basis does Quantify use one client's matters to inform advice to another?
- Decision: deferred; Michael says the basis depends on jurisdiction (Swiss and US anonymisation duties may differ). Working assumption for design: the firm gives Quantify access to its whole corpus. The demo uses public material only and does not raise the issue.
- Michael's words: "We'll figure this out later because it's going to depend on the jurisdiction. Swiss law might require us to anonymize in a different way than US law. For now, we'll treat it as they have access to the entire corpus of the firm's content... For the demo, we're not going to make that an issue." (quote)
- Consequence for the build: no ethics gate inside the demo scope; design the ingestion pipeline with jurisdiction-specific anonymisation as a pluggable step. This is the "hard gate before firm data" kept as a recorded later task, not removed. Items 21 to 23 proceed on their public-data defaults.
- Status: deferred

### 21. QR.6: What can a lawyer see when they click a flag's sources?
- Decision: custom: demo follows A (public disputes shown in full; no firm data, so nothing to hide); later, firm data uses a permission system mixing A, B and C
- Michael's words: "for firm data, eventually the mode will be that we have a permission system. If the lawyer has permission, they can see the entire detail; otherwise, they see an anonymized version... for the demo, I'm thinking we move with A." (quote)
- Consequence for the build: the demo shows full public sources. Design the provenance layer so each source has a visibility level (full detail for permitted lawyers, anonymised view with a minimum group size for everyone else). The permission model itself is later work; the anonymised view still has to resist re-identification (settled decision 3 extended to display time).
- Status: decided

### 22. Q8.9: Is the first product single-firm only, or does it pool across firms?
- Decision: chose option C (full pooling), not the recommended A
- Michael's words: paraphrase: chose "C: Full pooling" (paraphrase)
- Consequence for the build: tenancy and the data model assume statistics can pool across firms, which makes the statistics powered sooner but makes the cross-client legal basis (item 20, deferred) and the permission system (item 21) load-bearing. Not in demo scope, since the demo uses public data only. Pooling across firms was flagged as needing its own ethics review; that stays on the item 20 deferral.
- Status: decided (depends on deferred item 20)

### 23. QR.12: Where may a language model read real client documents?
- Decision: custom: demo uses vendor APIs with zero retention (and client consent where any non-public document is involved); production rollout to firms uses local tenancy (the firm's own environment)
- Michael's words: "on the demo, we're going to go with a vendor API with zero retention and client consent for the demo, because we're trying to use these custom specialist models... I imagine that it's going to be local tenancy when we're actually rolling it out to firms." (quote)
- Consequence for the build: demo may call vendor-hosted models, including specialist ones, on public documents; contract no-training and zero-retention terms must be checked per vendor (not yet verified). Architecture keeps models swappable so production can run inside a firm's tenancy. No real client documents go to a vendor API without client consent.
- Status: decided

### 24. QR.8: Who is the first paying customer?
- Decision: accepted default (A)
- Michael's words: paraphrase: chose "A: A law firm's risk or knowledge team (Recommended)" (paraphrase)
- Consequence for the build: first customer is a law firm; the cross-client question (items 20 to 22) stays open and in-house is a later segment. Items 20 to 22 are not reopened.
- Status: decided

### 25. Q25: Will the first firm's records include the contracts that never led to a dispute, with signing dates?
- Decision: chose option A (assume yes)
- Michael's words: paraphrase: chose "A: Assume yes" over the recommended ask-at-first-meeting (paraphrase)
- Consequence for the build: firm ingestion requires a full contract book with signing dates, so the section 5 style rate becomes reachable on firm data. Still unconfirmed with any real firm, so confirm at the first meeting; if the firm only keeps disputed matters, the design falls back to relative patterns.
- Status: provisional (assumption, unconfirmed with a firm)

## Deferred
- Item 20 (QR.5): legal basis for cross-client use of firm matters; decide per jurisdiction (Switzerland and the US) before any real firm data enters; needs the Swiss rules and a qualified ethics opinion

## Sent to research
- Update 2026-12-01: items 2 and 20 Swiss lookups were run (`docs/research/09-swiss-data.md`, `docs/research/09-swiss-rules.md`). Swiss decisions are plentiful (entscheidsuche.ch: 772,994, of which 19,110 Federal Supreme Court civil; 5 of 10 sampled contract decisions quote the clause, all 10 state amounts) but parties are anonymised, no contract-to-dispute dataset exists, and the reuse licence is unresolved (bger.ch all rights reserved; Hugging Face cards say CC BY 4.0). So the Swiss demo is feasible as real hand-labelled decisions plus a tagged synthetic or translated contract layer. Swiss rules: anonymised cross-client use is unsettled and no text covers know-how; vendor AI is permitted through the auxiliary-person route with informed client consent, per non-binding SAV guidance that is silent on training and anonymisation. Item 20 stays deferred. Unverified: current statute versions, some SSR article numbers, Federal Supreme Court rulings, FDPIC and cantonal guidance.
- Item 23 (QR.12): current zero-retention and no-training terms for the chosen specialist and frontier model vendors, and whether they sit inside a firm's own cloud tenancy; flips the production default if a vendor can't meet them
- Item 20 (QR.5): Swiss professional-secrecy and lawyer-conduct rules (for example Art. 321 of the Swiss Criminal Code and Art. 13 of the Federal Act on the Free Movement of Lawyers, to be verified) and what they require for anonymised cross-client use and AI vendors; flips the item 20 deferral into a decision once the rules are read
- Item 5 (Q11.1): survey every other public contract corpus and every other public dispute corpus (US first, then Swiss), with licences, size and whether any links clause to dispute; flips decision if a corpus makes a better first slice than US commercial supply/services
- Item 2 (Q11.2): which public Swiss sources exist for contracts and for court decisions that quote clauses (Federal Supreme Court, cantonal courts, entscheidsuche.ch, opendata.swiss), their licences, languages and rough yield; flips decision if there is no usable Swiss contract-to-dispute data (then Swiss demo becomes a method demo on translated or synthetic material, or is dropped)

## Overview changes to propose
Numbered for approval. All 11 approved by Michael on 2026-12-01 and applied to `docs/00-project-overview.md` (edit 8 uses Michael's "deferred" wording; edit 10 defines "not graph-RAG" rather than dropping it).
1. Section 7, add: demos for two jurisdictions, US (EDGAR contracts plus court opinions) and Switzerland (item 2).
2. Section 7, add: users are any attorney, drafting associate first, and every flag carries its own reasoning for partner review (item 13).
3. Section 6 workstream F, section 1: replace "moment of drafting" with use at first draft, redline review, pre-negotiation and post-signing review; first demo is a web page, Word add-in later (items 14, 15).
4. Section 3 and section 9: extend "clause-level patterns and outcomes" with counterparty, deal context (including governing law as a covariate, not part of pattern identity), party role and post-signing events; add evidence grade to the triggered-by edge (items 9, 10, 16, 17). This replaces the red team's suggestion to put governing law into pattern identity.
5. Section 7, "public data is fine": add "for permission; feasibility depends on how many contract-to-dispute pairs public sources link"; demo claims are descriptive, shows no dollars and no real-data rates (items 3, 4, 18; red-team change 2).
6. Section 5, example flag: add the denominator and time basis, show the evidence grade on "identified as a cause", say how many outcomes had a recorded amount, and state that public-data intervals reflect sampling noise only (item 25 assumes firms keep undisputed contracts; red-team change 1).
7. Section 7, "anonymize when the graph is built": extend to display time, with a permission-based view (full detail if permitted, anonymised otherwise) (item 21; red-team change 3).
8. Section 7 and section 8 risk 6, confidentiality: record that the cross-client legal basis is deferred and jurisdiction-specific (Swiss vs US), the demo does not raise it, and the target architecture pools across firms (items 20, 22). This differs from the red team's proposed hard gate ("no firm data before a written ethics opinion"); Michael decides which wording.
9. Section 8 risks, add four: no denominator or exposure time; post-signing drivers outside the wording; one firm's history may be too small (about 550 contracts per wording, an unsourced calculation); feedback from flags changing drafting (red-team change 5).
10. Sections 4 and 7, "not graph-RAG": define by what is computed (counts and estimates over typed edges; a language model may write the explanation but not the numbers) or drop the label (red-team change 7).
11. Section 1, pitch: phrase the demo-stage pitch as evidence and provenance first, with dollar exposure arriving with firm data (items 18, 25; red-team change 8).
