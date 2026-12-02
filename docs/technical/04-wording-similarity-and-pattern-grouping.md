# Lane 4: Wording similarity and pattern grouping

Date: 2026-12-01. Read with `docs/technical/00-lane-brief.md`. All web pages below were accessed 2026-12-01 unless stated.

## 1. Scope

Quantify needs to say that two clauses "say the same thing" so a new clause can be matched to a **pattern** (a named, lawyer-approved group of similar wordings inside one clause type). The settled design already fixes the clause type (taxonomy) and a few lawyer-readable features (efforts standard, cap basis, carve-outs). This layer answers three narrower questions. (a) How do we measure how close two clauses are? (b) How do we group clauses into patterns inside a type? (c) How do we keep patterns stable when models, data or the law change? An **embedder** is a model that turns text into a list of numbers (a "vector") so that similar texts land near each other; "clustering" is grouping those vectors automatically. The hybrid plan in `docs/research/05-graph-model-and-stats.md` (taxonomy first, then clustering, then a lawyer approves a versioned Pattern) is taken as given; this file compares the parts.

## 2. Option table

Costs: "demo" = one clause type to a few thousand clauses; "pilot" = tens of thousands. Embedding is cheap everywhere (see note 1); the real cost is lawyer time. Evidence quality refers to evidence that the option works for contract-clause grouping, not general quality.

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence | Fit with settled constraints | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| 1 | Isaacus Kanon 2.5 / Kanon 2 embedder (legal, API) | Mainstream in legal tech, small vendor | New (2025 to 2026) | Under $5 / under $50 at $0.35 per 1M tokens (`docs/research/05b-ai-models.md`) | Proprietary API | Swappable (API). Kanon 2 air-gappable on SageMaker; 2.5 is not. Languages not stated | Vendor wrote the benchmark; language coverage unknown; retention terms unread | Secondary (vendor benchmark, no independent replication found) |
| 2 | Voyage `voyage-law-2` (legal, API) | Mainstream | Older (still listed) | About $1 / about $10 at $0.12 per 1M | Proprietary API | Zero-retention opt-out exists (`05b`). Same vendor's multilingual model is separate | Ranked 8th on MLEB, behind Voyage's own general models | Secondary |
| 3 | Voyage general models (`voyage-3-large`, `voyage-4` family) | Mainstream | Current | About $1 / $10 | Proprietary API | Voyage 4 family shares one vector space, so variants can be swapped without re-embedding (Voyage docs via MongoDB page) | Possible training on customer data by default (MLEB paper); not legal-tuned | Secondary |
| 4 | OpenAI `text-embedding-3-large` / `-small` | Mainstream baseline | Mature | About $1 / $10 (about $0.13 and $0.02 per 1M, from aggregators) | Proprietary API | Easy, zero-retention API available [unverified for this account] | Ranked 9th and 15th on MLEB; not legal-specific | Secondary |
| 5 | Cohere Embed v4 (or newer v5) | Mainstream | Current | About $1 / $10 (about $0.12 per 1M, aggregators disagree) | Proprietary API | Multilingual. Fine for demo | Cohere terms reportedly bar benchmarking (MLEB paper), which collides with our own bake-off. Read the terms first | Secondary |
| 6 | Qwen3-Embedding (0.6B, 4B, 8B), open weights | Mainstream open | Current | Hosted API pennies, or a rented GPU for a few dollars / same | Apache 2.0 (Qwen blog) | Best fit for "models must be swappable" and in-tenancy production; multilingual | Needs a GPU or a host; MLEB (English) 8B ranks 4th, 4B ranks 6th, 0.6B ranks 11th | Secondary (benchmark is vendor-run) |
| 7 | BGE-M3 (BAAI), open, multilingual | Mainstream open | Mature | Pennies / small | MIT [unverified, single comparison site] | Multilingual (de, fr, it) and in-tenancy | MLEB rank 18 of 21 (English legal); old | Secondary |
| 8 | E5 (multilingual-e5, E5 Large Instruct), Nomic embed v2, Jina v4, Arctic Embed | Mainstream open | Mixed | Pennies / small | MIT, Apache or non-commercial, check each card [unverified] | Candidates as cheap multilingual baselines | E5 Large Instruct ranked 20th on MLEB; Nomic licence wording unclear in search | Secondary |
| 9 | Legal-BERT family and `legal-xlm-roberta`, `legal-swiss-roberta` | Mainstream research | Mature but dated | Free weights; needs fine-tuning | `cc` tag with no version on the Swiss and XLM models; English RoBERTa is CC BY-SA [unverified] | The only Swiss-trained models found. They are fill-mask models, not sentence embedders, so they need fine-tuning on labelled pairs first | Raw vectors from them are poor for similarity [inference]; not on MLEB | Primary (model cards) for existence; none for similarity |
| 10 | Lexical baseline: TF-IDF or BM25 on words and word-pairs, near-duplicate hashing (MinHash) | Mainstream, boring | Very mature | Free | Open source | Always run it as a floor. Fully explainable to a partner | Misses paraphrase; language-specific | [unsourced] standard technique |
| 11 | Feature-based patterns: rules over extracted features (no embeddings) | Mainstream in contract analytics | Mature concept | Cost is the model extraction pass (shared with the settled feature step) plus lawyer time to write rules | n/a | Matches the settled "lawyer-readable features" exactly. Stable, auditable, language-independent once features are extracted | Only captures features someone thought of; unknown variants fall in "other" | Unsourced for contracts; reasoning in `05-graph-model-and-stats.md` |
| 12 | Hybrid: type, then features, then embedding similarity inside a feature bucket | Mainstream pattern, no published contract study | Design only | Sum of 10, 11 and one embedder | n/a | Best match to the hybrid already adopted; rules give the pattern identity, vectors find near neighbours and unknown variants | More moving parts | Unsourced. `05-graph-model-and-stats.md` notes no published study clusters clauses by risk meaning |
| 13 | Clustering step: HDBSCAN (density-based) | Mainstream | Mature | Free | BSD library | Does not force every clause into a group: leftovers get label -1 (noise), which fits "anecdote, not pattern" | Results depend on `min_cluster_size` and neighbour count; often run after shrinking the vectors (UMAP) [inference] | Primary (HDBSCAN docs) |
| 14 | Clustering step: agglomerative (hierarchical) clustering | Mainstream | Mature | Free | BSD library | Gives a tree a lawyer can cut at a height they like, and each merge is inspectable | Forces every clause into a group unless a distance cut-off is set | Unsourced (standard method) |
| 15 | Pairwise judge: an LLM or Kanon universal classifier asks "do these two clauses mean the same for risk purposes, yes or no?" | Emerging | New | Dollars for a few thousand pairs / hundreds | API | Slow but handles carve-outs better than vectors [inference]. Use only to re-check borderline pairs after vector search | Cost scales with pairs; model-dependent answers | Unsourced for this task |
| 16 | Fine-tune a small embedder or SetFit-style classifier on lawyer-labelled pairs | Mainstream ML, unusual in law firms | Mature method | Hours of GPU, a few dollars / modest | Depends on base model | Uses the labels Michael and the attorney already produce; in-tenancy | Needs a few hundred good labels first; do not attempt before the bake-off | Unsourced |
| 17 | Translate-to-English first (LLM), then embed | Exotic | Works in practice [inference] | LLM cost per clause | API | Lets an English legal embedder handle Swiss text | Translation changes legal terms of art; adds a layer to audit | Unsourced |

## 3. Notes per option

**1. Kanon (Isaacus).** Kanon 2 Embedder is first on MLEB, score 86.03 on NDCG@10 (a standard retrieval score, higher is better, max 100); Voyage 3 Large is 85.71 and ahead of Kanon on the contractual group (86.05 vs 84.67). Source: https://arxiv.org/html/2510.19365v1. Isaacus's docs list `kanon-2.5-embedder` and `kanon-2-embedder` with 1,792 default dimensions (also 1,024, 768, 512, 256) and a 16,384-token window; the page says nothing about languages or data retention. Source: https://isaacus.com/docs/models/introduction. Its own launch post does not say whether non-English is supported and tells users to "test on your own data". Source: https://huggingface.co/blog/isaacus/kanon-2-embedder. A third-party summary says rankings were unreplicated independently (search summary only, https://huggingface.co/umarbutler).

**2 and 3. Voyage.** The MLEB table puts Voyage Law 2 at 79.63 (8th), below Voyage 3 Large (85.71), 3.5 (84.07) and 3.5 Lite (82.41). A legal-labelled model being beaten by its own vendor's general newer models is the main reason not to assume "legal" means "best". Voyage's docs still list `voyage-law-2` (16,000 tokens, 1,024 dimensions) and `voyage-multilingual-2` (32,000 tokens); the 4 series is the recommended current line and its members share a vector space. Sources: https://www.mongodb.com/docs/voyageai/models/text-embeddings/ and https://docs.voyageai.com/embeddings/. Prices and the zero-retention toggle are in `docs/research/05b-ai-models.md` items 12 and 13.

**4. OpenAI.** Ranked 9th (3-large, 78.91) and 15th (3-small, 73.88) on MLEB. Price of about $0.13 per 1M tokens comes from comparison pages, not OpenAI's own page: https://www.digitalapplied.com/blog/embedding-model-cost-calculator-vendor-comparison-2026 [unverified against vendor].

**5. Cohere.** Excluded from MLEB because its terms forbid benchmarking (MLEB paper, https://arxiv.org/html/2510.19365v1). Prices on aggregators range around $0.10 to $0.12 per 1M for v4, and one tracker says v5 is the newer model: https://www.kunalganglani.com/embedding-prices/embed-v4 [unverified]. Read the current terms before including Cohere in the bake-off.

**6. Qwen3-Embedding.** Open source under Apache 2.0 per the developers: https://qwenlm.github.io/blog/qwen3-embedding. MLEB: 8B 82.96 (4th), 4B 81.96 (6th), 0.6B 77.13 (11th). Beating most vendor APIs while being open makes it the leading candidate if production must run inside a firm's tenancy. Cost of running it: a rented GPU, or a host that serves it by API [unverified price].

**7 and 8. BGE-M3, E5, Nomic, Jina, Arctic.** On MLEB, BGE-M3 is 69.44 and E5 Large Instruct 68.11, so about 17 points below Kanon, but MLEB is English-only, so it says little about their German, French or Italian use. Licences came from one comparison page (https://surrealdb.com/blog/embedding-models-comparison) and must be checked on each model card [unverified]. Nomic's licence was described ambiguously.

**9. Legal-BERT family.** Joel Niklaus's multilingual `legal-xlm-roberta` and `legal-swiss-roberta` (four languages) are "fill-mask" models pretrained on legal text, not ready-made sentence embedders. Source: https://huggingface.co/collections/joelniklaus/legallms-65303ccfc2f20ed637f17cb6 and training data in https://arxiv.org/html/2306.02069v3. Treat as a fine-tuning base (option 16) only, not a first-round candidate.

**10. Lexical baseline.** Word-overlap methods are cheap and explainable. Running them in the bake-off shows whether a neural embedder earns its place. If TF-IDF already groups a clause type well (common for boilerplate such as notices or governing law), skip the embedder for that type.

**11. Feature-based patterns.** A pattern is defined as a rule such as: efforts standard = "best efforts" AND cap basis = "fees paid in prior 12 months" AND carve-outs include "gross negligence". Because the features are extracted once by a model and confirmed by a lawyer, the pattern definition is readable, versionable and independent of the embedder. This directly answers the known weakness that a negation or carve-out "can barely move the vector yet change the legal meaning" (`05-graph-model-and-stats.md`). I found no 2025 study measuring that failure on contract clauses; general negation blindness in embeddings is documented in https://arxiv.org/abs/2504.00584 (ECAI 2025) and https://arxiv.org/abs/2507.12782. So the contract-specific claim is [inference] and our trap set (section 4) is the way to test it.

**12. Hybrid.** Use features to make the pattern identity, and vectors only to (a) suggest which pattern a new clause belongs to, (b) surface clauses that sit outside every pattern, and (c) propose new feature values worth adding. This gives swappable models without changing what a pattern means.

**13 and 14. HDBSCAN and agglomerative.** HDBSCAN builds a hierarchy from density, keeps the most stable clusters, and labels points outside any cluster -1; `min_cluster_size` is the smallest group that counts. Source: https://hdbscan.readthedocs.io/en/latest/how_hdbscan_works.html. I found no paper comparing the two on contract clause variants; nearest work used KMeans on whole CUAD documents (https://arxiv.org/html/2509.00990v1) and a clause-recommendation paper that reports clause types cluster cleanly (https://arxiv.org/abs/2110.15794). For a non-engineer, agglomerative with a visible distance slider may be easier to review; HDBSCAN's noise label matches the evidence floor. Run both inside one clause type and compare against lawyer groups.

**15. Pairwise judge.** Not a grouping method; a checker. Isaacus's `kanon-universal-classifier` (zero-shot, 512-token window, $1.00 per 1M tokens per `05b` item 14) or a frontier LLM can score "same meaning?" for borderline pairs. Because patterns hinge on a few features, an LLM is better used for feature extraction (settled) than as a distance measure.

**16. Fine-tuning.** Becomes sensible once the gold set holds a few hundred lawyer-judged pairs. Defer.

**17. Translate first.** A fall-back for the Swiss slice if no multilingual embedder performs. Terms of art ("Haftung", "responsabilité") do not map one to one, so this must be audited.

**Multilingual evidence.** MLEB has no non-English datasets; its authors argue non-English data added noise (https://arxiv.org/html/2510.19365v1). For Swiss text, the best primary-style evidence found is a ZHAW project (JuRAG, June 2026) that tested twelve multilingual embedders on 165,556 Federal Supreme Court decisions; the best setup found the right passage in the top ten 73 percent of the time versus 19 percent for keyword search, German and English queries did better than French and Italian, and the evidence set was skewed to German. Source: https://blog.zhaw.ch/artificial-intelligence/2026/06/02/can-ai-bridge-switzerlands-legal-language-gap/. This is a blog summary; the paper and model names were not found [unverified]. It concerns court decisions, not contract clauses.

**Cost note 1.** At $0.12 to $0.35 per 1M tokens, embedding 10,000 contracts is tens of dollars once (`05b` item 17, estimate). Re-embedding after a model swap is therefore cheap; do not design to avoid it.

## 4. Test design: comparing embedders on a hand-labelled sample

Goal: pick one primary embedder (and one open fallback) for the demo, in about two days of effort plus about eight hours of labelling. This extends the "two-day bake-off" suggested in `05b-ai-models.md`.

**Sample.**
1. Pick 4 clause types where wording variation matters to risk (suggested: limitation of liability, indemnification, termination for convenience, efforts or MAC standards). Pull 150 real clauses each from EDGAR contracts, so a pool of 600. For Swiss, repeat on 100 clauses per language once Swiss text exists.
2. **Neighbour set (about 200 judgements).** Choose 40 "anchor" clauses per type (160 anchors). For each, collect the top 5 nearest clauses from each candidate embedder (and the TF-IDF baseline), merge duplicates (pooling, so no model gets graded only on its own favourites), and keep a random 25 percent for labelling. Expect about 800 to 1,000 anchor-neighbour pairs; label 400.
3. **Trap set (60 pairs).** Michael and the attorney write or edit pairs where a small wording change flips the risk meaning (add a carve-out, swap "reasonable" for "best" efforts, change the cap basis, make a duty mutual vs one-way), plus 30 paraphrase pairs where wording changes a lot but meaning does not. These are built from real clauses by editing, not invented from scratch.
4. **Grouping set.** For one clause type, 100 clauses that Michael sorts into piles by "means the same for risk purposes". Used to score clustering.

**Labels.** Each neighbour pair: same meaning for risk (yes), same topic but different risk meaning (no), unrelated (no). Michael labels all; the attorney independently relabels a random 20 percent (matches the settled audit rate range) and the disagreement rate is recorded. If they disagree more than about one pair in five, tighten the written definition before scoring [inference: threshold is a judgement call].

**Metrics (each computed per embedder, per clause type).**
- Precision at 5: of the 5 nearest neighbours, how many are "same meaning".
- Trap failure rate: share of trap pairs where the flipped clause scores as more similar to the anchor than the true paraphrase does. Lower is better. This is the number that matters most for Quantify.
- Separation score (AUC): chance that a random "same meaning" pair scores higher than a random "different" pair. 0.5 is chance, 1.0 is perfect.
- Cluster agreement (adjusted Rand index, ARI) between HDBSCAN or agglomerative groups and Michael's piles; also the percent left as noise.
- Cost and speed: dollars per 1,000 clauses, seconds per 1,000.
- Practical flags: licence, retention terms, language coverage, can it run in a firm's tenancy.

**How much it can tell you.** With about 400 labelled pairs, a precision figure near 0.8 has a 95 percent margin of about plus or minus 4 points; with 60 trap pairs the margin on a failure rate is about plus or minus 12 points [inference, standard binomial arithmetic]. So the test can separate embedders that differ by about 10 points or more, not small gaps. Models that differ by under that are a tie, and the tiebreak is cost, licence and swappability.

**How a non-engineer runs it.**
1. The builder (with AI help) writes one notebook that (a) takes a spreadsheet of clauses, (b) calls each embedder, (c) writes the pooled neighbour pairs to a Google Sheet.
2. Michael labels in the sheet with a drop-down (yes, topic only, unrelated), with model names hidden so labelling is blind.
3. A second notebook cell reads the finished sheet and prints one table (embedder by metric). No coding by Michael beyond pressing "Run all".
4. Michael checks the table against the labelled disagreements: open five pairs where the top model failed and decide whether the failure matters to a lawyer.
5. Candidate shortlist: Kanon 2.5, Kanon 2 (if air-gap matters), Voyage 3 Large or 4-large, voyage-law-2, OpenAI 3-large, Qwen3-Embedding 4B or 8B, BGE-M3, plus TF-IDF baseline. Add Cohere only if its terms permit benchmarking. Use free credits (Voyage 50M free tokens, Isaacus $100 credit per `05b`) so the test costs nothing. Public documents only, per settled constraints.

**Result rule agreed in advance.** If an embedder's trap failure rate stays above about 25 percent in every clause type [inference: arbitrary starting line], use embeddings only as a candidate finder inside feature buckets (option 12) and never as the pattern definition.

## 5. Versioning and drift

- **What to freeze.** Each pattern has an ID and a version number. A version stores: the feature rule, the lawyer-approved name and description, the example clauses, the embedder model name and version used, the date, and who approved. A clause-to-pattern assignment stores the pattern version, the similarity score, and the embedder used. Never overwrite old assignments when re-clustering (`05-graph-model-and-stats.md` item 16).
- **Why it matters for the statistics.** Headline counts use T1 cause links. If pattern membership changes silently, the over-representation figure changes with it. Count only against a pinned pattern version, and show that version on the flag.
- **Model swaps.** Store the clause text and the extracted features, never rely on stored vectors alone; re-embed on swap (cheap per cost note 1). Vectors from different vendors are not interchangeable. Within the Voyage 4 family they are, per the vendor's documentation (https://www.mongodb.com/docs/voyageai/models/text-embeddings/).
- **Drift check.** On any model, taxonomy or data change, run the new setup "in shadow": recluster, compare with the live version using ARI and a list of clauses that changed pattern, and send only the changed clauses to a lawyer. Approve a new pattern version only after review. Feature rules drift less than vectors because they depend on the extracted feature values, which a lawyer confirmed.
- **Drift in the real world.** New market wording (a new carve-out becoming standard) appears first as a growing noise group (HDBSCAN label -1) or as a new feature value. Review noise groups quarterly or after each ingest batch, and promote a group to a pattern only past a minimum size. Retire a pattern by marking the version "superseded" and keeping its past assignments.
- **Governing law** stays a covariate (settled): do not let the embedder or clustering split patterns by jurisdiction. Check that clusters do not simply track jurisdiction, language or contract length, which is the known risk that clusters group by topic or length instead of meaning (`05-graph-model-and-stats.md`).

## 6. Conflicts with settled constraints

1. **Swappable models vs embedding spaces.** Settled: models must be swappable. Vectors from different models cannot be compared, so a swap means re-embedding and re-clustering. Mitigated by putting pattern identity in features (option 11) and pinning model version on every assignment.
2. **Swiss languages vs the best-evidenced embedders.** The only legal embedding benchmark found (MLEB) is English-only, and Kanon's language coverage is unstated. The Swiss slice may have no benchmark support. A small in-house trap set in German, French and Italian (section 4) is the only direct evidence we can get.
3. **Pooled statistics across firms vs vectors.** Patterns pooled across firms should be pattern IDs and counts, not vectors or clause text. Whether vectors can leak text is a legal point I did not research [inference: treat as risky] and belongs with the anonymisation step.
4. **Stanford Material Contracts Corpus is non-commercial.** Embeddings and clusters derived from it may carry that restriction (open question in `docs/research/00-synthesis.md`). Keep derived artefacts out of anything used commercially until checked.
5. **Zero-retention for vendor APIs.** Demo uses public documents so the cloud API is fine, but Isaacus retention terms and Voyage's default were not confirmed (`05b`).
6. **Budget.** Option 16 (fine-tuning) and option 17 (translation layer) add work a part-time builder cannot absorb in the demo window. Leave them out.

## 7. Leaning (not a recommendation)

- **Pattern identity:** features-first rules (option 11), because they are lawyer-readable, stable and language-independent, and they sidestep the carve-out blindness of vectors.
- **Embedder for the demo (US):** decide by the bake-off. Prior from MLEB, with its conflict of interest: Kanon 2.5 and Voyage 3 Large close at the top, Qwen3-Embedding 8B the best open model, voyage-law-2 not obviously better than general Voyage models. Cheapest sensible plan: run the shortlist with free credits.
- **Embedder for production readiness:** an open model such as Qwen3-Embedding (Apache 2.0) as the in-tenancy fallback, since the closed Kanon 2.5 is not air-gappable per vendor.
- **Swiss slice:** try a multilingual open model (Qwen3-Embedding, BGE-M3) and Voyage or Cohere multilingual against a 60 to 100 pair trap set per language before committing; avoid translate-first unless all fail.
- **Clustering:** agglomerative with a visible cut-off for the lawyer review screen, HDBSCAN as a comparison; both only inside one clause type and feature bucket.
- **Pairwise LLM judge:** only for borderline cases, not as the main method.
- **Versioning:** pin pattern version and embedder version on every assignment; shadow-run any change.

## 8. Unverified and open facts (ranked)

1. Which clause-similarity performance each shortlisted embedder really has on contract wording variants and carve-out traps. Would change: the choice of embedder, and whether vectors can define patterns at all. Settled only by the bake-off in section 4.
2. Whether Kanon 2 and 2.5 handle German, French and Italian, and what the Isaacus data-retention terms say. Would change: Swiss slice choice and the demo's vendor risk.
3. Names and per-model scores in the ZHAW JuRAG multilingual results (blog only; no paper found). Would change: Swiss shortlist.
4. Cohere's current terms on benchmarking and on Embed v4 vs v5 pricing. Would change: whether Cohere can be in the bake-off.
5. Licences for BGE-M3, Nomic v2, E5 and the Swiss legal models, read from each model card. Would change: whether they can be used commercially in production.
6. Whether Voyage's default setting trains on API data (`05b` open item). Would change: only demo hygiene, since demo data is public.
7. Whether MLEB rankings hold up independently (none found). Would change: how much weight the prior in section 7 deserves.
8. Whether derived vectors from the Stanford corpus fall under its non-commercial licence. Would change: what can be shipped beyond the demo.
9. Whether any published study shows embedding errors on contract carve-outs (none found). Would change: how pessimistic to be about vectors.

## 9. Sources

- https://arxiv.org/html/2510.19365v1 , "The Massive Legal Embedding Benchmark (MLEB)", accessed 2026-12-01 (fetched; scores, datasets, caveats).
- https://isaacus.com/blog/introducing-mleb , MLEB launch post, via `docs/research/05b-ai-models.md`, 2026-12-01.
- https://huggingface.co/blog/isaacus/kanon-2-embedder , Kanon 2 Embedder launch post, 2026-12-01.
- https://isaacus.com/docs/models/introduction , Isaacus model docs, 2026-12-01.
- https://docs.voyageai.com/embeddings/ and https://www.mongodb.com/docs/voyageai/models/text-embeddings/ , Voyage model listings, 2026-12-01 (search result summaries).
- https://qwenlm.github.io/blog/qwen3-embedding , Qwen3 Embedding announcement, 2026-12-01 (search result summary).
- https://surrealdb.com/blog/embedding-models-comparison , embedding comparison with licence column, 2026-12-01 (secondary).
- https://www.digitalapplied.com/blog/embedding-model-cost-calculator-vendor-comparison-2026 and https://www.kunalganglani.com/embedding-prices/embed-v4 , price aggregators, 2026-12-01 (secondary).
- https://hdbscan.readthedocs.io/en/latest/how_hdbscan_works.html , HDBSCAN documentation, 2026-12-01.
- https://blog.zhaw.ch/artificial-intelligence/2026/06/02/can-ai-bridge-switzerlands-legal-language-gap/ , ZHAW JuRAG blog, 2026-12-01.
- https://arxiv.org/html/2306.02069v3 , Multi Legal Pile, and https://huggingface.co/collections/joelniklaus/legallms-65303ccfc2f20ed637f17cb6 , legal XLM-R and Swiss RoBERTa models, 2026-12-01 (search summaries).
- https://arxiv.org/abs/2504.00584 and https://arxiv.org/abs/2507.12782 , negation insensitivity in embeddings, 2026-12-01 (search summaries).
- https://arxiv.org/html/2509.00990v1 and https://arxiv.org/abs/2110.15794 , clustering of CUAD documents; ClauseRec, 2026-12-01 (search summaries).
- Internal: `docs/research/00-synthesis.md`, `docs/research/05-graph-model-and-stats.md`, `docs/research/05b-ai-models.md`.
