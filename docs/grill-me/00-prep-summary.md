# Grill-me prep: one-page summary

Prepared 2026-12-01. The interview hasn't been run, and Michael hasn't been asked any of these questions. The research synthesis (`docs/research/00-synthesis.md`) didn't exist when the domain agents ran, so they did their own targeted research. It arrived before ranking finished and broadly agrees: no dataset joins clause to dispute, the denominator is missing, and cross-client reuse is legally unsettled. Its points are folded into `ask-first.md` items 4, 5, 12 and 25. `answerable-by-research.md` lists what still needs a search before the interview.

## The 10 most consequential open questions

| # | Id | Question | Recommended default |
|---|---|---|---|
| 1 | QR.7 | What does the first demo actually show, given public data rarely links a contract to the clause that caused its dispute? | Real, hand-labelled public disputes carry every claim; a tagged synthetic layer only illustrates scale |
| 2 | QR.10 | Does the demo show wording-versus-wording rates, or only describe past disputes? | Descriptive only on real data; no absolute rates from a convenience sample |
| 3 | Q2.1 | Who is the demo audience, and what must they believe afterwards? | A firm's innovation/KM head: "our history could produce honest flags like this" |
| 4 | Q11.1 | Which governing law and practice-area pair? | US commercial supply and services, unless the audience is Canadian and data allows |
| 5 | Q4.1 | What is a "wording", the statistical unit? | Taxonomy type plus a few lawyer-readable features extracted by a model |
| 6 | Q5.1 | What does a `triggered-by` edge assert? | Tiered evidence grades; headline counts use court or tribunal findings only |
| 7 | QR.4 | Who assigns and signs off a cause link? | Model proposes, one lawyer confirms, plus a double-labelled audit sample |
| 8 | QR.5 | On what legal basis does one client's matter inform another's advice? | Public and non-client material only until a written ethics opinion exists |
| 9 | Q8.9 | Single-firm graph or pooled across firms? | Single-firm; aggregate sharing on the roadmap |
| 10 | QR.8 | Is the first customer a law firm or an in-house team? | Law firm, but put the in-house case to Michael explicitly, since it removes the cross-client problem |

The full ranked list of 25 is in `ask-first.md`.

## Top 3 risks from the red team

1. **The core edge may not exist in public data (R7).** Contracts (EDGAR) and judgments (CourtListener, CanLII) live in separate systems. No dataset found links a contract to the clause that caused its dispute. The demo's honesty depends on how many pairs can be built by hand.
2. **No denominator, and a filtered numerator (R3, R1).** Most disputes settle quietly, so observed disputes and dollar figures are the tail. Without the contracts that never went wrong, observed over a stated time, the hypothetical "8% (4% to 14%)" in `docs/00-project-overview.md` section 5 can't be read as a risk. The red team estimates about 550 contracts per wording to tell 8% from 4% (its own calculation, unsourced), which is more than one firm may hold (R9).
3. **Cross-client use is the problem, and anonymization doesn't cure it (R5, R6).** Using client A's matter to advise client B raises a confidentiality question before any anonymization does. The section 5 "click through to sources" feature can also re-identify by design.

## Under-specified workstreams

- **D, Quantification:** the estimate itself is undefined. It could be share disputed, risk over a horizon, expected loss or a difference against an alternative wording. So are the denominator, censoring and the minimum evidence before a flag shows.
- **C, Extraction and labelling:** what "caused" means and who decides are open. No published agreement rate exists for causation labels, so it has to be measured.
- **B to E handover, the path from demo data to firm data:** no workstream owns the step where a real firm's files enter. That step is where licensing, ethics sign-off, hosting and model-processing terms all land at once.
- **G, Demo scope:** it has no audience, success test or time budget yet.
- **F, Product architecture:** this one is over-specified rather than under-specified. It assumes the "moment of drafting", but the evidence suggests a report before a negotiation or redline review fits slow, caveated statistics better.

## Suggested overview changes before the interview

The full list is at the end of `red-team.md`. The changes worth making first, so the interview doesn't re-litigate them:
1. Rewrite the section 5 example flag with a denominator, an exposure time and an evidence grade on "identified as a cause".
2. Add "permission, not feasibility" to the "public data is fine" decision in section 7.
3. Extend "anonymize when building the graph" to cover display time, and separate it from the legal basis for cross-client use.
4. Add three missing risks to section 8: no denominator, post-signing drivers, and one firm's sample size.
5. Define "not graph-RAG" by what is computed, or drop it.

None of these have been applied. The overview is unchanged, pending Michael's approval.
