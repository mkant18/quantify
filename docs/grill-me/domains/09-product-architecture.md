# 09 Product architecture

Prepared 2026-12-01 for the grill-me interview. Overview section 7 already settles: demo first, graph-based not graph-RAG, graph design and product architecture are separate tracks. Nothing below re-asks those. The research synthesis (`docs/research/`) did not exist when this was written.

## Top 3

1. Q9.1: What is the demo's delivery surface (Word add-in, standalone dashboard, or both)?
2. Q9.4: Who hosts the graph and the AI calls (Quantify SaaS, firm tenant, hybrid), given the graph holds cross-client information?
3. Q9.6: Is the graph per-firm only, or is there ever a shared cross-firm graph?

## What we already know

- Competitors converge on a Word add-in plus a web app on the same backend. Harvey says its Word add-in uses the same infrastructure as its web app, only reads the open document, and offers separate US and EU instances; deployment is via the Microsoft 365 Admin Center, Intune or SCCM (https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy, accessed 2026-12-01). LegalOn supports centrally managed deployment too (https://intercom.help/legalon/en/articles/11719831-installing-the-word-add-in-when-microsoft-365-permissions-are-centrally-managed, accessed 2026-12-01).
- Spellbook claims zero-data-retention agreements with OpenAI and Anthropic and Canada/US cloud data centres; vendor claims only, no independent audit found (https://spellbook.com/security, accessed 2026-12-01).
- Litera says Litera One is hosted on Azure with Azure OpenAI, and its Kira sub-processor page says Azure regions follow the Kira hosting region (https://www.litera.com/node/423 and https://litera.com/node/446, accessed 2026-12-01; whether Kira is inside Litera One is unconfirmed).
- DraftWise markets a Word add-in that pulls precedent from DMSs (iManage, NetDocuments, others) and returns it as redlines; sources are vendor and secondary (https://www.draftwise.com/blog/streamline-contract-drafting-with-draftwises-imanage-integration, accessed 2026-12-01). Luminance shows markups inside Word per its own page (https://www.luminance.com/negotiate/, accessed 2026-12-01); its hosting model was not found (unsourced).
- Office.js runs in Word on the web, Windows, Mac and iPad (https://learn.microsoft.com/en-us/office/dev/add-ins/word/word-add-ins-programming-overview, accessed 2026-12-01). Paragraph add/change events exist on `Word.Document` and need WordApi 1.6 plus a Microsoft 365 subscription; some APIs are WordApiDesktop only (https://learn.microsoft.com/en-us/javascript/api/word/word.paragraph, accessed 2026-12-01). So "live as they type" is technically possible but needs debouncing and has platform gaps.
- Google Docs editor add-ons: the trigger documentation I could read did not show a Docs edit/change event (onEdit and onChange appear under Sheets); not confirmed outright (https://developers.google.com/workspace/add-ons/concepts/editor-triggers, accessed 2026-12-01).
- iManage now steers AI vendors to its MCP Server instead of bulk export, with user permissions and ethical walls enforced and content "never replicated" in third-party stores (https://imanage.com/imanage-products/the-imanage-platform/ai/model-context-protocol/, accessed 2026-12-01; vendor claim). NetDocuments runs an ndConnect partner programme (Harvey, Legora, others) with an MCP tier (https://www.netdocuments.com/ndconnect, accessed 2026-12-01). Tension: a graph built from a firm's history needs bulk historical ingestion, which these channels discourage.
- Graph storage: Apache AGE (openCypher on Postgres) is generally available on Azure Database for PostgreSQL Flexible Server per a Microsoft blog dated 2026-05-04 (https://techcommunity.microsoft.com/blog/adforpostgresql/postgresql-as-your-graph-database-in-the-ai-era/4516323, accessed 2026-12-01). Neo4j is offered managed (AuraDB) on AWS, Azure and GCP (https://www.capitalone.com/software/blog/graph-database-evaluation/, accessed 2026-12-01; date unclear). Memgraph's managed options were not found (unsourced).

## Questions

### Q9.1: What is the demo's primary delivery surface: a Word add-in, a standalone web dashboard, or both?
- Why it matters: The pitch is "a flag reaches the lawyer while drafting". A dashboard alone does not show that. A Word add-in alone costs real build time and has little room for the provenance and statistics that make the product credible.
- Decision it unlocks: What gets built first, which skills are needed, and what the demo script looks like.
- Options: A) Word add-in task pane only (most convincing, slower; Office.js plumbing, sideloading, auth). B) Web dashboard where a user pastes or uploads a draft (fast, but loses the "in the flow of drafting" story). C) Thin add-in that sends clauses to a web dashboard for the full provenance view (best story; two surfaces to build).
- Recommended default: C, with the add-in only showing flagged clauses and a "see evidence" link, because competitors all ship Word plus web and the evidence view needs more room than a task pane.
- Depends on: Q9.2; domain 2 (demo scope) and domain 1 (who the first users are).
- Can research answer it first? partly (what competitor demos show; Office.js sideload effort). Whether a pasted-draft demo would persuade Law Firm X is Michael's call.
- Evidence: https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy (accessed 2026-12-01); https://learn.microsoft.com/en-us/office/dev/add-ins/word/word-add-ins-programming-overview (accessed 2026-12-01).

### Q9.2: When does a flag appear: live as they type, on demand, or on save/redline compare?
- Why it matters: Live flagging needs low latency, debouncing and a quiet UX, or lawyers switch it off. On-demand is easy but passive. Compare-time suits negotiation (counterparty paper arrives).
- Decision it unlocks: The trigger model, latency budget, and whether clause detection must run in real time.
- Options: A) Live on paragraph change (best "moment of drafting"; WordApi 1.6 events, debounce, cost per call). B) On demand, "Check this document" button (simple, predictable). C) On open/save or on comparing an incoming redline (fits negotiation, defers real-time).
- Recommended default: B for the demo, with C as the first extension, because flags rest on precomputed graph statistics and an on-demand check shows the whole document at once without a latency risk.
- Depends on: Q9.1; domain 5 (clause detection speed) and domain 6 (models).
- Can research answer it first? partly (Office.js event reliability and limits; how Spellbook, Luminance and LegalOn trigger). Lawyers' tolerance for interruptions is a user question (domain 1).
- Evidence: https://learn.microsoft.com/en-us/javascript/api/word/word.paragraph (accessed 2026-12-01).

### Q9.3: Do we support editors other than Word, and when?
- Why it matters: Building for several editors early spreads a small team thin. Skipping them may exclude firms or in-house teams on Google Docs or contract lifecycle tools (CLMs) like Ironclad.
- Decision it unlocks: Whether the core is an editor-neutral "check these clauses" API from day one.
- Options: A) Word only (focus; misses in-house and CLM buyers). B) Editor-neutral API, Word first, CLM connectors later (some upfront discipline). C) Word, Google Docs and a CLM together (breadth; Google Docs appears to lack a change event, so parity is uncertain).
- Recommended default: B, because it costs one clean API boundary now and builds no second integration.
- Depends on: Q9.8; domain 1 (outside counsel or in-house users?).
- Can research answer it first? yes (Google Docs add-on capabilities, Ironclad and other CLM extension APIs; Ironclad was not checked and is unsourced here).
- Evidence: https://developers.google.com/workspace/add-ons/concepts/editor-triggers (accessed 2026-12-01).

### Q9.4: Who hosts the graph and the AI calls: Quantify SaaS, the firm's own tenant, or a hybrid?
- Why it matters: The graph holds clause-level patterns and outcomes derived from client matters. Even anonymized, a firm's security team will ask where it lives and who can read it. Competitors answer with region-pinned cloud, zero-retention LLM terms and SOC 2.
- Decision it unlocks: Deployment topology, what security paperwork is needed, and cost to run the demo.
- Options: A) Quantify-hosted multi-tenant SaaS, region-pinned (cheapest; hardest sell to cautious firms). B) Single-tenant deployment in the firm's own cloud account (strong story; heavy ops per firm). C) Hybrid: graph and extraction inside the firm's tenant, only anonymized clause text sent to hosted model endpoints.
- Recommended default: A for the demo on public data (no client data exists), designed so C is reachable; revisit once Law Firm X's security questions are known.
- Depends on: Q9.6; domain 8 (anonymization), domain 10 (liability), domain 6 (can models run in the firm's Azure OpenAI?).
- Can research answer it first? partly (what competitors offer; Azure OpenAI regional terms). Which risk Michael will carry is his decision.
- Evidence: https://spellbook.com/security; https://www.litera.com/node/423; https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy (all accessed 2026-12-01).

### Q9.5: What stores the graph: a native graph database (Neo4j, Memgraph) or Postgres with a graph layer (Apache AGE or plain relational tables)?
- Why it matters: This shapes cost, the hosting options in Q9.4, and iteration speed. The overview 9 graph is small and fixed-shape, and most of the work is aggregation per clause pattern, which is relational-friendly. This does not re-open graph-based vs graph-RAG; it is only the storage choice.
- Decision it unlocks: Database, query language and operational burden.
- Options: A) Neo4j (mature Cypher, managed AuraDB; licensing and an extra system to run). B) Postgres plus Apache AGE (one system, openCypher, managed on Azure; smaller ecosystem). C) Plain Postgres tables and recursive queries, no graph engine (simplest; harder multi-hop exploration later).
- Recommended default: B or C for the demo, because the demo graph is small, statistics are the hard part (domain 7), and one Postgres instance is what a firm's Azure team will already accept. This challenges over-engineering, not the graph design.
- Depends on: Q9.4; domain 4 (graph model: how deep the traversals go).
- Can research answer it first? yes (benchmarks at our scale, AGE maturity and limits, Neo4j licensing, Memgraph managed options).
- Evidence: https://techcommunity.microsoft.com/blog/adforpostgresql/postgresql-as-your-graph-database-in-the-ai-era/4516323; https://www.capitalone.com/software/blog/graph-database-evaluation/ (accessed 2026-12-01).

### Q9.6: Is the graph strictly per-firm, or is there ever a shared cross-firm graph?
- Why it matters: Sample size is the central weakness (overview risk 3). A shared graph fixes it and creates the largest confidentiality and competitive problem (overview risk 6, domain 8). Choosing late means rebuilding tenancy.
- Decision it unlocks: Tenancy model, data-sharing contracts, and whether a public-data graph is a separate shared base layer.
- Options: A) Strictly per-firm isolated graphs (clean confidentiality; small samples). B) Per-firm graphs plus a shared public-data base (public cases and filings) that everyone queries (more data; no client leakage). C) Opt-in pooled cross-firm statistics (most power; hardest legal and trust problem).
- Recommended default: B, because it improves sample size with data that is already public and leaves C as a later opt-in decision for Michael with lawyers.
- Depends on: Q9.4; domain 3 (data sourcing), domain 7 (statistics), domain 8 (ethics), domain 10 (business).
- Can research answer it first? partly (how DraftWise, Harvey and Luminance treat cross-customer learning; industry norms are only partly findable). Appetite for pooling is Michael's decision.
- Evidence: https://www.draftwise.com/blog/streamline-contract-drafting-with-draftwises-imanage-integration (accessed 2026-12-01; vendor).

### Q9.7: How do firm documents get into the graph: bulk DMS export, DMS API/MCP connectors, or file drops?
- Why it matters: The graph needs historical contracts and dispute files, not only the current document. iManage and NetDocuments steer AI vendors toward user-permissioned MCP access, which suits live retrieval but is awkward for one-off historical ingestion, and ethical walls differ per matter.
- Decision it unlocks: Ingestion pipeline design and what we ask Law Firm X for.
- Options: A) One-time curated export by the firm's IT or knowledge-management team, processed in their environment (simplest; manual). B) Official DMS connector (iManage MCP/API, NetDocuments ndConnect) with service-account access (scalable; needs partner status and ethical-wall handling). C) Demo only: public corpus, no DMS integration.
- Recommended default: C for the demo, A for the first firm pilot, B only after a firm commits, because partner programmes are a commercial step, not a build step.
- Depends on: Q9.4; domain 3 (data sourcing), domain 5 (extraction).
- Can research answer it first? yes (iManage and NetDocuments API terms, partner requirements, whether service-account bulk access is permitted).
- Evidence: https://imanage.com/imanage-products/the-imanage-platform/ai/model-context-protocol/; https://www.netdocuments.com/ndconnect (accessed 2026-12-01; vendor).

### Q9.8: Should the API be a product, or internal only?
- Why it matters: An external API lets CLMs, other editors and a firm's own tools consume flags. It also commits us to versioning and support, and lets callers strip the uncertainty payload (interval, provenance).
- Decision it unlocks: Whether the add-in and dashboard share a documented public contract, and whether flag payloads must always include provenance and confidence.
- Options: A) Internal API only, shared by add-in and dashboard (least overhead). B) Documented API for pilot firms (enables integration; support burden). C) Full public API with SDKs (premature).
- Recommended default: A, built so the flag payload always carries provenance, interval and reasoning, because overview section 3 makes those mandatory and a stripped number would break "not a precise number".
- Depends on: Q9.3, Q9.1.
- Can research answer it first? no (product strategy); competitor API offerings can be skimmed.
- Evidence: none.

### Q9.9: Does draft text leave the lawyer's machine, and in what form?
- Why it matters: The draft under negotiation is itself confidential and often privileged. Harvey's add-in reads only the open document, which sets a visible bar. Sending whole drafts to a hosted service is a bigger ask than sending extracted clauses.
- Decision it unlocks: Where clause detection and matching run (client side, firm tenant, vendor cloud) and what the add-in may read.
- Options: A) Send the full draft to the backend (best detection; largest exposure). B) Extract and send only clause text, with party names masked client-side (smaller exposure; masking is imperfect). C) Run matching inside the firm's tenant (strongest; ties to Q9.4 options B/C).
- Recommended default: B, because it matches the "clause-level patterns" premise in overview section 7 and is buildable without per-firm infrastructure.
- Depends on: Q9.4; domain 8 (anonymization) and domain 6 (models).
- Can research answer it first? partly (Office add-in privacy and permissions model; Harvey's and Spellbook's stated handling). Acceptable exposure is a firm and Michael decision.
- Evidence: https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy (accessed 2026-12-01); https://learn.microsoft.com/en-us/office/dev/add-ins/concepts/privacy-and-security (appeared in search results; not read in full).

### Q9.10: How does the lawyer act on a flag inside Word: task-pane card only, margin comment, or tracked-change suggestion?
- Why it matters: Competitors write suggestions as tracked changes and margin comments. A Quantify flag is evidence, not a rewrite; pushing a rewrite risks sliding into advice, and the "alternative wording" in overview section 5 has its own small sample. Comments left in a draft could also reach the counterparty.
- Decision it unlocks: The add-in UI contract and what may be written into the document.
- Options: A) Read-only task-pane cards, nothing written to the document (safest; least integrated). B) Margin comments with a link to evidence (familiar; leaves a trail in shared drafts). C) Alternative wording as a tracked change (most useful; strongest liability and leak risk).
- Recommended default: A for the demo, with B behind an "internal only" toggle later, because comments in a draft sent to the other side would disclose our analysis.
- Depends on: Q9.1; domain 10 (liability), domain 1 (users).
- Can research answer it first? partly (how Spellbook and LegalOn mark up; Office comment APIs). The counterparty-leak risk is unsourced and worth confirming with lawyers.
- Evidence: https://spellbook.com/security (secondary description of tracked changes and comments; accessed 2026-12-01).

### Q9.11: What is the minimum security and compliance posture before showing Law Firm X real drafts?
- Why it matters: Competitors lead with SOC 2, ISO 27001 and zero-retention LLM terms. Firm procurement will ask in the first meeting. Over-investing early delays the demo; under-investing ends the conversation.
- Decision it unlocks: Whether the demo runs only on public data and synthetic drafts, and which attestations are planned versus deferred.
- Options: A) Public data and synthetic drafts only, no attestations (fastest). B) Same, plus a written security overview and enterprise-API zero-retention model terms (cheap credibility). C) Begin SOC 2 now (slow, costly, pre-revenue).
- Recommended default: B, because overview section 7 says confidentiality is workable and B answers the first questions without a certification project.
- Depends on: Q9.4; domain 10 (business/liability), domain 8.
- Can research answer it first? yes (which attestations competitors hold and what LLM vendors offer at API level).
- Evidence: https://spellbook.com/security; https://help.harvey.ai/articles/harvey-for-word-add-in-security-and-data-privacy (accessed 2026-12-01).

### Q9.12: How are graph versions handled so a flag can be reproduced later?
- Why it matters: A flag cites "11 of 140". If the graph is re-labelled or grows, the same draft gives different numbers, and a lawyer who relied on one cannot show what they saw. This is architecture, not statistics.
- Decision it unlocks: Whether graph snapshots, label versions and an audit log of served flags are in the data model.
- Options: A) Latest graph only (simple; no reproducibility). B) Versioned snapshots, each flag stamped with a graph version (reproducible; storage and tooling cost). C) Full event-sourced history (heavy).
- Recommended default: B, because the cost is a version column and archived snapshots at our size, and it protects the user.
- Depends on: Q9.5; domain 5 (label changes), domain 7 (interval recalculation).
- Can research answer it first? no (a design judgement).
- Evidence: none.

### Q9.13: Who administers the product inside a firm: who reviews labels and approves what enters the graph?
- Why it matters: Overview risk 5 says dispute-to-clause links are judgements. Someone in the firm (knowledge management, a partner) may need to correct them in a review surface, which is a product component not yet scoped.
- Decision it unlocks: Whether the standalone dashboard includes a labelling and review queue, and the roles and permissions model.
- Options: A) No firm-facing review; Quantify staff curate (simple; does not scale, firm cannot trust unseen labels). B) Dashboard review queue for KM or partners (builds trust; more UI). C) Lawyer thumbs-up/down on flags only (cheap; weak signal).
- Recommended default: B in a minimal form for the pilot, because trust in the dispute-to-clause link is the product's core risk.
- Depends on: Q9.1; domain 5 (labelling workflow), domain 1.
- Can research answer it first? partly (human-in-the-loop review UIs in tools like Kira). Who in a firm would own it is a user question.
- Evidence: none.
