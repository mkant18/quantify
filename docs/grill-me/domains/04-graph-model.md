# 04 Graph model and granularity

Prepared 2026-12-01 for the grill-me interview. No research synthesis existed at the time (`docs/research/` empty). All access dates 2026-12-01.

## Top 3

1. Q4.1: What is the statistical unit ("wording")? Every count, denominator and flag hangs on it.
2. Q4.4: Do clean contracts (no known dispute) go in the graph? Without them there is no denominator and the product is just a list of bad clauses.
3. Q4.6: Is "triggered-by" one clause, or a set of interacting clauses? Cap + indemnity + carve-out disputes break a one-clause edge.

## What we already know

- CUAD v1: 510 commercial contracts, 41 clause categories, 13,000+ labels, CC BY 4.0, built for M&A-style review. https://www.atticusprojectai.org/cuad (2026-12-01); https://arxiv.org/abs/2103.06268 (2026-12-01). It is a clause-TYPE taxonomy; it does not define wording patterns inside a type.
- LEDGAR: about 100,000 provisions, 12,000+ labels, 60,000+ SEC contracts, built semi-automatically (noisy). https://aclanthology.org/2020.lrec-1.155 (via search summary, 2026-12-01).
- Stanford Material Contracts Corpus: 1,038,766 SEC-filed contracts (2000 to 2023), metadata mostly ML-generated and possibly wrong, licence CC BY-NC-SA 4.0 (commercial use needs permission). https://mcc.law.stanford.edu/ (via search summary, 2026-12-01). I saw no contract-to-litigation links; that would need a separate source (not confirmed against the site).
- SALI LMSS: open taxonomy of matters, documents, areas of law, etc. Sources disagree on size ("almost 10,000" vs "over 11,000" tags); spec licence CC BY-ND; an OWL form exists; v3 in progress. https://sali.org/Using-the-LMSS ; https://www.artificiallawyer.com/2022/03/09/the-standardisation-movement-grows-as-sali-releases-lmss-2-0/ (2026-12-01). The sali.org front page does not say it covers contract clause types (https://sali.org/, 2026-12-01).
- Clause interaction is a known practitioner issue: a cap on "all claims" is generally read to reach indemnity unless carved out; fixes are carve-outs or a separate indemnity cap. https://docket.acc.com/node/4168 ; https://www.americanbar.org/groups/intellectual_property_law/publications/landslide-extra/limitations-of-liability/ (2026-12-01). I found no empirical study quantifying this (one query only).
- Property graph vs RDF: Neo4j (vendor) says property graphs are an application/analytics model and RDF cannot distinguish multiple same-type edges between two nodes without reification. https://neo4j.com/blog/rdf-vs-property-graphs-knowledge-graphs/ (2026-12-01). A Dagstuhl paper proposes property graphs for law versioning: https://drops.dagstuhl.de/storage/08tgdk/tgdk-vol004/tgdk-vol004-issue002/TGDK.4.2.4/TGDK.4.2.4.pdf (2026-12-01). One legal GraphRAG comparison reported RDF recovered more information on harder questions (search summary; that is retrieval, not Quantify's use). I found no independent benchmark for contract statistics.
- Overview section 7 settles: clause-level patterns and outcomes, anonymized at build, graph-based not graph-RAG. Not re-asked below.

## Critique of the section 9 strawman

- **No denominator logic.** Statistics "attach to Clause pattern", but nothing requires storing the no-dispute contracts that share the pattern. Clean contracts are implied by "Contract contains Clause instance" but never named as a requirement. Biggest hole (Q4.4).
- **Triggered-by is Dispute to one Clause instance.** Real disputes turn on interactions (cap, indemnity, carve-out, definitions). A single edge forces a lossy judgment or false single-clause attribution (Q4.6).
- **"Clause pattern" is one flat layer.** The overview says type is too coarse and exact text too fine, yet the sketch has one pattern level. A hierarchy (type > pattern > variant) is probably needed so thin patterns can borrow strength from their parent type (Q4.1, Q4.2).
- **No pattern versioning.** Patterns anchor the stats. If one is split or merged, historical counts change. Nothing handles that (Q4.3).
- **No time.** No signing date, dispute filing date or vintage. Disputes lag contracts by years, so recent contracts look clean because they are young (right-censoring) (Q4.7).
- **No amendments, restatements or related agreements.** Master agreement plus SOWs plus amendments is the norm. One "Contract" node misattributes clauses and disputes (Q4.5).
- **No negotiation history.** Not essential for outcomes, but it is where bargaining power lives, which confounds results. Probably defer (Q4.8).
- **Deal context as a node is odd.** Size band, industry, jurisdiction are covariates, not entities. Make them properties unless you want to traverse by them. Governing law and forum are also separate things; the sketch merges them.
- **Resolution and Damages as separate nodes is premature.** Most disputes settle with no disclosed amount. "Reliability" on a Damages node invites false precision; "unknown" must be a first-class state (Q4.9).
- **No party role.** A wording's risk depends on which side it binds. No Party/role in the sketch (Q4.10).
- **Provenance only on one edge.** Instance-of (pattern assignment) is also a model or lawyer judgment and needs method and confidence, or errors there are invisible.
- **Anonymization tension.** Clause instance keeps "the actual text", which may sit badly with anonymization at build (Q4.11).
- **Storage undecided** and it affects versioning and aggregation (Q4.12).

## Questions

### Q4.1: Is the statistical unit a clause type, a lawyer-curated pattern, a data-derived cluster, or exact text?
- Why it matters: Every flag count ("140 contracts, 11 disputes") depends on it. Too coarse hides the gap between "best efforts" and "commercially reasonable efforts"; too fine leaves n=1 everywhere. Overview risk 4 names the problem, not the answer.
- Decision it unlocks: The definition of the node statistics attach to, and the demo flag format.
- Options: A) Lawyer-defined pattern families inside a fixed type taxonomy (explainable, slow, labour-bound). B) Embedding clusters (scales, but drift and hard to explain to a partner). C) Hybrid: type from a taxonomy, pattern defined by a short list of lawyer-readable features (efforts standard, cap basis, carve-outs) extracted by a model (explainable and scalable; needs a feature schema per type).
- Recommended default: C, for 3 to 5 clause types in the demo; features are legible, so a partner can disagree with a pattern rather than a cluster id.
- Depends on: Q4.2; domain 5 (can extraction fill the features reliably?); domain 7 (minimum n per pattern).
- Can research answer it first? partly (how CUAD, LEDGAR and contract-analytics vendors define sub-clause variants; whether anyone publishes pattern-level outcome data).
- Evidence: https://www.atticusprojectai.org/cuad (2026-12-01).

### Q4.2: Which taxonomy is the type layer: CUAD 41, SALI LMSS, LEDGAR labels, or our own?
- Why it matters: The type layer parents every pattern and is the fallback when a pattern is too thin. A licensed taxonomy carries legal and portability consequences.
- Decision it unlocks: The type vocabulary and its licence constraints.
- Options: A) CUAD (CC BY 4.0, free, but M&A-oriented, so gaps for supply and services disputes). B) SALI LMSS (broad, OWL-native, ecosystem value; CC BY-ND spec means no derivatives, and clause-type coverage is unconfirmed). C) Own small taxonomy for the demo, mapped to CUAD ids (fits the chosen dispute types; mapping work later).
- Recommended default: C with a documented CUAD mapping, since CUAD's M&A orientation may not match the demo's dispute types.
- Depends on: Q4.1; domain 2 (which clause types the demo covers); domain 11 (practice area).
- Can research answer it first? yes (check CUAD's category list against candidate demo clause types; check LMSS for clause-level classes and what CC BY-ND means for extending it).
- Evidence: https://www.atticusprojectai.org/cuad ; https://sali.org/Using-the-LMSS (2026-12-01).

### Q4.3: When a pattern definition changes, are historical statistics recomputed, and is the old version kept?
- Why it matters: A split or merge silently changes counts behind a flag someone already relied on. Without versioning a flag cannot be reproduced; with naive recompute the audit trail breaks.
- Decision it unlocks: Whether patterns are immutable-versioned and whether flags cite a taxonomy version.
- Options: A) Immutable pattern versions, `supersedes` edges, stats per version, old versions retained (reproducible; more complexity). B) Overwrite and recompute, changelog only (simple; flags not reproducible). C) Freeze patterns for the demo, design versioning later (cheapest; migration risk).
- Recommended default: C, but store `taxonomy_version` on every instance-to-pattern edge from day one, which makes A possible later at near-zero cost.
- Depends on: Q4.1, Q4.12.
- Can research answer it first? partly (ontology versioning practice; the Dagstuhl paper is about statutes, so related but not the same).
- Evidence: https://drops.dagstuhl.de/storage/08tgdk/tgdk-vol004/tgdk-vol004-issue002/TGDK.4.2.4/TGDK.4.2.4.pdf (2026-12-01).

### Q4.4: Do contracts with no known dispute go into the graph, and how many?
- Why it matters: A rate needs a denominator. Case-derived sources over-represent disputed contracts; if only those are loaded, every wording looks dangerous. Not in section 9.
- Decision it unlocks: Corpus design (contracts-first vs cases-first) and what "exposure" means.
- Options: A) Contracts-first: a large clean corpus (e.g. SEC-filed contracts), attach disputes where found (honest denominator, but "clean" really means "no dispute found", which is biased). B) Cases-first: start from decisions and pull contracts (cheap, no denominator). C) Both, with a per-contract field recording which sources were searched for disputes (most honest, most work).
- Recommended default: C built on A; "no dispute observed" must record the sources searched so absence is not read as evidence.
- Depends on: domain 3 (what data exists); domain 7 (censoring, unobserved settlements).
- Can research answer it first? partly (whether any public corpus links SEC contracts to cases; my one search found none).
- Evidence: https://mcc.law.stanford.edu/ (2026-12-01).

### Q4.5: Is the contract node one document, or an agreement family (master, SOWs, amendments, side letters)?
- Why it matters: Disputes cite the agreement as amended. Without amendments, a clause removed later still gets blamed and counts are wrong.
- Decision it unlocks: Whether there is an Agreement-family node and an `amends` edge, and which version a Clause instance belongs to.
- Options: A) One node per executed document with `amends` edges and effective dates (accurate; more extraction). B) One node per family with consolidated latest text (simple; loses history). C) Demo ignores amendments and says so.
- Recommended default: C, choosing standalone demo contracts; reserve `family_id` and `amends` fields.
- Depends on: Q4.4; domain 5 (can amendments be linked automatically?).
- Can research answer it first? partly (how EDGAR exhibits mark amendments; whether MCC metadata exposes it).
- Evidence: https://mcc.law.stanford.edu/ (2026-12-01).

### Q4.6: Can a dispute be triggered by a combination of clauses, and how is that represented?
- Why it matters: Cap, indemnity and carve-out interplay is a standard drafting and litigation issue. A one-clause edge drops the interaction or inflates the wrong pattern's rate.
- Decision it unlocks: Whether an "Issue" node sits between Dispute and clause instances, and whether stats exist at combination level.
- Options: A) Single edge; interactions captured as clause features (the cap pattern has "carves out indemnity: yes/no") (simple, stats per pattern). B) Issue node with 1..n clause instances and a role per clause (accurate; combination counts become tiny). C) A, plus an Issue node used only for display and provenance.
- Recommended default: A for statistics with a "co-implicated clauses" tag on the edge, because combination-level n will be too small to estimate. Revisit if the demo corpus shows many multi-clause disputes.
- Depends on: Q4.1; domain 5 (labelling multi-clause causes); domain 7.
- Can research answer it first? partly (practitioner sources exist; no empirical study found).
- Evidence: https://docket.acc.com/node/4168 ; https://www.americanbar.org/groups/intellectual_property_law/publications/landslide-extra/limitations-of-liability/ (2026-12-01).

### Q4.7: What time model does the graph carry: signing date only, or signing, filing, resolution and legal-regime dates?
- Why it matters: Disputes lag signing by years, so young contracts look safe. Law changes alter what a wording does. Without dates a flag cannot say "this is a 2010s pattern".
- Decision it unlocks: Required date properties on Contract, Dispute and Resolution, and whether vintage is a covariate or a filter.
- Options: A) Dates as plain properties, vintage computed at query time (cheap). B) Bitemporal (valid time and record time) so label corrections are reproducible (heavy). C) No time in the demo.
- Recommended default: A, plus an `observed_through` date per source so exposure time can be computed.
- Depends on: Q4.4; domain 7 (censoring and survival treatment).
- Can research answer it first? partly (the statistics side is domain 7; data side is which dates public sources give).
- Evidence: none (unsourced).

### Q4.8: Is negotiation history (drafts, redlines, who asked for what) in the graph?
- Why it matters: Wording often reflects bargaining power, which confounds outcomes (risk 1). But redlines are firm-private and absent from public data.
- Decision it unlocks: Whether the schema reserves Draft/Revision nodes now and whether the demo mentions it.
- Options: A) Out of the demo; later firm-private extension. B) Minimal "negotiated: yes/no, concession direction" property. C) Full revision graph (only possible with firm data).
- Recommended default: A. It cannot be shown with public data; put it on the roadmap, not the schema.
- Depends on: domain 3 (will the firm supply drafts?); domain 2.
- Can research answer it first? no (scope call for Michael).
- Evidence: none.

### Q4.9: How are unknown and partial outcomes (confidential settlement, no damages figure) represented?
- Why it matters: Overview risk 2: most disputes settle quietly. If missing damages become null or zero, medians are biased. The sketch's Damages node implies a value exists.
- Decision it unlocks: Whether Resolution carries an outcome enum (judgment, settled-undisclosed, dismissed, withdrawn, unknown) and whether Damages is a typed property (awarded, claimed, estimated, undisclosed) instead of a node.
- Options: A) Damages as properties with status and source; "undisclosed" explicit (simple). B) Damages as a node, several estimates per dispute (supports claimed vs awarded; heavier). C) Coarse bucket only (low, medium, high, undisclosed).
- Recommended default: A with claimed and awarded as separate fields; the demo will have few of either and a node adds nothing.
- Depends on: domain 3; domain 7 (selection bias).
- Can research answer it first? partly (what damage fields public decisions reliably give).
- Evidence: none (unsourced).

### Q4.10: Does the graph record party role (supplier or buyer, licensor or licensee) and which side the clause binds?
- Why it matters: "Best efforts" binds one party. Shown to the other side's lawyer, the same flag means the opposite.
- Decision it unlocks: Whether Clause instance has `obligates_party` / `benefits_party` and whether flags are side-specific.
- Options: A) Roles as properties on the clause instance (extractable; moderate effort). B) Party nodes with role edges (enables counterparty analysis; raises anonymization issues). C) No role in the demo.
- Recommended default: A. Cheap now, and flag wording depends on it.
- Depends on: Q4.1; domain 1 (which side the user acts for); domain 8 (party nodes and anonymization).
- Can research answer it first? no.
- Evidence: none.

### Q4.11: Which nodes survive anonymization: is the clause text stored in the graph, or only ids and features?
- Why it matters: Section 7 says clause-level patterns and outcomes are stored, anonymized at build. Section 9 keeps "the actual text" in Clause instance, which can re-identify a deal. I am not challenging the decision; I am asking which node types it leaves standing.
- Decision it unlocks: Whether Clause instance stores text, and how provenance click-through works.
- Options: A) Keep text, drop party names (provenance works; text can identify the deal). B) Text in a restricted store; graph holds ids, hashes and features only (safer; click-through needs access control). C) Public-data demo only, defer.
- Recommended default: C for the demo, but build the separation of B so it is not a rewrite.
- Depends on: domain 8 (rules and re-identification risk); domain 9 (access control).
- Can research answer it first? partly (domain 8 research).
- Evidence: none.

### Q4.12: Property graph, RDF/OWL, or relational tables with a graph view?
- Why it matters: Statistics are mostly counts and joins; traversals are shallow (contract to clause to pattern to dispute). The choice affects tooling, versioning and who can query it.
- Decision it unlocks: The datastore and schema language for the demo.
- Options: A) Property graph (e.g. Neo4j): edges with properties (provenance, confidence) are natural; weaker formal validation. B) RDF/OWL/SHACL: aligns with SALI's OWL form and has strong validation; edge properties need reification, steeper learning. C) Relational (e.g. Postgres) node and edge tables, with a graph visualisation on top: best for counts, intervals and audit.
- Recommended default: C for the demo; the workload is aggregation with provenance, not multi-hop traversal. Keep node and edge tables so a move to A is cheap. This only partly challenges "graph-based" in section 7: the model stays a graph, but need not live in a graph database.
- Depends on: Q4.3, Q4.11; domain 9.
- Can research answer it first? partly (no independent benchmark found; check what comparable legal knowledge-graph products use).
- Evidence: https://neo4j.com/blog/rdf-vs-property-graphs-knowledge-graphs/ (vendor); https://drops.dagstuhl.de/storage/08tgdk/tgdk-vol004/tgdk-vol004-issue002/TGDK.4.2.4/TGDK.4.2.4.pdf (2026-12-01).

### Q4.13: What is the minimum node and edge set for the demo?
- Why it matters: The sketch has 7 node types and 7 edge types. Building all of them delays the one thing a firm needs to see: a believable flag with provenance.
- Decision it unlocks: The cut line for the demo schema and the "later" list.
- Options: A) Contract, Clause instance, Clause pattern, Dispute, Outcome (damages as properties), `triggered-by` with provenance; context as Contract properties. B) The full section 9 set. C) A plus Agreement family and party role.
- Recommended default: A. Context, Resolution and Damages collapse into properties; amendments, negotiation history and interactions are reserved, not built.
- Depends on: Q4.1, Q4.4, Q4.5, Q4.9; domain 2.
- Can research answer it first? no (demo scope call for Michael).
- Evidence: none.

## Notes for the interviewer

- Several sources above are search-result summaries (LEDGAR figures, MCC contents, LMSS size). Verify against primary pages before quoting them to Michael.
- Finding no empirical study of clause-combination effects in one search means "not found", not "does not exist".
