# Lane brief (shared by all phase 1 technical research agents)

Date: 2026-12-01. This is the common context for the technical option-space research. Each lane agent reads this file, then its own lane instructions.

## What Quantify is
A tool that turns a law firm's contracts and the disputes that followed into a graph, then flags clauses in a new draft that resemble clauses that went wrong before. See `docs/00-project-overview.md`. Nothing is built.

## Rules for every agent
- Write no product code, install nothing, create no accounts, start no trials, contact no vendors, buy nothing, download no dataset files. Reading pages and writing markdown is fine.
- Do not spawn agents. Soft cap about 25 searches or fetches. Prefer sources from the last two years (today is 2026-12-01).
- Every factual claim needs a URL and access date (2026-12-01) or is marked `[unsourced]`. Mark inference as `[inference]`. Mark things you could not read as `[unverified]`.
- Do not redo what `docs/research/*.md` already answers with a primary source. Read the relevant files there first (list is under each lane) and build on them. Cite them as `docs/research/<file>`.
- Output: one markdown file at the path given in your lane. Reply with only the path and a summary of at most 100 words.
- Audience: a law student who is not a software engineer will later choose between the options. Write in plain Canadian English; gloss each technical term the first time it appears.

## Required structure of your file
1. **Scope**: one paragraph, what this layer does for Quantify.
2. **Option table**: columns: option, mainstream or exotic, maturity, rough cost (demo and pilot scale), licence, fit with the settled constraints below, main risk, evidence quality (primary source, secondary, unsourced). List every credible option, including unconventional ones. Aim for 6 to 15 options.
3. **Notes per option**: a short paragraph each with sources.
4. **Conflicts with settled constraints**: any option or layer where a settled decision causes trouble.
5. **Leaning (not a recommendation)**: one leaning per layer sub-decision with the reason.
6. **Unverified and open facts**: a ranked list of facts a search could still settle, with what each would change.
7. **Sources**: URL, title, access date.

## Settled constraints (from docs/grill-me/answers.md; do not reopen)
- Two demos: US (EDGAR contracts; Harvard CAP and CourtListener bulk opinions; Stanford Material Contracts Corpus, non-commercial use only) and Swiss (data availability still being researched). Swiss slice may need German, French and Italian text; US is English.
- Demo is a web page (paste a clause or upload a draft, get flags with sources and reasoning). A Word add-in comes later. Flag logic sits behind an API.
- Wording unit: a clause type from a taxonomy plus a few lawyer-readable features extracted by a model (for example efforts standard, cap basis, carve-outs). Governing law is a recorded covariate, not part of pattern identity.
- Cause links ("triggered-by" edges) carry an evidence grade: T1 court or tribunal finding, T2 pleaded by a party, T3 reviewer or model inference. Headline counts use T1 only.
- A model proposes each link; one lawyer confirms; a double-labelled audit sample (10 to 20 percent, unsourced) measures disagreement. Michael (law student) and an attorney do all labelling; no paid labelling budget. Gold set 50 to 100 disputes after a 20-dispute pilot.
- The graph also holds counterparty, deal context, party role, and post-signing events.
- Demo shows no dollar figures and no rates on real data: descriptive plus one relative over-representation statistic worded "associated with". A visibly tagged synthetic layer illustrates scale only and never feeds a headline number.
- Three evidence tiers on every flag: pattern alert, anecdote, no evidence. Never show "low risk" for absence of evidence.
- Flags are side-aware: the user picks their client's side, with an optional both-sides view. Every labelled dispute records each party's role and which side lost.
- Demo may use vendor model APIs with zero retention (public documents only). Production runs inside the firm's own tenancy, so models must be swappable.
- Target architecture pools statistics across firms. Display needs a permission system: full detail if permitted, anonymised view (with a minimum group size) otherwise. The legal basis for cross-client use is deferred and jurisdiction-specific; the ingestion pipeline needs a pluggable anonymisation step.
- Budget: two to three months for the demo, built by a non-engineer with AI help (assume one part-time builder). Cheap and boring beats clever.
- Evidence floor: a flag below the floor shows as "anecdote", not as a rate.

## Existing research to read first (all in docs/research/)
00-synthesis.md (with addendum), 03-datasets.md, 05-graph-model-and-stats.md, 05b-ai-models.md, 06-delivery-surfaces.md, 07-regulatory-scan.md, 08-*.md. Read only the ones your lane needs.
