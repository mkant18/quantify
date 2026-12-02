# Lane 9: Application and API architecture
Researched: 2026-12-01. Builds on `docs/research/06-delivery-surfaces.md` (Word add-in facts are not repeated there; cited as `docs/research/06-delivery-surfaces.md`). Prices are list prices as read on 2026-12-01, in USD unless stated, and change often.

## 1. Scope
This layer is everything between the graph and the lawyer's screen: the web page for the demo (paste a clause or upload a draft), the API (a set of web addresses that other programs call; here the "flag logic" lives behind it), the later Word add-in that calls the same API, login, the rules about who sees full detail versus an anonymised view, the record of who did what (audit log), background work (slow jobs such as reading an uploaded draft), hosting, monitoring, testing, and the paperwork a firm's security team will ask for. It does not choose the database, the models or the anonymisation method (other lanes).

## 2. Option table

### 2a. Web and API stack

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence | Fit with settled constraints | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| A1 | FastAPI (Python API) + small React/Vite or plain HTML page | Mainstream | High | Free software; hosting $0-10 / $25-100 per month | MIT / open source [inference: from general knowledge, not fetched] | Best. One API serves web page and Word add-in. Python matches the data and model work. Models stay swappable behind it. | Builder must learn two pieces (API and page); AI help makes this feasible | Secondary / unsourced |
| A2 | Next.js (React framework) full-stack + separate Python API | Mainstream | High | Vercel Pro $20 per developer seat per month; Hobby is free but terms unclear for commercial use | MIT (Next.js) [unsourced] | Good for a polished page; adds a second language (JavaScript) and a second server | More moving parts for one part-time builder | Primary (Vercel pricing) |
| A3 | Django or Flask (Python) with server-rendered pages | Mainstream | High | Free software; same hosting | BSD [unsourced] | Good. One language, built-in admin and login. Less natural as a clean API for a Word add-in (Django REST Framework fills this) | Older style; fewer AI-help examples for modern UIs | Unsourced |
| A4 | Streamlit (Python script becomes a web page) | Mainstream for data demos | High | Community Cloud free: unlimited public apps, one private app | Apache-2.0 [unsourced] | Fast demo, but it is a page, not an API; the Word add-in would still need a separate API. Hard to control layout and login | Free host is US-only, sleeps when idle, one private app | Primary (Streamlit docs, via search) |
| A5 | Gradio | Mainstream for model demos | High | Free software [unsourced] | Apache-2.0 [unsourced] | Exposes an auto API, but built for model demos, not multi-user permissioned views | Poor fit for side-aware views, login and audit | Unsourced (search returned nothing on Gradio hosting) |
| A6 | Reflex (Python writes both page and server) | Newer | Medium [unverified] | Free software; hosting not checked | Apache-2.0 [unverified] | One language end to end; unknown how well it supports a separate API for Word | Smaller community; less AI-help coverage | Unverified |
| A7 | Low-code (Retool, Budibase, Appsmith, Airtable-style) | Mainstream for internal tools | High | Not priced here [unverified] | Mixed | Fast for an internal review screen (the lawyer-confirm labelling queue). Weak for a client-facing demo and hard to turn into the API | Lock-in; firm security review of a third-party low-code host | Unverified |
| A8 | Supabase as back end (Postgres + auto REST API + login) with a thin page | Mainstream for startups | High | Free: 500 MB database, pauses after a week idle; Pro $25 per month, 8 GB | Apache-2.0 core [unsourced] | Good for the demo. Row-level security is native Postgres. Production must run in the firm's own tenancy, so Supabase hosted is demo only (self-hosting is possible but is real work) | Free project pauses; hosted service cannot be the production target | Primary (Supabase pricing page) |
| A9 | Serverless functions (Vercel, Cloudflare Workers, Azure Functions) | Mainstream | High | Often free at demo scale | Proprietary hosts | Fine for a thin API; awkward for long model calls and file parsing | Time limits on long jobs; vendor lock-in | Secondary |

### 2b. Word add-in layer (facts beyond `docs/research/06-delivery-surfaces.md`)

| # | Option | Mainstream or exotic | Maturity | Rough cost | Licence | Fit | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| B1 | Task-pane add-in (Office.js, same HTTPS page as the demo), sideloaded | Mainstream | High | Free; needs a Microsoft 365 account | n/a | Best for demo. Reuses the web page and API | Sideload lives in browser local storage on the web; testing only | Primary |
| B2 | Same add-in, admin-deployed in a firm tenant | Mainstream | High | Free to the builder; firm admin time | n/a | Realistic pilot route (see `docs/research/06-delivery-surfaces.md`) | Firm IT dependency | Primary |
| B3 | Marketplace (AppSource) listing | Mainstream | High | Partner Center account needed; fee not checked [unverified] | n/a | Later step | Must work on every platform it claims; review duration not found | Primary |

### 2c. Authentication

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence | Fit | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| C1 | Microsoft Entra ID (work login) / Entra External ID | Mainstream | High | External ID core free for first 50,000 monthly active users; premium add-ons have no free tier; rates above 50,000 not read | Proprietary | Best long-term fit: law firms already run Microsoft 365, and the Word add-in has built-in single sign-on with Entra | Setup is fiddly for a non-engineer; Microsoft reserves the right to enforce the free limit for B2B guests with 12 months' notice | Primary (search summary of Microsoft page) |
| C2 | Auth0 | Mainstream | High | Free: 25,000 MAU, 5 organizations, 1 enterprise connection. B2B Essentials from $150 per month (500 MAU) | Proprietary | Good; organizations feature maps to firms | Price jumps for firm SSO (Essentials 3 enterprise connections included, extra $100 per month each) | Primary |
| C3 | Clerk | Mainstream | High | Free: 50,000 retained users; Pro $25 per month ($20 annual); organizations add-on free up to 100 organizations and 20 members each; extra SSO connection $75 per month | Proprietary | Easy for a React page; weaker fit with Word add-in token flow [inference] | Firm SSO costs extra per firm | Primary |
| C4 | Supabase Auth | Mainstream | High | Free: 50,000 MAU; Pro $25 per month with 100,000 MAU | Open source core [unsourced] | Simple if A8 is chosen; ties logins to Postgres row-level security | Enterprise SSO (SAML) availability by plan not read | Primary (partial) |
| C5 | Self-run open source (Keycloak, Authentik) | Mainstream, heavier | High | Hosting cost only | Apache-2.0 [unsourced] | Fits "runs in the firm's own tenancy" | Operating it is real work | Unsourced |
| C6 | Magic-link login with allow-listed emails (demo only) | Unconventional | n/a | Free | n/a | Cheapest honest demo gate; no passwords | Not acceptable for production | [inference] |

### 2d. Multi-tenant design (firm separation, later pooling)

| # | Option | Mainstream or exotic | Maturity | Rough cost | Fit | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|
| D1 | Shared tables with a `firm_id` column and Postgres row-level security (RLS) | Mainstream | High | Lowest | Easy pooling later; one place for the anonymised view | A mistake in one policy leaks across firms; owners and superusers bypass RLS unless forced | Primary (PostgreSQL docs) |
| D2 | Schema-per-firm (one Postgres schema each) | Mainstream | High | Low to medium | Clean separation; migrations must run per firm; pooling needs a cross-schema job | Migration sprawl as firm count grows | Unsourced |
| D3 | Database-per-firm (or whole deployment per firm in the firm's tenancy) | Mainstream for regulated buyers | High | Highest | Matches "production runs inside the firm's own tenancy" best | Pooling across firms then needs a separate, deliberate export pipeline | [inference] |
| D4 | Hybrid: per-firm private store plus a separate pooled store that only receives anonymised, thresholded rows | Unconventional but fits the constraint | Medium | Medium | Matches the settled target (pooled statistics, permissioned display) | Needs the anonymisation step to be right; most design work | [inference] |
| D5 | Graph-database-native partitioning | Exotic | Depends on database lane | Unknown | Depends on lane 8 choice | Few graph databases have row-level security [unverified] | Unverified |

### 2e. Jobs, hosting, observability

| # | Option | Maturity | Rough cost | Notes | Evidence quality |
|---|---|---|---|---|---|
| E1 | Postgres-backed job queue (for example a jobs table polled by one worker) | High | $0 extra | Cheapest and boring. Enough for tens of uploads a day | [inference] |
| E2 | Redis queue (Celery, RQ, arq) | High | $0-15 per month extra | Standard Python route; one more service | Unsourced |
| E3 | Managed workflow (Temporal, cloud queues) | High | Higher | Overkill for the demo | Unsourced |
| H1 | Render (Free, $7, $25 web instances; Postgres $6 / $19 / $40) | High | Demo $0-13; pilot $50-150 | SOC 2 Type II and ISO 27001 listed for all tiers; reports available from Pro | Primary |
| H2 | Fly.io (smallest always-on machine $2.19 per month; 1 GB $6.70; Managed Postgres Developer $4) | High | Demo $5-15 | No platform fee; US/EU regions | Primary |
| H3 | Azure Container Apps (free grant 180,000 vCPU-seconds, 360,000 GiB-seconds, 2 million requests per month; scales to zero) | High | Demo about $0; per-second rates not read | Best bridge to firm Azure tenancy and Entra | Primary (partial) |
| H4 | Cheap virtual private server (Hetzner and similar) | High | Roughly EUR 5-7 per month but prices rose in June 2026 and plan names changed | Cheapest; you run the server yourself | Secondary, conflicting |
| H5 | Vercel (front end only) | High | Hobby free; Pro $20 per seat | Pairs with a separate API host | Primary |
| H6 | Streamlit Community Cloud | High | Free | See A4 | Primary |

Observability and testing (no cost table needed): error tracking and logs (Sentry, OpenTelemetry-style traces, host built-in logs) and tests (pytest for the API, a fixed set of "golden clauses" with expected tier outputs, a Playwright browser test for the page). All `[unsourced]`; none priced here.

## 3. Notes per option

**A1 FastAPI plus simple page.** My reading is this is the lowest-risk spine: the API is the product, and the page and Word pane are two thin clients of it. Python is also where the extraction, anonymisation and model calls will live. [inference]. No source fetched for FastAPI itself.

**A2 Next.js.** Good looking pages, but it adds a second language. Vercel Hobby is free; Vercel's pricing page does not say whether Hobby bars commercial use, so treat as `[unverified]`. Pro is $20 per developer seat per month with a $20 usage credit. Source: https://vercel.com/pricing (2026-12-01).

**A4 Streamlit.** Community Cloud allows one private app per workspace, with private-app viewers signing in by Google or a 15-minute emailed link; apps are hosted in the United States and sleep when idle. The 1 GB limit and sleep behaviour come from a forum post and may be dated. Sources: https://docs.streamlit.io/streamlit-community-cloud/share-your-app and https://docs.streamlit.io/deploy/streamlit-community-cloud/status (found via search, 2026-12-01). For Quantify the real issue is that Streamlit makes a page, not an API, and the side-aware, permissioned views are awkward in it [inference].

**A5, A6, A7.** Gradio, Reflex and low-code: searches returned nothing usable, so these are `[unverified]`. Low-code may still suit one internal screen, the lawyer confirm-or-reject queue for model-proposed cause links, because that screen is only for Michael and the attorney [inference].

**A8 Supabase.** Free: $0, 500 MB, projects pause after a week idle; Pro $25 per month, 8 GB, never pauses. SOC 2 and ISO 27001 come with the Team plan, not Free or Pro. Source: https://supabase.com/pricing (2026-12-01). Good demo back end; not the production target because production runs in the firm's tenancy.

**B (Word add-in).** Facts on sideloading, centralized deployment and requirement sets are in `docs/research/06-delivery-surfaces.md`. New facts here:
- Sideloading to Word on the web: open a document, Home > Add-ins > More Settings > Upload My Add-in, choose the manifest file. The manifest is stored in the browser's local storage, so clearing the cache or switching browser means sideloading again. It works with a personal Microsoft account or a Microsoft 365 tenant account. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/testing/sideload-office-add-ins-for-testing (2026-12-01).
- HTTPS is mandatory for Office on the web and for AppSource; add-ins run in a browser control that enforces cross-origin rules, so the API must allow the add-in's origin (CORS). The CORS point is from a third-party site; treat as secondary. Source: https://learn.microsoft.com/office/dev/add-ins/develop/add-in-manifests and search summary (2026-12-01).
- The unified manifest (Microsoft 365 JSON manifest) works directly in Office on the web and in Office on Windows 2304 or later; Mac and mobile get a generated older-style manifest from AppSource or the admin centre. Source: same search summary (2026-12-01).
- Microsoft's performance guidance: load in 500 ms or less, respond to interactions in under one second, use a CDN. Source: https://learn.microsoft.com/en-us/office/dev/add-ins/overview/add-in-development-best-practices (accessed via redirect, 2026-12-01). A flag lookup that calls a model will exceed this, so the pane must show progress and the API must return fast "pattern alert / anecdote / no evidence" results first, with model reasoning after [inference].
- Enterprise targets face extra Marketplace requirements (Microsoft points to its submission FAQ). Not read in detail: `[unverified]`.

**C1 Entra ID and the add-in.** Word add-ins can call `getAccessToken` to get a token for the signed-in Microsoft 365 user without a second login; the server must validate the token (issuer, audience, scope `access_as_user`) and can read the user's tenant ID (`tid`) and object ID (`oid`). Microsoft now steers new work to MSAL with nested app authentication; the older SSO is labelled "legacy". Microsoft also says never to rely on SSO alone and to keep a fallback login. Sources: https://learn.microsoft.com/en-us/office/dev/add-ins/develop/sso-in-office-add-ins (2026-12-01). Implication [inference]: the tenant ID is a ready-made `firm_id`, so firm separation can key off the Entra tenant. The demo's web page and the add-in should share one identity provider so the same API checks the same kind of token.

**C2, C3, C4 Auth0, Clerk, Supabase.** Auth0: free 25,000 MAU, 5 organizations, 1 enterprise connection; B2B Essentials $150 per month at 500 MAU rising to $2,100 at 10,000; Professional $800 per month at 500 MAU. Source: https://auth0.com/pricing (2026-12-01). Clerk: Hobby free to 50,000 retained users; Pro $25 monthly; organizations add-on free to 100 organizations with 20 members each; Enhanced add-on $100 per month; second SSO connection $75 per month. Source: https://clerk.com/pricing (2026-12-01). Supabase: 50,000 MAU free; Pro 100,000. Source: https://supabase.com/pricing (2026-12-01). At demo scale (a handful of invited users) all of these are free; the cost question only arrives with firm-by-firm single sign-on in a pilot.

**D Multi-tenant.** Postgres RLS: switched on per table; with no policy it denies everything; policies compare each row to the current user or a session setting; table owners and superusers bypass it unless the table is set to FORCE; policies that look only at the row itself are the fastest and safest, while ones that consult other tables can show stale data under concurrent writes; foreign-key and uniqueness checks bypass RLS and can leak existence of rows. Source: https://www.postgresql.org/docs/current/ddl-rowsecurity.html (2026-12-01). The choice between D1-D4 is the main architecture decision of this lane and depends on lane 8 (graph store) and on the deferred legal basis for pooling.

**Permission and anonymised-view model [inference, design sketch].** Every returned fact carries a `source_firm_id` and a `visibility` setting. The API decides per request: if the caller's firm equals the source firm, or a recorded permission grants it, return full detail (dispute, parties, clause text); otherwise return only a group count and the relative over-representation statistic, and only when the group meets the minimum group size. Below the evidence floor or the minimum size, the response is the "anecdote" or "no evidence" tier, never a rate and never "low risk". Doing this in the API (one function) and again as database policy (RLS or a view that only exposes thresholded aggregates) gives two layers, so a bug in one does not leak. The anonymiser stays a swappable step on the ingestion side, as the settled constraints require.

**Audit logging [inference, design sketch].** Append-only table recording who (user, firm), what (clause hash not clause text, side chosen, tier shown, model name and version, prompt version), when, and which graph facts were returned. Two audiences: (1) the firm, which will ask who saw what; (2) Quantify, which needs to reproduce a flag later. Store hashes rather than the user's pasted text by default, since pasted text may be privileged. Keep model proposals, the confirming lawyer and the double-label results as their own audited records, because those feed the T1-T3 evidence grades.

**E Jobs.** Uploading a long draft means splitting it into clauses, classifying each and querying the graph; that exceeds a normal web request. A jobs table plus one worker process (E1) is enough for the demo; the page polls for status. Move to Redis (E2) only if volume demands it. [inference].

**H Hosting prices.**
- Render: Free web (512 MB), $7 (0.5 CPU, 512 MB), $25 (1 CPU, 2 GB); Postgres Free (256 MB), $6, $19, $40; extra storage $0.30 per GB; the page does not say how the free tier spins down. SOC 2 Type II and ISO 27001 are listed for all tiers; access to the reports starts at Pro; HIPAA BAA only on Scale and Enterprise. Source: https://render.com/pricing (2026-12-01).
- Fly.io: smallest always-on machine $2.19 per month, 1 GB $6.70, Managed Postgres Developer $4, free plan covers about $5 of usage per month after adding a card; outbound data $0.02 per GB. Source: https://docs.fly.io/about/pricing (2026-12-01).
- Azure Container Apps: free monthly grant, scales to zero. Per-second rates did not load. Source: https://azure.microsoft.com/en-us/pricing/details/container-apps/ (2026-12-01).
- Hetzner-style VPS: Hetzner confirms a price adjustment from 15 June 2026; third-party pages disagree on current plan names and prices (CX22 may be retired; CPX22 listed near EUR 6.49). Source: https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/ (2026-12-01) and secondary blogs. `[unverified]`.

**Cheapest credible demo hosting [inference from the prices above].** Demo with public documents only, a few invited viewers:
1. FastAPI plus static page on Fly.io: about $2-7 per month for the app plus $4 Postgres, so roughly $6-12.
2. Render: free or $7 web service plus $6 Postgres, roughly $13 per month; free tiers are $0 but with limits that are not stated on the page.
3. Supabase Free for database and login, plus a free or $7 host: $0-7, accepting the one-week idle pause (risky for a live demo; a $25 Pro month for the demo window removes it).
4. Azure Container Apps within the free grant: about $0 if traffic is tiny; best if the demo should look like the eventual Azure-in-firm path.
A real-world demo budget of about $15-30 per month with a custom domain is plausible. A firm sees a hosted public-document demo as low-risk only if it contains no client data, which the settled constraints already guarantee.

**Security review: what a firm will ask.** Evidence on this is mostly vendor and bar-association guidance, not firm-published checklists, consistent with `docs/research/06-delivery-surfaces.md`.
- Core questions: what happens to data when it reaches an AI model, who can see it, where it is stored and for how long, whether data can be deleted on request, whether it goes to subprocessors, who owns outputs, and whether data is barred from model training. Source: https://www.miamidadebar.org/?p=3480 and https://gavel.io/resources/legal-ai-security-questions-all-law-firms-should-ask-their-legal-software-vendors (via search summary, 2026-12-01).
- Questionnaires: SIG (Standardized Information Gathering; the full library is reported as 855 questions) and CAIQ (the Cloud Security Alliance's free Consensus Assessments Initiative Questionnaire; a public CAIQ on the CSA STAR registry is a common first read). Source: https://secureframe.com/blog/sig-questionnaire and https://upguard.com/blog/sig-questionnaire (via search summary, 2026-12-01).
- Certifications: SOC 2 and ISO 27001 reports are third-party evidence; guidance says absence is a red flag but presence is not sufficient. Trust-center pages let a vendor publish the SOC 2 Type II, CAIQ and a pre-answered SIG behind an NDA. Same sources.
- Contract terms: explicit ban on using firm data for AI training, a named contractual provision with the model provider (zero retention), human review of outputs, escalation paths for leaks. Sources: draftwise and OurFirm.ai guides listed in Sources (search summary only).
- Penetration tests and ISO 27001 specifics: not covered by what I read. `[unverified]`.
- Cost of SOC 2: audit fee about $5,000-$25,000 for a Type 1 at small companies, all-in first year $15,000-$40,000 including a compliance tool; Drata median about $25,000 per year, Vanta about $20,000 per year, a reseller lists Vanta from $7,200 per year for 1-20 staff. Most sources are vendors or resellers, so treat as rough. Source: search summaries from scrut.io, drata.com, vendr.com, soc2auditors.org (2026-12-01).
- Implication [inference]: a two-person demo will not hold SOC 2. Plan for (a) a short written security overview, (b) a pre-filled CAIQ, (c) using hosts that hold SOC 2 themselves (Render lists it; Azure and Supabase Team do), (d) the "runs in your tenancy, no client data leaves" story for pilots, which removes most questions about Quantify's own certificates.

## 4. Conflicts with settled constraints
- **Production in the firm's tenancy versus pooled statistics across firms.** A single shared database (D1) contradicts "production runs inside the firm's own tenancy". Pooling then needs D4 (a separate pooled store receiving only anonymised rows) or per-firm deployments that export thresholded aggregates. This is the largest unresolved tension in the lane; the legal basis for cross-client use is deferred, so the architecture must make pooling off by default.
- **Demo hosts versus production.** Hosted Supabase, Vercel, Render and Streamlit Cloud are demo conveniences. Production runs in a firm's tenancy (probably Azure for Microsoft 365 firms [inference]), so the API should be container-packaged and cloud-neutral from day one.
- **Model swappability versus add-in latency.** Models inside the firm's tenancy may be slower than vendor APIs; the Word pane's performance guidance (sub-second responses) needs a cached, non-model first response.
- **Free auth tiers versus firm SSO.** Demo auth is free, but every firm's SSO adds per-connection cost on Auth0 ($100 per month each beyond included) and Clerk ($75 per month each beyond the first); Entra avoids this for Microsoft 365 firms.
- **Word add-in write-back.** Unresolved in lane 6 (tracked-change insertion), so the API should return suggestions as data, not as document edits.
- **Free tiers and "no dollar figures".** Not a conflict, but the synthetic layer must be tagged in the API response itself (a field), so every client shows the tag.
- **Stanford Material Contracts Corpus non-commercial licence.** Not an architecture conflict, but a public hosted demo using it should be access-limited and labelled non-commercial [inference].

## 5. Leaning (not a recommendation)
- **Stack:** FastAPI API plus a small React or plain-HTML page. Reason: one API for page and Word pane; Python everywhere else; Streamlit and Gradio would need rebuilding.
- **Word add-in:** Same page inside a sideloaded task pane, later. Reason: lane 6 and the sideload steps above; the API should already return JSON a task pane can render.
- **Auth:** Magic-link allow-list or Supabase/Clerk free tier for the demo; Entra ID for pilots. Reason: free now, and Entra gives single sign-on and a tenant ID for firms on Microsoft 365.
- **Multi-tenancy:** Start with D1 (shared tables, `firm_id`, RLS forced on, plus an API-layer check) in the demo, designed so D3/D4 can replace it. Reason: simplest and cheapest, but only if the anonymised view is built as its own thresholded view, not as a filter.
- **Permissions and anonymisation:** One API function decides full or anonymised, with the minimum group size and evidence floor enforced there and in the database. Reason: two independent layers.
- **Audit:** Append-only log from the first version, hashes not clause text by default. Reason: cheap now, painful to add later.
- **Jobs:** Postgres jobs table plus one worker. Reason: no extra service.
- **Hosting:** Fly.io or Render for the demo (about $10-15 per month), container-packaged; Azure Container Apps as the pilot target. Reason: price and portability.
- **Observability and testing:** Host logs plus an error tracker; pytest plus a fixed golden-clause set that checks the three tiers and that "no evidence" never reads as "low risk". Reason: those are the product's core promises.
- **Security paperwork:** Pre-filled CAIQ and a short security overview for the demo; SOC 2 deferred until a paying pilot asks. Reason: cost ($15,000-$40,000 first year) versus a two-person demo.

## 6. Unverified and open facts (ranked)
1. Whether Office.js can insert tracked-change revisions (carried from lane 6). Changes whether the add-in suggests edits or only flags.
2. Which firm identity provider the pilots use (all Microsoft 365 and Entra?). Settles Entra versus Auth0/Clerk.
3. Whether a firm will accept a vendor-hosted pilot or insists on its own tenancy. Settles D1 versus D3/D4 and the hosting target.
4. Current Azure Container Apps per-second rates and whether Entra External ID suits law-firm users. Settles the pilot cost.
5. Free-tier behaviour on Render (spin-down time) and Supabase (one-week pause) for a live demo. Settles whether to pay $7-25 for the demo window.
6. AppSource review time, Partner Center fees and the extra enterprise requirements. Settles the marketplace timeline.
7. Reflex, Gradio and low-code hosting and API support (searches returned nothing). Would only matter if Michael prefers a no-JavaScript route.
8. Penetration-test and ISO 27001 expectations from law firms; Vercel Hobby commercial-use terms; current Hetzner prices.
9. How Supabase or a graph database handles row-level security if lane 8 picks a graph database without it (D5).

## 7. Sources (all accessed 2026-12-01)
- https://render.com/pricing: Render pricing
- https://supabase.com/pricing: Supabase pricing
- https://clerk.com/pricing: Clerk pricing
- https://auth0.com/pricing: Auth0 pricing
- https://vercel.com/pricing: Vercel pricing
- https://docs.fly.io/about/pricing: Fly.io resource pricing
- https://azure.microsoft.com/en-us/pricing/details/container-apps/: Azure Container Apps pricing (rates did not load)
- https://azure.microsoft.com/pricing/details/microsoft-entra-external-id/ and https://learn.microsoft.com/en-gb/entra/external-id/external-identities-pricing: Entra External ID pricing (search summary only; not opened)
- https://learn.microsoft.com/en-us/office/dev/add-ins/testing/sideload-office-add-ins-for-testing: Sideload Office Add-ins to Office on the web
- https://learn.microsoft.com/en-us/office/dev/add-ins/develop/sso-in-office-add-ins: Legacy Office single sign-on
- https://learn.microsoft.com/en-us/office/dev/add-ins/overview/add-in-development-best-practices: Best practices for Office Add-ins
- https://learn.microsoft.com/office/dev/add-ins/develop/add-in-manifests: Office Add-ins manifests (search summary)
- https://www.postgresql.org/docs/current/ddl-rowsecurity.html: PostgreSQL row security policies
- https://docs.streamlit.io/streamlit-community-cloud/share-your-app and https://docs.streamlit.io/deploy/streamlit-community-cloud/status: Streamlit Community Cloud (search summary)
- https://docs.hetzner.com/general/infrastructure-and-availability/price-adjustment/: Hetzner price adjustment (search summary)
- https://www.miamidadebar.org/?p=3480, https://gavel.io/resources/legal-ai-security-questions-all-law-firms-should-ask-their-legal-software-vendors, https://draftwise.com/blog/what-to-ask-before-deploying-legal-ai-a-security-guide-for-law-firms, https://ourfirm.ai/blog/security-questions-to-ask-ai-vendors: legal AI security questions (search summary only)
- https://secureframe.com/blog/sig-questionnaire, https://upguard.com/blog/sig-questionnaire: SIG overview (search summary only)
- https://drata.com/learn/soc-2/cost, https://www.scrut.io/post/cost-of-soc-2-audit, https://soc2auditors.org/insights/drata-pricing/, https://www.vendr.com/marketplace/Drata: SOC 2 cost (search summary only; vendor or reseller sources)
- `docs/research/06-delivery-surfaces.md`: Lane 6 delivery surfaces (Word add-in facts)
