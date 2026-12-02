# Models, stack, data and prior art: synthesis
Written: 2026-12-02. Author: main session (Claude Opus 5.5), from lane files 10–14.
Citation key: [10] `10-specialist-models-reading.md`, [11] `11-specialist-models-similarity-stats.md`, [12] `12-tech-stack.md`, [13] `13-training-data-repos.md`, [14] `14-prior-art-and-reusable-code.md`. Sources and confidence levels are in those files. **(inference)** marks my reasoning across lanes.

This updates `00-synthesis.md` sections 3–5. Where the two disagree, this file is newer.

---

## 1. The short answer

- **Specialist legal models are not the edge.** Fine-tuned general encoders match or beat legal LLMs on clause classification, and the top 12 models on LegalBench sit within two points of each other [10]. The edge is **labelled data for the dispute-to-clause link**. No model or benchmark exists for it anywhere [10, 14].
- **Embedder:** an open model (Qwen3-Embedding-4B, Apache 2.0) nearly ties the best paid legal embedder on contracts. `voyage-law-2` is no longer the default [11].
- **Stack:** one Postgres (tables plus pgvector), one Python codebase, one React app serving both the Word add-in and the web fallback. A separate graph database isn't needed [12].
- **Data:** nothing public links contract text to a dispute and its damages. The best new finds are the **FJC Integrated Database** (federal contract cases with outcomes and amounts), **ACORD** and the **alea-institute** clause sets (CC BY 4.0), and **ASBCA board decisions** (contract disputes that quote clauses) [13].
- **Prior art:** nobody has built this. The closest is construction-dispute research. Reuse covers parsing, citations, statistics and the add-in shell. The three core pieces (linker, pattern grouping, exposure model) must be built [14].

## 2. Which models, and the best ones

| Job | Correct category | Demo pick | Production pick | Source |
|---|---|---|---|---|
| Clause segmentation | Specialist enricher or a heuristic plus an LLM | Kanon 2 Enricher, or Docling structure plus a cheap frontier model | Kanon 2 Enricher in-tenant (SageMaker, air-gapped per vendor) | [10] |
| Clause-type classification | Fine-tuned encoder classifier | Kanon universal classifier (zero-shot), or RoBERTa-large / ModernBERT fine-tuned on CUAD and LEDGAR | Same encoder, fine-tuned on the firm's labels | [10] |
| Clause span extraction (whole contract) | LLM with structured output | Cheap frontier model | Fine-tuned 7B–14B open decoder (Qwen class) | [10] |
| Wording similarity (embedding) | Dense embedder | Bake-off: Qwen3-Embedding-4B vs Kanon 2 vs Cohere Embed vs voyage-law-2 | Winner if open (Qwen3), else Kanon 2 in-tenant; later fine-tune with sentence-transformers on hard negatives | [11] |
| Reranking | Cross-encoder | Skip; none shown to help on contracts | Fine-tune one on lawyer-checked pairs if retrieval is the bottleneck | [11] |
| Pattern grouping | Clustering inside each CUAD type | Agglomerative clustering; HDBSCAN as a second opinion; lawyer approves | Same, versioned | [11] |
| Dispute-to-clause linking | Retrieval, then an LLM proposes the link with a quoted span, then a lawyer confirms | Frontier model with a mandatory quoted span | Cross-encoder or classifier fine-tuned on the confirmed links, with the review queue kept | [10] |
| Damages and outcome extraction | LLM with strict JSON, plus a check that every number appears in the source text | Frontier model | Small fine-tuned open model; build a damages test set, since none exists | [10] |
| Flag explanation text | General LLM | Cheap frontier model | In-tenant open model | [10] |
| Statistics | Bayesian hierarchical (partial pooling) | PyMC | CmdStanPy | [11] |

**Corrections to `05b-ai-models.md`** [10, 11]:
- The paper behind 05b's "specialists win" claim shows RoBERTa-large leading LEDGAR (88.6 micro-F1). SaulLM-7B trails on rare classes. Soften the Legal-BERT and Saul picks.
- voyage-law-2 ranks 8th of 21 on MLEB.
- SetFit is a few-shot classifier, not an embedder fine-tune.
- **Caveat:** MLEB is run by Isaacus, which sells Kanon, and all embedding benchmarks test query-to-passage retrieval, not clause-to-clause similarity. The bake-off in [11] still decides it.

## 3. Tech stack [12]

```
EDGAR / opinions / firm DOCX+PDF
        │ Docling
        ▼
 Python pipeline (jobs table) ──► model APIs (demo) / Azure OpenAI or vLLM in-tenant (prod)
        │
        ▼
 Postgres: graph tables + pgvector ◄── PyMC stats jobs
        │
        ▼
 FastAPI ──► one React app ──► Word task pane (Office.js)  +  web fallback  +  lawyer review screen
        │
     Entra ID sign-in; Azure, region-pinned (Canada or US); promptfoo for evals
```

**Skip:**
- Kuzu, TGI and LlamaParse: archived.
- Memgraph: BSL licence.
- Marker: weights have revenue limits.
- Arize Phoenix: Elastic Licence.
- Apache AGE: release-candidate releases only.
- A separate orchestrator (Prefect or Dagster): not needed until scheduled runs.

**Conflicts settled (inference):**
- **Postgres vs Neo4j.** [14] suggests a Neo4j loader pattern and 00-synthesis picked Neo4j. Quantify's queries are two hops, and Postgres removes both a second database and the GPLv3 question. Use Postgres. Revisit only if path queries grow.
- **Review queue.** [14] suggests OpenContracts (MIT, active). [12] says build one screen in the app. The queue is "show span, approve, reject, edit", which is one table and one page. Build it, and look at OpenContracts only if annotation needs grow (document-level highlighting, many reviewers).

## 4. Training and evaluation data [13]

| Rank | Dataset | Use | Licence | Commercial? |
|---|---|---|---|---|
| 1 | FJC Integrated Database (civil) | Base rates for federal contract cases: outcomes and amounts by nature of suit | None stated (federal data) | Likely; confirm |
| 2 | alea-institute clause sets (same-diff, clause-type) | Wording-variant pairs and 79 clause types from EDGAR | CC BY 4.0 (card) | Yes |
| 3 | ACORD | 126,662 rated query-clause pairs; best test set for "which wording resembles which" | CC BY 4.0 | Yes |
| 4 | ASBCA decisions | Real contract disputes that quote clauses and state money | CC BY 4.0 tag; decisions are US government works | Probably |
| 5 | CourtListener bulk files | Opinions and dockets; joins to FJC | Public Domain Mark 1.0 | Apparently yes (bulk only, not the API) |
| 6 | ICAT | 60 Indian judgments with clause-to-judgment annotation | CC BY-SA 4.0 | Yes, share-alike |
| 7 | Contractual Events in Court Decisions | Contract events in 207 Louisiana opinions | CC BY 4.0 | Yes |

**What changed since `03-datasets.md`:**
- CourtListener *bulk files* carry a Public Domain Mark. The API restriction still applies to the API. Confirm with Free Law Project, because this may make CourtListener the main dispute source instead of Harvard CAP.

**Licence traps:**
- Stanford's Material Contracts Corpus (1M exhibits) is CC BY-NC-SA.
- MIT-tagged mirrors of the same filings don't clear that.
- CBCA is tagged NC, but the decisions can be re-scraped from cbca.gov.
- COLIEE and the ContractNLI mirror are research-only.

**Demo data route (inference):** ASBCA decisions plus CourtListener contract opinions give the clause-to-dispute pairs. FJC gives honest dispute-side base rates. EDGAR via the alea sets gives "the same wording elsewhere". All look commercially usable, pending licence checks.

## 5. Prior art and what not to build [14]

**Nobody has built Quantify.** That rests on about a dozen searches, not a full literature sweep. The closest work and lessons:
- **Construction-dispute prediction:** Ayhan, Dikmen and others. Small data, no open code. It shows the idea is studied in one sector.
- **Polymarket rules-to-dispute paper:** AUC 0.78, but average precision 0.012. Rare events make single-contract prediction weak, which supports showing rates and intervals, not scores.
- **Lloyd's "Wordings Matter":** the insurance industry feeds disputed claims back into wordings. This is the closest commercial analogue (snippet-only).
- **CourtQuant:** a litigation-prediction startup that shut down in 2020 because funders wouldn't rely on the model alone. This supports "evidence with provenance", not "a number".

**Build vs reuse:**

| Component | Verdict | What to use |
|---|---|---|
| Parsing | Reuse | Docling (MIT) |
| Citation parsing in opinions | Reuse | eyecite (BSD-2) |
| Clause taxonomy and labels | Reuse | CUAD categories (no licence file in the repo; confirm), ACORD, alea |
| Statistics | Reuse | PyMC / Bambi |
| Word add-in shell | Reuse | Office add-in samples (MIT); check `Lordlaafje/word-redlining-plugin` (MIT) for writing tracked changes (README only) |
| Review queue | Build (small) | OpenContracts as fallback |
| Dispute-to-clause linker | **Build** | Nothing exists |
| Pattern grouping | **Build** (thin layer over the embedder and clustering) | — |
| Exposure model | **Build** (PyMC model) | — |

**Avoid:**
- LexNLP and ContraxSuite: AGPL, no commits since 2023.
- Blackstone: abandoned in 2021.
- CourtListener app code: AGPL. Its data is fine.

## 6. Next steps (inference)

1. **Run the 2-day embedder bake-off** in [11], using ACORD and alea same-diff. It decides the production embedder and the on-premises question.
2. **Licence checks, about one hour:**
   - FJC IDB terms
   - CourtListener bulk Public Domain Mark (with Free Law Project)
   - CUAD repo licence
   - ASBCA scrape vs re-scrape
3. **Pull 20 ASBCA or CourtListener contract opinions** for the labelling pilot already proposed in 00-synthesis (about $5.5k). The model proposes a link with a quoted span, and the lawyer confirms.
4. **Spike the Word tracked-changes write** using the redlining plugin's approach.

## 7. Not verified

- Many figures are from search snippets, marked in each lane file:
  - Kanon 2.5 has no MLEB score (the leaderboard loaded empty).
  - The two Kanon 2 scores conflict (81.9 vs 86.03).
  - The two COLIEE 2025 scores weren't reconciled.
- FJC's contract nature-of-suit codes are from memory; the codebook wasn't retrieved. The reliability of its money fields (Eisenberg and Schlanger, 2003) wasn't read.
- Several Hugging Face licences are card tags, not licence files.
- Azure Canadian regions, SOC 2 cost and Prodigy's licence are unverified [12].
- The construction papers, startup closures and Lloyd's report are snippet-only. The Aletras (2016) and Katz (2017) papers are cited from memory [14].
- No model was run and no dataset downloaded.
