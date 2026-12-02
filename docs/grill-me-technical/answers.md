# Quantify technical interview answers

Interview date: 2026-12-01
Interviewer session: Claude Sonnet 5.5, Claude Code session on branch claude/technical-interview-michael-7e7286
Research status at start: files 13 to 15 answered (Swiss reuse terms and contract sources; vendor retention terms; minimum group sizes). Still open: Swiss clause-quoting yield, who can read German/French/Italian, real tier-1 yield, EDGAR-versus-litigated mismatch, multilingual accuracy, bger.ch and entscheidsuche.ch terms, primary-page licence texts.
Resume point: TQ11 (Block C; TQ10 recorded, TQ11 was asked but not answered, Michael paused). Blocks A and B were played back and confirmed. Next sitting: re-ask TQ11, then TQ12, then Block C playback, then Block D. Carry-forward rules: US demo only for now; Stanford stays in the comparison set (non-commercial, invite-only); tier 1 means "clause at issue in a litigated ruling" and screens say "litigated", never "caused"; paid labelling is allowed but unbudgeted.

Setup note: this branch lacked the prep files, so `claude/michael-technical-interview-e9d9fe` (which holds `docs/grill-me-technical/` and `docs/technical/`) was merged in before starting.

### TQ1. What material does the Swiss demo use?
- Decision: chose option C (US demo first, Swiss later)
- Michael's words: paraphrase: chose "C: US first, Swiss later" over the recommended A (paraphrase)
- Consequence for the build: demo scope is US only (EDGAR plus court opinions). Swiss demo follows afterwards, probably using court-quoted wording (option A) when it starts; it may fall outside the two-to-three-month budget (item 7). Softens settled item 2 from "two demos" to "two demos in sequence". TQ9 (Swiss languages) becomes "not now".
- Status: decided

### TQ2. What are the disputed clauses compared against?
- Decision: chose option B (EDGAR plus the Stanford corpus), not the recommended A
- Michael's words: paraphrase: chose "B: EDGAR plus Stanford corpus" (paraphrase)
- Consequence for the build: reference set gets Stanford's pre-extracted contracts, saving filtering time. Stanford is licensed non-commercial, so anything derived from it inherits that limit: the demo must stay non-commercial, access-limited and labelled (TQ23 keeps its Stanford wording and invite-only default), and it cannot be shown to firms as a commercial product without the Stanford authors' consent (consistent with item 5's note). Reference clauses still must be cut to the same quote-length as court-quoted clauses and the mismatch tested. Suggest keeping an EDGAR-only build path so the number can be re-run without Stanford before any commercial use.
- Status: decided

### TQ3. How do we turn PDFs and web pages into text?
- Decision: custom: expect most documents to arrive already scanned and OCR'd; decide on an OCR service later only if needed. Working default: option A (local readers; cloud OCR only if needed, public documents only).
- Michael's words: "I think almost everything we're going to have is already going to be scanned and OCR'd, but we can figure out an API for OCR later on if that's something we really need." (quote)
- Consequence for the build: build the reading step as a swappable module; start with local readers and the sources' existing text. No OCR vendor chosen. Open check: confirm that the CAP/CourtListener/EDGAR text is clean enough, on a small sample, before relying on it.
- Status: provisional (OCR vendor deferred until the sample shows a need)

### TQ4. How do we find clauses and their features?
- Decision: custom, resolved at follow-up to: prompt a general model first (option A) as the baseline; survey existing legal-NLP models and training sets; fine-tune a specialist or scaled-down model for extraction and summary only if the baseline misses the accuracy bar
- Michael's words: "First, we're going to look and see if there are any trained models out there or any training sets for law... Then we're going to be trying to amend a specialist model like Laia, Jev, or one of the scale-down models. It's a scale-down CDM for extraction and summary" (quote; model names as transcribed, unclear); at follow-up chose "Prompt first, then fine-tune (Recommended)" (paraphrase)
- Consequence for the build: baseline is a prompted general model with a fixed answer format; fine-tuning stays an option, not a commitment, so labels aren't pulled away from the dispute gold set (item 12). Survey of legal models and datasets goes to research; the specialist model names need confirming. Buying extraction (Zuva) remains a fallback (TQ25).
- Status: provisional (model survey sent to research; fine-tune only if baseline misses the bar)

### TQ5. How do we link a dispute to a clause?
- Decision: custom: a mixture of A and B. Use the court's verified quote as the clause where that is all there is (A); where the full contract is available, also search the whole contract for the matching clause (B).
- Michael's words: "I think it should be a mixture of A and B. In many cases, I think there will be the full contract available." (quote). Also corrected the interviewer: "There is no such rule as a no-paid labeling rule. We don't have a rule like that." (quote)
- Consequence for the build: two link paths: quote-only (verbatim quote checked by code) and full-contract (best-matching clause found in the contract, quote verified against it). More build than A alone. The full-contract share is Michael's expectation; the earlier 15-opinion sample (item 3) found none, so measure it in the 20-dispute pilot and size the B path to what appears. Correction noted: item 12 said no paid labelling budget is needed because Michael and the attorney label, not that paid labelling is banned. Options elsewhere that cited a "no-paid-labelling rule" (TQ4 C, TQ6 C, TQ7, TQ8) are read as "uses the unpaid hours of two people" and paid help is allowed if worth it.
- Status: decided (full-contract share to be measured in the pilot)

### TQ6. Who or what proposes the strongest evidence grade?
- Decision: custom, then chose "Clause at issue in the ruling": tier 1 means the court opinion itself puts the clause at issue and applies it in deciding the case; a plain-code check (verified quote from TQ5 plus the court applying the clause) proposes it; the lawyer confirms. Who lost and the court's reasoning are separate recorded fields, not required for the grade.
- Michael's words: "It's not that a court is finding this. It's that it leads to litigation in the first place, and then, secondarily, that we can lose litigation... we want to look at different ways that courts came out... we're going to need an immense amount of data." (quote); at restatement chose "Clause at issue in the ruling (Recommended)" (paraphrase)
- Consequence for the build: this redefines the working meaning of tier 1 from "court found the clause caused the dispute" (the interviewer's reading of item 10) to "clause was at issue in a litigated ruling". More links qualify (higher yield, less empty demo) but the headline now means "litigated", not "caused", so on-screen wording must say that and must not claim causation. Item 10's text ("court or tribunal finding") still fits; flag for overview and design notes. Rule still needs to be tested for inflation (TQ7, TQ24): an opinion that only mentions a clause in passing must not grade as tier 1.
- Status: decided

### TQ7. How large is the audit sample?
- Decision: accepted default (A, all three parts)
- Michael's words: paraphrase: chose "A: All three parts (Recommended)" (paraphrase)
- Consequence for the build: read item 11's "10 to 20 percent" as a share of proposed links; double-label the whole 20-dispute pilot; keep one third of second reviews blind to the model's proposal. Extra hours fall mostly in the pilot. Links within one dispute are not independent, so quote agreement with that caveat.
- Status: decided

### TQ8. What tool do we label in?
- Decision: accepted default (A)
- Michael's words: paraphrase: chose "A: Spreadsheet, then decide (Recommended)" (paraphrase)
- Consequence for the build: shared spreadsheet for the 20-dispute pilot (one row per proposed link, dropdowns, one column per reviewer, blind-review copy for the blind third); Argilla or a simple custom page chosen after the pilot shows what fields are needed. No spend yet.
- Status: decided

### TQ9. How are German, French and Italian handled?
- Decision: settled by item TQ1 (Swiss demo comes after the US demo)
- Michael's words: not asked
- Consequence for the build: not now. When the Swiss demo starts, ask this then; the first action is to find out who can read each language, before any model testing. Original recommendation was to keep original languages and hand-label about 30 clauses per language.
- Status: deferred (parked until the Swiss demo starts)

### TQ10. How much of the "after signing" and "both sides" parts do we build for the demo?
- Decision: accepted default (A, staged)
- Michael's words: paraphrase: chose "A: Staged (Recommended)" (paraphrase)
- Consequence for the build: every dispute gets party roles and losing side from day one; after-signing events are labelled on a subset of US disputes first (subset size set after the pilot measures hours per dispute); the both-sides view uses quoted court reasoning only. Stages items 16 and 17; the Swiss part is moot until the Swiss demo.
- Status: decided

<!-- entries go here, in item order -->








## Deferred
- Item 3: OCR service choice; revisit only if sample documents turn out not to be usable text

- Item 9: Swiss languages (original versus translated) and who can read German, French and Italian; revisit when the Swiss demo starts
- Extra idea logged (not a question): confirm the corrected reading of tier 1 ("clause at issue in a litigated ruling") with the attorney before the pilot

## Sent to research
- Item 4: survey existing trained legal-NLP models and legal training sets for clause extraction and summary (Michael named specialist models; names unclear in transcript, confirm); flips decision if a specialist model clearly beats a prompted general model on our clause types

## Proposed edits
### To docs/00-project-overview.md
### To docs/technical/design-decisions.md
