# Lane 5b: AI models (specialist focus)
Researched: 2026-12-01   Agent: Claude research agent (Sonnet 5.5), lane 5b

All "accessed" dates are 2026-12-01. Many pages were read through an automated summariser, so figures are only as good as that summary; the ones that matter for a decision should be re-checked on the source page.

## Bottom line
Specialist models clearly beat general ones on narrow, labelled legal tasks when you fine-tune them (Lawma on court-case annotation, Legal-BERT on contract classification). They do not reliably win when used as prompted, general-purpose assistants: on CUAD clause extraction the best 2025 result in the one benchmark I found is a general GPT model, and no legal-specific LLM was in that comparison. The most mature specialist products are legal embedders and rerankers (Voyage law-2, Isaacus Kanon), which suit grouping wording variants. For the demo, use a specialist embedder API, a small CUAD-trained or open fine-tuned extractor, and open-weight models run locally on public contracts. For production, move to fine-tuned small open-weight models plus an air-gappable embedder, hosted privately, trained on the firm's own human-checked labels. The hardest job, linking a dispute to the clause that caused it, has no specialist model or benchmark I could find. Treat it as a human-in-the-loop task with fine-tuned models proposing links.

## Findings

### A. Do specialists beat general models?

1. A paper comparing 13 legal-specific Transformers with 9 generalist models on 3 English contract-classification tasks reports legal-specific models "consistently outperform" generalists. Legal-BERT and Contracts-BERT set new state of the art on two of the three tasks with about 69% fewer parameters than the best generalist. The summary did not name the tasks or give scores. Source: https://arxiv.org/abs/2508.07849 (accessed 2026-12-01). Confidence: single-source.

2. LexGLUE (the legal NLU benchmark, includes contract and case tasks) reports that legal-oriented pretrained models consistently improve over generic ones across multiple tasks. Task-level numbers not retrieved. Source: https://arxiv.org/abs/2110.00976 (accessed 2026-12-01). Confidence: single-source.

3. Lawma (ICLR 2025) fine-tunes Llama 3 8B on 260 legal classification tasks (US court databases). Model card: MIT licence, mean accuracy 80.3% vs 62.9% for GPT-4 and 42.6% for base Llama 3 8B Instruct, zero-shot MMLU-style prompt; beats GPT-4 on 95% of tasks. The paper abstract says a few hundred to a thousand labelled examples are usually enough to beat commercial models on a concrete annotation task. These are the authors' own figures, and the tasks are court-case classification, not contracts. Sources: https://huggingface.co/ricdomolm/lawma-8b ; https://arxiv.org/abs/2407.16615 (both accessed 2026-12-01). Confidence: verified (model card and paper agree) for the claim as the authors state it; not independently replicated.

4. Counter-evidence. ContractEval (Aug 2025) tested 19 LLMs (4 proprietary, 15 open-source) on the CUAD test set (4,128 data points, 41 clause categories). GPT-4.1 mini had the best F1 (0.644), GPT-4.1 0.641; the best open model was Qwen3 8B in thinking mode at 0.540; some small open models were very poor (one at 0.071). No legal-specific model was tested; SaulLM-7B was excluded because its context limit was too short for the longest contracts. The authors conclude most open models need targeted fine-tuning for high-stakes legal work. Source: https://arxiv.org/html/2508.03080v1 (accessed 2026-12-01). Confidence: single-source.
   This is the one-line frontier baseline row: on CUAD zero-shot, GPT-4.1 / GPT-4.1 mini F1 about 0.64 (same source).

5. A search summary (not a primary source) also reports studies where legal-domain LLMs fail to beat general ones, often on instruction following, and that domain training alone may not help if the base model is weak. I did not open those papers. Source: web search result list, https://arxiv.org/pdf/2603.25944 (listed, not read; accessed 2026-12-01). Confidence: unverified.

6. Net reading: fine-tuned specialists win where you have labels and a fixed task; prompted legal LLMs have not been shown to beat frontier general models on contract extraction. The only direct CUAD head-to-head I found for a fine-tuned encoder is old: DeBERTa-xlarge 47.8 AUPR and 44.0% precision at 80% recall on the original CUAD benchmark. Sources: https://arxiv.org/pdf/2103.06268 (original CUAD paper, found via search, 44.0% figure); https://benchmarklist.com/benchmarks/cuad/ (47.8 AUPR, odd import dates) (accessed 2026-12-01). Confidence: single-source for AUPR, and not comparable with ContractEval's F1.

### B. Legal LLMs (open weights)

7. SaulLM-7B / Saul-7B-Instruct (Equall): continued pretraining of Mistral-7B, MIT licence. Training corpus about 94B raw tokens, about 30B after cleaning. On LegalBench-Instruct, the paper reports average 0.61 for the instruct model, about 6 absolute points above the best Mistral-Instruct, and claims new state of the art for open models (2024). Model card warns of inaccurate output at 7B and says it is meant for text generation. Sources: https://huggingface.co/Equall/Saul-7B-Instruct-v1 ; https://arxiv.org/html/2403.03883 (accessed 2026-12-01). Confidence: verified (model card plus paper), author-reported.

8. SaulLM-54B and SaulLM-141B (Mixtral-based, July 2024): base, instruct and aligned releases, MIT licence per the paper and the 54B model card; one aggregator lists a Llama 3 licence, probably wrong. The 54B card says it may do worse outside US and European law and is not legal advice. Sources: https://arxiv.org/abs/2407.19584 ; https://huggingface.co/Equall/SaulLM-54B-Instruct (accessed 2026-12-01). Confidence: verified for MIT. I did not retrieve benchmark scores or hosting cost for these; at 54B to 141B they need multi-GPU servers.

9. Legal-BERT (nlpaueb): about 110M parameters (a small variant exists), trained on about 12 GB English legal text including 76,366 US contracts from EDGAR. Licence CC BY-SA 4.0, which carries share-alike terms to check before building on it. Source: https://huggingface.co/nlpaueb/legal-bert-base-uncased (accessed 2026-12-01). Confidence: single-source.

### C. Datasets for fine-tuning and evaluation

10. CUAD: 510 commercial contracts, over 13,000 expert labels, 41 clause categories (33 yes/no, 8 extractive values such as names, dates, numbers). Licence CC BY 4.0. The Hugging Face page lists 31 models fine-tuned on it. Source: https://huggingface.co/datasets/theatticusproject/cuad (accessed 2026-12-01). Confidence: single-source. Note CUAD labels clause types, not disputes; it cannot train the dispute-to-clause link.

11. ContractNLI and LEDGAR: not fetched directly (one ContractNLI URL returned 404). LEDGAR and ContractNLI are named in the task brief and LexGLUE includes a LEDGAR task per general knowledge, but I have no fetched source. Confidence: unverified.

### D. Legal embedding and retrieval models (grouping wording variants)

12. Voyage `voyage-law-2`: described as optimised for legal retrieval and RAG; 16,000-token context, 1024 dimensions. Price $0.12 per 1M tokens with 50M free tokens. Other Voyage prices: voyage-4 $0.06, voyage-4-large $0.12, voyage-4-lite $0.02, rerank-3 $0.05 (all per 1M tokens). Sources: https://docs.voyageai.com/docs/embeddings ; https://docs.voyageai.com/docs/pricing (accessed 2026-12-01). Confidence: verified (vendor pages, two pages agree on model existence; price from one page). The vendor's own legal benchmark blog page returned 404, so I have no vendor-cited accuracy figures.

13. Voyage data handling: on Voyage-hosted API endpoints customers can opt out of Voyage storing and using their data for training, giving zero-day retention. Opt-out is a dashboard toggle, needs a payment method and Admin role, and cannot be reversed in the dashboard. The page does not state the default. Private deployment (cloud marketplace or VPC) is not described there. Source: https://docs.voyageai.com/docs/faq (accessed 2026-12-01). Confidence: single-source.

14. Isaacus Kanon family (Australian legal-AI vendor): `kanon-2.5-embedder` (claims most accurate legal embedder on MLEB), `kanon-2-embedder`, `kanon-2-reranker`, `kanon-universal-classifier` (zero-shot "is this statement supported by this document", also usable as a reranker, 512-token window), `kanon-answer-extractor`, `kanon-2-enricher` (turns documents into structured sections, entities and relationships). Context 16,384 tokens for the Kanon 2 models. All are on the cloud API; all except the 2.5 embedder are also available for air-gapped deployment on Amazon SageMaker. Prices per 1M tokens: embedder $0.35, reranker $0.35, universal classifier $1.00, answer extractor $1.50, enricher $3.50. $100 free credit for new users; startup programme with $5k credit and 50% discount. Sources: https://isaacus.com/docs/models/introduction ; https://isaacus.com/pricing (accessed 2026-12-01). Confidence: verified for the model list and prices (vendor pages); capability claims are the vendor's own. Data retention was not on those pages; a trust centre (trust.isaacus.com) exists but I did not read it.

15. MLEB (Massive Legal Embedding Benchmark, Isaacus, 16 Oct 2025): 10 datasets across US, UK, Australia, Ireland, Singapore, EU. Kanon 2 Embedder 86% NDCG@10 first; Voyage 3 Large 85.7% second; Voyage 3.5 third (and first and second ahead of Kanon on contracts). Gemini Embedding, top of the general MTEB board, was only seventh. The authors say general retrieval rank did not predict legal retrieval rank. Caveats the article itself gives: Isaacus authored it and sells Kanon; Voyage may have trained on evaluation sets because it trains on customer data by default; Cohere was excluded because its terms bar benchmarking. Source: https://isaacus.com/blog/introducing-mleb (accessed 2026-12-01). Confidence: single-source, with an obvious conflict of interest. This is the best evidence found that legal-specialist embedders beat general ones, and it is vendor-run.

### E. Hosting and confidentiality

16. Options in practice. (a) Cloud API: Voyage (opt-out of training), Isaacus (retention terms not confirmed). (b) Private cloud: Isaacus models on SageMaker, air-gapped per vendor. (c) On-premises or own VPC: any open-weight model (Saul, Lawma, Legal-BERT, small Qwen or Gemma models) runs on firm hardware. Sending client contracts to an API means the vendor's servers process privileged text, so the vendor's retention, training, subprocessor and breach terms become part of the firm's confidentiality duty. I did not research the professional-responsibility rules; that belongs to workstream E. Sources: as items 13 and 14. Confidence: single-source for each vendor claim.

17. Cost scale for embedding, as an estimate not a quote. A 50-page contract is roughly 25,000 to 40,000 tokens (my assumption). At $0.12 to $0.35 per 1M tokens, 10,000 contracts is about 300M to 400M tokens, so about $36 to $140 once. This is cheap; extraction and linking by an LLM would dominate costs. Confidence: unverified (arithmetic on vendor prices and my token assumption).

## What I could not find or confirm
- Any specialist model or benchmark for linking a dispute to the clause that caused it. This looks like an unaddressed task. I did not search for it exhaustively.
- LegalBench head-to-head scores for current frontier models versus SaulLM on the same prompts; the SaulLM paper's comparison is against 2023-era open models only.
- ContractNLI and LEDGAR results or models; the one ContractNLI page tried returned 404.
- Voyage's own legal-retrieval figures (blog 404), and whether voyage-law-2 is still the recommended legal Voyage model versus the voyage-4 series, which the docs describe as general-purpose.
- Isaacus data retention and training terms; Voyage default data-training setting; Voyage private-deployment options.
- Hosting cost and benchmarks of SaulLM-54B/141B; vendor-tuned closed legal models (for example from Harvey or Thomson Reuters) were not researched because makers' documentation is thin and the budget was limited.
- The Hugging Face page lists 31 CUAD fine-tunes; I did not check their licences or quality. Many community models are unvetted.
- No independent replication of Lawma or MLEB.

## Implications for Quantify
- Three jobs, three model types. Clause extraction: fine-tuned encoder or small open LLM trained on CUAD, with a frontier model as a labelling aid only. Wording-variant grouping: a legal embedder plus clustering, which is where specialists have the best evidence. Dispute-to-clause linking: no specialist exists; use a cross-encoder or classifier fine-tuned on lawyer-checked links, with provenance stored on the edge as the overview already specifies.
- Recommended demo stack (public data, speed over privacy): `voyage-law-2` or Kanon 2.5 embedder through the API (free credits cover a demo; embed both and compare on a hand-labelled sample, because MLEB is vendor-run); Kanon universal classifier or reranker for zero-shot clause type; a Lawma-style small open model or Legal-BERT fine-tuned on CUAD (check Legal-BERT's share-alike licence); Saul-7B-Instruct only for optional explanation text, since ContractEval suggests prompted legal LLMs are not proven. Frontier models are a labelling and checking aid only.
- Recommended production stack (client data): open-weight models in the firm's own VPC or on-premises (a small base such as Llama 3 8B or Qwen, fine-tuned on the firm's human-checked labels; Lawma shows a few hundred to a thousand examples can suffice on its tasks), an air-gapped embedder (Kanon via SageMaker, or an open embedder), and a human review queue for every dispute-to-clause link. The Kanon 2.5 embedder is not air-gapped per the vendor, so the production embedder would be the older Kanon 2 embedder or another model.
- Evaluate on the firm's own data before choosing; published legal benchmarks are mostly US court text, not private commercial contracts, and vendor benchmarks are self-run.

## Open questions this raises for Michael
1. Is the demo allowed to use cloud APIs on public contracts only, with a firm-hosted production build later? That decides the whole split above.
2. Will Law Firm X accept any third-party API for production, or only on-premises or its own cloud tenant?
3. Who will check labels, and how many dispute-to-clause links can they review? The fine-tuning plan depends on whether hundreds of verified links are achievable.
4. Is the Legal-BERT share-alike licence acceptable if Quantify may become a commercial product?
5. Do you want a small bake-off (about two days, using free credits and CUAD) before committing to an embedder?

## Sources (full list)
- https://huggingface.co/Equall/Saul-7B-Instruct-v1 (2026-12-01)
- https://arxiv.org/html/2403.03883 (2026-12-01)
- https://arxiv.org/abs/2407.19584 (2026-12-01)
- https://huggingface.co/Equall/SaulLM-54B-Instruct (2026-12-01)
- https://docs.voyageai.com/docs/embeddings (2026-12-01)
- https://docs.voyageai.com/docs/pricing (2026-12-01)
- https://docs.voyageai.com/docs/faq (2026-12-01)
- https://huggingface.co/datasets/theatticusproject/cuad (2026-12-01)
- https://isaacus.com/blog/introducing-mleb (2026-12-01)
- https://isaacus.com/docs/models/introduction (2026-12-01)
- https://isaacus.com/pricing (2026-12-01)
- https://arxiv.org/abs/2508.07849 (2026-12-01)
- https://arxiv.org/abs/2407.16615 (2026-12-01)
- https://huggingface.co/ricdomolm/lawma-8b (2026-12-01)
- https://arxiv.org/html/2508.03080v1 (2026-12-01)
- https://arxiv.org/abs/2110.00976 (2026-12-01)
- https://huggingface.co/nlpaueb/legal-bert-base-uncased (2026-12-01)
- https://arxiv.org/pdf/2103.06268 and https://benchmarklist.com/benchmarks/cuad/ (search results only, 2026-12-01)
- https://arxiv.org/pdf/2603.25944 (search result listing only, not read, 2026-12-01)
