# Quantify technology stack
Written: 2026-12-02   Author: stack research agent (Claude Sonnet 5.5)

Builds on `00-synthesis.md`, `05-graph-model-and-stats.md`, `06-delivery-surfaces.md` and domain 09 of the grill-me bank. It does not repeat them. Everything marked **(verified)** was checked on 2026-12-02 against the GitHub repository (licence file, archived flag, last push, latest release) through the GitHub API. Everything marked **(unverified)** is a search-snippet or memory claim I did not confirm at the source. Items marked **(recommendation)** are my design judgement.

## 1. The answer

**One Python codebase, one Postgres database, one HTTPS web app.** That is the whole demo, and it is also the shape that moves into a firm's tenant. Postgres holds the relational graph tables, the embeddings (pgvector) and the review queue. Docling parses. FastAPI serves. One React app is both the Word task pane and the web fallback. PyMC does the statistics. Langfuse or a plain log table does observability. There is no graph database, no vector database, no orchestrator and no separate labelling product in the demo.

The production stack is the same containers, deployed into the firm's Azure subscription, with Entra ID sign-in and the model endpoints swapped for in-tenant ones. The design rule: **every demo component must run unchanged inside a firm's own tenant or on-prem, so the production move is configuration, not a rewrite.**

## 2. Summary table

| Layer | Demo | Production | Why | Licence (verified) |
|---|---|---|---|---|
| 1. Parsing and OCR | Docling (PDF, DOCX, HTML in one library); python-docx or Docling's DOCX path for tracked changes and numbering checks | Docling in the firm's tenant; Azure Document Intelligence only where the firm already approves it for scanned PDFs | Local, free, handles all three input types and OCR; no data leaves the machine | Docling MIT; python-docx MIT (unverified); Tesseract Apache-2.0 |
| 2. Graph store | Plain Postgres tables (nodes and edge tables, recursive CTEs) | Same, on Azure Database for PostgreSQL | The schema is small, fixed and mostly aggregated; one system a firm's IT already accepts | PostgreSQL licence |
| 3. Vector store | pgvector inside the same Postgres | Same | Corpus is thousands to low millions of clauses; no second system | pgvector: PostgreSQL licence |
| 4a. Orchestration | Plain Python scripts plus a `jobs` table in Postgres | Same, or Prefect if a firm wants a scheduler | One developer; the pipeline is batch and rerunnable | n/a (Prefect: Apache-2.0) |
| 4b. Model serving | Hosted API for public data (frontier model for extraction and linking proposals; legal embedder via API) | vLLM on the firm's GPU or Azure AI Foundry / Azure OpenAI in the firm's tenant | Public data lets the demo skip serving entirely; production needs in-tenant or air-gapped | vLLM Apache-2.0; Ollama MIT (dev only) |
| 5. Review queue | Own review screens in the web app, backed by an `attribution` table | Same, with Entra roles | The review is the product (provenance, evidence span, lawyer verdict); an external tool would need the same custom UI anyway | n/a |
| 6. Statistics | PyMC, run offline, results in a versioned table | Same, or Stan via CmdStanPy if sampling speed matters | Python end to end; another agent covers depth | PyMC Apache-2.0; Stan BSD-3-Clause |
| 7. Backend and web | FastAPI + one Vite/React app (the same app as the task pane) | Same, behind Azure App Service or Container Apps with Entra ID (MSAL, OIDC) | One language on the server, one front end for both surfaces | FastAPI MIT |
| 8. Word add-in | Yeoman `generator-office` React task pane, sideloaded, thin client calling the API | Same code, admin-deployed through the Microsoft 365 integrated apps portal; later Marketplace | Read path is solid; see doc 06 | generator-office MIT |
| 9. Hosting and security | One small cloud VM or Container Apps on public data only; no client data | Firm's Azure tenant (or on-prem Kubernetes); region pinned to Canada or the US | Law firms are overwhelmingly Microsoft shops (unverified, see section 10) | n/a |
| 10. Evaluation and observability | promptfoo for extraction and linking tests; structured logs; Langfuse self-hosted only if traces are needed | promptfoo in CI; Langfuse self-hosted in the firm's tenant, or logs only | Tests on a hand-labelled set matter more than dashboards | promptfoo MIT; Langfuse MIT outside `ee/`; Phoenix Elastic-2.0 |

## 3. Layer by layer

### 3.1 Parsing and OCR

**Docling** for demo and production. Its README lists PDF, DOCX, HTML, images, layout, reading order, table structure and OCR. MIT, pushed 2026-12-02, release v2.155.0 on 2026-11-30 **(verified)**. It runs in-process, so no data leaves the machine, which decides it for confidential contracts.

- **Marker:** code Apache-2.0, but the model weights are modified OpenRAIL-M, free only for research, personal use and startups under US$5M funding or revenue (README, **verified**). Its accuracy claims are vendor benchmarks **(unverified)**. Licence risk for a product sold to firms; skip.
- **Unstructured:** Apache-2.0, active **(verified)**. Capable, but its best paths lean to its hosted platform. Fallback.
- **Azure Document Intelligence:** good OCR and layout, fits an Azure tenant, and container versions exist for disconnected use **(unverified, snippet)**. A production option for scans where the firm already approves it.
- **LlamaParse:** `llama_parse` now points to `llama_cloud_services`, which is archived and deprecated, maintained only until 2026-05-01 **(verified)**. Hosted. Skip.
- **Tika** (Apache-2.0, active) extracts text but not layout or tables. **pdfplumber** (MIT, pushed 2026-11-21) is a coordinate tie-breaker for born-digital PDFs. Neither is the main parser. **(verified)**
- **OCR:** Docling's bundled options, with Tesseract (Apache-2.0, active **(verified)**) as the plain fallback.

DOCX (recommendation): parse natively, not via PDF, and keep numbering and cross-references ("subject to Section 12.3") as metadata, since carve-outs change a clause's meaning. Clause segmentation, not parsing, is the hard part; check boundaries by hand on 30 EDGAR contracts first.

### 3.2 Graph store: is a graph database needed?

**No.** Plain Postgres tables (recommendation, from doc 05's schema):

- Seven node types and a few edges, fixed in shape. Queries are two hops: pattern to instances to attributions to disputes and outcomes. All numbers are computed in Python.
- The workload is aggregation per pattern, which SQL does well. Graph versioning (domain Q9.12) is a version column.
- One Postgres is what a firm's Azure team already approves. A second engine is a second security review per firm.

| Option | Licence | Status (verified 2026-12-02) | Verdict |
|---|---|---|---|
| Neo4j Community | GPL-3.0 | Active, pushed 2026-11-23 | Works; GPL awkward if shipped to firm servers; extra system. Fallback. |
| Memgraph | Business Source Licence 1.1 and Enterprise licence (LICENSE file) | Active, v3.14.0 on 2026-10-21 | Not open source. Skip. |
| Kuzu | MIT | **Archived 2025-10-10** | Dead upstream. Fork LadybugDB (MIT) is active (v0.23.1, 2026-11-29) but young. Watch only. |
| Postgres + Apache AGE | Apache-2.0 | Active, but latest tags are `rc0` (v1.8.0-rc0, 2026-09-19). Domain 09 cites Azure GA (not re-checked) | Only if lawyers need openCypher path queries. |
| Plain Postgres | PostgreSQL licence | n/a | **Pick.** |

If the UI wants a graph picture, render it from the tables in the browser.

### 3.3 Vector store

**pgvector** in the same Postgres. The LICENSE file is the PostgreSQL licence (GitHub shows NOASSERTION); pushed 2026-12-02 **(verified)**. A firm's book is perhaps 10^4 to 10^6 clauses, which pgvector handles, joins to the relational tables, and backs up and encrypts with Postgres. Clustering is batch: pull vectors, run HDBSCAN, write cluster IDs back.

- **Qdrant** (Apache-2.0, active): the swap if filtered search slows past tens of millions of vectors.
- **LanceDB** (Apache-2.0, active): a second store; skip.
- **Weaviate:** BSD-3-Clause plus a separate Weaviate Licence in a `wl` directory (LICENSE file). Skip. **(all verified)**

### 3.4 Orchestration and model serving

**Orchestration:** plain Python with a `jobs` table (`stage`, `input_id`, `status`, `error`) for resumable batch stages. Prefect and Dagster are both Apache-2.0 and active **(verified)**, but each adds a server to run and explain to a firm's IT. Move to Prefect only if a firm wants scheduled runs with alerts.

**Serving:**

- **Demo:** hosted APIs on public data: a frontier model for extraction and link proposals, a legal embedder via API (doc 00). Run the two-day CUAD embedder bake-off first.
- **Production:** Azure OpenAI or Azure AI Foundry in the firm's tenant where approved (terms and region per firm, **unverified**), or **vLLM** (Apache-2.0, pushed 2026-12-02, about 98,000 stars **(verified)**) on the firm's GPU for the open-weight fine-tuned model.
- **Ollama** (MIT, active): laptop or tiny on-prem only.
- **TGI:** its README says maintenance mode and recommends vLLM or SGLang; repository archived (**verified**). Skip.
- **SageMaker:** only for firms on AWS.

### 3.5 Labelling and review

**Build the lawyer review queue as a screen in the web app** (recommendation). The task is not generic labelling: the reviewer sees a dispute, the quoted clause and the model's proposed attribution with its evidence span, then confirms, rejects, re-points or marks "no clause attributable" (doc 05). Each verdict writes to the `attribution` table with reviewer, time and graph version, under the firm's access rules. Any external tool still needs that custom UI plus a second user store and audit log. At pilot scale it is a few days of work.

- **Label Studio:** Apache-2.0, release 1.23.2 on 2026-09-29 **(verified)**. Best of the group, if CUAD-style span labelling is wanted in the demo.
- **Argilla:** latest release v2.8.0 on 2025-03-11 **(verified)**; slow. Skip.
- **doccano:** MIT, last push 2026-04-14 **(verified)**. Dated. Skip.
- **Prodigy:** commercial **(unverified, from memory)**. Skip.

### 3.6 Statistics

PyMC (Apache-2.0 per its LICENSE file, **verified**) with ArviZ, run offline, writing a versioned `estimates` table keyed by pattern version, stratum and model run (doc 05). The API serves precomputed rows, so no flag waits on sampling. Stan (BSD-3-Clause, **verified**) via CmdStanPy is the alternative if sampling speed matters.

### 3.7 Backend, web app and auth

- **Backend:** FastAPI (MIT, active **(verified)**) with Pydantic models so provenance, interval and reasoning cannot be dropped from a flag (domain Q9.8).
- **Front end:** one Vite/React app that renders in the task pane and in a browser. Skip Next.js: no SEO pages, and a second Node runtime to host is cost for one developer (recommendation).
- **Auth, production:** Entra ID with OIDC through MSAL. Validate tenant, audience and roles on every call; map Entra groups to reviewer, matter-team and admin roles. In Word, use Office single sign-on with the dialog API as fallback **(unverified; spike early)**. Firms without Entra can use plain OIDC with the same code.
- **Matter access** (recommendation): Postgres row-level security keyed to ethical walls and the access tiers and minimum cell sizes doc 00 flags, cheaper than retrofitting in the API.

### 3.8 Word add-in

`generator-office` (Yeoman, MIT, pushed 2026-11-20 **(verified)**) with the React and TypeScript task-pane template. Microsoft also offers a Microsoft 365 Agents Toolkit route **(unverified)**; Yeoman is the shortest path. Keep the add-in thin: read the selected clause or document with Office.js, send clause text with party names masked client-side (Q9.9), render cards with a "see evidence" link to the web view. Trigger by a "Check this document" button (Q9.2); write nothing to the document in the demo (Q9.10). Host the static build on any HTTPS URL. Sideload for the demo, integrated apps portal for pilots, Marketplace later (doc 06). Test Word on Windows and on the web, since requirement-set support differs.

### 3.9 Hosting and security

**Azure first** (recommendation). Firms' identity (Entra), add-in deployment channel and often approved AI endpoint are Microsoft; Litera runs on Azure (doc 09). AWS works for firms already there, and the containers are portable. I found no evidence on the Azure/AWS split among firms, so that is **(unverified)**.

- **Demo:** one small VM or container service, public data only, light paperwork (Q9.11 option B).
- **Production:** one deployment per firm in the firm's subscription from the same images, with Postgres, API, model endpoint and storage inside the tenant (Q9.4 option C). A Bicep or Terraform template makes this repeatable.
- **Encryption:** TLS in transit, encryption at rest, customer-managed keys in Key Vault where required, no secrets in the manifest or front end.
- **Audit:** an append-only `audit_log` (who viewed which flag or matter provenance, when, graph version) plus cloud activity logs; this also answers Q9.12.
- **Residency:** Canada Central or East for Canadian firms, a US region for US firms **(unverified; confirm per service)**, and any hosted model endpoint in the same region.
- **SOC 2 and ISO 27001:** firms ask in the first meeting. Start with a written security overview and zero-retention API terms; deploying in the firm's tenant moves many controls onto the firm's own. Start SOC 2 Type I only after a signed pilot. Cost and timelines not researched **(unverified)**.
- **Hygiene:** no client text in logs, traces or error reports.

### 3.10 Evaluation and observability

First build the labelled test set: hand-checked clause boundaries, types, pattern groupings and links from the pilot. Then:

- **promptfoo** (MIT, about 28,000 stars **(verified)**): run extraction and linking prompts against the set in CI and compare models.
- **Langfuse:** MIT outside `ee/` directories (LICENSE file), v4.91.0 on 2026-12-01 **(verified)**. Self-host in the tenant only, since traces hold clause text. Optional in the demo.
- **Phoenix:** Elastic License 2.0 (LICENSE file, **verified**); no reason to prefer it.
- Otherwise structured logs plus the `jobs` and `audit_log` tables. Track boundary F1, type accuracy against CUAD, lawyer acceptance of proposed links, time per reviewed dispute, and lawyer agreement within clusters.

## 4. Architecture diagram

```
 DEMO (public data)                              PRODUCTION (firm's Azure tenant or on-prem)
 ------------------                              -------------------------------------------
 EDGAR HTML / CUAD / CAP opinions                Firm export (PDF, DOCX) via DMS drop
        |                                                   |
        v                                                   v
 +-----------------------------------------------------------------------------+
 | Ingest worker (plain Python, jobs table)                                    |
 |  Docling parse + OCR -> clause segmentation -> embed -> HDBSCAN patterns    |
 |  model proposes clause<->dispute attribution                                |
 +-----------------------------------------------------------------------------+
        | embeddings: hosted API (demo)          | embeddings/LLM: vLLM or Azure
        v                                        v   OpenAI/Foundry in-tenant (prod)
 +--------------------------------+      +--------------------------+
 | PostgreSQL                     |<-----| Stats batch (PyMC)       |
 |  nodes + edge tables (graph)   |----->| writes versioned         |
 |  pgvector (embeddings)         |      | estimates table          |
 |  attribution + review queue    |      +--------------------------+
 |  estimates, audit_log, jobs    |
 +--------------------------------+
        ^
        |
 +--------------------------------+   Entra ID (OIDC) in prod
 | FastAPI                        |<--------------------------+
 |  /flags  /evidence  /review    |                           |
 +--------------------------------+                           |
        ^                    ^                                |
        | HTTPS              | HTTPS                          |
 +--------------+     +----------------+                      |
 | Word task    |     | Web app        |----------------------+
 | pane (React) |     | (same React    |   lawyer review queue,
 | Office.js    |     |  build)        |   evidence view
 +--------------+     +----------------+

 Evaluation: promptfoo against hand-labelled set (CI); Langfuse optional, in-tenant.
```

## 5. What to skip

- **A graph database** (Neo4j, Memgraph, Kuzu, AGE). Revisit only if a real query needs deep path traversal.
- **Kuzu itself.** Archived since 2025-10-10. LadybugDB is a watch-item, not a dependency.
- **A separate vector database** until the corpus reaches tens of millions of clauses.
- **An orchestrator** (Prefect, Dagster, Airflow) until a firm asks for scheduled runs with alerting.
- **LlamaParse, Tika, TGI.** Deprecated, weak on layout, and in maintenance mode respectively.
- **Marker** unless its weight licence is bought or cleared.
- **An external labelling product** for the link-verification queue (Argilla, doccano, Prodigy). Build the four-button screen.
- **Next.js, a second JS runtime, and a public API with SDKs** (domain Q9.8: internal API only).
- **Live as-you-type flagging, tracked-change writes, Google Docs, DMS connectors.** Per docs 06 and 09.
- **Kubernetes for the demo.** One VM or a container service is enough. Production on-prem may need it; build the images first.
- **SOC 2 before a signed pilot.**
- **Fine-tuning a legal LLM before the labelled set exists.**
- **LKIF, LegalRuleML, FIBO** (already skipped in doc 05).

## 6. Open items

Spike first: clause segmentation on 30 EDGAR contracts, a Docling vs Unstructured vs Azure Document Intelligence bake-off on 20 ugly PDFs, and Office SSO in a real Microsoft 365 test tenant. pgvector filtered search at scale is a known weak spot **(unverified)**, so keep the vector calls behind one small interface. Ask Law Firm X whether they run Azure or AWS, because I found no evidence on the split.

## 7. Sources

All GitHub facts below were read through the GitHub API (repository metadata, LICENSE and README files, latest releases) on 2026-12-02.

- GitHub repositories (https://github.com/<owner>/<repo>): docling-project/docling, Unstructured-IO/unstructured, datalab-to/marker, run-llama/llama_cloud_services, apache/tika, jsvine/pdfplumber, tesseract-ocr/tesseract, neo4j/neo4j, memgraph/memgraph, kuzudb/kuzu, LadybugDB/ladybug, apache/age, pgvector/pgvector, qdrant/qdrant, lancedb/lancedb, weaviate/weaviate, PrefectHQ/prefect, dagster-io/dagster, vllm-project/vllm, ollama/ollama, huggingface/text-generation-inference, HumanSignal/label-studio, argilla-io/argilla, doccano/doccano, pymc-devs/pymc, stan-dev/stan, langfuse/langfuse, Arize-ai/phoenix, promptfoo/promptfoo, OfficeDev/generator-office, fastapi/fastapi. Specific files read: marker README, llama_cloud_services README, memgraph, pgvector, weaviate, pymc, langfuse and phoenix LICENSE files, text-generation-inference README.
- From the earlier research in this repository: `docs/research/00-synthesis.md`, `05-graph-model-and-stats.md`, `06-delivery-surfaces.md`, `docs/grill-me/domains/09-product-architecture.md`, including their Microsoft Learn, Harvey, Litera and Microsoft Tech Community links (not re-fetched).
- Not checked at the source (claims marked unverified above): Azure Document Intelligence container availability, Azure region and model availability for Canada, Entra and Office SSO details, Prodigy licensing, SOC 2 cost and timeline, python-docx licence, law-firm Azure/AWS split.
