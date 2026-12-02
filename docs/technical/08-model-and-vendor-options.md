# Lane 8: Model and vendor options
Researched: 2026-12-01. All access dates are 2026-12-01. Not legal advice; the Swiss and privacy points are a scan for a lawyer to confirm.

Evidence labels: **[P]** read on the vendor's own page; **[S]** secondary (search summary or third-party site); **[inference]** my reasoning; **[unsourced]** general knowledge, not checked; **[unverified]** could not read. Prices are USD per million tokens (MTok). A "token" is a word fragment, roughly three-quarters of an English word; the model bills by tokens in and out.

## 1. Scope
This layer is every language model and embedding model Quantify calls, and where those models run. Quantify needs three kinds of model job (see `docs/research/05b-ai-models.md`): (a) reading a contract and labelling clause type plus a few features (extraction); (b) turning clause text into numbers so similar wordings group together (an "embedder", whose output is called an embedding); (c) proposing which clause a dispute blames (linking), which a lawyer then confirms. The demo may use vendor APIs with zero retention on public documents. Production must run in the firm's own tenancy, so every model call must sit behind one swappable interface.

## 2. Option table
Cost columns: demo = about 5,000 documents, pilot = about 50,000, for extraction unless noted. Assumption **[inference]**: one contract is about 30,000 input tokens and 2,000 output tokens, one pass. Real runs will use two to five passes (verify, link), so multiply accordingly. Newer Claude tokenizers produce about 30% more tokens than older ones ([P] Anthropic pricing page), so token counts must be measured, not assumed.

| # | Option | Mainstream / exotic | Maturity | Rough cost demo / pilot | Licence | Fit with settled constraints | Main risk | Evidence |
|---|---|---|---|---|---|---|---|---|
| 1 | Anthropic Claude via first-party API (Sonnet 5.5 $2 in / $10 out; Haiku 5.5 $0.10 / $0.50; Opus 5.5 $4 / $20) | Mainstream | Production | Sonnet 5.5: $400 / $4,000 ($200 / $2,000 batch). Haiku 5.5: $20 / $200. Opus 5.5: $800 / $8,000 | Commercial API terms | Demo: good (ZDR by agreement). Production: via firm cloud (rows 5 to 7) | Model retired on about 60 days notice; ZDR needs a separate agreement | [P] |
| 2 | OpenAI GPT via API (gpt-6.2-sol $2 / $10; gpt-6-luna $0.10 / $0.50; embeddings 3-small $0.02, 3-large $0.13) | Mainstream | Production | sol: $400 / $4,000. luna: $20 / $200. 3-large embeddings: about $20 / $200 | Commercial API terms | Demo: good (no training by default; ZDR needs approval) | Fast churn; EU-residency variants deprecated on short notice | [P] |
| 3 | Google Gemini via Gemini API or Vertex AI (3.1 Pro $2 / $12; 3.5 Flash-Lite $0.30 / $2.50; Embedding 2 $0.20) | Mainstream | Production (Pro is labelled "Preview") | Pro: about $420 / $4,200. Flash-Lite: about $70 / $700 | Commercial API terms | Demo: good. Vertex gives regional endpoints | Preview-labelled models can change; abuse logging by default | [P] |
| 4 | Mistral (Large 3 about $0.50 / $1.50; EU company; open weights too) | Mainstream in EU | Production | About $90 / $900 | Apache 2.0 (Large 3) [S]; Medium 3.5 reported as modified MIT with revenue cap [S] | Good for EU or Swiss residency story; also self-hostable | Data-terms and "EU-only" claims are conditional and not read from Mistral's own terms | [S] |
| 5 | Claude or GPT through Azure (Microsoft Foundry / Azure OpenAI), Switzerland North or EU Data Zone | Mainstream in enterprise | Production | Same token prices as vendor [inference]; Azure bills separately | Microsoft DPA | Best match for "firm's own tenancy"; EU Data Zone includes Switzerland [S] | Swiss-only processing may not be available for current GPT models; community report only [S] | [P] for data terms, [S] for region availability |
| 6 | Claude (and Llama, Mistral, others) through AWS Bedrock, Europe (Zurich) region | Mainstream in enterprise | Production | Regional endpoints carry a 10% premium over global [P]; otherwise vendor price [inference] | AWS terms plus model licence | Zurich is a real region; newer Claude reaches it through EU cross-region profiles [S] | EU profiles may route to other EU regions; Bedrock sets its own retirement dates [P] | [P] / [S] |
| 7 | Gemini and Claude through Google Vertex AI, regional or multi-region endpoint | Mainstream | Production | Regional endpoints carry a 10% premium over global for Claude [P] | Google Cloud terms | Fits firms already on GCP | Global endpoint can serve from any region [P] | [P] |
| 8 | Open-weight general models in own VPC: gpt-oss-120b (Apache 2.0, 117B parameters, 5.1B active, fits one 80 GB GPU); Qwen3-30B-A3B-2507 (Apache 2.0); Llama 3.3 (Meta community licence); Mistral Large 3 | Mainstream (rising) | Production-capable | GPU rental or purchase **[unsourced]**; no per-token fee. For ContractEval, best open model scored 0.540 F1 vs 0.644 for GPT-4.1 mini | See notes | Best fit for production tenancy and swappability | Lower accuracy zero-shot; you run the servers | [P] licences, [P] benchmark |
| 9 | Swiss-built Apertus (8B and 70B; Apache 2.0 per its Hugging Face page; EPFL, ETH Zurich, CSCS; Swisscom hosts for business customers) | Exotic | Young (Sept 2025) | Self-host, or Swisscom platform (price not found) | Apache 2.0 [P] | Swiss sovereignty story; German, French, Italian not confirmed by name on the model page | No legal benchmark found; no output filter | [P] model page, [S] rest |
| 10 | Legal-tuned open models: Saul-7B (MIT), SaulLM-54B / 141B (MIT), Lawma-8B (MIT), Legal-BERT (CC BY-SA 4.0) | Exotic | Research | Self-host | See `docs/research/05b-ai-models.md` | Lawma and Legal-BERT suit fixed-label tasks after fine-tuning | Prompted legal LLMs not shown to beat frontier on contracts | [P] (via 05b) |
| 11 | Voyage legal and general embedders (voyage-law-2 $0.12; voyage-4 $0.06; rerank-3 $0.05) | Niche-mainstream | Production | $18 (inside the 50M free tokens, after a 150M-token run only the excess is billed) / about $180 | Commercial API terms | Demo: good; opt-out of training is irreversible in dashboard | Private deployment not confirmed | [P] (via 05b) |
| 12 | Isaacus Kanon (embedder $0.35; reranker $0.35; classifier $1.00; enricher $3.50) | Exotic (Australian legal specialist) | Young but documented | Embedder: about $53 / $525 | Commercial API terms | Air-gapped on SageMaker except the 2.5 embedder (per vendor) | Retention and training terms not found; trust centre lists controls only | [P] (via 05b) and [P] trust page |
| 13 | Harvey (legal assistant platform; Completion API sold as extra) | Mainstream for large firms | Production | Quote only; no price found | Enterprise contract | Not a swappable component; EU-hosted endpoint exists | Not self-serve; data terms not found; can't be an interchangeable model | [P] docs, terms [unverified] |
| 14 | Small fine-tuned model per task (Lawma-style, 8B open model trained on lawyer-checked labels) | Exotic | Research | Training cost **[unsourced]**; needs hundreds to a thousand labels per 05b | Base model licence | Matches "swappable, in tenancy" best once labels exist | Dispute-to-clause labels are scarce | [P] (via 05b) |

## 3. Notes per option

**1. Anthropic.** Prices are from https://platform.claude.com/docs/en/about-claude/pricing (accessed 2026-12-01). Batch (asynchronous, half price) and prompt caching stack. US-only inference costs 1.1 times the base price; no Swiss or EU-only switch is listed on that page [P]. Retention: "we automatically delete inputs and outputs on our backend within 30 days of receipt or generation", with zero data retention only "when you and we have agreed otherwise (e.g. zero data retention agreement)" (https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data). ZDR covers eligible APIs on commercial keys, but "for Covered Models, we require limited data retention and review" and "Anthropic still retains User Safety classifier results" (https://privacy.claude.com/en/articles/8956058-i-have-a-zero-data-retention-agreement-with-anthropic-what-products-does-it-apply-to). Training: a search summary of an Anthropic page says it does not train on API inputs without permission; I did not read the primary text [S]. Retirement: "For publicly released models, Anthropic gives at least 60 days' notice before retirement"; active models list "not sooner than" dates, for example Sonnet 5.5 not before 2027-09-28; Sonnet 4.5 was notified 2026-09-30 and retired 2026-11-30 (https://platform.claude.com/docs/en/about-claude/model-deprecations). Pinning: use the dated model ID, not an alias; the Anthropic page says partner platforms (Bedrock, Google-managed) set their own dates.

**2. OpenAI.** Prices: https://developers.openai.com/api/docs/pricing. Terms: "data sent to the OpenAI API is not used to train or improve OpenAI models" unless you opt in; "abuse monitoring logs are generated for all API feature usage and retained for up to 30 days"; ZDR "requires prior OpenAI approval" (https://developers.openai.com/api/docs/guides/your-data). Deprecation policy: GA models get at least 6 months notice, preview models as little as 2 weeks; but a feature change (EU data residency for GPT-5.2, GPT-5.4, GPT-5.4 mini) was announced 2026-11-18 with shutdown 2027-01-11, under two months (https://developers.openai.com/api/docs/deprecations). GPT-4o, GPT-4.1 snapshots shut down 2027-01-14. The page did not state which regions are supported for residency; see the separate residency guide [unverified].

**3. Google Gemini.** Prices: https://aistudio.google.com/docs/pricing; paid-tier content is "not used to improve our products", free tier is. Vertex: "Google won't use your data to train or fine-tune any AI/ML models without your prior permission or instruction"; "Google may log prompts to detect potential abuse"; zero retention "may not be possible for some" advanced models; the global endpoint "can serve from any region" (https://docs.cloud.google.com/vertex-ai/generative-ai/docs/data-governance). Gemini 3.8 Flash doubles in price on 2027-01-01 [P], a reminder that list prices move. Gemini Embedding was seventh on the vendor-run legal benchmark MLEB (05b).

**4. Mistral.** Price $0.50 / $1.50 for Large 3 per Mistral's pricing page as relayed by a search summary (https://mistral.ai/en/pricing) [S]. Mistral Large 3 Apache 2.0 [S] (https://osai-index.eu/news/mistral-3-large). Reports say regional EU routing adds 10% and the default endpoint makes no guarantee of where requests are processed (https://the-decoder.com/mistral-now-offers-eu-data-processing-and-priority-access-but-both-come-with-important-limits/) [S]. I found no authoritative statement of opt-out or ZDR terms [unverified]; one aggregator contradicts another on training defaults.

**5. Azure.** Operative text: prompts, completions, embeddings and training data "are NOT available to OpenAI or other providers of Models sold by Azure", "are NOT used to train any generative AI foundation models without your permission", and processing stays "within the customer-specified geography (unless you are using a Global or DataZone deployment type)". Abuse monitoring: a sample "may be selected for review", reviewers for EEA deployments "are located in the European Economic Area". Modified Abuse Monitoring (the opt-out) "will no longer be available" for models released on or after 2026-11-01, from a date to be announced (https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy). That last point weakens a zero-retention story for new Azure models. Region facts: the EU Data Zone follows the Azure EU Data Boundary, which includes Switzerland; a June 2026 Microsoft Q&A thread reports no GPT LLMs on Standard deployments in Switzerland North, only Data Zone Standard (https://learn.microsoft.com/en-au/answers/questions/5933839/clarification-needed-gpt-standard-deployments-in-s) [S, forum post]. Claude is also sold in Foundry, billed through Azure Marketplace, with a US-Data-Zone option at 1.1 times [P].

**6. AWS Bedrock.** Zurich region launched with generative AI in November 2024 (Claude 3 Haiku, 3.5 Sonnet at launch). Newer models are reached through EU cross-region inference profiles whose destinations include Zurich, with latency cost when requests route elsewhere (https://aws.amazon.com/blogs/alps/unlocking-ai-flexibility-in-switzerland-a-guide-to-cross-region-inference-for-eu-data-processing-and-model-access) [S]. A model-by-model table for Zurich was not read [unverified]. Regional endpoints cost 10% more than global [P]. A Zurich law firm's blog argues models bought through a hyperscaler can meet professional-secrecy needs where the same models bought directly cannot (https://www.vischer.com/en/knowledge/blog/the-cloud-and-professional-secrecy-a-sample-clause) [S].

**7. Vertex AI.** See row 3 for terms. Anthropic's pricing page says Google-managed Claude supports regional endpoints only for Sonnet 4.6 and earlier, with multi-region for 4.5 and later [P]; so a single Swiss-region Claude on Vertex is probably not available for current models [inference].

**8. Open-weight general models.** gpt-oss-120b: "Apache 2.0", 117B total / 5.1B active parameters, "fit into a single 80GB GPU" (https://huggingface.co/openai/gpt-oss-120b) [P]. Qwen3-30B-A3B-Instruct-2507: Apache 2.0 (https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507) [P]; I did not check other Qwen sizes, and one licence guide mentions a non-commercial Qwen research licence for unspecified models [S]. Llama 3.3: above 700 million monthly active users "you must request a license from Meta", and derived models must carry "Llama" at the start of their name (https://dev.meta.ai/llama/llama3_3/license) [P]; the acceptable-use policy and any EU restriction on newer Llama versions were not read [unverified]. Benchmark: on CUAD, best open model Qwen3 8B thinking 0.540 F1 vs GPT-4.1 mini 0.644 (https://arxiv.org/html/2508.03080v1, via 05b).

**9. Apertus.** The model page lists Apache 2.0, 1,811 languages, 65,536-token context, no output filter yet (https://huggingface.co/swiss-ai/Apertus-70B-Instruct-2509) [P]. Swisscom says business customers can reach it on its Swiss AI platform (https://swisscom.ch/en/about/news/2025/09/02-apertus) [S]. Whether it handles Swiss legal German, French and Italian well is unknown [unverified].

**10. Legal-tuned open models.** All claims are taken from `docs/research/05b-ai-models.md` and not re-checked. Legal-BERT's CC BY-SA share-alike could constrain a commercial product (05b open question 4).

**11 and 12. Embedders.** Voyage lets customers opt out of storage and training, giving zero-day retention, via dashboard toggle that cannot be reversed (https://docs.voyageai.com/docs/faq, via 05b) [P]; default not stated. Isaacus: its trust centre lists "Data retention procedures established" and "Customer data deleted upon leaving" but says nothing on training, regions or subprocessors; a SOC 2 Type II report can be requested (https://trust.isaacus.com) [P]. Prices from https://docs.voyageai.com/docs/pricing and https://isaacus.com/pricing (via 05b). Embedding cost for 5,000 documents at 150M tokens: Voyage law-2 about $18, OpenAI 3-large about $20, Gemini Embedding 2 about $30, Isaacus about $53 [inference from vendor prices]. Embedding is small next to extraction.

**13. Harvey.** Developer docs exist; the Completion API "requires an additional purchase" and is arranged through an account manager; an EU-hosted deployment has its own endpoint (https://developers.harvey.ai/guides/introduction) [S, via search]. Directory sites disagree on whether a public API exists [S]. Training and retention terms not found. Treat as a possible later partner or comparison, not a build component.

**14. Fine-tuned small model.** Lawma-8B beat GPT-4 on 95% of its tasks after fine-tuning on a few hundred to a thousand labels, by the authors' own figures (https://arxiv.org/abs/2407.16615, via 05b). This is the only route that scales to the pilot at low per-document cost and runs fully in-tenancy; the labels are the bottleneck.

### Deprecation and version pinning, summarised
| Vendor | Notice | Pinning advice |
|---|---|---|
| Anthropic | At least 60 days for released models; "not sooner than" dates published | Pin dated IDs; Bedrock and Google-managed follow their own calendars |
| OpenAI | At least 6 months for GA, about 2 weeks for previews; feature changes can be shorter | Pin dated snapshots; avoid "preview" names |
| Google | Not read [unverified]; Pro is labelled Preview | Pin versions; recheck each quarter |
| Open weights | None: you hold the file | Store a hash of the exact weights; the licence version is fixed at download |

Every pinned model will retire within about 12 to 18 months **[inference from the dates above]**, so the evaluation set (section 7) must be re-runnable on a replacement with one command.

## 4. Conflicts with settled constraints
- **"Swappable models" versus provider features.** Zero-retention and residency terms differ by vendor, so swapping a model can silently change the privacy position. Record the data terms in the same config as the model name.
- **Swiss residency versus the best models.** The strongest models may reach Switzerland only via EU cross-region routing (Bedrock) or Data Zone deployments (Azure), which keep data in the EU zone, not Switzerland [S]. That may be acceptable (see revFADP below) but is a decision for the Swiss firm.
- **Zero retention is never total.** Anthropic keeps "User Safety classifier results" and limited retention for "Covered Models"; Google may log for abuse; Azure's opt-out is being withdrawn for new models; OpenAI ZDR needs approval. For the demo this does not matter (public documents). For production it is why the firm's own tenancy plus open weights remains the fallback.
- **Stanford Material Contracts Corpus is non-commercial** (settled constraint). Sending it to a vendor API for extraction is fine technically, but any fine-tune built on it must not be shipped in a commercial product [inference; lane 3 owns the licence read].
- **Demo US versus Swiss language.** Many US-trained legal models and benchmarks are English-only (MLEB includes EU data, not named Swiss, 05b); German, French and Italian contract quality must be tested, not assumed.
- **Gold set size versus fine-tuning.** 50 to 100 gold disputes will not fine-tune a linker; they only evaluate one. Fine-tuning (row 14) needs a separate, larger confirmed set.

## 5. Swiss and EU residency and the revFADP
- **Cross-border rule.** Under the revised Federal Act on Data Protection (revFADP, in force 1 September 2023 [S]), Art. 16(1) allows disclosure abroad if the Federal Council has found the destination adequate; Art. 16(2)(d) allows standard contractual clauses (including the FDPIC's own); Art. 17 lists exceptions. The US is adequate only for companies certified under the Swiss-US Data Privacy Framework, effective 15 September 2024; practitioners advise checking the vendor is "Active" and carries the Swiss extension (https://www.edoeb.admin.ch/en/cross-border-transfer-of-personal-data; https://admin.ch/gov/en/start/documentation/media-releases.msg-id-102054.html) [S, search summaries]. The record of processing under Art. 12 must name countries and safeguards [S].
- **Processor rule (Art. 9).** Using a model vendor to process personal data is processor engagement, which needs a contract and the controller keeps responsibility. I did not retrieve Art. 9 text [unverified].
- **Legal entities.** The revFADP protects natural persons only, not companies [unsourced]. Contract parties are mostly companies, but names of signatories, employees, individuals in disputes and sole traders are personal data. This reduces the revFADP burden on corporate-only data but does not remove it.
- **The bigger Swiss issue is professional secrecy**, not data protection. Art. 321 of the Swiss Criminal Code (StGB) binds lawyers [S]; a Swiss firm commentary says sending data to a provider "may itself undermine the secrecy", warns that training on investigation data could breach it, and says a consumer AI platform is unlikely to meet the threshold (https://www.mondaq.com/new-technology/1838554/maintaining-privilege-in-ai-assisted-internal-investigations) [S]. The VISCHER sample clause says secrecy holders need extra contract precautions with cloud providers, especially with a foreign link, and notes the US CLOUD Act (see row 6). No Swiss Bar Association (SAV) position on AI or cloud was found [unverified].
- **Practical read [inference].** Demo on public documents sits outside both regimes. A Swiss production pilot realistically means one of: open weights on firm or Swiss-provider servers; Azure Data Zone or Bedrock Zurich with a secrecy clause; or Swisscom-hosted models. A lawyer must pick.
- **EU.** EU Data Zone and EU-only Mistral routing give EU processing; the EU AI Act and GDPR were not in scope (lane 7 did not cover them).

## 6. Cost summary (extraction, one pass, 150M tokens in and 10M out per 5,000 documents)
| Model | Demo (5,000) | Pilot (50,000) | Batch (half) demo / pilot |
|---|---|---|---|
| Claude Haiku 5.5 | $20 | $200 | $10 / $100 |
| GPT-6 luna | $20 | $200 | $10 / $100 |
| Gemini 3.5 Flash-Lite | $70 | $700 | $35 / $350 |
| Mistral Large 3 [S] | $90 | $900 | $45 / $450 |
| Claude Sonnet 5.5 | $400 | $4,000 | $200 / $2,000 |
| GPT-6.2 sol | $400 | $4,000 | $200 / $2,000 |
| Gemini 3.1 Pro | $420 | $4,200 | $210 / $2,100 |
| Claude Opus 5.5 | $800 | $8,000 | $400 / $4,000 |
| Self-hosted open weights | GPU hours **[unsourced]** | GPU hours **[unsourced]** | n/a |

Arithmetic [inference] from the vendor prices in section 3. Multiply by the number of passes (verification, link proposals, judge). Dispute opinions add more tokens. A sensible pattern is a cheap model for first-pass clause labels and a mid-priced model only for linking; the pilot at $200 to $4,000 per pass is well inside a student budget, so cost should not drive the choice, residency and terms should.

## 7. Evaluation harnesses and LLM-as-judge risks
- **Public benchmarks.** CUAD (510 contracts, 41 clause categories, CC BY 4.0; 05b). ContractEval (19 models on CUAD; 05b). LegalBench (162 tasks, NeurIPS 2023; https://hazyresearch.stanford.edu/legalbench) [S]. MLEB (embedding retrieval, vendor-run, 05b). All test general legal skill, not Quantify's dispute-to-clause linking; none replaces your own gold set (50 to 100 disputes).
- **Harness tools.** Inspect AI, promptfoo and lm-evaluation-harness are common open-source test runners; I did not research them [unsourced]. Boring option: a script that runs each candidate model over the gold set, stores raw output with the model ID and date, and prints precision, recall and agreement with the lawyer's label. A 20-dispute pilot is the place to prove this works.
- **Embedder bake-off.** 05b already suggests a two-day comparison of voyage-law-2, Kanon 2.5 and one general embedder on a hand-labelled sample, because the leading legal-embedder result is vendor-run.
- **LLM-as-judge (a model grades another model's output).** Findings from 2025 to 2026 papers via a search summary [S]: judges tend to favour their own outputs (one paper says most of the measured effect disappears once quality is controlled; another argues it is partly a measurement artefact); position bias in pairwise comparisons is now small but rubric-based judging still shows model-specific position effects; style and length effects remain (https://arxiv.org/html/2604.23178; https://arxiv.org/pdf/2410.21819; https://arxiv.org/html/2506.22316v3). I found no legal-domain study of judge reliability or calibration against lawyer labels [unverified].
- **Rules for Quantify [inference].** (1) The judge must be a different model family from the model that proposed the link. (2) A judge never decides T1 status or any headline number; only a court or tribunal finding does. (3) Use a judge only to triage which proposals to show first; a lawyer still confirms each. (4) Calibrate any judge against the double-labelled audit sample before relying on it; if judge-versus-lawyer agreement is no better than lawyer-versus-lawyer disagreement, drop it. (5) Swap order of options and randomise rubric order. (6) Keep the judge model version pinned; a swap changes scores.

## 8. Leaning (not a recommendation)
- **Demo extraction and linking proposals:** a mid-priced frontier model on a first-party API under a ZDR agreement, using batch mode, because the documents are public, cost is trivial, and the ContractEval result shows frontier beats open models zero-shot. Haiku-tier for first-pass clause labels, Sonnet or GPT-sol tier for linking. Reason: speed and accuracy where privacy is not at stake.
- **Demo embedder:** run Voyage law-2 and one more (Kanon or general) on a small labelled sample, keep the winner. Reason: vendor benchmark is self-run.
- **Production hosting route:** open weights in the firm's cloud tenant first (gpt-oss-120b or Qwen3 class, Apache 2.0, one 80 GB GPU), with Bedrock Zurich or Azure Data Zone as a second route if the firm accepts hyperscaler terms. Reason: matches "inside the firm's own tenancy" and reduces vendor-term exposure.
- **Swiss option:** test Apertus and Mistral against the first Swiss slice only if German, French and Italian accuracy on the general models proves weak. Reason: unproven for law.
- **Version pinning:** dated IDs, one config file recording model ID, vendor terms and region, and a re-runnable gold-set test. Reason: retirements arrive on 60 days to 6 months notice.
- **Judge:** do not use LLM-as-judge for any decision; allow it as a triage aid after calibration. Reason: no legal evidence on reliability.
- **Harvey:** skip for the build; revisit only as a comparator. Reason: not swappable, terms unknown.

## 9. Unverified and open facts (ranked)
1. Which current frontier models are actually deployable in Azure Switzerland North and Bedrock Zurich (and whether routing leaves Switzerland). Changes whether Swiss-only processing is possible with a frontier model.
2. Isaacus and Voyage default retention, training and region terms (not on pages read). Changes whether either is usable on Swiss or firm data.
3. Whether the Swiss firm treats data going to an EU zone as acceptable under secrecy rules; Art. 321 StGB commentary and any SAV position. Changes the production hosting route.
4. Mistral's own terms (training default, ZDR, EU-only claims). Changes whether it is a Swiss or EU route.
5. Apertus quality on German, French and Italian legal text. Changes the Swiss open-weight choice.
6. Anthropic's commercial no-training text (primary) and Gemini and OpenAI retirement timelines on Vertex and Azure. Changes version-pinning cost.
7. Llama's acceptable-use policy and any EU limits; non-commercial Qwen variants. Changes whether Llama is a safe base.
8. GPU rental cost for gpt-oss-120b or Qwen3 at 50,000 documents. Changes the open-weight cost column.
9. revFADP Art. 9 text and the exact Federal Council adequacy list for the EU. Changes the contract checklist.
10. Whether any legal-domain study calibrates LLM judges against lawyers. Changes whether judges are ever useful.

## 10. Sources (accessed 2026-12-01)
- https://platform.claude.com/docs/en/about-claude/model-deprecations (Anthropic model deprecations)
- https://platform.claude.com/docs/en/about-claude/pricing (Anthropic pricing)
- https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data (Anthropic retention)
- https://privacy.claude.com/en/articles/8956058-i-have-a-zero-data-retention-agreement-with-anthropic-what-products-does-it-apply-to (Anthropic ZDR scope)
- https://developers.openai.com/api/docs/guides/your-data (OpenAI data controls)
- https://developers.openai.com/api/docs/pricing (OpenAI pricing)
- https://developers.openai.com/api/docs/deprecations (OpenAI deprecations)
- https://aistudio.google.com/docs/pricing (Gemini pricing)
- https://docs.cloud.google.com/vertex-ai/generative-ai/docs/data-governance (Vertex data governance)
- https://learn.microsoft.com/en-us/azure/foundry/responsible-ai/openai/data-privacy (Azure data privacy)
- https://learn.microsoft.com/en-au/answers/questions/5933839/clarification-needed-gpt-standard-deployments-in-s (Swiss North Q&A thread; community)
- https://aws.amazon.com/blogs/alps/unlocking-ai-flexibility-in-switzerland-a-guide-to-cross-region-inference-for-eu-data-processing-and-model-access (AWS Alps blog; via search summary)
- https://huggingface.co/openai/gpt-oss-120b (gpt-oss model card)
- https://huggingface.co/Qwen/Qwen3-30B-A3B-Instruct-2507 (Qwen model card)
- https://dev.meta.ai/llama/llama3_3/license (Llama 3.3 licence)
- https://huggingface.co/swiss-ai/Apertus-70B-Instruct-2509 (Apertus model card)
- https://swisscom.ch/en/about/news/2025/09/02-apertus (Swisscom on Apertus; via search summary)
- https://osai-index.eu/news/mistral-3-large and https://mistral.ai/en/pricing and https://the-decoder.com/mistral-now-offers-eu-data-processing-and-priority-access-but-both-come-with-important-limits/ (Mistral; via search summary)
- https://trust.isaacus.com (Isaacus trust centre)
- https://developers.harvey.ai/guides/introduction (Harvey developer docs; via search summary)
- https://www.edoeb.admin.ch/en/cross-border-transfer-of-personal-data and https://admin.ch/gov/en/start/documentation/media-releases.msg-id-102054.html (FDPIC and Federal Council; via search summary)
- https://www.vischer.com/en/knowledge/blog/the-cloud-and-professional-secrecy-a-sample-clause and https://www.mondaq.com/new-technology/1838554/maintaining-privilege-in-ai-assisted-internal-investigations (Swiss secrecy commentary; via search summary)
- https://arxiv.org/html/2604.23178, https://arxiv.org/pdf/2410.21819, https://arxiv.org/html/2506.22316v3 (LLM-as-judge bias; via search summary)
- https://hazyresearch.stanford.edu/legalbench (LegalBench; via search summary)
- `docs/research/05b-ai-models.md` and `docs/research/07-regulatory-scan.md` (prior lanes; their primary URLs are listed there)
