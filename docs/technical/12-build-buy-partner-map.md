# Lane 12: Build, buy and partner map

Researched: 2026-12-01. Agent: lane 12 research agent. About 18 searches and fetches, mostly search summaries (not full-page reads), so many items are `[unverified]` at the contract-terms level. Shared context: `docs/technical/00-lane-brief.md`. Builds on `docs/research/01-existing-products.md` (what the vendors do) and `docs/research/04-labelling-vendors.md` (labelling cost and CUAD).

## 1. Scope

This file asks: which parts of Quantify could be bought, borrowed or partnered instead of built? The parts are (a) clause extraction (finding and typing clauses, pulling features such as efforts standard), (b) dispute and court data, (c) open datasets for testing and training, (d) annotation tooling for the lawyer-labelling workflow, (e) graph storage, and (f) an assistant or contract platform that could host Quantify's flags later. For each option I give the terms, how you would connect to it (API means a programmatic connection; export means a file dump), what it replaces, and how badly you would be hurt if it vanished or changed terms (dependency risk). The core join (clause wording linked to dispute outcome, with evidence grades) is not sold by anyone I found (`docs/research/01-existing-products.md`), so it stays a build.

## 2. Option table

Cost columns are rough and mostly `[unsourced]` where no price is public. "Fit" is against the settled constraints in the lane brief.

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence or terms | Fit with settled constraints | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| 1 | Zuva DocAI (extraction API, spun out of Kira) | Mainstream | Production, since 2021 | Demo: free tier. Pilot: about $1.25 per document plus $0.0015 per field per page; for a 20-page contract and 10 fields about $1.55 [inference from published rates] | Commercial API; Analyze product restricted to in-house teams (law firms excluded) | Good for demo (public EDGAR text, English only [unverified]); production in a firm's own tenancy needs an on-premises or private option [unverified] | Vendor sees every document; fixed clause taxonomy may not match ours; English focus; Litera ownership terms | Secondary (vendor pricing page via search summary) |
| 2 | Kira (Litera) | Mainstream | Mature | Enterprise quote [unsourced] | Enterprise licence; no public API found | Poor as a building block: no public API found; competitor to the "extraction" half | No programmatic access; could become a competitor | Secondary |
| 3 | Luminance, Spellbook, Evisort/Workday, Lexion (contract-AI platforms) | Mainstream | Mature to fast-growing | Quote only [unsourced] | Enterprise SaaS; developer API terms not found for Luminance or Evisort | Partner or later host (Spellbook is a Word add-in, our later surface). Not a data source | Closed; each is a possible competitor or acquirer; no dispute data | Secondary |
| 4 | Ironclad (CLM with export API) | Mainstream | Mature, $200M+ ARR | Quote only; bulk export is a paid add-on | API with OAuth scopes; exports are Workflow Activity Feed and audit log, not clause data [per search summary] | Partner channel: a firm's own contract repository could feed Quantify via the firm's account | Export covers workflow activity, not necessarily extracted clauses [unverified]; firm must buy add-on | Secondary |
| 5 | Harvey (assistant API) | Mainstream | Production; public developer docs | Enterprise contract; no self-serve key | Completion API, MCP server guide; access provisioned per enterprise customer | Poor for demo (no self-serve). Possible later host or competitor. Violates "models swappable" if we depend on its orchestration | Lock-in to a competitor's model layer; Harvey could add the same feature | Secondary (aggregator pages; docs seen only via search) |
| 6 | Thomson Reuters CoCounsel, Casetext, Practical Law (clause library) | Mainstream | Mature | Subscription [unsourced] | A CoCounsel Legal connector page is reported to bar use of TR content to train AI or as a retrieval source (Japanese page, my paraphrase) | Poor: clause library cannot be redistributed or used as our reference corpus | Licence bars the exact use we would want | Secondary, `[unverified]` |
| 7 | Lex Machina (LexisNexis) API | Mainstream | Mature | Quote only; one unverified listing shows $2,250 a month for some LexisNexis API | LexisNexis general terms reportedly limit AI training and outside AI tools | Poor for demo: cannot show raw outcomes, and AI limits clash with our model use | Cost; terms; no clause linkage | Secondary |
| 8 | Trellis API (state trial courts) | Mainstream | Production | Quote only; aggregators list from $99 a month (unverified) | Public website terms reportedly ban automated access and resale; API contract not public | Possible later source of state-court outcomes; too costly and restrictive for demo | Terms; coverage of 17 states only (`docs/research/01-existing-products.md`) | Secondary |
| 9 | Docket Alarm API (now vLex/Clio) | Mainstream | Mature | Add-on to a subscription; sales-set price | API needs account plus sales enablement; PACER-backed | Possible production source of US dockets. Bulk PACER cost passes through [inference] | Cost; Clio ownership; terms unseen | Secondary |
| 10 | vLex Vincent AI (Clio) | Mainstream | Mature, acquisition closed | Quote only | No public API or terms found | Not usable as a building block; part of the competitive landscape | No API; could add similar features | Secondary |
| 11 | CourtListener (Free Law Project): REST API, bulk CSV, database replica, MCP server | Mainstream (open) | Mature | Bulk is free [per the settled US-demo plan]; API is a membership benefit or commercial agreement | Free Law Project terms; specific API licence and AI-use terms not confirmed | Best fit for the US outcome side (already settled) | Rate limits and commercial terms unconfirmed; opinions only, not contracts | Primary (Free Law Project page, partial) |
| 12 | Open legal NLP datasets: CUAD, MAUD, ContractNLI, LegalBench | Mainstream (research) | Mature | Free | CUAD and ContractNLI CC BY 4.0; MAUD CC BY 4.0 (paper appendix); LegalBench varies by task (some CC BY-SA, some CC BY-NC-SA) | Good for testing the extraction step and building the clause taxonomy. Does not contain disputes | Labels are clause spotting, not cause; US English only; LegalBench task licences must be checked one by one | Primary and secondary |
| 13 | Swiss datasets: Niklaus et al. Swiss Rulings, Swiss Judgment Prediction, Swiss Landmark Decisions Summarization; OpenCaseLaw; entscheidsuche.ch | Exotic (academic) | Research quality | Free | Swiss Rulings: card metadata says CC BY-SA 4.0, text says CC BY 4.0 (conflict); OpenCaseLaw says CC0; entscheidsuche.ch terms not read | Best fit for the Swiss demo's court side (German, French, Italian). No contract text | Licence conflict; share-alike obligations; pseudonymised decisions; no contracts | Secondary (search summaries only) |
| 14 | Open Australian Legal Corpus | Exotic | Mature | Free | CC BY 4.0 on the compilation; documents mostly permissive, vary by source | Low: wrong jurisdiction for both demos. Useful only as a model for building a legal corpus | Irrelevant jurisdiction | Secondary |
| 15 | Annotation tools: Label Studio Community, Prodigy, doccano, INCEpTION | Mainstream | Mature | Label Studio CE free (self-hosted); Prodigy about $390 once (individual); Label Studio cloud $99 per user per month | Label Studio Apache-2.0 [per search summary]; Prodigy commercial; INCEpTION not checked | Good: two labellers, no paid labelling budget, free or cheap tool is enough. Note CE reportedly lacks role-based access and some quality features | Setup time for a non-engineer; reviewer-disagreement metrics may need custom code | Secondary |
| 16 | Graph storage: Neo4j Community, Kuzu and its forks (Ladybug, RyuGraph), or plain Postgres tables | Mainstream (Neo4j, Postgres); Kuzu exotic | Neo4j mature; Kuzu archived Oct 2025 | Free | Kuzu MIT; Neo4j licence not checked here | A graph database is optional at 50 to 100 disputes [inference]; Postgres plus a join table is boring and enough | Kuzu is archived (Apple deal); forks are young | Secondary for Kuzu; Neo4j and Postgres unsourced |
| 17 | LegalSifter (owns Lawgeex since 2023) and LexCheck | Mainstream, small | Older | Quote only | Not found | Low; just landscape | Thin recent news; possible exit or acquisition | Secondary (CB Insights pages) |

## 3. Notes per option

**1 and 2. Zuva and Kira.** Zuva's own pricing page lists $1.25 base per document and $0.0015 per field per page, with a free tier of 25 files (https://zuva.ai/pricing, via search summary, accessed 2026-12-01). One third-party listing says the free tier is 5 documents and quotes $10 per document, so the prices conflict. Zuva Analyze is limited to in-house teams under the Litera deal terms (`docs/research/01-existing-products.md`). Kira's page lists over 1,400 pre-built smart fields but no API (https://www.litera.com/products/kira, via `docs/research/01-existing-products.md`). What it would replace: the "extract clause type" step. What it would not replace: the lawyer-readable features (efforts standard, cap basis), because those are our own schema, so a language model prompt will be needed anyway [inference]. Dependency risk: medium. Contracts leave our control, and Zuva's taxonomy would shape ours.

**3. Luminance, Spellbook, Evisort, Lexion.** None showed a developer API in my searches. The Spellbook Word add-in is the interesting partner route for the later Word surface, but no integration terms were found (https://natlawreview.com/article/spellbook-builds-its-ai-foundation-launch-autonomous-contract-management, accessed 2026-12-01). Dependency risk: high if relied on, since each is a possible competitor. Treat as landscape, not parts.

**4. Ironclad.** The developer docs describe an asynchronous bulk export (POST /exports, check job, download), OAuth scopes, and say the export is part of the paid Security and Data Pro add-on (https://support.ironcladapp.com/hc/en-us/articles/24410480657815-Export-Data-in-Bulk-Using-APIs, https://developer.ironcladapp.com/docs/data-exports-getting-started, accessed 2026-12-01). The export types named are an audit log and a workflow feed, so it may not give us clause text. If a pilot firm uses Ironclad, this is the likeliest route to its contracts; ask the firm, not Ironclad.

**5. Harvey.** Developer docs are public (Completion API, audit logs, Vault, an MCP server guide) at https://developers.harvey.ai/guides/introduction (via search, accessed 2026-12-01). Third-party trackers say access is per enterprise customer, with no public key programme. One piece about access needing an extra purchase concerned Legora and may not apply to Harvey. Harvey's connector library for iManage, NetDocuments and SharePoint was reported in early access in June 2026 (secondary). Dependency risk: high; Harvey is the most likely competitor if the idea works, and relying on its orchestration conflicts with swappable models.

**6. Thomson Reuters.** I found no public API page for Practical Law clause access. A 2020 press release said Practical Law and Westlaw Edge Litigation Analytics data would be available through APIs (https://www.thomsonreuters.com/en/press-releases/2020/january/thomson-reuters-legal-data-now-available-through-apis.html, accessed 2026-12-01). A Claude connector page for CoCounsel Legal says the connector is a pilot, needs a licence, and restricts using TR content to train AI or as a retrieval source (https://claude.com/ja/connectors/cocounsel-legal; the page is in Japanese and I am paraphrasing). Clause Finder in Word is a product feature, not an API. Verdict: not a usable reference corpus for Quantify.

**7. Lex Machina.** Access is by request form with no public price; LexisNexis general terms reportedly limit model training and outside AI tools (https://lexmachina.com/api, https://www.lexisnexis.com/en-us/terms/general.page, via search, accessed 2026-12-01; the terms text itself was not read). It replaces nothing we need for the demo, since it holds outcomes by case type, not clauses.

**8. Trellis.** Sales-led, with the public website terms reportedly banning automated access and resale (https://support.trellis.law/trellis-api, https://www.vaquill.ai/blog/trellis-api-state-court-data-what-it-offers, accessed 2026-12-01; the second is a third-party blog). Aggregator prices from $99 a month are not reliable.

**9 and 10. Docket Alarm, vLex and Vincent.** Docket Alarm's API is an add-on to a subscription and needs sales enablement (https://www.docketalarm.com/api-docs, accessed 2026-12-01). Clio agreed to buy vLex for US$1 billion on 2025-06-30, and the close was announced with a $500M Series G (https://techcrunch.com/2025/06/30/legal-software-company-clio-drops-1b-on-law-data-giant-vlex, https://www.clio.com/about/press/clio-completes-landmark-1b-vlex-acquisition-series-g-5b-valuation/, accessed 2026-12-01). I found no Vincent API. Docket Alarm is the realistic production-scale docket source for US contract disputes that CourtListener lacks, but only for a funded stage.

**11. CourtListener.** Free Law Project lists five services: database replication, bulk CSV, REST API, webhooks and an MCP server (a connector that lets AI assistants query it). It says API access is a membership benefit or by commercial agreement (https://wiki.free.law/c/courtlistener/help/api, accessed 2026-12-01). Rate limits, licence text and AI-use terms were not on that page. This is the settled US source, so the open question is terms, not choice.

**12. CUAD, MAUD, ContractNLI, LegalBench.** CUAD has 510 contracts and over 13,000 labels in 41 categories (`docs/research/04-labelling-vendors.md`). MAUD's paper appendix says CC BY 4.0, with 152 merger agreements and 47,457 annotations in the final version (https://arxiv.org/abs/2301.00876v3, accessed 2026-12-01; v1 said 39,000). ContractNLI's project page says CC BY 4.0, though it also mentions a download agreement whose extra terms I could not see (https://stanfordnlp.github.io/contract-nli, accessed 2026-12-01). LegalBench licences differ by task; CUAD-derived tasks are CC BY 4.0, a definition-extraction task is CC BY-SA 4.0, and one task is CC BY-NC-SA 4.0 (https://hazyresearch.stanford.edu/legalbench, https://huggingface.co/datasets/nguha/legalbench, accessed 2026-12-01). What they replace: a hand-built test set for the extraction step and a starting taxonomy. What they do not give: any dispute link. Dependency risk: low, as these are static files, but note the repo-level licence on the Stanford Material Contracts Corpus (non-commercial only) is a separate, stricter case and is already settled.

**13. Swiss data.** Niklaus et al. released Swiss Rulings (about 637,000 Federal Supreme Court cases), Swiss Judgment Prediction (about 85,000 cases, German, French, Italian, 2000 to 2020) and a landmark-decision summarisation set of about 20,000 rulings with headnotes (https://huggingface.co/datasets/rcds/swiss_rulings/blob/main/README.md, https://arxiv.org/abs/2410.13456v3, accessed 2026-12-01). The Swiss Rulings card is internally inconsistent on licence (CC BY-SA 4.0 in metadata, CC BY 4.0 in the text). CC BY-SA means anything we derive and publish may have to be shared under the same terms; ask whether that matters for a demo [inference]. OpenCaseLaw states its decision data is CC0 (https://docs.libratech.ai/en/integrations/switzerland/opencaselaw, accessed 2026-12-01, vendor-style page). The Federal Supreme Court's own site asks for a two-second delay between requests. None of these hold contract text, so the Swiss demo's contract side is still open (a Swiss-lane question, not mine).

**14. Open Australian Legal Corpus.** CC BY 4.0 on the compilation, with documents under varied, mostly permissive licences, and MIT for the builder code (https://huggingface.co/datasets/umarbutler/open-australian-legal-corpus/blob/main/README.md, https://github.com/isaacus-dev/open-australian-legal-corpus-creator, accessed 2026-12-01). It is useful only as a pattern for how one person built a licensed legal corpus; it is out of jurisdiction.

**15. Annotation tools.** Label Studio Community is free and self-hosted; a cloud plan is $99 per user per month; role-based access and some quality features reportedly need a paid plan (https://labelstud.io/guide/label_studio_compare, accessed 2026-12-01, secondary summaries). Prodigy is commercial and self-hosted from about $390 for an individual licence (same search, secondary). INCEpTION and doccano were not verified. Given two labellers and a model-proposes, lawyer-confirms workflow, the decision is mostly about whether the tool can show a proposed link, a grade (T1, T2, T3) and a second-reviewer status; a spreadsheet may do for the 20-dispute pilot [inference].

**16. Graph storage.** Kuzu (an embedded graph database, MIT licence) was archived in October 2025 after Apple reportedly agreed to buy Kuzu Inc.; forks (Ladybug, RyuGraph) continue (https://www.puppygraph.com/blog/what-is-kuzudb, https://pypi.org/project/kuzu/, accessed 2026-12-01). At 50 to 100 labelled disputes the data is small enough that ordinary relational tables could hold the graph, and queries for "clauses linked to disputes" are joins [inference]. Neo4j's licence was not checked.

**17. Lawgeex and LexCheck.** CB Insights pages say LegalSifter acquired Lawgeex in September 2023, and LexCheck launched DealDesk services in December 2023; nothing newer turned up (https://www.cbinsights.com/company/lexcheck, accessed 2026-12-01). Landscape only.

## 4. Conflicts with settled constraints

- **Zero retention and in-firm tenancy versus hosted APIs (1, 5).** Sending contracts to Zuva or Harvey is fine for public demo documents, but production inside the firm's tenancy needs a private deployment that I could not confirm either offers.
- **Models must be swappable versus Harvey-style orchestration (5).** Depending on a vendor's own orchestration layer works against that rule.
- **AI-use restrictions in LexisNexis and Thomson Reuters terms (6, 7).** The terms reportedly bar training and retrieval use of their content, which is the exact use a flag engine would make.
- **Non-commercial Stanford Material Contracts Corpus versus CC BY-SA Swiss data (13).** Two different licence regimes sit in one product; derived data may need to be segregated per demo.
- **Pooled statistics across firms versus CLM vendors (3, 4).** A firm's data sitting in Ironclad or Evisort is governed by the firm's vendor contract; pooling it may need vendor consent as well as client consent [inference; unverified].
- **Labels versus causation (12).** CUAD, MAUD and ContractNLI label clauses, not cause; they cannot stand in for the gold set of 50 to 100 disputes.
- **Demo budget versus quote-only vendors (7 to 9).** None publish prices, so none can be budgeted for the demo.

## 5. Leaning (not a recommendation)

- **Clause extraction:** lean to a model prompt on our own taxonomy (with CUAD and MAUD as test data) over Zuva, because the lawyer-readable features are our schema and models must be swappable. Zuva is a cheap fallback.
- **US court data:** CourtListener bulk, as already settled. Defer Docket Alarm and Trellis to after the demo.
- **Swiss court data:** Niklaus datasets and OpenCaseLaw for the demo, after reading the Swiss Rulings licence conflict and entscheidsuche terms.
- **Datasets for testing:** CUAD, MAUD, ContractNLI (all CC BY 4.0 as stated); use LegalBench only for tasks whose licence is checked.
- **Annotation:** a free tool or a spreadsheet for the 20-dispute pilot; pick a tool only after the pilot shows what fields are needed.
- **Graph store:** Postgres tables first; revisit a graph database only if queries get awkward. Avoid the archived Kuzu.
- **Contract platforms and assistants:** treat as later hosts or competitors, not dependencies. Plan the API-behind-flags design so a Word add-in or Harvey-style tool could call it.

## 6. Unverified and open facts (ranked)

1. CourtListener API terms: rate limits, commercial use, AI-use terms. Would change whether the US demo can call the API or must use bulk only.
2. Swiss Rulings licence (CC BY-SA 4.0 or CC BY 4.0) and entscheidsuche.ch terms. Would change how Swiss derived data can be shared.
3. Whether Zuva (or any extraction vendor) offers private or on-premises deployment. Would settle if buying is allowed in production.
4. LexisNexis and Thomson Reuters actual contract terms on AI use (I saw only secondary summaries). Would confirm or lift the exclusion of items 6 and 7.
5. What Ironclad's export contains (clause data or only workflow activity). Would show whether a CLM-sourced pilot is feasible.
6. ContractNLI's download agreement and MAUD and CUAD repository-level terms (the paper statements were read via summaries, not the GitHub LICENSE files).
7. Neo4j licence and cost versus Postgres for this scale.
8. INCEpTION and doccano capabilities for graded, model-proposed links.
9. Whether Docket Alarm or Trellis would give a small, non-commercial research price.
10. Luminance and Evisort developer API availability.

## 7. Sources

All accessed 2026-12-01, mostly via search summaries, not full-page reads.

- https://zuva.ai/pricing (Zuva pricing, via search)
- https://www.litera.com/products/kira (Kira product page, via `docs/research/01-existing-products.md`)
- https://natlawreview.com/article/spellbook-builds-its-ai-foundation-launch-autonomous-contract-management (Spellbook)
- https://support.ironcladapp.com/hc/en-us/articles/24410480657815-Export-Data-in-Bulk-Using-APIs (Ironclad bulk export)
- https://developer.ironcladapp.com/docs/data-exports-getting-started (Ironclad export developer docs)
- https://developers.harvey.ai/guides/introduction (Harvey developer docs, via search)
- https://www.thomsonreuters.com/en/press-releases/2020/january/thomson-reuters-legal-data-now-available-through-apis.html (TR APIs, 2020)
- https://claude.com/ja/connectors/cocounsel-legal (CoCounsel connector terms; Japanese)
- https://lexmachina.com/api (Lex Machina API)
- https://www.lexisnexis.com/en-us/terms/general.page (LexisNexis general terms; not read in full)
- https://support.trellis.law/trellis-api (Trellis API)
- https://www.vaquill.ai/blog/trellis-api-state-court-data-what-it-offers (third-party blog)
- https://www.docketalarm.com/api-docs (Docket Alarm developer API)
- https://techcrunch.com/2025/06/30/legal-software-company-clio-drops-1b-on-law-data-giant-vlex (Clio and vLex)
- https://www.clio.com/about/press/clio-completes-landmark-1b-vlex-acquisition-series-g-5b-valuation/ (deal completion)
- https://wiki.free.law/c/courtlistener/help/api (CourtListener; fetched)
- https://arxiv.org/abs/2301.00876v3 (MAUD)
- https://stanfordnlp.github.io/contract-nli (ContractNLI)
- https://hazyresearch.stanford.edu/legalbench and https://huggingface.co/datasets/nguha/legalbench (LegalBench)
- https://arxiv.org/abs/2103.06268 (CUAD; see `docs/research/04-labelling-vendors.md`)
- https://huggingface.co/datasets/rcds/swiss_rulings/blob/main/README.md (Swiss Rulings)
- https://arxiv.org/abs/2410.13456v3 (Swiss Landmark Decisions Summarization)
- https://docs.libratech.ai/en/integrations/switzerland/opencaselaw (OpenCaseLaw)
- https://huggingface.co/datasets/umarbutler/open-australian-legal-corpus/blob/main/README.md (Open Australian Legal Corpus)
- https://github.com/isaacus-dev/open-australian-legal-corpus-creator (corpus builder, MIT)
- https://labelstud.io/guide/label_studio_compare (Label Studio comparison)
- https://www.puppygraph.com/blog/what-is-kuzudb and https://pypi.org/project/kuzu/ (Kuzu archive)
- https://www.cbinsights.com/company/lexcheck (LexCheck and Lawgeex status)
