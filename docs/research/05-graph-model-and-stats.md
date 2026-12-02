# Lane 5: Graph data model and statistics
Researched: 2026-12-01   Agent: Lane 5 research agent (Claude)

All "accessed" dates below are 2026-12-01. Items labelled **Recommendation** are my own design reasoning, not sourced facts. About 22 searches/fetches were used. Most search tool summaries were secondary; where I only have a search snippet I say so.

## Bottom line

Use a **property graph** for the demo (recommended: Neo4j Community Edition, or a Kuzu-fork if an embedded database is wanted), and keep all statistics in Python/Stan outside the database; the graph's job is provenance and traversal, not computation. Reuse ontologies only as **labels and identifiers** (ECLI/ELI for citing cases and statutes, SALI LMSS for matter and clause-type vocabulary, CUAD's 41 categories as the demo's clause taxonomy), not as the storage model; LKIF, FIBO and LegalRuleML are too heavy or the wrong domain. Canonicalise clauses with a **hybrid**: a fixed clause-type taxonomy first, then embedding clustering inside each type, with a lawyer-approved "pattern" version. For the numbers, use a **hierarchical (partially pooled) Bayesian model with exposure time and censoring**, a separate severity model, and explicit sensitivity bounds for undisclosed outcomes. The section 9 strawman is missing the most important thing: **contracts that never had a dispute, and for how long they were watched** (the denominator). Without that, no rate can be computed. A revised minimal schema is in "Implications".

## Findings

### A. Ontologies and standards

1. **LKIF Core** is an OWL ontology of basic legal concepts from the EU ESTRELLA project, organised as 15 modules, intended for exchanging legislation, cases and policy. It is academic (2007 to 2009 papers) and the GitHub repo is the practical access point; I did not check maintenance activity. Fit: conceptual inspiration (Norm, Legal Action, Agent roles), not something to load. Source: https://en.wikipedia.org/wiki/Legal_Knowledge_Interchange_Format ; https://github.com/RinkeHoekstra/lkif-core (accessed 2026-12-01). Confidence: single-source (search summary of secondary pages).

2. **LegalRuleML** is an OASIS Standard (v1.0, 30 August 2021), an XML rule language that models obligations, permissions, prohibitions, violations and penalties, defeasibility (rules overridden by exceptions), authorship and time-varying validity. Fit: it formalises what a clause *means* as machine-executable rules; Quantify only needs what a clause *is and what happened*, so skip it for the demo. Source: https://docs.oasis-open.org/legalruleml/legalruleml-core-spec/v1.0/legalruleml-core-spec-v1.0.html (accessed 2026-12-01). Confidence: verified (primary source).

3. **Akoma Ntoso (LegalDocML)** is an OASIS Standard XML vocabulary for legislative, parliamentary and judicial documents; its TC scope explicitly includes court judgments and contracts. It aligns with CEN MetaLex and with ELI / URN:LEX naming. Fit: a possible structural markup for contracts and judgments (clause boundaries, cross-references), useful later; heavy for a demo. Source: https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=legaldocml (accessed 2026-12-01). Confidence: single-source.

4. **ELI (European Legislation Identifier)** gives each legal text a URI built from template components, with metadata embedded as RDFa or JSON-LD and a data model following FRBR and aligned with Schema.org's legal extension. Fit: use for citing statutes and regulations in EU contexts; limited relevance for US/Canadian demo data. Source: https://eur-lex.europa.eu/eli-register/about.html (accessed 2026-12-01). Confidence: single-source (primary, but one page).

5. **ECLI (European Case Law Identifier)** has five colon-separated parts: ECLI, country code, court code, year, case-specific number. Introduced by Council Conclusions 2011/C 127/01; revised ("ECLI 2.0") by Council conclusions of 7 October 2019; voluntary for member states; EU courts have assigned ECLIs to decisions since 1954. Fit: a good stable key for any European dispute node. For US and Canadian cases, other citation schemes apply (neutral citations, docket numbers); I did not research these. Sources: https://e-justice.europa.eu/topics/legislation-and-case-law/european-case-law-identifier-ecli_en ; https://en.wikipedia.org/wiki/European_Case_Law_Identifier (accessed 2026-12-01). Confidence: verified (two sources, one official).

6. **FIBO** (Financial Industry Business Ontology) is an OWL ontology of financial business concepts, hosted by the EDM Council and standardised by OMG. I could not confirm from the page that it covers contract clauses or disputes. Fit: only if the demo narrows to loan or derivatives agreements and wants counterparty and instrument vocabulary. Source: https://spec.edmcouncil.org/fibo/ (accessed 2026-12-01). Confidence: single-source; coverage of contracts unconfirmed.

7. **SALI LMSS (Legal Matter Specification Standard)** is described as an open-source standard taxonomy for classifying matters, time, documents and organisations. Size, format and licence were not stated on the page I fetched. Fit: the most relevant "other" standard for a law-firm product, since firms already use it for matter and practice-area tagging (that last point is my inference, not confirmed). Source: https://sali.org/ (accessed 2026-12-01). Confidence: single-source.

8. **CUAD (Contract Understanding Atticus Dataset)** is 510 commercial contracts with 41 clause categories and over 13,000 expert labels, licensed CC BY 4.0, from the NeurIPS 2021 datasets track. Fit: the ready-made clause-type taxonomy and extraction benchmark for the demo. It has no dispute outcomes. Source: https://www.atticusprojectai.org/cuad (accessed 2026-12-01). Confidence: single-source (primary).

9. **Recommendation (design):** no existing standard models "clause X was alleged to have caused dispute Y with cost Z", so Quantify's core schema is new. Borrow identifiers (ECLI, ELI), vocabularies (CUAD categories, SALI) and metadata fields; do not adopt a reasoning ontology.

### B. Property graph versus RDF, and database choice

10. Neo4j (a vendor, so advocacy) argues RDF is a W3C data-exchange standard while property graphs are an application database model, and that plain RDF cannot attach properties to a relationship. RDF-star / SPARQL-star (e.g., in GraphDB) closes that gap by annotating statements directly. Source: https://neo4j.com/blog/rdf-vs-property-graphs-knowledge-graphs/ (accessed 2026-12-01). Confidence: single-source, vendor-biased. I could not confirm RDF-star's W3C status.

11. GQL, the ISO property-graph query language, was published as ISO/IEC 39075:2024 on 12 April 2024. Cypher is the de facto implementation in practice. Sources: https://webstore.iec.ch/publication/94107 ; https://en.wikipedia.org/wiki/Graph_Query_Language (accessed 2026-12-01). Confidence: verified.

12. Neo4j Community Edition is GPLv3; Enterprise is under a commercial licence and adds backups, clustering and failover. Neo4j also advertises a free Startup License for Enterprise (50 employees or fewer) and free-for-development Desktop. I could not confirm a single-database limit in Community. Source: https://neo4j.com/licensing/ ; https://community.neo4j.com/t/what-is-the-major-difference-between-community-and-enterprise/75258 (accessed 2026-12-01). Confidence: verified for licence split (two sources).

13. Kuzu (embedded graph database, MIT-licensed) was acquired by Apple; its GitHub repo was archived on 10 October 2025. A community fork, LadybugDB (MIT), exists; FalkorDB has an embedded mode under SSPL. I did not verify the fork's maintenance or licence. Source: https://uwaterloo.ca/computer-science/news/waterloo-based-graph-database-start-up-kuzu-acquired-apple ; https://9to5mac.com/2026/02/11/kuzu-database-company-joins-apples-list-of-recent-acquisitions/ (accessed 2026-12-01). Confidence: verified for acquisition and archive (two sources); fork details single-source.

14. **Recommendation (pick):** a **property graph**, because (a) the central object is an edge with its own evidence, judge and confidence (the "triggered-by" edge), which property graphs hold natively; (b) the team will write traversal queries ("all disputes linked to this pattern"), which Cypher/GQL handles well; (c) RDF's reasoning strengths (OWL inference) are not needed. Specific pick for the demo: **Neo4j Community** (largest tooling and documentation, GPLv3 is fine for an internal demo; revisit if Quantify is ever distributed to a firm's servers). Avoid Kuzu itself (archived). A plain Postgres with edge tables would also work at demo scale; a graph database earns its place only if the demo shows path queries. Export to RDF/JSON-LD later if a firm wants interoperability. Not sourced.

### C. Canonicalising clauses into patterns

All of this subsection is design reasoning except where cited.

15. **Plain English:** a "pattern" is a family of wordings that a lawyer would say mean the same thing for risk purposes ("best efforts" supplier obligations, however phrased). Three ways to make families:
   - **Taxonomy-based:** lawyers define the list (CUAD's 41 types, or finer sub-types such as "efforts: best / reasonable / commercially reasonable") and a model or rules assign each clause. Pros: explainable, stable, lawyers can audit it, matches how firms already talk. Cons: coarse unless sub-types are written by hand; labour-heavy; misses unanticipated wording differences.
   - **Embedding clustering:** convert each clause to a vector and group by similarity (HDBSCAN, agglomerative). Pros: finds variants nobody listed, scales. Cons: clusters shift when the model or data changes; clusters can group by topic or length instead of risk-relevant meaning; a negation or a carve-out ("except for gross negligence") can barely move the vector yet change the legal meaning; hard to explain to a partner.
   - **Hybrid (recommended):** fixed clause-type taxonomy first (CUAD categories), then embedding clustering *within* a type, then a lawyer reviews and names each cluster and fixes its definition; a small set of lawyer-defined "risk-relevant features" (e.g., has cap, has carve-outs, efforts standard, mutual or one-way) can be extracted as structured tags so patterns can be compared on meaningful axes and not only on vector distance.
16. **Technical:** treat patterns as versioned (pattern id plus version), keep the instance-to-pattern link many-to-many with a similarity score, and never overwrite old assignments when re-clustering (otherwise statistics silently change). Evaluate cluster quality by checking that lawyers agree that members "mean the same thing", not just by silhouette scores.
17. **Evidence in the literature (thin):** a 2025 paper combined Top2Vec text embeddings with Node2Vec graph embeddings and KMeans on the ACORD and CUAD contract datasets and reports the hybrid beat text-only or graph-only (https://arxiv.org/html/2509.00990v1); a judgment-key-points paper found HDBSCAN beat agglomerative clustering on Legal-BERT embeddings in manual evaluation (https://arxiv.org/pdf/2212.12238); ContractBERT reports a contract-tuned encoder clusters clauses by type more cleanly than generic BERT (https://arxiv.org/pdf/2110.15794). Accessed 2026-12-01. Confidence: single-source each; I found no study of clause clustering for *risk-relevant* equivalence, which is Quantify's actual need.

### D. Statistics, each in plain English first

18. **Partial pooling / hierarchical Bayesian models / shrinkage.**
   *Plain English:* if a wording appeared in 5 contracts and 1 had a dispute, "20%" is mostly noise. Instead of trusting each wording's own tiny record, the model assumes wordings of the same kind are related, estimates how much they really differ from each other, and pulls each wording's estimate toward the group average, strongly when data are thin and barely when data are plentiful. That pull is "shrinkage". Stan's case study frames it as three options: complete pooling (everyone identical), no pooling (everyone separate), and partial pooling, the middle path where each item has its own rate informed by all items.
   *Technical:* for pattern j with n_j contracts and y_j disputes, y_j ~ Binomial(n_j, p_j), logit(p_j) = mu + u_j, u_j ~ Normal(0, tau). The between-pattern spread tau controls pooling: tau near 0 gives complete pooling, large tau gives no pooling (eight-schools tutorials describe this). Extend to levels (pattern within clause type within contract family) and add covariates (deal size, jurisdiction). Prior on tau (e.g., half-normal) matters when there are few groups: **recommendation** to run prior sensitivity checks. Sources: https://mc-stan.org/users/documentation/case-studies/pool-binary-trials.html ; https://mc-stan.org/rstanarm/articles/pooling.html (Carpenter et al.); https://www.tensorflow.org/probability/examples/Eight_Schools (accessed 2026-12-01). Confidence: verified (multiple sources on the concepts). The beta-binomial variant and the exact formulas above are standard but I did not source them separately.

19. **Rare events.**
   *Plain English:* when an event is rare, ordinary regression tends to understate its probability and gives wild estimates when a wording has zero or one event. Fixes either add mild prior information (Bayesian priors, or Firth's penalised likelihood) or correct the bias directly.
   *Technical:* King and Zeng (2001, Political Analysis) show standard logistic regression can underestimate rare-event probabilities and propose a bias correction plus guidance on sampling designs; critics say the correction can overcorrect, and Firth's penalised likelihood is a common alternative. In a Bayesian hierarchical model, the prior and pooling do this job. Sources: https://gking.harvard.edu/publication/logistic-regression-in-rare-events-data/ ; https://arxiv.org/pdf/2101.07620 (accessed 2026-12-01). Confidence: verified (two sources).

20. **Survival / time-to-event models and censoring.**
   *Plain English:* a contract signed last year with no dispute is not a "no dispute" yet; it is a "no dispute so far". A contract running 10 years with no dispute is stronger evidence than one running 1 year. Counting disputes per contract ignores this. Survival analysis uses how long each contract was observed (exposure) and treats "not yet" as partial information ("censored"), not as zero.
   *Technical:* model the hazard of a dispute over contract age with right-censoring at observation end, and left-truncation for contracts entering the data late (e.g., from a litigation database that only sees the contract once a dispute starts). Options: piecewise-exponential (Poisson with exposure offset; easy to make hierarchical, **recommended** for the demo), Cox, or parametric Weibull. Source for the competing-risks tooling is in finding 21; the general survival background above is standard methodology I did not source separately. Confidence: unverified (stated from general knowledge).

21. **Competing risks (settle versus judgment versus terminate).**
   *Plain English:* a dispute can end by settlement or by a court ruling, and a contract can end by expiry or termination before any dispute. These outcomes compete, and treating the others as simple "not yet" gives a biased answer (one guide notes that ignoring competing events biases the Kaplan-Meier estimate upward).
   *Technical:* cause-specific hazard models censor at competing events; Fine-Gray models the subdistribution hazard and maps to cumulative incidence; the two answer different questions, and some methodologists advise cause-specific models for prediction. A Belgian working paper treated settlement and trial judgment as separate exits and found judge characteristics affect time to judgment but not time to settlement; a Princeton student thesis on securities class actions found a sign reversal only visible through competing-risks analysis (student work, unreviewed). Sources: https://casrai.org/guides/competing-risks-cumulative-incidence-fine-gray-model ; https://www.cesifo.org/DocDL/cesifo1_wp6450.pdf ; https://theses-dissertations.princeton.edu/entities/publication/762965e6-cf6d-4f41-993c-50ae88386412 (accessed 2026-12-01). Confidence: single-source for litigation applications; verified for the methods (several sources).

22. **Settled, undisclosed and unobserved outcomes (selection and informative missingness).**
   *Plain English:* disputes that settle quietly are missing from the record, and the ones that reach a public judgment are not a random sample. Priest and Klein's classic selection argument says litigated disputes differ systematically from all disputes, because some cases are more likely to settle than others. The "50% win rate" prediction itself is weakly supported and depends on symmetric stakes; the selection insight is the robust part. So the visible data cannot be taken at face value, and the honest output is a range under stated assumptions, not one number.
   *Technical:* (i) model the dispute count and outcome status as separate layers: P(dispute), P(outcome type | dispute), P(amount disclosed | settled), amount | disclosed; (ii) treat undisclosed amounts as censored or missing-not-at-random, not as zero and not as ignorable; (iii) run **sensitivity / tipping-point analysis**: vary a non-identifiable parameter (e.g., undisclosed settlements are k times larger or smaller than disclosed) and report the range, in the style of Scharfstein's "censoring bias function" approach; inverse-probability-of-censoring weighting helps only if the weights' drivers are measured, and is sensitive to violations of non-informative censoring. Sources: https://www.rand.org/pubs/reports/R3032.html ; https://www.yalejreg.com/wp-content/uploads/11.-Klerman-Lee.-The-Selection-of-Disputes-at-Forty.-Print-1.pdf ; https://arxiv.org/html/2405.15740v1 ; https://arxiv.org/pdf/2411.16902 (accessed 2026-12-01). Confidence: verified for selection (several sources); single-source for the sensitivity-analysis framing. I found nothing specific to undisclosed settlement amounts.

23. **Confounders.**
   *Plain English:* a risky wording may sit in risky deals (large, cross-border, aggressive counterparties), so the wording gets blamed for the deal. Fix: compare like with like, i.e., include deal size, jurisdiction, industry, forum and counterparty type in the model, and say plainly that unmeasured factors remain. A subtle one: lawyers deliberately pick wording based on how risky they think the deal is, so wording can be a *symptom* of risk.
   *Technical:* include confounders as covariates (or hierarchical effects) in the hazard or logistic model; check overlap (are there both patterns in each deal-size band?); optionally use propensity scores or doubly robust estimators; report E-value-style sensitivity ("how strong would an unmeasured confounder need to be to explain this away"; VanderWeele and Ding 2017, Annals of Internal Medicine, found only as a citation in my search, not read). The product should say "associated with", never "caused". Confidence: unverified for the specifics (standard methodology stated from general knowledge); E-value citation single-source.

24. **Data-source structure problem (Recommendation, design reasoning).** Public case law gives disputes with no denominator (you see only contracts that failed); public contract repositories give denominators with no outcomes. A numerator-only sample supports only relative claims (e.g., "this wording is over-represented among disputes", like a case-control design), not absolute rates. Absolute rates need either a firm's own full contract book with its own disputes, or an external base rate to anchor on. This should shape how the demo is framed.

### E. Critique of the strawman graph (section 9)

All **Recommendation / design reasoning**, based on the overview plus the findings above.

- **No exposure or observation window.** Contract needs effective date, term, end/termination reason, and an observation window (when we started and stopped being able to see disputes). Without it there is no denominator and no censoring.
- **No "no dispute" and "cause unknown" states explicitly.** The graph only draws edges for disputes. Add a data-completeness flag per contract (is this contract's dispute history actually known, or just not seen?).
- **"Triggered-by" as a single edge is too simple.** Causes are often several clauses, partial, or none (fraud, non-performance, a facts dispute). Make attribution its own node linking dispute, optional clause instance, role (primary / contributing / mentioned), judge type (court / lawyer / model), evidence span, confidence, and allow multiple competing attributions. Include an explicit "no clause attributable" option.
- **Dispute-to-contract should be many-to-many** (disputes span a master agreement plus order forms or amendments), and contracts need a "related contract" edge (amendment, master/child).
- **Resolution and Damages as separate nodes is over-built and lossy.** Merge into Outcome with mode (settled / judgment / award / withdrawn / ongoing / unknown) and an amount with a required status field (disclosed / undisclosed / non-monetary / estimated / unknown), currency, date (for inflation), and basis (claimed / awarded / paid / legal costs). Legal costs are a different cost than damages and both matter to the pitch.
- **Deal context as a node is unnecessary.** Size band, industry and governing law are attributes of the contract; only use nodes where you traverse or share them (jurisdiction, forum, counterparty type).
- **Missing: Source node.** Every contract, dispute and judgment needs a provenance record (document, URL or firm file, date, reliability), since provenance is the product's selling point.
- **Missing: party, drafter and negotiation history.** Who proposed the wording and who won the point is a confounder and a feature. Probably later, but the schema should not block it.
- **Missing: clause interactions and position.** Wordings matter in combination (efforts clause plus a termination right); store clause order and allow an optional "co-occurs with" feature at the pattern level.
- **"Statistics live on the pattern" mixes derived and raw data.** Keep estimates in a separate, versioned derived layer keyed to (pattern version, stratum, model run), so a number can be reproduced and an estimate never silently changes.
- **Clause pattern needs versioning and a similarity score on the instance-of edge** (see finding 16); also instances should store a text hash and span, not necessarily full text, to ease anonymisation.

## What I could not find or confirm

- Whether FIBO covers contract clauses or disputes (the page did not say).
- SALI LMSS size, format and licence; whether firms actually use it widely for matter tagging.
- Whether Neo4j Community has a single-database limit; current maintenance status and licence of LadybugDB and other Kuzu forks; Neo4j's current terms were seen only via search snippets.
- RDF-star's current W3C status.
- Any published study that clusters contract clauses by risk-relevant meaning, or links clause wording to dispute rates (this appears to be a real gap, but absence of search hits is not proof).
- Any source on statistical treatment of undisclosed settlement amounts specifically; the Heckman selection approach was not covered by results.
- The Princeton thesis and Belgian paper were seen as search summaries, not read in full.
- The beta-binomial hierarchical rare-event treatment in Gelman et al., Bayesian Data Analysis, and the E-value paper itself were not read.
- Citation schemes for US/Canadian case law (neutral citations, CourtListener-style ids) were not researched.
- Basic survival analysis (Kaplan-Meier, Cox, left-truncation), propensity scores, and Stan/PyMC tooling are described from general knowledge without sources here.

## Implications for Quantify

1. **Pick:** property graph, Neo4j Community for the demo; statistics outside the database in Python with Stan or PyMC (recommendation).
2. **Revised minimal schema (recommendation).** Nodes and key properties:
   - **Source**(id, kind, url_or_file, date, reliability)
   - **Contract**(id, type, effective_date, term_end, termination_reason, governing_law, forum_clause, size_band, industry, party_types, obs_start, obs_end, dispute_history_known: yes/no/partial, source_id)
   - **ClauseInstance**(id, contract_id, position, clause_type [CUAD/SALI label], text_hash, span, structured_tags)
   - **Pattern**(id, version, clause_type, definition, review_status)
   - **Dispute**(id, filed_date, forum, case_id [ECLI or docket], status, source_id)
   - **Attribution**(id, dispute_id, clause_instance_id or "none", role, judged_by [court/lawyer/model], evidence_span, confidence)
   - **Outcome**(id, dispute_id, mode, date, amount, amount_status, currency, basis [claimed/awarded/paid/costs], source_id)

   Edges: Contract-CONTAINS->ClauseInstance; ClauseInstance-INSTANCE_OF{similarity, method}->Pattern; Dispute-INVOLVES->Contract (many); Attribution-ABOUT->Dispute and -POINTS_TO->ClauseInstance; Dispute-HAS_OUTCOME->Outcome; Contract-RELATED_TO{amends/child_of}->Contract; everything -FROM->Source. A separate derived table (not graph) holds estimates by (pattern version, stratum, model run).
3. **Estimation plan for the demo:** hierarchical Poisson/piecewise-exponential model with exposure offset for dispute rate; separate severity model (log-scale, with a censoring or missing layer for undisclosed amounts); expected exposure combined by simulation to give an interval; every flag shows the sensitivity range for undisclosed outcomes and the covariates adjusted for; wording stays "associated with".
4. **The demo's biggest design risk is the data shape (finding 24):** do not claim absolute rates from litigation-only or contract-only public data. Either build a synthetic/semi-synthetic demonstration with clearly labelled assumptions, or limit public-data claims to relative over-representation.
5. **Reuse list:** CUAD categories as the clause-type taxonomy, SALI vocab for matter and practice area, ECLI/ELI for citation keys; skip LKIF, LegalRuleML and FIBO for now.

## Open questions this raises for Michael

1. For the demo, is a **fully synthetic or semi-synthetic graph** acceptable (to show the full flag with real statistical machinery), or must every number trace to real public cases?
2. Who is the authority on **pattern definitions**: do you want a lawyer to review and name patterns, and roughly how much lawyer time is realistic?
3. Is the target firm's own contract book likely to include **contracts with no dispute and their full history**, or only matters the firm worked on when something went wrong? This determines whether absolute rates are possible at all.
4. Should the product's cost number include **legal fees**, not just damages and settlements?
5. Are you comfortable with a **GPLv3** database (Neo4j Community) for the demo, or do you prefer a permissive or embedded option?
6. Which jurisdictions does the demo cover (this decides ECLI/ELI versus US/Canadian citation keys)?

## Sources (full list; all accessed 2026-12-01)

- https://docs.oasis-open.org/legalruleml/legalruleml-core-spec/v1.0/legalruleml-core-spec-v1.0.html
- https://eur-lex.europa.eu/eli-register/about.html
- https://www.oasis-open.org/committees/tc_home.php?wg_abbrev=legaldocml
- https://spec.edmcouncil.org/fibo/
- https://www.atticusprojectai.org/cuad
- https://sali.org/
- https://en.wikipedia.org/wiki/Legal_Knowledge_Interchange_Format
- https://github.com/RinkeHoekstra/lkif-core
- https://e-justice.europa.eu/topics/legislation-and-case-law/european-case-law-identifier-ecli_en
- https://en.wikipedia.org/wiki/European_Case_Law_Identifier
- https://neo4j.com/blog/rdf-vs-property-graphs-knowledge-graphs/
- https://webstore.iec.ch/publication/94107
- https://en.wikipedia.org/wiki/Graph_Query_Language
- https://neo4j.com/licensing/
- https://community.neo4j.com/t/what-is-the-major-difference-between-community-and-enterprise/75258
- https://uwaterloo.ca/computer-science/news/waterloo-based-graph-database-start-up-kuzu-acquired-apple
- https://9to5mac.com/2026/02/11/kuzu-database-company-joins-apples-list-of-recent-acquisitions/
- https://arxiv.org/html/2509.00990v1
- https://arxiv.org/pdf/2212.12238
- https://arxiv.org/pdf/2110.15794
- https://mc-stan.org/users/documentation/case-studies/pool-binary-trials.html
- https://mc-stan.org/rstanarm/articles/pooling.html
- https://www.tensorflow.org/probability/examples/Eight_Schools
- https://gking.harvard.edu/publication/logistic-regression-in-rare-events-data/
- https://arxiv.org/pdf/2101.07620
- https://casrai.org/guides/competing-risks-cumulative-incidence-fine-gray-model
- https://www.cesifo.org/DocDL/cesifo1_wp6450.pdf
- https://theses-dissertations.princeton.edu/entities/publication/762965e6-cf6d-4f41-993c-50ae88386412
- https://www.rand.org/pubs/reports/R3032.html
- https://www.yalejreg.com/wp-content/uploads/11.-Klerman-Lee.-The-Selection-of-Disputes-at-Forty.-Print-1.pdf
- https://arxiv.org/html/2405.15740v1
- https://arxiv.org/pdf/2411.16902
