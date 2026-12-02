# Lane 11: Specialist models for similarity and numbers
Researched: 2026-12-02   Agent: Claude research agent (Sonnet 5.5)

Extends `05b-ai-models.md` and `05-graph-model-and-stats.md`; does not repeat them. Labels: **verified** = read on the source page or package index this session; **(unverified)** = search snippet or general knowledge only; **reasoning** = my design judgement, not a finding.

## Bottom line
1. **The embedder pick in 05b shifts.** `voyage-law-2` is only 8th of 21 on MLEB. General Voyage models and the Apache-2.0 Qwen3 embedders beat it. On the contracts subset, Qwen3-Embedding-4B (84.19) is within half a point of the leader, Kanon 2 (84.67). The demo should compare Kanon, a current Voyage model and Qwen3, not lean on voyage-law-2. Production can use an open Qwen3 embedder fully on-premises, with little measured loss.
2. **No published benchmark tests Quantify's task.** MLEB, LegalBench-RAG and the other benchmarks I found score query-to-passage retrieval. Quantify needs symmetric clause-to-clause similarity that separates "except for gross negligence" from its absence. The bake-off below is built for that, and it matters more than any leaderboard.
3. **Clustering:** use agglomerative clustering with a fixed cut inside each CUAD type, then lawyer review. Do not use BERTopic. HDBSCAN is acceptable only as a proposal tool, not the system of record.
4. **Statistics:** PyMC or Stan (via CmdStanPy), not lifelines or scikit-survival, because the model must be hierarchical with a censored likelihood. Conformal prediction is a secondary tool for match sets, not for the exposure interval.

## 1. Embedding models

**Category.** Dense bi-encoder embedders, used to compute clause-to-clause similarity. The unit is a clause (roughly 50 to 500 tokens), so long-context ability (16k to 32k) is irrelevant here.

**Best benchmark evidence.** MLEB (Massive Legal Embedding Benchmark), run by Isaacus, authors Umar Butler, Abdur-Rahman Butler and Adrian Lucas Malec; blog 16 Oct 2025, paper arXiv 2510.19365. Ten datasets, NDCG@10, 21 models. Scores below are from the paper's HTML table (verified), as of 21 Oct 2025:

| Rank | Model | Avg | Contracts | Licence / access |
|---|---|---|---|---|
| 1 | Kanon 2 Embedder | 86.03 | 84.67 | API; air-gapped on SageMaker (per vendor) |
| 2 | Voyage 3 Large | 85.71 | 86.05 | API |
| 3 | Voyage 3.5 | 84.07 | 85.92 | API |
| 4 | Qwen3-Embedding-8B | 82.96 | 82.88 | Apache 2.0 (verified, HF card) |
| 6 | Qwen3-Embedding-4B | 81.96 | 84.19 | Apache 2.0 (Qwen family; 8B card verified) |
| 7 | Gemini Embedding | 80.90 | 77.88 | API |
| 8 | Voyage Law 2 | 79.63 | 81.65 | API |
| 9 | OpenAI text-embedding-3-large | 78.91 | 79.70 | API |
| 10 | Jina Embeddings v4 | 78.62 | 76.44 | licence (unverified; likely non-commercial) |
| 11 | Qwen3-Embedding-0.6B | 77.13 | 76.61 | Apache 2.0 (unverified for 0.6B) |
| 18 | BGE-M3 | 69.44 | 73.04 | MIT (unverified) |

Read this carefully:
- **Conflict of interest.** Isaacus authors the benchmark and sells the top model. The paper itself says Voyage, Jina and Google may have trained on benchmark data through default data-sharing terms, and that Cohere was excluded because its terms forbid benchmarking. Verified.
- **Contracts column.** The three contract datasets are clause retrieval, licence TL;DR and consumer-contract QA. They are all retrieval, not clause-to-clause matching. On this column Voyage 3 Large and 3.5 beat Kanon 2. Verified.
- **Newer entries I could not confirm.** `kanon-2.5-embedder` is listed in the vendor docs as the flagship and "currently ranks as" the best on MLEB (vendor claim, verified as a claim). The live leaderboard page loaded empty for me, so I have no Kanon 2.5 score. A search snippet attributes MLEB scores of Kanon 2 81.9, Voyage 4 Large 81.1 and voyage-law-2 79.6 to a 2026 paper (GreenLeaf Law Embed Tiny, arXiv 2608.24936, single author). I could not open its table, and 81.9 conflicts with the original 86.03, so I treat it as **(unverified)** and probably a different evaluation setup.
- **Independent check.** AIMultiple ran 200 questions per domain over 25 models (results to 1 Oct 2026; verified from the page). On its CUAD legal column: Cohere Embed 5 Fast 0.762, Cohere Embed 5 Pro 0.759, Gemini Embedding 2 0.731, Voyage 4 Large 0.704, Voyage 4 0.700. The page calls its own results development-set, uses BM25-selected questions and incomplete labels. Weak evidence, but it is the one neutral run I found, and it ranks Cohere ahead of Voyage on legal contracts, the opposite of MLEB's ordering.
- **LegalBench-RAG** (Pipitone and Alami, arXiv 2408.10343, Aug 2024): 6,858 query-answer pairs over ContractNLI, CUAD, MAUD and Privacy QA. I did not retrieve embedder scores. MLEB's authors criticise it as too contract-narrow. It is an evaluation corpus, not a leaderboard I could use.
- **MTEB legal subsets:** not retrieved. General MTEB rank did not predict legal rank in MLEB (Gemini is top-ranked on general boards, 7th here, per 05b and verified above).
- **Legal RAG Bench** (Butler and Butler, arXiv 2603.01710, Mar 2026, same authors as MLEB): Kanon 2 lifted retrieval accuracy by 34 points over the other two embedders tested. Same vendor again; Australian criminal-law corpus, not contracts.
- **CanLegalRAGBench** (arXiv 2605.30497, Zhao et al., Canadian case law): abstract says open-source embedders are "competitive with closed source models". I did not get numbers. Relevant if the firm is Canadian.

**Candidate notes**

| Candidate | Category role | Licence | On-prem / air-gap | Rough cost | Note |
|---|---|---|---|---|---|
| Kanon 2 / 2.5 embedder (Isaacus) | Legal-specialist API | Proprietary | Kanon 2 yes (SageMaker); 2.5 API-only (vendor docs, verified) | $0.35 per 1M tokens (05b) | Best vendor-run score |
| Voyage 4 / 4-large | General API | Proprietary | API; private deployment (unverified) | $0.06 and $0.12 per 1M (05b) | Newer than law-2; no legal-specific v4 listed |
| `voyage-law-2` | Legal API | Proprietary | as above | $0.12 per 1M | Still listed as current; 8th on MLEB |
| `voyage-4-nano` | Small open weights | Apache 2.0 (verified, HF card) | Yes | Own GPU or CPU | 0.3B, 2048 dim default; the card gives no figures. No legal benchmark found |
| Qwen3-Embedding 0.6B / 4B / 8B | Open general | Apache 2.0 | Yes | 8B needs a 24 GB GPU class card (reasoning) | Best open evidence on MLEB |
| Cohere Embed 5 | General API | Proprietary | Private deployment (unverified) | (unverified) | Terms bar benchmarking per MLEB; read them before bake-off |
| Gemini Embedding 001 / 2 | General API | Proprietary | No | (unverified) | Weak on MLEB contracts |
| OpenAI text-embedding-3-large | General API | Proprietary | No | (unverified) | 9th on MLEB |
| BGE-M3 | Open general | MIT (unverified) | Yes | Cheap | 18th on MLEB; baseline only |
| EmbeddingGemma, Jina v4, nomic / ModernBERT-embed | Open | Gemma terms, CC BY-NC (likely), Apache (all unverified) | Yes | Cheap | Not worth bake-off slots on current evidence |

I found no open legal-specific embedder with a credible independent result. Treat any "legal fine-tune" on Hugging Face as unvetted until it runs in the bake-off.

**Cost.** Clause-level embedding is trivial: 1 million clauses at about 150 tokens is 150M tokens, so $9 to $53 at the prices above (arithmetic, reasoning). A self-hosted 4B model on a single GPU is comparable in practice.

## 2. Rerankers and cross-encoders

**Category.** A cross-encoder reads the draft clause and a candidate pattern together and scores the pair. Use it as a second stage on the top 10 to 20 pattern candidates from the embedder. It can also catch negation and carve-outs that the embedder blurs (reasoning).

**Evidence is thin and mixed.**
- LegalBench-RAG's authors report a general-domain reranker (ColBERT) did not help and can hurt legal retrieval (secondary source in a search summary, (unverified)).
- A contract-management study found an off-the-shelf BGE-reranker-large did not improve the top-10 from Qwen3-Embedding-4B (snippet, (unverified)).
- A public-defender retrieval study found most open rerankers fell below a majority baseline; only Qwen3-8B reranker slightly beat it (snippet, (unverified)).
- Jina's claims that v3.5 improves on legal tasks are vendor figures (unverified).

| Candidate | Licence (verified from HF card unless noted) | Air-gap | Cost / note |
|---|---|---|---|
| `kanon-2-reranker` | Proprietary | Yes via SageMaker | $0.35 per 1M tokens; vendor-run evidence only |
| Voyage `rerank-3` | Proprietary | (unverified) | $0.05 per 1M (05b); 32k context |
| Qwen3-Reranker-4B | Apache 2.0, 4B | Yes | MTEB-R 69.76 (vendor card) |
| BGE-reranker-v2-m3 | Apache 2.0, 0.6B | Yes | Cheapest open baseline |
| Jina reranker v3 | **CC BY-NC 4.0** (non-commercial; commercial terms from Jina) | Only via AWS/Azure listings or a paid licence | Rule out for a commercial product without a deal |

**Recommendation (reasoning).** Do not buy a reranker for the demo. Add one only if the bake-off shows the embedder's top-1 pattern match is wrong while the correct pattern sits in the top 5. In production, fine-tune a small cross-encoder (BGE-reranker-v2-m3 or Qwen3-Reranker as the base) on the firm's lawyer-approved clause-to-pattern pairs, because off-the-shelf rerankers have not been shown to help on contracts.

## 3. Clustering for wording variants

**Category.** Quantify's need is not topic discovery. It is "group clauses a lawyer would treat as the same wording family", with three constraints: (a) rare wordings must not be discarded, since rare wordings are where the risk is; (b) results must be deterministic and versioned; (c) a new draft clause must be assignable without re-clustering the corpus. This is reasoning, but it follows from 05 findings 15 and 16.

| Option | Verdict |
|---|---|
| **Agglomerative (average or complete linkage, cosine, fixed distance threshold), inside each clause type** | **Correct default.** Deterministic. No noise bucket. The threshold is an explicit, auditable knob that lawyers can calibrate against their own "same pattern?" judgments. New clauses join the nearest cluster centroid or medoid. Cost: O(n^2) memory per type, fine up to tens of thousands of clauses per type. |
| HDBSCAN (`hdbscan` 0.8.44, BSD, verified; also in scikit-learn) | Good for *proposing* clusters and finding outliers. Its "noise" label removes rare wordings, and soft-membership scores are awkward to version. General text evidence conflicts: one study favours HDBSCAN, another found it worst on 5 of 6 datasets because of noise labelling (search snippets, (unverified)). Use as a second opinion. |
| BERTopic (0.17.4, MIT, verified) | **Wrong category.** It is topic modelling (UMAP, then HDBSCAN, then keyword labels). Stochastic by default, many interacting hyperparameters, topic labels that describe subject matter, not legal meaning (snippets, (unverified)). Not suitable as a wording-family system. |
| LLM-assisted clustering | **Use as the labelling step, not the grouping step.** Have a model name each cluster, list its distinguishing features (efforts standard, cap, carve-outs) and flag members that look wrong. Feed structured tags (05 item 15) back as features. A lawyer approves. LLM-only grouping is not reproducible and costs more. |

Embedding distance alone will not separate negations and carve-outs (reasoning, and an open risk the bake-off measures). Mitigation: cluster on the embedding plus extracted structured tags, or run a cross-encoder or LLM check on borderline merges.

## 4. Fine-tuning a firm-specific embedder

**Category corrections.**
- **SetFit** (1.2.0, Apache 2.0, verified) is a few-shot *classifier* built on sentence-transformers. Its headline is about 8 labelled examples per class (vendor claim, verified on the docs page). It suits "assign a clause to one of 41 CUAD types or a lawyer's sub-type", not producing a general similarity space. Use it for the type classifier, not as the embedder.
- **sentence-transformers** (6.3.0, Apache 2.0, verified) is the embedder fine-tune tool. Its docs recommend MultipleNegativesRankingLoss for (anchor, positive) pairs and for triplets, with extra hard negatives accepted as additional columns. CoSENT or AnglE losses suit pairs with a similarity score (verified, loss-overview page).

**Data needed (reasoning, with the published anchors noted).** No source gives a legal-specific minimum. Lawma (05b) suggests hundreds to a thousand labels suffice for classification, which is a different task.
- Pairs: 500 to 2,000 lawyer-confirmed same-pattern pairs is a workable first target.
- Hard negatives: 500 to 2,000 *near-miss* pairs, the most valuable data. Same type, high cosine, different legal effect (negation, carve-out, efforts standard, cap vs no cap). Mine them with the base embedder, then have a lawyer confirm.
- Hold out 20 percent by contract, not by clause, to avoid leakage.
- Base to fine-tune: Qwen3-Embedding-0.6B or 4B (Apache 2.0). A proprietary API embedder cannot be fine-tuned this way.
- Gate: fine-tune only if the bake-off shows an open model within a few points of the best API model, or the best model fails minimal pairs. Otherwise the frozen embedder plus a fine-tuned reranker is cheaper to maintain.
- Cost: a 0.6B to 4B contrastive run on a few thousand pairs fits on one consumer GPU in hours (reasoning). Lawyer time to confirm pairs dominates.

## 5. Statistical modelling

**Category.** The model needs: partial pooling across patterns, an exposure offset, right-censoring and left-truncation, a separate severity layer with a missing-not-at-random layer for undisclosed amounts, and posterior simulation to produce an exposure interval (05 items 18 to 22). That is a hierarchical Bayesian model written as an explicit likelihood. Survival packages fit single-level models.

Licences and versions below are verified from PyPI or CRAN this session unless marked.

| Library | Version, licence | Hierarchical pooling | Censoring / exposure | Verdict |
|---|---|---|---|---|
| **PyMC** | 6.4.0, Apache 2.0 | Yes | Yes (Poisson offsets; censored likelihoods are a documented pattern, (unverified) in this session) | **Best demo fit.** Python, one environment with the NLP stack, easy to read |
| **Stan via CmdStanPy** | 1.3.2, BSD-3 | Yes | Yes (write `target +=` censoring terms directly) | **Best production fit.** Stable, fast, strict diagnostics; needs a C++ toolchain (a Windows friction point) |
| NumPyro | 0.22.0 on PyPI; licence field blank on the index. Apache 2.0 per general knowledge, (unverified) | Yes | Yes | Choose only if GPU-scale speed is needed; not at this data size |
| Bambi | 0.22.0, MIT | Yes (formula interface on PyMC) | Limited (censoring via formula, (unverified)) | Convenient for the simple rate model; drop to PyMC for severity |
| brms | 2.24.0, GPL-2 (CRAN) | Yes | Yes, mature | Excellent, but adds R and a GPL package. Fine as a prototyping cross-check |
| lifelines | 0.30.3, MIT | **No** pooling | Yes | Good for Kaplan-Meier plots and sanity checks only |
| scikit-survival | 0.28.0, GPL-3.0-or-later | **No** pooling | Yes | Prediction-focused; GPL; not a fit |

**Pick.** PyMC for the demo, with a piecewise-exponential (Poisson with exposure) rate model plus a lognormal severity model. If a number goes to a firm, re-implement in Stan or cross-check against it, since a second engine reproducing the posterior is cheap assurance. Both run on-premises with no data leaving the machine. Cost is compute only.

**Conformal prediction.** Conformalized survival analysis (Candès, Lei and Ren, arXiv 2103.09763) wraps any survival model to give calibrated lower bounds on survival time under right-censoring. Its guarantee is *marginal* coverage and rests on exchangeability (as stated in snippets; the details are (unverified) here). My reasoning:
- **Not for the exposure interval.** Per-pattern data are sparse, selection-biased (05 item 22) and non-exchangeable. A marginal guarantee averaged over all patterns says little about a pattern with five contracts. The Bayesian interval with an explicit sensitivity range is more honest.
- **Useful for the match set.** Conformal classification (MAPIE 1.6.0, BSD-3, verified) can return "the clause matches one of these patterns with 90 percent coverage, or none confidently". That directly supports the "flag only if match confidence is high" behaviour and the abstain case.
- **Optional audit.** Backtest interval coverage on held-out contracts, conformal or not.

## What changed since 05b
- **voyage-law-2 is demoted.** 05b listed it as the default demo embedder. MLEB puts it 8th; current Voyage docs list a general v4 family and no newer legal Voyage model, and `voyage-law-2` remains listed as current. Verified.
- **New Voyage open model:** `voyage-4-nano` is Apache 2.0 and open-weight (verified), a candidate for an air-gapped production embedder. No legal evidence yet.
- **Open embedders are stronger than 05b assumed.** Qwen3-Embedding-4B and 8B are 4th and 6th on MLEB, ahead of Gemini, OpenAI and voyage-law-2, and are Apache 2.0. 05b's "air-gapped embedder: Kanon 2 via SageMaker or an open embedder" should now lean to the open one.
- **Kanon 2.5** exists as the vendor's flagship but remains API-only, so it cannot be the production pick for client data. Its score is unconfirmed by me.
- **Newer, vendor-independent evidence** is small but real: AIMultiple's October 2026 run favours Cohere Embed 5 and Gemini Embedding 2 on a CUAD column, against MLEB's Kanon and Voyage lead. Rankings are not stable across harnesses, which is the strongest reason to run our own bake-off.
- **A gap is now explicit:** none of the benchmarks tests clause-to-clause similarity or minimal-pair sensitivity.
- **Reranker and licence screens added.** Jina rerankers are CC BY-NC; BGE and Qwen3 rerankers are Apache 2.0.

## Recommendations

| Job | Demo (public data, cloud OK) | Production (client data) |
|---|---|---|
| Embedder | Run the bake-off. Prior: Kanon 2.5 and Voyage 4-large via API vs Qwen3-Embedding-4B local | Qwen3-Embedding (fine-tuned) or `voyage-4-nano` fully on-premises; Kanon 2 via SageMaker if the firm accepts the vendor |
| Reranker | None at first. `kanon-2-reranker` or BGE-reranker-v2-m3 if top-5 recall beats top-1 | Fine-tuned small cross-encoder on firm-approved pairs |
| Clustering | Agglomerative inside each CUAD type, fixed threshold, HDBSCAN as a second opinion, LLM labelling, lawyer sign-off | Same, versioned, with assignment of new clauses to centroids |
| Fine-tuning | Skip. SetFit only if a sub-type classifier is needed | sentence-transformers, MNRL with confirmed hard negatives, split by contract |
| Statistics | PyMC (Poisson-exposure rate model plus severity), lifelines for plots | CmdStanPy (Stan) with PyMC cross-check; conformal sets for pattern matching |

## Two-day embedder bake-off

**Question.** Which embedder best groups clauses into patterns the way a lawyer would, and does it hold up on negations and carve-outs?

**Dataset (build on day 1).** CUAD (510 contracts, CC BY 4.0, 41 types) has type labels only, so type retrieval is too easy and not the real question.
1. Pick 3 to 4 clause types with real wording variety: for example limitation of liability / cap on liability, termination for convenience, non-compete, and exclusivity or efforts-style language.
2. Sample about 400 clauses per type from CUAD spans.
3. **Pair set.** For each type, 150 same-pattern / different-pattern pairs, labelled by one lawyer or a lawyer plus a frontier-model first pass that the lawyer corrects. Roughly 500 pairs total; about 4 to 6 lawyer hours.
4. **Minimal-pair set.** 100 triples per type written from real clauses: original, a meaning-flipping edit (negation, added carve-out, changed standard such as "best" to "reasonable" efforts, cap added or removed), and a meaning-preserving paraphrase. A model generates them, a lawyer checks a sample of 100.
5. Embed clause text only, no query instructions beyond each vendor's recommended document or "symmetric" setting. Note the setting used.

**Metrics.**
- Pair average precision, same-pattern vs different-pattern, using cosine similarity (primary).
- Minimal-pair triplet accuracy: paraphrase must score closer to the original than the flipped edit (the safety metric).
- Cluster agreement: run the agglomerative recipe from section 3 at a threshold tuned on half the pairs; report adjusted Rand index on the other half.
- Secondary: latency, cost per million tokens, and dimension size.

**Models (7).** Kanon 2.5 embedder (and Kanon 2 if allowed), Voyage 4-large, `voyage-law-2` (to test the 05b assumption), Qwen3-Embedding-4B, Qwen3-Embedding-0.6B, `voyage-4-nano`, plus BGE-M3 as a floor. Add Cohere Embed 5 and Gemini Embedding 2 only after reading their terms; MLEB reports Cohere's terms forbid benchmarking, and I did not read them.

**Decision rule.** Pick the best open model if it is within 3 points of the best API model on pair AP and not worse on minimal-pair accuracy. Otherwise use the API model for the demo only and fine-tune the open model on the hard negatives the bake-off finds. Log all scores and thresholds, since the threshold is itself a pattern-definition choice.

**Day 2 afternoon.** Cross-encoder spot test: rerank top 10 with BGE-reranker-v2-m3 and `kanon-2-reranker` on the pair set to see whether minimal-pair accuracy improves.

## Not found or not verified
- A live MLEB leaderboard (the page loaded empty), any Kanon 2.5 score, and any MLEB score for Voyage 4 or Gemini Embedding 2.
- The GreenLeaf comparison table and the 81.9 versus 86.03 discrepancy.
- Licences for BGE-M3, Qwen3-Embedding-4B and 0.6B cards, Jina v4, EmbeddingGemma, nomic, NumPyro; Cohere and Voyage private-deployment terms.
- Any legal-specific benchmark of clause-to-clause similarity, minimal pairs, or reranking on contracts.
- Conformal prediction details beyond the survival papers' abstracts; no source on small-sample hierarchical conformal.
- PyMC/Bambi censoring documentation and Windows install friction for CmdStanPy.

## Sources (accessed 2026-12-02)
- MLEB: https://arxiv.org/html/2510.19365v1 (table verified); https://isaacus.com/blog/introducing-mleb ; https://isaacus.com/mleb (empty); https://isaacus.com/docs/models/introduction
- Other benchmarks: https://arxiv.org/abs/2608.24936 ; https://aimultiple.com/embeddings ; https://arxiv.org/abs/2603.01710 ; https://arxiv.org/abs/2605.30497 ; https://arxiv.org/abs/2408.10343 (search result only)
- Vendor and model pages: https://docs.voyageai.com/docs/embeddings ; https://docs.voyageai.com/docs/reranker ; huggingface.co cards for voyageai/voyage-4-nano, Qwen/Qwen3-Embedding-8B, Qwen/Qwen3-Reranker-4B, jinaai/jina-reranker-v3, BAAI/bge-reranker-v2-m3
- Tools: https://huggingface.co/docs/setfit/index ; https://www.sbert.net/docs/sentence_transformer/loss_overview.html ; PyPI pages (pymc, cmdstanpy, lifelines, scikit-survival, mapie, sentence-transformers, setfit, hdbscan, bertopic, bambi, numpyro); https://cran.r-project.org/web/packages/brms/index.html
- Snippet only (unverified): https://arxiv.org/pdf/2103.09763 ; https://arxiv.org/pdf/2305.03144 ; https://arxiv.org/pdf/2401.02709 ; https://arxiv.org/html/2507.23364v1 ; https://arxiv.org/pdf/2511.14671 ; https://arxiv.org/pdf/2601.14348
