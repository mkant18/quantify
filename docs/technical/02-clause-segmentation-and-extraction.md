# Lane 2: Clause segmentation and extraction

Date: 2026-12-01. Read with `docs/technical/00-lane-brief.md`. Builds on `docs/research/05b-ai-models.md` (ContractEval, Lawma, Legal-BERT, DeBERTa figures) and `docs/research/03-datasets.md` (CUAD licence); those are not re-derived here.

## 1. Scope

This layer takes a contract or pasted clause and does three things. (a) **Segmentation**: cut the document into clauses. (b) **Typing**: label each clause with a type from the taxonomy (CUAD's 41 categories are the starting list). (c) **Feature extraction**: pull a few lawyer-readable features out of each clause, such as efforts standard (best / reasonable / commercially reasonable), cap basis (fees paid, fixed amount) and carve-outs. The output is the "wording unit" the rest of the graph uses. Errors here propagate: a clause typed wrongly will be compared with the wrong precedents.

## 2. Option table

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence | Fit with settled constraints | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| 1 | Rules and regex (headings, numbering, keyword lists, e.g. LexNLP) | Mainstream (as baseline) | High, old | Near zero / near zero; builder time | LexNLP open-source (licence `[unverified]`) | Good for segmentation and for fixed phrases ("best efforts"); swappable; no vendor | Brittle on scanned or oddly numbered contracts; weak on typing | Secondary |
| 2 | Fine-tuned encoder (Legal-BERT, DeBERTa, RoBERTa) on CUAD labels, extractive "find the span" | Mainstream in research, fading in practice | High | Low: one GPU-day class job `[inference]` / low | Legal-BERT CC BY-SA 4.0 (share-alike); DeBERTa MIT `[unverified]`; CUAD labels CC BY 4.0 | Runs in the firm's tenancy; but English-only, and CUAD has no efforts or cap-basis labels | Accuracy ceiling; each new feature needs new labels | Primary (CUAD paper), old |
| 3 | Prompted frontier LLM, one call per document, JSON output | Mainstream | High | About $0.002 to $0.05 per 18-page contract `[inference]`, see section 4 / hundreds of contracts for tens of dollars | Vendor terms | Best for new features (no training); vendor APIs allowed in demo; models swappable if a thin wrapper is used | Recall misses; cost and drift; production needs in-tenancy models | Primary (ContractEval) |
| 4 | Prompted open-weight LLM (Qwen3, Llama, Mistral, Apertus) | Mainstream | Medium | GPU rent or hosted API; low / moderate | Mostly Apache 2.0 or MIT; Apertus see notes | Matches the production-in-firm-tenancy rule | Zero-shot much worse than frontier on CUAD (ContractEval) | Primary |
| 5 | Small fine-tuned open model (LoRA on 7B to 8B) on lawyer-checked labels | Mainstream emerging | Medium | Low to moderate; label cost is the real cost | Base-model licence | Matches the "production in-tenancy" and "swappable" rules; labels come from the same lawyers who confirm links | Needs hundreds to thousands of labels; our label budget is tiny | Secondary and vendor-authored |
| 6 | Hybrid cascade: rules segment, small model types, frontier model extracts features only on flagged clauses | Mainstream in vendor products | Medium | Lowest per document of the LLM options | Mixed | Fits "cheap and boring" and the swappable-model rule | More moving parts to maintain | Inference `[inference]` |
| 7 | Vendor-enforced structured outputs (Claude `output_config.format`, OpenAI structured outputs) | Mainstream | High; Claude: stable | No extra charge, small extra input tokens | Vendor terms | Output always valid JSON; but locks schema style to vendor | Subset of JSON Schema; schema change breaks cache | Primary (docs) |
| 8 | Library wrappers: Instructor (Pydantic plus retries) | Mainstream | High | Free | MIT | Works across 15+ providers; easy model swap | Retries add cost; validates shape, not truth | Primary (docs) |
| 9 | Constrained decoding for open models (Outlines, XGrammar, Guidance, llama.cpp grammars) | Mainstream for self-hosting | Medium | Free | Outlines Apache 2.0 | Needed only if option 4 or 5 is used | Can lower reasoning quality; engine differences | Primary (JSONSchemaBench) |
| 10 | Long context (send whole contract) | Mainstream | High; Claude 1M tokens at standard price | Cheapest to build | n/a | Simple; one call | Misses in long documents; cost scales with length | Secondary |
| 11 | Chunk and retrieve (RAG) or iterative retrieval | Mainstream | Medium | Moderate build effort | n/a | Needed for long documents or small-context open models | Retriever errors cap accuracy | Secondary (2026 theses, `[unverified]` in detail) |
| 12 | Commercial extraction APIs (Zuva API, Kira, Luminance) | Mainstream | High | Zuva reported $1.25 per document plus per-field-page fee (`[unverified]`); Kira $30K to $150K+ per year (secondary) | Proprietary | Poor: not swappable, wording features are fixed | Black box; a competitor to Quantify | Vendor claims only |
| 13 | LLM-orchestrated iterative retrieval (agent loops over the document) | Exotic | Low (2026 thesis) | Moderate | n/a | Possibly better for full clause text | One unreviewed thesis | Secondary |
| 14 | Synthetic-label distillation (frontier model labels, small model trained) | Exotic but rising | Low to medium | Moderate | Check frontier model terms on training | Fits production in-tenancy; avoids lawyer labelling | Inherits the teacher's errors; vendor-authored evidence | Secondary, vendor-authored |

## 3. Notes per option

**1. Rules.** Segmentation by headings and numbering is cheap and explainable. LexNLP is an open-source toolkit that segments into pages, paragraphs, sections and sentences (https://arxiv.org/pdf/1806.03688v1.pdf, accessed 2026-12-01). Research frames contract segmentation as boundary detection scored with Pk or WindowDiff (two standard "how far off are the cut points" scores) (search summary of a 2025 USP thesis, https://pcs.usp.br/pcspf/wp-content/uploads/sites/8/2025/12/Monografia_PCS3560_SEM_2025_Grupo_S05.pdf, accessed 2026-12-01, `[unverified]`). One 2026 paper used an LLM for segmentation (ROUGE F1 0.95, a text-overlap score) and a fine-tuned Legal-RoBERTa for typing (arXiv 2603.09990, accessed 2026-12-01, `[unverified]`, search snippet only). Rule-based efforts detection ("best efforts" vs "reasonable efforts") is plausible by keyword `[inference]`; I found no benchmark that labels efforts standards (searched; see section 6).

**2. Fine-tuned encoders.** CUAD is 510 contracts, 13,000+ annotations, 41 clause types (https://arxiv.org/abs/2103.06268, accessed 2026-12-01). The paper reports its annotation value at more than $2 million (9,283 pages, each reviewed at least four times at an assumed $500 per hour) (via https://www.worldcc.com/portals/iaccm/Resources/10045_0_CUADpaper.pdf; the arXiv PDF would not read, so single copy, accessed 2026-12-01). The best 2021 model, DeBERTa-xlarge, reached 47.8 AUPR (area under the precision-recall curve) and 44.0% precision at 80% recall (Hugging Face metric README citing the paper, https://huggingface.co/spaces/evaluate-metric/cuad/blob/main/README.md, accessed 2026-12-01). In plain terms: if you insist on finding 80% of the true clauses, fewer than half of what it returns is correct. The paper's own abstract says "substantial room for improvement". Legal-BERT carries a share-alike licence (CC BY-SA 4.0; `docs/research/05b-ai-models.md`). Fine-tuned encoders cannot extract new features without new labels.

**3. Prompted frontier LLM.** ContractEval (NLLP 2025) tested 19 LLMs on the CUAD test split (4,128 data points, 41 categories, 102 contracts): GPT-4.1 mini F1 0.644, GPT-4.1 0.641; best open model Qwen3 8B thinking 0.540. Proprietary models led on correctness; open-source models said "no related clause" too often; thinking mode raised "output effectiveness" but lowered correctness; quantization (shrinking the model) cut cost and accuracy; authors say most models perform like junior legal assistants (https://arxiv.org/html/2508.03080v1; https://aclanthology.org/2025.nllp-1.19; accessed 2026-12-01). The models tested are 2025 vintage; today's frontier (Claude Sonnet 5.5, Opus 5.5, GPT-5.x/6.x) is untested on ContractEval as far as I found `[unverified]`. Vendor claims such as Sirion's "94.2% F1" (https://www.sirion.ai/de/library/contract-insights/clause-extraction-benchmark-sirion-vs-llms/) are marketing, not evidence.

**4. Open-weight prompted.** Same ContractEval table: some small open models scored 0.071. Swiss option: Apertus (EPFL, ETH Zurich, CSCS), 8B and 70B, about 40% non-English pretraining data; the licence is reported variously as Apache 2.0 and as a custom open licence with an acceptable-use policy, so check Hugging Face (https://huggingface.co/swiss-ai/Apertus-70B-2509; secondary: https://heise.de/-10629547; accessed 2026-12-01, `[unverified]`). I found no contract-extraction score for Apertus.

**5. Small fine-tuned model.** Lawma 8B (Llama 3 8B fine-tuned) beat GPT-4 on US court-case classification tasks per its authors; those tasks are not contracts (`docs/research/05b-ai-models.md`; https://arxiv.org/abs/2407.16615). "A Few Good Clauses" (arXiv 2605.05532, May 2026) reports Olava Extract, a self-hosted legal Mixture-of-Experts (many small expert sub-networks) model, at macro F1 0.812 and micro F1 0.842 on 26 extraction fields, best of six, with inference cost 78% to 97% lower than five frontier models (https://arxiv.org/abs/2605.05532, abstract only; full text unreadable; accessed 2026-12-01). Caveats: it is a vendor's own model and test set, trained on 89,517 synthetic labels, and the 26 fields are not CUAD (search summary of the paper, `[unverified]`). A TU Delft 2026 thesis reports token F1 on a 4B local model rising from 0.341 to 0.505 with iterative retrieval (https://repository.tudelft.nl/record/uuid:1cca8afa-7aae-425c-9d06-ce98dce177b9; search summary, `[unverified]`).

**6. Cascade.** `[inference]` Rules or a cheap model locate and type clauses; the expensive model runs only on the clause text to extract the efforts, cap and carve-out features. Keeps cost low and puts the model-swap seam in one place.

**7. Vendor structured outputs.** Claude structured outputs use constrained decoding against your JSON schema and are stable (not beta) on the Claude API, Bedrock, Google Cloud and Foundry. Limits: no recursive schemas, no `oneOf`, no numeric or length constraints, `additionalProperties` must be false. No separate fee; a small extra system prompt; the first call with a new schema is slower, and compiled grammars are cached 24 hours (https://platform.claude.com/docs/en/build-with-claude/structured-outputs, first 100,000 characters read, accessed 2026-12-01). OpenAI offers the equivalent `[unverified]`. Practical point for lawyer-readable features: use `enum` fields for efforts standard so the model must pick from a fixed list, with an "other" value and a quoted-evidence string field.

**8. Instructor.** Python library, MIT; you describe the output as a Pydantic model (a typed Python class), it validates the reply and retries with the error message if invalid; works with 15+ providers including OpenAI, Anthropic, Gemini, Mistral, Ollama (https://python.useinstructor.com/, accessed 2026-12-01). Good for the model-swappable requirement.

**9. Constrained decoding for self-hosted models.** JSONSchemaBench (about 10,000 real schemas; six frameworks: Guidance, Outlines, llama.cpp, XGrammar, OpenAI, Gemini) found Guidance ahead overall and constrained decoding can cut generation time about 50% (https://arxiv.org/html/2501.10868v2 and v3, via search summary, accessed 2026-12-01). A separate paper (SLOT) reports XGrammar at 97.1% schema accuracy vs Outlines 76.4% on one complex-schema task, and 99.5% for a fine-tuned Mistral-7B with XGrammar (https://arxiv.org/pdf/2505.04016, search summary, `[unverified]`). Caution: "Let Me Speak Freely?" (EMNLP 2024 industry track) found format restrictions can hurt reasoning but help classification; its fix is to answer in free text then convert, and its schemas were simple (https://arxiv.org/abs/2408.02442, accessed 2026-12-01). Outlines is Apache 2.0, backends include vLLM, Ollama, transformers, llama.cpp, OpenAI, Gemini (https://github.com/dottxt-ai/outlines, accessed 2026-12-01).

**10 and 11. Long context vs chunking.** I did not find a primary head-to-head on cost and accuracy. Findings: a CUAD study with reduced-context Claude 3.5 Sonnet got recall 0.77 and precision 0.66, limited by the retriever (search summary, `[unverified]`); a 2026 TU Delft thesis says retrieval improves accuracy and consistency over long-context on legal text (search summary, `[unverified]`). Claude Opus and Sonnet 4.6 and later include a 1M-token window at standard price; Haiku 5.5 pays higher prices above 100,000 tokens (https://platform.claude.com/docs/en/about-claude/pricing, accessed 2026-12-01). A typical CUAD contract is about 18 pages (9,283 pages over 510 contracts) so whole-document prompts fit comfortably `[inference]`; chunking matters only for very long documents or small open models. ContractEval excluded SaulLM-7B because its context was too short for the longest contracts (`docs/research/05b-ai-models.md`).

**12. Commercial extraction APIs.** Kira accuracy "90%+" and fees ($30K to $150K+ per year) are vendor or review-site figures (https://fast.io/resources/best-ai-contract-review-tools-2026/, search summary, `[unverified]`). Zuva API (formerly DocAI) is listed at $1.25 per document plus $0.0015 per field per page on a third-party listing; G2 says no price given (https://sourceforge.net/software/product/Zuva-DocAI/, https://www.g2.com/products/zuva-docai/pricing, `[unverified]`). They are also competitors per `docs/research/01-existing-products.md`.

**13 and 14.** Iterative retrieval and synthetic-label distillation: see option 5 sources; both rest on one thesis and one vendor paper respectively.

## 4. Cost per document (inference, not measured)

Assumptions `[inference]`: 18-page contract is about 12,000 to 15,000 input tokens, plus 1,500 output tokens for typed clauses and features in one structured response. Claude 4.7+ tokenizers produce about 30% more tokens than older ones (pricing page), so add that for Claude.

| Model | Price per million tokens (in/out), standard | Approx. per contract | With batch (about 50% off) |
|---|---|---|---|
| Claude Sonnet 5.5 | $2 / $10 | about $0.04 to $0.05 | about $0.02 to $0.025 |
| Claude Haiku 5.5 (prompts up to 100k tokens) | $0.10 / $0.50 | about $0.002 | about $0.001 |
| OpenAI gpt-5.4-mini | $0.75 / $4.50 | about $0.02 | about $0.01 |
| OpenAI gpt-5.4-nano | $0.20 / $1.25 | about $0.005 | about $0.003 |

Prices from https://platform.claude.com/docs/en/about-claude/pricing and https://developers.openai.com/api/docs/pricing (both accessed 2026-12-01). So extracting 500 contracts costs roughly $1 to $25 at demo scale. Cost is not the constraint; accuracy and labelling are. Vendor paper claim of 78% to 97% cost cut for a self-hosted small model (option 5) is `[unverified]` on a different task.

## 5. Multilingual (DE / FR / IT / EN)

- **No contract-extraction benchmark exists in German, French or Italian that I could find.** CUAD is English only. ConReader's authors note their definition extraction relies on English regexes (https://arxiv.org/pdf/2210.08697, search summary). The closest German work is AGB-DE (German consumer-contract clause assessment), which is consumer terms, not commercial contracts (https://arxiv.org/pdf/2406.06809, accessed 2026-12-01, `[unverified]`). Searched: one query each for DE/FR contract extraction and Swiss legal; both returned nothing contract-specific.
- **Swiss legal benchmarks exist but test something else.** Swiss-Bench SBP-002 (395 expert items, German/French/Italian, ten frontier models, March 2026) is regulatory Q&A, not extraction. Mean correct: Italian 32.0%, French 21.4%, German 19.2%; top model 38.2%. The authors say the language gap is descriptive only because Italian had far more easy task types (https://arxiv.org/html/2603.23646v1, accessed 2026-12-01). Licence CC BY-NC-SA. Also SwiLTra-Bench (Swiss legal translation, 180,000+ pairs), LEXam (Swiss exam questions, English and German), LEXTREME (search summary of arXiv 2306.09237, `[unverified]`).
- `[inference]` Frontier models are multilingual enough to run option 3 on German, French and Italian text without changes, but the accuracy is unmeasured; the demo needs a small hand-labelled Swiss test set (even 30 clauses per language) before any claim. Rules (option 1) must be written per language and Swiss legal terms (OR, "Treu und Glauben", "Mängelhaftung") need a lawyer. Embedding-based typing would need a multilingual embedder, which is a lane-3 question.
- Sirion's "100+ languages" and "94% accuracy" pages are marketing, not evidence.

## 6. Evidence on lawyer-readable features

- **No benchmark found** that labels efforts standards, cap basis or carve-outs. CUAD has a Cap On Liability category (whether present, extracted as a span) but not "cap basis" as a typed value (CUAD category list is in the dataset card, `docs/research/03-datasets.md`; per-feature label detail not re-read here, `[unverified]`). ACORD (arXiv 2501.06582) is an expert-annotated retrieval benchmark for clause drafting covering Limitation of Liability, Indemnification, Change of Control and Most Favored Nation, not extraction (https://arxiv.org/pdf/2501.06582v4, search summary, accessed 2026-12-01).
- `[inference]` So Quantify must build its own small feature gold set. The same lawyers labelling disputes can label 50 to 100 clauses for features, since the task is much easier than causation (`docs/research/04-labelling-vendors.md`).
- LegalBench (162 tasks, six types of legal reasoning, 20 LLMs evaluated) includes CUAD-derived and contract-classification tasks, which would be a cheap second check; I did not retrieve per-task scores (https://arxiv.org/abs/2308.11462, abstract only, accessed 2026-12-01).

## 7. Conflicts with settled constraints

1. **Production in the firm's tenancy vs best accuracy.** The best measured zero-shot results are proprietary frontier APIs; open models trail badly on CUAD (ContractEval 0.540 vs 0.644). Option 3 for the demo is allowed, but the production path needs option 5 and a label set the tiny team may not have.
2. **No paid labelling vs fine-tuning.** Options 2, 5 and 14 want hundreds to thousands of labels. Michael and the attorney have a gold set of 50 to 100 disputes; feature labels would compete for the same hours.
3. **Swiss languages vs evidence.** Nothing measures extraction accuracy in DE/FR/IT contracts; the Swiss demo's flags would rest on unmeasured accuracy, and the evidence floor and "never show low risk" rules matter more there.
4. **Stanford corpus non-commercial licence** and **CC BY-SA on Legal-BERT** constrain training on or shipping derived models from those sources (`docs/research/05b-ai-models.md`, `docs/research/03-datasets.md`).
5. **Zero-retention vendor APIs**: Claude structured outputs on a zero-data-retention account may have caveats about caching the compiled schema (24-hour grammar cache) `[unverified]`.

## 8. Leaning (not a recommendation)

- **Segmentation:** rules on headings and numbering first, with an LLM fallback for documents where numbering fails. Cheapest and the failures are visible.
- **Typing and features:** one prompted frontier-model call per clause or per document, with a Pydantic-style schema in which efforts standard, cap basis and carve-outs are fixed lists plus an "other" value and a quoted-text field. Keep the model call behind one function so models can be swapped.
- **Structured output:** vendor structured outputs for the demo, Instructor as the portable wrapper, Outlines or XGrammar only if a self-hosted model is added.
- **Long context vs chunking:** send whole contract (they fit), chunk only for outliers. Reason: no evidence chunking helps at this size, and it adds retriever errors.
- **Small fine-tuned model:** defer until the confirmed-label set exists; the audit sample and lawyer-confirmed features become the training data.
- **Multilingual:** same prompt in each language, measured on a 30-clauses-per-language hand-labelled set before any Swiss flag is shown.
- **Skip** commercial extraction APIs: fixed fields, not swappable, competitor.

## 9. Unverified and open facts (ranked)

1. How current frontier models (Claude Sonnet 5.5 / Opus 5.5, GPT-5.x/6.x, Gemini) score on CUAD or ContractEval. A 2026 re-run or a two-day bake-off on the CUAD test split would settle whether option 3 clears the bar or option 5 is needed.
2. Accuracy of those models on German, French and Italian contract clauses. Needs a small Swiss test set; would change whether Swiss flags can ship.
3. Whether any dataset labels efforts standard, cap basis and carve-outs (CUAD label guidelines, MAUD, ACORD). Would decide whether the gold feature set is built from scratch.
4. Per-task LegalBench scores for contract tasks, and a primary check of LegalBench licences per task.
5. Full text of "A Few Good Clauses" (models, cost basis, test set ownership) and the two TU Delft theses; the numbers here are abstract or search-summary level.
6. Whether Apertus's licence is Apache 2.0 or custom, and its legal-extraction ability.
7. Long-context versus chunking head-to-head on contracts with cost; none primary found.
8. OpenAI structured outputs details and whether structured outputs work with zero-retention on both vendors.
9. Zuva and Kira real pricing (only needed if the "buy not build" option is reopened).

## 10. Sources (all accessed 2026-12-01)

- https://arxiv.org/abs/2103.06268 — CUAD paper (abstract read; figures via secondary copies)
- https://www.worldcc.com/portals/iaccm/Resources/10045_0_CUADpaper.pdf — CUAD paper copy (cost and 44.0% figure, via search summary)
- https://huggingface.co/spaces/evaluate-metric/cuad/blob/main/README.md — CUAD metric README (47.8 AUPR, 44.0%)
- https://arxiv.org/html/2508.03080v1 and https://aclanthology.org/2025.nllp-1.19 — ContractEval
- https://arxiv.org/abs/2308.11462 — LegalBench (abstract)
- https://arxiv.org/abs/2407.16615 — Lawma
- https://arxiv.org/abs/2605.05532 — A Few Good Clauses (abstract; vendor-authored)
- https://repository.tudelft.nl/record/uuid:1cca8afa-7aae-425c-9d06-ce98dce177b9 — TU Delft thesis on iterative retrieval (search summary)
- https://arxiv.org/html/2603.23646v1 — Swiss-Bench SBP-002
- https://arxiv.org/pdf/2406.06809 — AGB-DE (search listing)
- https://arxiv.org/pdf/2210.08697 — ConReader (search listing)
- https://arxiv.org/pdf/2501.06582v4 — ACORD (search listing)
- https://arxiv.org/pdf/1806.03688v1.pdf — LexNLP
- https://arxiv.org/pdf/2603.09990 — two-stage NDA segmentation and typing paper (snippet only)
- https://arxiv.org/html/2501.10868v2 — JSONSchemaBench
- https://arxiv.org/pdf/2505.04016 — SLOT (search summary)
- https://arxiv.org/abs/2408.02442 — Let Me Speak Freely?
- https://platform.claude.com/docs/en/build-with-claude/structured-outputs — Claude structured outputs
- https://platform.claude.com/docs/en/about-claude/pricing — Claude pricing
- https://developers.openai.com/api/docs/pricing — OpenAI pricing
- https://python.useinstructor.com/ — Instructor
- https://github.com/dottxt-ai/outlines — Outlines
- https://huggingface.co/swiss-ai/Apertus-70B-2509 and https://heise.de/-10629547 — Apertus
- https://sourceforge.net/software/product/Zuva-DocAI/ , https://www.g2.com/products/zuva-docai/pricing , https://fast.io/resources/best-ai-contract-review-tools-2026/ — vendor pricing (unverified)
- https://www.sirion.ai/de/library/contract-insights/clause-extraction-benchmark-sirion-vs-llms/ — vendor marketing, not relied on
- `docs/research/05b-ai-models.md`, `docs/research/03-datasets.md`, `docs/research/04-labelling-vendors.md`, `docs/research/01-existing-products.md`
