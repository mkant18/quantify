# Answerable by research: facts the technical interview needs

Written 2026-12-01. These are facts a search, a count or a small test could settle, so they are not asked of Michael. Part 1 lists the three facts that blocked the top of the list and were researched before the interview (files 13 to 15 in `docs/technical/`). Part 2 lists what is still unknown, ranked by how much it would change. Almost everything in the lane files was read from search summaries; treat all costs, licences and vendor terms as leads.

## Part 1. Researched before the interview

| Fact | Result (file) | Effect on the question list |
|---|---|---|
| Swiss decision reuse terms and any public Swiss contract source (TQ1, TQ9) | Art. 5 URG (Swiss Copyright Act) denies copyright in "decisions issued by authorities" (bilingual copy, not Fedlex). The `rcds/swiss_rulings` dataset card gives two different licences (CC-BY-SA-4.0 and CC-BY-4.0). bger.ch and entscheidsuche terms unreadable. No public Swiss commercial-contract source found. No primary yield count; inference is about 11,000 to 19,000 civil decisions in ten years, clause-quoting share unknown (`13-swiss-data-reuse-and-contract-sources.md`) | TQ1 default A (decisions supply disputes and clause wording) is supported. Reuse plan: store facts and short quotes with credit and link out (option D in file 13). A 100-decision sample is the way to measure Swiss yield. |
| Which vendors meet "zero retention and no training" for public documents with no special contract (TQ17, TQ18) | Isaacus yes by default (keeps copies for debugging); Voyage yes after a one-time dashboard opt-out; Bedrock yes after a self-service setting for models that allow it. Anthropic (30 days, agreement for zero retention), OpenAI (prior approval), Google, Azure (opt-out being withdrawn for new models) and Mistral need an agreement or are unclear. Swiss residency unconfirmed for most (`14-vendor-retention-and-training-terms.md`) | For the demo (public documents) this does not block any default. For production it supports TQ18 default (decide per firm; own tenancy and open weights stay the fallback). Record terms next to the model name (TQ17). |
| What minimum group sizes regulators use (TQ20) | Published minimums run from 3 to 11: CMS 11; ONS 5 contributors (survey) or 3 (administrative); ICO cites NHS k=5. Washington opinion 202402 read in full: gives no number and says anonymisation alone is not enough. No Swiss threshold found; no legal benchmarking vendor publishes one. Statistics Canada and Eurostat figures unverified (`15-minimum-cell-size-benchmarks.md`) | TQ20 now proposes: at least 5 distinct contributing firms (not 5 disputes), or 11 as the conservative figure; counsel decides. |

## Part 2. Still unknown, ranked by what it would change

1. **Real count of Swiss decisions that quote contract clauses** (hand-count of a 100-decision sample of 4A decisions). Would settle whether the Swiss demo is a real-data demo or only a method demo (TQ1, TQ9). Needs hours of a reader of German or French.
2. **Whether Michael or the attorney can read German, French or Italian decisions** (settled item 12 left it open). Asked inside TQ9, not researched.
3. **Real T1 yield** (share of disputes where a court itself identifies the clause as the cause) from the 20-dispute pilot. Would set the evidence floor and whether the demo looks empty (TQ13, TQ14, TQ24). Only knowable by doing the pilot.
4. **Size of the mismatch between EDGAR clauses and litigated clauses** (the reference-set problem). A small comparison on one clause type would show it (TQ2, TQ13).
5. **Accuracy of document readers, extractors and embedders on German, French and Italian legal text.** A 20-document reader test and a 30-clauses-per-language test (TQ3, TQ4, TQ9, TQ11).
6. **bger.ch and entscheidsuche.ch terms** (need a browser, not a script), and the official Fedlex text of Art. 5 URG.
7. **Anthropic, Mistral and Google Swiss or EU residency**, and Azure/Bedrock availability in Switzerland for the models actually needed (TQ18).
8. **Whether Office.js can insert tracked changes** in Word (decides whether the later add-in suggests edits or only flags).
9. **Licence texts read from primary pages:** Stanford corpus (non-commercial), SDV, Presidio, Marker weights, PyMuPDF, promptfoo, Inspect, Neo4j Community in a customer environment.
10. **What Swiss and US ethics counsel would accept as an anonymised view** (a lawyer's opinion, not research): the deferred settled item 20.
11. **Statistics Canada, Eurostat and HHS minimum cell sizes** read from primary pages.
12. **Prices:** Azure Document Intelligence, Auth0, Entra, hosting. Low impact at demo scale.

Do not run Part 2 during the interview. If Michael says "research it" on an item, log it under "Sent to research" in `answers.md`.
