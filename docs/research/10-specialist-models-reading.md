# Specialist models for the "reading" jobs
Researched: 2026-12-02   Lane: reading models (extends 05b-ai-models.md)

Method note: pages were read through an automated summariser. "(unverified)" marks anything seen only in a search snippet or a page I could not open. Prices are per 1M tokens unless stated. Model names on the Vals board are quoted as that page lists them; I did not check them against vendor sites. For Isaacus and Voyage prices and for the Lawma and ContractEval figures, see 05b (items 3, 4, 12 to 14); I do not repeat them.

## Bottom line
1. The strongest new finding is a challenge to 05b. The one table I could open in the "legal beats general" paper (arXiv 2508.07849) does not show legal specialists consistently winning. On LEDGAR the best model is a generalist (RoBERTa-large, 88.6 micro-F1), the spread across encoders is under a point, and 7B decoders (including SaulLM-7B at 86.6) trail the encoders. Legal-BERT is fine, not special. Do not pick it for its pedigree, and drop Saul for any classification job.
2. Clause-type classification is a solved-enough problem for an encoder. Clause extraction from whole contracts and dispute linking are not, and the right tool changes by job (below).
3. The Isaacus Kanon 2 Enricher does not extract money or outcomes. Its schema has no amount node and no event or outcome node. It is a structure and entity tool, not a damages extractor.
4. No public dataset links court opinions to the contract clause that caused the dispute. The nearest evidence (ContractNLI) shows models can get the verdict right while citing the wrong evidence. Treat every dispute-to-clause edge as model-proposed, human-confirmed.

## Job 1: clause extraction, segmentation and type classification

(a) Category. Two sub-tasks.
- Segmenting a contract into clauses: a token-classification model (one pass, no generation) or plain rules plus an LLM check. Kanon 2 Enricher is this kind of model: it classifies tokens in a single pass and outputs a structure graph (divisions, articles, sections, clauses, headings, definitions, cross-references). The vendor says its output cannot invent text because it only labels input tokens (vendor claim, unverified). Source: isaacus.com/blog/kanon-2-enricher.
- Typing a clause (LEDGAR-style, 100 classes) or pulling a CUAD-style span: a fine-tuned encoder (Legal-BERT, RoBERTa-large, DeBERTa class) is the right category. It is cheap, deterministic, runs on a CPU or one small GPU, and the LEDGAR table above shows no decoder beating it. For CUAD span extraction across a 40-page contract, a frontier LLM with structured output is still the practical baseline, and a small fine-tuned decoder (7B to 14B) is the production target when the firm has labels.

(b) Candidates.
- Encoder classifier: RoBERTa-large or DeBERTa fine-tuned on LEDGAR; Legal-BERT or Contracts-BERT as the legal option (see 05b item 9 for Legal-BERT's CC BY-SA licence). Licence for RoBERTa-large is MIT as far as I know (unverified, not checked this session).
- A June 2026 paper further pre-trains ModernBERT on all US court opinions (arXiv 2606.28538, Stammbach and Henderson; 8,192-token context, usable for embeddings and reranking). It names no contract task, and I could not find the checkpoint repository or its licence. (unverified, and it is court text, not contracts, so it fits Job 2 better.)
- Zero-shot, no training data: Isaacus `kanon-universal-classifier` (512-token window). I found no published accuracy for it on LEDGAR or CUAD, so it needs a bake-off.
- Structure: `kanon-2-enricher`, API or SageMaker air-gapped (listing wording: isolated from outside networks, vendor claim). Native context 16,384 tokens, longer documents chunked and stitched; the vendor gives no accuracy loss figure.
- Frontier LLMs with structured output: on the Vals LegalBench board (13 Oct 2026) the top 12 sit between 86.7% and 88.6%, with Claude Fable 5, Claude Fable 5.1 and Gemini 4 Argon at the top and cheap models (Gemini 3.8 Flash, $0.75 in / $3.75 out) within about 1.6 points. Vals states the unit as unlisted; I assume per 1M tokens.
- Open-weight small fine-tunes: community Qwen3 and Qwen3.5 fine-tunes on CUAD exist (ClauseQwen, OpenBrief Nano and others on Hugging Face). Their reported scores are self-run on about 100 examples (unverified, not opened). Treat them as proof the recipe works, not as models to adopt.

(c) Evidence and who ran it.
- Encoders versus decoders on LEDGAR and UNFAIR-ToS: arXiv 2508.07849 (academic authors). Legal-BERT 88.2/82.5 micro/macro-F1; RoBERTa-large 88.6/83.6; Mistral-7B 86.4/79.2; SaulLM-7B 86.6/79.4. On UNFAIR-ToS, Contracts-BERT leads on macro-F1 (83.4) and all models are within about 1 point on micro-F1. The paper says decoders do worse on rare classes. The paper's own headline claim is stronger than its table.
- Vals LegalBench is run by Vals AI with Stanford CodeX, LawBeta and Together AI as listed partners. It is saturated and uses short pre-segmented tasks, so it says "a cheap model is nearly as good" for prompted classification, not how a model does on a 200-page contract. I found no 2026 frontier-model score on full-contract CUAD span extraction; ContractEval (05b item 4) used GPT-4.1 era models.
- LegalOn's 2026 Contract Review Benchmark says general models fail on precision-critical review. It is vendor-run, LLM-judged and measures review, not extraction. One line only; do not lean on it. Source: legalontech.com.

(d) Licence and on-prem. Encoders: open, on-prem trivial. Kanon models: SageMaker air-gapped (all except 2.5 embedder per the vendor docs); weights are not downloadable as far as I could find. Frontier LLMs: API only, so client text leaves the firm.

(e) Cost. Encoder fine-tune: a GPU-hour or two, then pennies per contract. Enricher: $3.50 (05b item 14). Frontier LLM on 10,000 contracts at an assumed 30,000 tokens each is 300M input tokens: about $225 at $0.75, about $600 at $2 (arithmetic on Vals prices and my token assumption).

## Job 2: dispute-to-clause linking

(a) Category. Split it into three steps rather than one model.
1. Find the quoted or paraphrased contract language in the opinion: span retrieval, handled by an embedder plus a cross-encoder reranker (or Kanon reranker or answer extractor).
2. Match that quote to the clause instance in the contract: bi-encoder plus cross-encoder, which is cheap and checkable.
3. Decide whether the dispute "turned on" that clause: this is a judgment, closest to legal NLI or case entailment. A frontier LLM proposes with a quoted evidence span and rationale; a fine-tuned cross-encoder takes over only once lawyers have labelled a few hundred verified links.

(b) Candidates.
- Reranker and cross-encoder: `kanon-2-reranker` (API and SageMaker); `BAAI/bge-reranker-v2-m3`, 568M parameters, Apache-2.0 per search results (unverified, not opened; confirm on the model card). General-domain rerankers can hurt on legal data (LRAGE experiment, unverified snippet), so test before trusting.
- Evidence-grounded NLI: a small model post-trained on verdict labels only. arXiv 2610.06962 reports ContractNLI accuracy 0.747 to 0.896 after label-only training and span F1 0.493 to 0.564. Model not named on the abstract page; single seed, single corpus (the authors say so).
- Frontier LLM for the proposal step, same Vals prices as Job 1.
- Harvey Tenet (post-trained open-weight, Kimi K3 base, Harvey's blog) is agentic, states no licence, and I saw no download link. It is a "what changed" item, not a candidate.

(c) Evidence.
- ContractNLI (Stanford, 2021) is the right analogue: 17 fixed hypotheses and evidence spans per contract. The 2026 result above is the useful point: verdict accuracy rose from 0.75 to 0.90 while span F1 stayed near 0.56, and the authors report the two only weakly correlate across six systems. That supports storing the evidence span on the edge and sampling spans for human review, not trusting the verdict.
- COLIEE 2025 Task 2 (legal case entailment) was won by NOWJ with F1 0.3195, self-reported in their abstract (arXiv 2509.08025), using BM25, monoT5, BGE-m3, LLM2Vec and Qwen/DeepSeek rerankers. A second paper reports F1 0.343 at rank 22 of 35 for a different team; I did not reconcile the two (different metric or setting, unverified), so use COLIEE as "hard, scores are low", not as a number to plan with.
- Nothing I found links opinions to the contract clauses at issue. Near misses: ACORD (clause retrieval for drafting), PROVBENCH (clauses to statutes), CLAUSE (synthetic discrepancies on CUAD and ContractNLI) (all unverified, search snippets). Quantify would be building the first evaluation set.

(d) Licence and on-prem. Open rerankers and any fine-tuned encoder run on-prem. Kanon via SageMaker. Frontier LLMs are API only.

(e) Cost. Reading an opinion is 10,000 to 30,000 tokens (my assumption). Even 5,000 opinions through a $0.75-input model is under $120. The real cost is the lawyer time to label links, not compute.

## Job 3: outcomes, damages and dispute metadata

(a) Category. Split by field.
- Court, parties, dates, citations, procedural posture: legal NER or an enricher. Kanon 2 Enricher covers persons, organisations, locations, dates (nine types) and citations. Its schema has no money, event or outcome nodes (isaacus.com/docs/ildgs/introduction), so it will not give damages.
- Amounts and outcomes (awarded, denied, settled, amount, currency, which party): a frontier LLM or small fine-tuned decoder with a strict JSON schema, then deterministic checks (the number must appear verbatim in the source text; currency parsed; sum checks). General small extractors (GLiNER2, Apache-2.0 per its paper; NuExtract, licence not confirmed) are worth a bake-off for the NER part, though I found no legal benchmark for them.

(b) and (c) Evidence. There is no public benchmark for damages extraction from opinions (search result: you would have to build one). Nearest analogues, all snippet-level (unverified):
- arXiv 2506.08827 (traffic-accident rulings, Argentina): embedding-based segment selection then LLM extraction of compensation amounts. GPT-4 Turbo 86.1% overall, LoRA-tuned LLaMA-2 70B 79.4%, base LLaMA-3 8B 76.6%; small models hallucinated before tuning. Overall accuracy, not amounts alone.
- A French appellate study reports one error in 100 documents with Llama 3 plus domain instructions (QUT journal; not opened).
- Harvey's Review Tables post claims a post-trained open model at about a tenth of the cost per cell (vendor claim).

(d) On-prem. Open-weight fine-tuned 8B to 14B models, own VPC. (e) Cost. Under $0.01 per opinion on a small open model or cheap API; again, the labelled gold set is the expense. Damages are the weakest data in the whole project (05b and the overview both flag that most outcomes are undisclosed), so extraction accuracy is not the binding limit.

## Job 4: explanation text (optional)
(a) A frontier or mid-size general LLM given the clause, the matched past clauses and the stored evidence spans, instructed to quote only. This is generation, so hallucination control matters more than domain tuning. (b) Gemini Flash class (cheap, fast on the Vals board) for the demo; an open-weight 8B to 30B model in-tenant for production. SaulLM is not supported by anything I found beyond its own 2024 paper (05b item 7), and the 2508.07849 decoder results are unflattering. (c) No benchmark measures flag-explanation quality; use a hand-checked sample with a "every claim has a quoted span" rule. (d) Open models run on-prem. (e) Negligible per flag.

## Recommendation table

| Job | Demo (public data, cloud OK) | Production (client data, on-prem or private cloud) |
|---|---|---|
| 1a Clause segmentation | Kanon 2 Enricher API, or rules plus a frontier LLM | Enricher via SageMaker (air-gapped per vendor), or rules plus an open 8B to 14B model |
| 1b Clause type | Kanon universal classifier zero-shot; fine-tune RoBERTa-large or Legal-BERT on LEDGAR and CUAD as a comparison | Fine-tuned encoder on the firm's labelled clauses; no decoder needed |
| 1c CUAD-style span extraction | Frontier LLM, structured output, cheap tier (Gemini Flash class) | Small fine-tuned open decoder (7B to 14B) after a few hundred to a thousand labels |
| 2 Dispute-to-clause | Embedder plus reranker find candidates; frontier LLM proposes link with quoted span; lawyer confirms | Same, with a cross-encoder fine-tuned on confirmed links; open model for the proposal; review queue for every edge |
| 3 Outcomes and damages | Frontier LLM to JSON, plus verbatim-number check | Fine-tuned open 8B model, same checks; Enricher only for parties, dates, citations |
| 4 Explanations | Cheap frontier tier | In-tenant open model, quote-only prompt |

## What changed since 05b
- 05b's lead claim that legal-specific transformers "consistently outperform" generalists is not supported by the table in the paper it cites. RoBERTa-large wins LEDGAR; decoders (Saul included) trail on rare classes. 05b's Legal-BERT and Saul picks should be softened accordingly.
- Kanon 2 Enricher exists as a documented clause segmenter, but it has no money or outcome fields. 05b listed it without saying so. Context window and availability otherwise match 05b.
- Vals LegalBench (Oct 2026) shows the frontier bunched at 87 to 88.6%, with cheap Flash-tier models within about 1.6 points. Money is better spent on labels and evaluation than on the priciest model.
- Evidence on dispute linking improved from "nothing" to "analogue found": ContractNLI-style label training lifts accuracy far more than span quality. Design consequence: store spans, sample them for review.
- Harvey published Tenet, an open-weight post-trained model (Kimi K3 base; about 150 B300 GPUs for about two months; licence not stated). It shows firms are post-training open models, but it is agentic, large and unavailable to us as a drop-in.
- Gaps in 05b filled: LEXam (arXiv 2505.12864, law-school exam questions, University of Zurich; measures reasoning, so it barely bears on reading jobs) and LegalBench-RAG (6,858 query-answer pairs, contracts only, per its abstract) are not useful for choosing these models. ContractNLI and COLIEE are covered above.
- No newer Lawma was found. Lawma's claims remain author-reported and are on court-case classification, not contracts.
- Still open: the court-opinion ModernBERT checkpoints (licence and repo not confirmed), Kanon classifier accuracy, and any full-contract CUAD result for a current frontier model.

## Suggested bake-off (two to three days)
1. 200 CUAD contracts: Enricher segmentation versus rules; Kanon universal classifier versus fine-tuned RoBERTa-large versus a cheap frontier model on clause type.
2. 50 hand-picked contract-dispute opinions from the demo corpus, labelled by a lawyer with the disputed clause and span: measure link precision at 1, span overlap and the cost per opinion for three approaches.
3. Report span-level scores, not only verdict accuracy.

## Sources
- https://arxiv.org/html/2508.07849v2 (read; table used above, 2026-12-02)
- https://www.vals.ai/benchmarks/legalbench (read, snapshot 13 Oct 2026)
- https://isaacus.com/blog/kanon-2-enricher (read)
- https://isaacus.com/docs/ildgs/introduction (read)
- https://isaacus.com/docs/models/introduction (read)
- https://www.legalontech.com/post/the-contract-review-benchmark-2026 (read, vendor-run)
- https://arxiv.org/abs/2610.06962 (abstract read)
- https://arxiv.org/abs/2509.08025 (abstract read)
- https://arxiv.org/abs/2606.28538 (abstract read)
- https://arxiv.org/abs/2506.08827 (abstract read)
- https://harvey.ai/blog/post-training-update-harvey-tenet (read, vendor)
- https://arxiv.org/abs/2505.12864 (LEXam, search result only)
- https://arxiv.org/html/2408.10343v1 (LegalBench-RAG, search result only)
- https://arxiv.org/pdf/2110.01799 (ContractNLI, search result only)
- https://huggingface.co/BAAI/bge-reranker-v2-m3 (search result only, licence unverified)
- https://arxiv.org/html/2501.06582v2 (ACORD), https://arxiv.org/html/2511.00340v1 (CLAUSE), https://arxiv.org/pdf/2507.01734.pdf (German clauses): search results only
- https://arxiv.org/abs/2407.16615 and https://github.com/socialfoundations/lawma (Lawma; search result only for the ICLR additions)
- https://arxiv.org/pdf/2504.01840 (LRAGE, search result only)
- https://arxiv.org/pdf/2507.18546 (GLiNER2, search result only)
- https://huggingface.co/AaronTekle/ClauseQwen and related community Qwen fine-tunes (search results only)
