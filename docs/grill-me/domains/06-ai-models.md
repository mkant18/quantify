# 06 AI model selection

Prepared 2026-12-01. Question bank only; no interview has been run. Domain: which models do clause extraction, dispute-to-clause linking and wording similarity, where they run, whether client text may leave the firm, and how the choice is made reproducible.

## Top 3

- **Q6.1**: May client contracts go to a third-party model API at all (the live-data gate for everything else in this domain)?
- **Q6.4**: Who or what makes the dispute-to-clause "triggered-by" judgment, and what is the model's role versus a lawyer's (overview risk 5)?
- **Q6.9**: What is the reproducibility contract (pinned versions, stored raw outputs, re-run policy) for every model-made label that feeds a statistic?

## What we already know

All access dates 2026-12-01. Model names are as they appear in the vendor pages fetched on that date.

- **Public benchmarks exist but are a weak guide to Quantify's tasks.** CUAD: over 13,000 expert annotations (https://arxiv.org/abs/2103.06268); the Atticus page says 510 contracts and 41 clause categories, CC BY 4.0 (https://www.atticusprojectai.org/cuad). A fine-tuned DeBERTa-xl scored 47.8 AUPR and 44.0 precision at 80% recall (secondary, via a search summary of ConReader: https://arxiv.org/pdf/2210.08697). LegalBench: 162 tasks, six reasoning types, 20 LLMs evaluated (https://arxiv.org/abs/2308.11462). LegalBench-RAG: 6,858 query-answer pairs over 79M+ characters, measures retrieval only (https://arxiv.org/abs/2408.10343). None of these measures dispute-to-clause causation, and I found no public benchmark for it (absence claim, unsourced).
- **Proprietary LLMs beat open-weight LLMs on CUAD.** ContractEval (4 proprietary, 15 open-source models on CUAD) found proprietary models better on correctness, and open-source models more often wrongly answered "no related clause" (https://arxiv.org/abs/2508.03080). The abstract gives no F1 numbers; I did not read the tables.
- **Vendor-reported extraction accuracy is modest.** Harvey (a vendor, so discount it) reports out-of-the-box LLMs found only about 65-70% of valid deal points on its 4,000+ data-point contract benchmark (https://www.harvey.ai/blog/contract-intelligence-benchmark, search snippet only). Vals' VLAIR (Feb 2025) reportedly found at least one AI tool beat the lawyer baseline on data extraction; I did not get the numbers (https://www.vals.ai/industry-reports/vlair).
- **Legal embeddings.** voyage-law-2: 16K context; averages 65.39 NDCG@10 vs 59.22 for OpenAI v3-large across eight legal datasets, vendor-reported (https://blog.voyageai.com/2024/04/15/domain-specific-embeddings-and-retrieval-legal-edition-voyage-law-2/). MLEB (Isaacus) is an open legal retrieval benchmark; Isaacus's own Kanon 2 Embedder reportedly ranks first at 86.03 NDCG@10, ahead of Voyage 3 Large at 85.71 (secondary summary; https://arxiv.org/html/2510.19365v1). I found no evidence Kanon weights are open; Isaacus says it can be self-hosted. These are retrieval benchmarks, not "are these two wordings the same pattern" benchmarks, which is Quantify's need.
- **Anthropic terms.** Zero data retention (ZDR) is per organisation, by arrangement with Anthropic, and some models are excluded (https://platform.claude.com/docs/en/manage-claude/api-and-data-retention, via search summary). On the first-party API, `inference_geo` offers only `us` and `global`, workspace geo is `us` only, and US-only inference costs 1.1x (https://platform.claude.com/docs/en/manage-claude/data-residency). So there is no Canadian or EU region on the first-party API as of today.
- **Canada via cloud providers.** AWS reports Claude on Bedrock through cross-Region inference for Canada (https://aws.amazon.com/blogs/machine-learning/accelerate-generative-ai-innovation-in-canada-with-amazon-bedrock-cross-region-inference). An AWS news item says a Canada profile for Claude Haiku 5.5 keeps inference between ca-central-1 and ca-west-1 (https://aws-news.com/article/2026-10-30-amazon-bedrock-now-offers-canada-cross-region-inference-for-claude-haiku-55). One search summary suggested older profiles may route to US regions; confirm per model before relying on it.
- **OpenAI terms.** Not trained on API data by default; ZDR needs prior approval; Canadian data residency exists at rest, but in-region inference is listed for US and Europe only (https://openai.com/business-data/, https://developers.openai.com/api/docs/guides/your-data). Search summary only; verify on the English pages.
- **Professional-conduct guidance.** The Canadian Bar Association warns that entering confidential information into a free third-party tool that trains on user data could breach confidentiality (https://www.cba.org/Publications-Resources/Practice-Tools/Ethics-of-Artificial-Intelligence-for-the-Legal-Pr/Guidelines-Relating-to-Use). I did not find a provincial law society rule; that belongs to domains 8 and 11.
- **Not covered here:** current per-token pricing, current LegalBench leaderboard scores, open-weight model quality on contracts, Azure and Vertex terms.

## Questions

### Q6.1: May a firm's real client contracts be sent to a third-party model API, and if so under what minimum conditions?
- Why it matters: Overview section 7 says anonymization happens at graph build, and public data is fine for the demo. It does not say whether text is anonymized before or after it reaches a model. If extraction runs on raw text, the API is where confidentiality is first exposed, and the build must be API-based or self-hosted from day one.
- Decision it unlocks: the data-handling tier for the production pipeline, and whether a self-hosted path must be built at all.
- Options: A) Never; all client text is processed on infrastructure the firm controls (open-weight models; weakest quality, highest ops cost). B) Only via enterprise terms with ZDR inside a firm-controlled cloud tenancy in a Canadian region (Bedrock/Vertex/Azure); good quality, vendor and region lock. C) Direct vendor API with ZDR and a DPA; simplest and best models, but residency may not be Canadian. D) Anonymize locally first (pattern/NER scrub), then any API; cheaper, but scrub errors leak and may hurt extraction.
- Recommended default: B for any real client data; A and D not built until a firm demands them. The demo uses public data on a direct API (C), so nothing is blocked.
- Depends on: Q6.2; domain 8 (anonymization timing, law-society confidentiality rules), domain 10 (liability if a vendor leaks), domain 1 (the first firm's own IT policy).
- Can research answer it first? partly (vendor terms, regional availability, law-society guidance in the target province); the risk appetite is Michael's and the firm's.
- Evidence: https://platform.claude.com/docs/en/manage-claude/data-residency ; https://www.cba.org/Publications-Resources/Practice-Tools/Ethics-of-Artificial-Intelligence-for-the-Legal-Pr/Guidelines-Relating-to-Use (accessed 2026-12-01)

### Q6.2: Is Canadian (or EU) in-region processing a hard requirement, a selling point or irrelevant?
- Why it matters: Per the sources above, first-party Anthropic offers only US/global inference; OpenAI's in-region inference is US/EU; Canadian in-region Claude is through Bedrock profiles. A hard requirement narrows the vendor set and changes cost; getting it wrong either blocks sales or over-engineers.
- Decision it unlocks: the allowed hosting regions and thus the shortlist of platforms.
- Options: A) Hard requirement: inference and storage in the firm's home jurisdiction (narrower model choice, some lag behind newest versions). B) Preferred, with documented exceptions for US processing under ZDR (flexible; needs clear per-firm disclosure). C) Not required; global routing (cheapest, best capacity, likely a deal-breaker for conservative firms).
- Recommended default: B for the demo and first pilot, with region as configuration rather than code, so A is a switch.
- Depends on: Q6.1; domain 11 (which province/country the first firm sits in), domain 1 (who the first buyer is).
- Can research answer it first? partly (what regions each vendor offers per model today); Michael decides the target jurisdiction.
- Evidence: https://platform.claude.com/docs/en/manage-claude/data-residency ; https://aws.amazon.com/blogs/machine-learning/accelerate-generative-ai-innovation-in-canada-with-amazon-bedrock-cross-region-inference (accessed 2026-12-01)

### Q6.3: Which model class does first-pass clause extraction and segmentation: frontier LLM, small LLM, or fine-tuned encoder?
- Why it matters: Extraction runs over every contract in the history, so it dominates cost. But a missed or misbounded clause silently removes a data point from the denominator of every rate. ContractEval suggests open models often say "no clause" when one exists, which biases rates in a hard-to-see way.
- Decision it unlocks: the extraction architecture and its budget per contract.
- Options: A) Frontier LLM for everything (highest recall and flexibility; costliest, version churn). B) Cheap LLM first pass, frontier LLM on low-confidence or high-stakes clause types (cost-efficient; needs a routing rule and calibration). C) Fine-tuned encoder, CUAD-style (cheap, deterministic, auditable; needs labels and covers only trained clause types, whereas graph "wording patterns" may not map to CUAD's 41 types).
- Recommended default: B, with the clause-type list kept open-ended (not tied to CUAD) and a hand-labelled gold set of about 100 contracts to measure recall before trusting any rate.
- Depends on: Q6.8; domain 4 (clause taxonomy, pattern granularity), domain 5 (who labels the gold set), domain 2 (demo contract count).
- Can research answer it first? partly (current model scores on CUAD/ContractEval tables and pricing); the accuracy bar is Michael's call.
- Evidence: https://arxiv.org/abs/2508.03080 ; https://www.atticusprojectai.org/cuad (accessed 2026-12-01)

### Q6.4: Does a model propose the dispute-to-clause "triggered-by" link, and who confirms it?
- Why it matters: Overview risk 5. This is the judgment every downstream number depends on, and I found no public benchmark for it. A confidently wrong model corrupts exposure estimates; a human-only process cannot scale beyond the demo.
- Decision it unlocks: the labelling workflow and what the edge's provenance field records (model, lawyer or court).
- Options: A) Take only links stated by a court or award (high trust, tiny sample, strong bias toward litigated cases). B) Model proposes with cited evidence spans, a lawyer confirms or rejects (best quality; lawyer time is the bottleneck). C) Model only, confidence stored and propagated into the interval (scales; errors invisible unless sampled).
- Recommended default: B for the demo, moving to C with audit sampling once measured agreement with lawyers is known; court-stated links are tagged highest trust.
- Depends on: Q6.3, Q6.9; domain 5 (labeller identity, agreement metrics), domain 7 (how label noise enters the confidence interval), domain 4 (edge provenance schema).
- Can research answer it first? partly (published work on causation extraction from judgments); the acceptable error rate is Michael's.
- Evidence: no dispute-to-clause benchmark found (unsourced). Related: https://arxiv.org/abs/2308.11462 (accessed 2026-12-01)

### Q6.5: How is "similar wording" computed to assign clause instances to clause patterns: embeddings, LLM judgment, rules, or a mix?
- Why it matters: Overview risk 4 (unit of analysis). Retrieval embeddings reward topical similarity, but "best efforts" vs "commercially reasonable efforts" differ by two words and matter completely. Wrong similarity either merges patterns that should be separate or splits one into tiny-sample fragments.
- Decision it unlocks: the similarity model and the test used to judge a pattern assignment.
- Options: A) Legal embeddings (voyage-law-2 or similar) plus clustering (fast, cheap; weak on small decisive word differences, vendor lock). B) LLM-assigned normalized pattern labels (precise on key terms; non-deterministic, costly, drifts between versions). C) Hybrid: embeddings find candidate neighbours, LLM or rules decide same pattern, key terms (efforts standard, cap, carve-outs) extracted explicitly (best precision, most code).
- Recommended default: C, because patterns are where statistics attach in the strawman graph, so they need a defensible same/different test, not just a nearest-neighbour score.
- Depends on: Q6.6; domain 4 (what "a wording" means, pattern granularity).
- Can research answer it first? partly (published embedding benchmarks are retrieval-based and do not test near-duplicate discrimination; this needs a small in-house test set).
- Evidence: https://blog.voyageai.com/2024/04/15/domain-specific-embeddings-and-retrieval-legal-edition-voyage-law-2/ ; https://arxiv.org/html/2510.19365v1 (accessed 2026-12-01)

### Q6.6: Do we depend on a proprietary embedding API, or insist on self-hostable open-weight embeddings?
- Why it matters: Vectors are stored and clusters built on them. If a vendor retires or silently updates the model, pattern assignments must be redone and old results cannot be reproduced.
- Decision it unlocks: the embedding model, and whether vectors are treated as a disposable cache or a record.
- Options: A) Vendor API (voyage-law-2, OpenAI, Kanon): best reported quality; ongoing cost, retirement risk, text leaves the firm. B) Open-weight model self-hosted (a legal-BERT or general open embedder): stable, no egress, likely lower legal quality (unsourced). C) Both: open model as system of record, vendor model as challenger scored on our test set.
- Recommended default: C, starting with the vendor model on public demo data, every vector tagged with model name and version.
- Depends on: Q6.1, Q6.5, Q6.9.
- Can research answer it first? yes for the shortlist, licences and MLEB-style comparisons; a local test is still needed.
- Evidence: https://arxiv.org/html/2510.19365v1 (accessed 2026-12-01)

### Q6.7: Build on prompted off-the-shelf models, buy a legal-AI vendor's extraction, or fine-tune our own?
- Why it matters: Harvey and other vendors already do clause extraction. Building duplicates them; buying puts a third party in the data path and gives it the labels. Fine-tuning needs labelled data the project does not yet have.
- Decision it unlocks: whether the model layer is our code, a vendor integration, or a training project.
- Options: A) Prompt general frontier models with our own schema (fastest, full schema control; no moat, prompt-engineering fragility). B) Buy extraction from a legal-AI vendor and import its output (less to build; schema mismatch with our graph, licence and data-use terms). C) Fine-tune an open model on lawyer-confirmed labels (cheaper at scale, private; needs thousands of labels and ML ops).
- Recommended default: A for the demo; revisit C once the Q6.4 label set exists. The differentiator is the graph and its outcomes, not the extractor.
- Depends on: Q6.3, Q6.4; domain 10 (where the moat is), domain 5 (realistic label volume).
- Can research answer it first? partly (the landscape session should list vendors; their API terms and schema openness need checking).
- Evidence: https://www.harvey.ai/blog/contract-intelligence-benchmark ; https://www.vals.ai/industry-reports/vlair (accessed 2026-12-01)

### Q6.8: What accuracy bar must extraction and linking meet, measured on what, before a number is shown to a lawyer?
- Why it matters: Without a bar, "the model seems fine" becomes the test. Public scores measure other tasks, and vendor figures (about 65-70% of deal points) suggest real-world recall is well short of perfect.
- Decision it unlocks: the acceptance test, the size of the hand-labelled evaluation set, and a "do not ship below X" rule.
- Options: A) Match a lawyer baseline on a held-out set (defensible; needs a lawyer-labelled set). B) Fixed thresholds per task chosen by Michael (clear; arbitrary without data). C) No threshold; surface uncertainty and let label error flow into the interval (honest; harder to explain and test).
- Recommended default: A for clause extraction, with C layered on for linking, because linking has no ground-truth standard.
- Depends on: Q6.3, Q6.4; domain 5 (labelling resources), domain 7 (propagating measurement error into intervals).
- Can research answer it first? partly (published inter-annotator and lawyer-baseline numbers); the bar is Michael's.
- Evidence: https://www.vals.ai/industry-reports/vlair ; https://arxiv.org/abs/2103.06268 (accessed 2026-12-01)

### Q6.9: What is the reproducibility and audit contract for every model-made output?
- Why it matters: A flag shows provenance to a lawyer who may rely on it. If a vendor deprecates a model, or a "latest" alias is silently updated, the same contract can yield different labels and a flag can change with no new evidence. Without stored raw outputs a past flag cannot be explained.
- Decision it unlocks: the metadata stored on each label and the policy when models change.
- Options: A) Pin exact dated model IDs; store prompt, version, parameters, raw output and hash per label; re-run only on a deliberate versioned release (strong audit; storage and manual re-run process). B) Pin versions but regenerate everything on any model change (always current; flags move without warning). C) Use latest aliases, log only final labels (cheap; non-reproducible).
- Recommended default: A, with the gold set re-scored on each model change and a written "label set v-N" release note, because the output claims to rest on evidence.
- Depends on: none directly; informs Q6.4, Q6.6, Q6.10; domain 4 (provenance fields on edges), domain 9 (storage and versioning of the graph), domain 10 (what an auditor could demand).
- Can research answer it first? partly (vendors' deprecation windows and snapshot policies; the policy itself is a design choice).
- Evidence: not gathered; deprecation policies unchecked (unsourced).

### Q6.10: One model family for everything, or a different family for checking?
- Why it matters: A model that both proposes and validates a label tends to confirm its own mistakes. A different family as checker reduces that, but adds cost and a second vendor in the data path (Q6.1).
- Decision it unlocks: the number of model families and vendors in the pipeline.
- Options: A) Single vendor and family (simplest contract; correlated errors). B) Two families, the second verifies disagreements (decorrelated errors; double vendor review and bills). C) One model plus human sampling only (cheap; humans catch only what they sample).
- Recommended default: C for the demo; add B for the linking step only if Q6.4 shows disagreement matters.
- Depends on: Q6.1, Q6.4; domain 5 (human review capacity).
- Can research answer it first? partly (published evidence on LLM-as-judge self-preference in legal tasks).
- Evidence: none gathered (unsourced).

### Q6.11: What monthly model budget and per-contract cost ceiling should the design target?
- Why it matters: Frontier-model cost on long contracts across thousands of documents, plus re-runs per Q6.9, can dominate the project. An unstated ceiling means an architecture gets built, then thrown away.
- Decision it unlocks: whether to use batch processing, prompt caching and cheap-first routing, and the demo corpus size.
- Options: A) Tight ceiling (tens of dollars for the demo): small models, small corpus. B) Moderate (hundreds to low thousands): frontier models on a few hundred contracts. C) No fixed ceiling until the demo works.
- Recommended default: B with a hard stop; research supplies unit prices and batch discounts before the interview.
- Depends on: Q6.3; domain 2 (demo corpus size), domain 10 (funding).
- Can research answer it first? yes for unit prices and batch discounts; the ceiling is Michael's.
- Evidence: not gathered; see https://platform.claude.com/docs/en/about-claude/pricing (unsourced here).

### Q6.12: Must the demo's model stack match the stack a real firm would later get?
- Why it matters: If the demo uses direct APIs on public contracts but production needs a Canadian cloud tenancy (Q6.2), "it worked in the demo" does not carry over, and numbers shown to a first firm may change when models switch.
- Decision it unlocks: whether the demo pins the production-grade model path early or uses the fastest path and plans a migration.
- Options: A) Fastest direct API, migrate later (fastest; risk of quality drift and rework). B) Build through the target platform (for example Bedrock in Canada) from the start (no migration surprise; slower setup, a cloud account to create). C) Run both once and compare (extra work, but yields evidence for Q6.2 and Q6.6).
- Recommended default: A for building, plus one comparison run on the production-path model before the first firm meeting.
- Depends on: Q6.2, Q6.9; domain 2 (what the demo must prove).
- Can research answer it first? partly (which models exist on the target platform in the target region).
- Evidence: https://aws.amazon.com/blogs/machine-learning/accelerate-generative-ai-innovation-in-canada-with-amazon-bedrock-cross-region-inference (accessed 2026-12-01)

### Q6.13: Is multilingual or civil-law (for example French, Quebec) support a model-selection criterion now, or deferred?
- Why it matters: Many models are strongest on English, US-style contracts (unsourced general claim; voyage-law-2 does report gains on German and Chinese sets). If the target is Canadian, bilingual contracts and civil-law concepts change which models qualify.
- Decision it unlocks: whether non-English capability is a selection criterion in the first model shortlist.
- Options: A) English common law only for now (simple; limits market). B) English plus French required (wider fit; harder evaluation). C) Language-agnostic by design (flexible; unverifiable without per-language test sets).
- Recommended default: A, with language stored as an attribute on every document, since the jurisdiction is not yet decided.
- Depends on: domain 11 (jurisdiction and practice area), domain 3 (which public data exists in which language).
- Can research answer it first? partly.
- Evidence: https://blog.voyageai.com/2024/04/15/domain-specific-embeddings-and-retrieval-legal-edition-voyage-law-2/ (accessed 2026-12-01)

### Q6.14: Is the model choice disclosed to the firm, and may the firm veto or swap the provider?
- Why it matters: A firm's risk team may approve one vendor and refuse another, and professional-conduct guidance puts the burden on the lawyer. If the model is hard-wired, a veto kills the sale.
- Decision it unlocks: whether the product has a provider setting and a published list of subprocessors.
- Options: A) Fixed vendor, disclosed (simple; sale depends on that vendor's acceptance). B) Pluggable provider behind one interface, the firm picks from an approved list (more sales paths; extra testing, results differ per provider). C) Bring-your-own-endpoint in the firm's own cloud (strongest confidentiality; most support work).
- Recommended default: B in the interface design only, supporting one provider in practice until a firm asks for another.
- Depends on: Q6.1, Q6.9; domain 9 (architecture seams), domain 10 (liability, subprocessor contracts).
- Can research answer it first? no (a business decision informed by how firms buy legal software).
- Evidence: https://www.cba.org/Publications-Resources/Practice-Tools/Ethics-of-Artificial-Intelligence-for-the-Legal-Pr/Guidelines-Relating-to-Use (accessed 2026-12-01)
