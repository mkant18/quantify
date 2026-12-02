# Prompt 04: technical design research, then prepare a technical grill-me

Run this in a fresh session in this folder, on branch `grill-me-interview` (or a branch cut from it). Do phase 1 fully before phase 2. This prompt **prepares** the technical interview. It does not run it. A separate session runs the interview (phase 3 below says what to hand over).

---

This is an execution brief. Don't run a brainstorming or design interview about how to do this task, and don't ask Michael clarifying questions. If something is ambiguous, make a reasonable call, write it down and keep going. Write no product code, install nothing, create no accounts, start no trials, contact no vendors, buy nothing and download no dataset files. Reading pages and writing markdown is fine.

## Who you are writing for

Michael is a law student working with a fully trained attorney. He is not a software engineer. In the earlier interview he asked twice for plainer questions. So every technical question you write must (a) say in one sentence what the choice is, (b) gloss every term the first time it appears, (c) give a concrete example, and (d) say what changes in the product, cost or risk depending on the answer. Use plain Canadian English.

## Read first

- `docs/00-project-overview.md`: updated on 2026-12-01 with the decisions below.
- `docs/grill-me/answers.md`: the 25 decisions from the product interview. These are settled constraints for this task. Do not reopen them. Where an answer has a technical consequence, it is in the "Consequence for the build" line.
- `docs/research/00-synthesis.md` (with its addendum), then the lane files `05-graph-model-and-stats.md`, `05b-ai-models.md`, `06-delivery-surfaces.md`, `03-datasets.md`, `07-regulatory-scan.md` and the `08-*`, `09-*` and `10-*` files (the `10-us-*` files cover US ethics, state AI opinions, data law and unauthorized practice). Read them for what is already known, and do not redo anything they answer with a primary source.
- `docs/grill-me/domains/04` to `09` and `docs/grill-me/question-bank.md` (domains 4 to 9) only for the technical questions already raised there. Many are answered by the product interview; list those as "settled" rather than re-asking.
- `docs/grill-me/interview-script.md`: the format for the technical interview should reuse it.

Settled constraints to carry (from `answers.md`; check the file for the exact wording):
- Two demos: a US demo (EDGAR contracts, Harvard CAP and CourtListener bulk opinions, Stanford corpus for non-commercial use) and a Swiss demo. Swiss research is in `docs/research/09-swiss-data.md` and `09-swiss-rules.md`: real Swiss decisions are available, Swiss contracts cannot be linked to them, and the reuse licence is unresolved.
- The demo is a **web page** (paste a clause or upload a draft, get flags with sources and reasoning), with a Word add-in later. Keep the flag logic behind an API.
- Wording unit: a taxonomy type plus lawyer-readable features extracted by a model. Governing law is a covariate, not part of pattern identity.
- Cause links carry an evidence grade (court finding, party allegation, model inference); headline counts use court findings only.
- A model proposes each cause link and one lawyer confirms, with an audit sample. Michael and an attorney do the labelling.
- The graph also holds counterparty, deal context, party role and post-signing events.
- The demo shows no dollar figures and no rates on real data (descriptive plus one relative stat). A tagged synthetic layer illustrates scale only.
- Three evidence tiers: pattern alert, anecdote, no evidence.
- Flags are side-aware (user picks their client's side) with an optional both-sides view.
- Demo may use vendor model APIs with zero retention. Production runs in the firm's own tenancy, so models must be swappable.
- Target architecture pools across firms; display needs a permission system (full detail if permitted, anonymised otherwise). The legal basis for cross-client use is deferred and jurisdiction-specific.
- Budget: two to three months for the demo.
- Text languages: English, and for the Swiss slice possibly German, French and Italian.

## Phase 1: research the whole technical option space

Goal: a map of every credible way to build each layer, with trade-offs, costs, maturity and sources, so Michael can choose with open eyes. Breadth matters here, including options that look unconventional. For each layer, list the realistic options, say which are mainstream and which are exotic, and say what each would mean for the settled constraints above. Do not recommend a single stack yet; record a leaning per layer with the reason, and flag what is unverified.

Lanes (one `lean-worker` per lane, `model: sonnet`, launched in parallel in one message; use `haiku` only for pure page-listing work). Each writes `docs/technical/<NN>-<topic>.md` and replies with only the path and a summary of at most 100 words. Soft cap of about 25 searches or fetches per agent. Every factual claim needs a URL and access date, or is marked unsourced. Agents must not spawn agents. Today's date is in the environment; prefer sources from the last two years.

1. **Ingestion and document processing.** Getting contracts and court opinions in (EDGAR full-text and bulk, CAP bulk, CourtListener bulk, PDF and HTML parsing, OCR, layout-aware parsers, redaction handling, deduplication, amendment and version linking, entity resolution between a contract's parties and a case's parties). Include multilingual (DE, FR, IT, EN) handling and Swiss decision formats.
2. **Clause segmentation and extraction.** Rule-based, classic ML (CUAD-style fine-tuned encoders), prompted frontier LLMs, small fine-tuned open models, structured-output and constrained decoding, long-context versus chunking, extraction of lawyer-readable features (efforts standard, cap basis, carve-outs). Accuracy evidence on CUAD, ContractEval and similar, with cost per document.
3. **Dispute-to-clause linking and cause grading.** How to find which clause a court opinion relied on, which party lost, and the evidence grade. LLM pipelines, citation and quote matching, cross-encoders, weak supervision, active learning, human-in-the-loop review tools, annotation tooling (Label Studio, Prodigy, Argilla, others), agreement measurement, and how to design the audit sample.
4. **Wording similarity and pattern grouping.** Legal embedders, general embedders, multilingual embedders, clustering inside a taxonomy, feature-based pattern definitions, versioning of patterns, handling drift. Include a small test design for comparing embedders on a hand-labelled sample.
5. **Data store and graph model.** Property graph (Neo4j, Memgraph, Apache AGE), RDF and triple stores, relational-first (Postgres with recursive queries or JSONB), document stores, columnar analytics (DuckDB, Parquet), vector stores, hybrid designs, and whether a native graph database is needed at all at demo and at pooled-firm scale. Licensing for each. How provenance, evidence grades and per-record visibility (for the permission system) are stored. Schema fixes already proposed in `05-graph-model-and-stats.md`.
6. **Statistics and quantification engine.** Relative over-representation measures, small-count intervals (Wilson, Jeffreys, exact), empirical-Bayes and hierarchical partial pooling, covariate adjustment, causal-inference options and their honest limits, survival and exposure-time models, missing and censored outcomes, multiple-comparison control, conformal and calibration approaches, sensitivity analysis, and how to run a simulation that checks interval coverage. Include options for presenting uncertainty to lawyers. Name libraries.
7. **Synthetic data layer.** Ways to generate a tagged synthetic graph that looks realistic without leaking into headline numbers: simulation from stated assumptions, LLM-generated contracts and disputes, perturbation of real data, and the guard rails that keep synthetic items visibly separate.
8. **Model and vendor options.** Frontier API models, legal specialist models and embedders, open-weight models that fit a firm's own tenancy, hosting routes (Azure, AWS, GCP, Swiss and EU regions, on-premises), zero-retention and no-training terms per vendor, deprecation and version-pinning policies, cost per document at demo and pilot scale, evaluation harnesses, and LLM-as-judge risks. Cover Swiss and EU data-residency options and the revFADP.
9. **Application and API architecture.** Web stack options for a paste-and-upload page, an API layer that a Word add-in can reuse later, Office.js add-in constraints, authentication, multi-tenant design for firm separation and later pooling, the permission and anonymised-view model, audit logging, background jobs and queues, deployment targets, observability and testing. Include the cheapest credible demo hosting and what a firm's security review would ask for (SOC 2, ISO 27001, penetration tests).
10. **Privacy-preserving techniques.** Anonymisation and de-identification methods for contract and case text, quasi-identifier handling, minimum cell sizes (k-anonymity), differential privacy for aggregate pooling, secure aggregation and federated approaches for cross-firm pooling, re-identification risk testing, embedding inversion risk, and what each costs in accuracy. Note where legal rules (deferred in the product interview) constrain the choice.
11. **Evaluation and quality.** How to measure each stage and the whole flag: gold-set design, metrics for extraction and linking, calibration of the evidence tiers, regression tests for model or prompt changes, demo-day failure handling, and what a sceptical partner would ask to see.
12. **Build, buy and partner map.** Existing products, platforms and open-source projects that could replace part of the build (contract-AI platforms, legal-data vendors, knowledge-graph tools, annotation platforms, Harvey-style assistants' APIs, clause-library tools), their terms and integration routes, and what would be a dependency risk. Include anything a competitor or a research lab has open-sourced that fits.

After the agents return, read the lane files yourself, then write `docs/technical/00-synthesis.md`: the option map per layer in one table each (option, maturity, rough cost, fit with the settled constraints, main risk, evidence quality), the layers where the options conflict with a settled decision, the cross-layer dependencies (which choices lock in which), the top 10 technical risks, and what remains unverified. Mark inference as inference. Commit phase 1 on the branch.

## Phase 2: design the technical grill-me

Create `docs/grill-me-technical/` with the same structure as `docs/grill-me/`, adapted. Use `lean-worker` agents (sonnet) to draft the bulk, but you write the ranking, the defaults and the script.

- `00-prep-summary.md`: one page, the 10 most consequential technical questions, top risks, and which choices lock in the most.
- `ask-first.md`: a ranked list of at most 25 technical questions, ordered so each follows the ones it depends on, grouped into blocks (for example: data and sources; extraction and labelling; storage and model of the graph; statistics and display; models and hosting; privacy and permissions; application and delivery; build versus buy). Each item uses the same fields as `docs/grill-me/ask-first.md`: why it is on the list, options, recommended default, depends on, covers. Every question must meet the plain-language rules above, and each option must say what it means for cost, speed, risk and the settled constraints. Where the right answer is a fact a search could settle, it does not belong here; it goes to `answerable-by-research.md`.
- `answerable-by-research.md`: facts the interview needs that remain unknown after phase 1, ranked, with what each would change. Run the few that block the top of the list before you finish, as extra lane agents with files under `docs/technical/`.
- `interview-script.md`: adapt `docs/grill-me/interview-script.md`. Keep the one-question-at-a-time loop, the use of the AskUserQuestion tool with the recommended option first, the block playbacks, the "skip, later, research it" options, and the recording rules. Add three rules from the first interview: write each question so it stands alone for someone who has not read the files, and re-ask in plainer words if Michael says it is unclear; never make "challenge a settled decision" a surprise, state it in the question; and let Michael choose a custom answer or "all of the above" without arguing, then record the technical consequence.
- `red-team.md`: a short adversarial pass on the technical design (what breaks at pooled scale, what fails a firm security review, where the model errors compound, where Swiss and US data diverge). Use one `michael-evidence-reviewer` or a separate agent so it is independent of the author.
- `question-bank.md`: only if useful. The ranked list is the thing that is used. Do not pad it.

Do not run the interview. Do not edit `docs/00-project-overview.md`.

## Phase 3: hand over

1. Write the prompt for the interview session as `prompts/05-run-technical-grill-me.md`, modelled on `prompts/03-research-then-grill-me.md` phase 2: read the new files, run the technical interview exactly as the new script says, record in `docs/grill-me-technical/answers.md`, propose (never apply without approval) edits to the overview and to a new `docs/technical/design-decisions.md`, and end with a report.
2. Commit everything on the branch. Do not push unless Michael says so in the chat.

## Done means

- `docs/technical/` has one file per lane plus `00-synthesis.md`, with sources and access dates, and unverified claims marked.
- `docs/grill-me-technical/` has the prep summary, the ranked list of at most 25 questions, the answerable-by-research list, the script and the red-team file.
- `prompts/05-run-technical-grill-me.md` exists and is ready to paste.
- No product code, installs, accounts, contact with vendors or dataset downloads.
- Everything committed, nothing pushed.

## Report

End with: the number of options mapped per layer, the five layers where Michael's choice changes the most, the top 5 technical risks, what remains unverified, and the path of the interview prompt.
