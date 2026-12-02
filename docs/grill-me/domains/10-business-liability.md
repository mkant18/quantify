# 10 Business model, liability and go-to-market

Prepared 2026-12-01. Prep only: no interview was run. Access date for every URL below: 2026-12-01. Search-result summaries were mostly not opened as full pages, so figures marked "reported" are second-hand.

## Top 3

1. **Q10.1** Who is the first paying buyer (firm KM/innovation, managing partner, in-house GC, LPL insurer, litigation funder)? It decides whose data the demo must use and what "exposure" must mean.
2. **Q10.4** Whose outcome data is the moat, and does the first customer's data stay inside that customer or feed a shared pool? This is the same fork as the cross-client confidentiality risk (overview section 8, item 6).
3. **Q10.7** What does a wrong or missing flag cost the firm, and what must the product say and log so Quantify stays a decision aid rather than the thing a malpractice claim blames?

## What we already know

- **Outcome-data products sell to firms and to risk-takers.** Lex Machina (acquired by LexisNexis 23 Nov 2015, terms undisclosed) is SaaS used by over two thirds of the Am Law 100 and by corporates such as Allstate, Berkshire Hathaway, Eli Lilly and Microsoft. https://www.relx.com/media/press-releases/archive/23-11-2015 ; https://lexmachina.com/about (reported via search summary).
- **Lex Machina prices are not public.** Quotes depend on users, practice areas, courts and API access; third-party estimates range from about $5,000 per seat to $75,000+ per enterprise licence and are unreliable. https://www.capterra.com/p/178650/Lex-Machina/ ; https://getpulsesignal.com/pricing/lexmachina
- **Funders and insurers are an early market for outcome prediction.** Solomonic (UK, founded 2017) says it serves law firms, funders and insurers; Therium and Vannin use it; it lists Herbert Smith Freehills and Eversheds Sutherland (self-reported). https://solomonic.co.uk/ ; https://globallegalpost.com/news/litigation-funder-therium-capital-management-inks-deal-with-data-analytics-firm-solomonic-41848557
- **Pre/Dicta targets large-firm litigators, law-department litigators, plaintiffs' firms and funders.** An old pre-launch listing showed $1,800 per case on a 50-case plan; current pricing is not published; no independent accuracy validation found. https://lawnext.com/startup-alley-pre-dicta ; https://abovethelaw.com/2024/06/3-questions-for-a-legal-tech-founder-and-handicapper-part-ii
- **Gavelytics shut down in June 2022 for lack of funding** and was bought by Pre/Dicta in January 2023 for an undisclosed sum. The cautionary tale for outcome data without a funded business. https://www.lawnext.com/2023/01/shuttered-legal-analytics-company-gavelytics-is-acquired-by-recently-launched-analytics-company-pre-dicta.html
- **Theo Ai** (litigation outcome prediction) started with funders and has expanded to Big Law and in-house; reported $2.2M pre-seed (Nov 2024), $4.2M seed (May 2025), $3.4M more (Nov 2025). https://legaltechnology.com/litigation-outcome-prediction-startup-theo-ai-raises-4-2m-seed-funding/ ; https://siliconangle.com/2025/11/12/legal-ai-startup-theo-ai-lands-3m-grow-predictive-litigation-tools/
- **Harvey is the horizontal incumbent.** Reported valuations: $8B (Dec 2025), $11B (Mar 2026), about $15.5B (2026); ARR estimates $300M (Sacra, May 2026) to $400M+; sources conflict on dates. https://techcrunch.com/2025/12/04/legal-ai-startup-harvey-confirms-8b-valuation ; https://sacra.com/c/harvey/
- **Harvey pricing is unpublished.** Third-party estimates cluster around $1,200 per lawyer per month with a roughly 20-seat, 12-month floor; a spokesperson reportedly said "a few hundreds of dollars per seat". Unresolved. https://www.eesel.ai/blog/harvey-ai-pricing ; https://spellbook.com/learn/harvey-ai-pricing
- **Law firms are pushing back on all-or-nothing per-seat pricing** (Law360 headline only; article not opened). https://www.law360.com/pulse/articles/2387366
- **Vendor terms disclaim output.** Harvey's agreement calls the service "a research tool" whose output "is not legal advice" and "may contain errors"; it excludes consequential damages and has liability caps. https://www.harvey.ai/en-US/legal/platform-agreement ; https://www.harvey.ai/legal/purchase-order-terms
- **The lawyer stays responsible.** ABA Formal Opinion 512 applies Rules 1.1, 5.1 and 5.3 to generative AI; no "AI exception". https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/
- **PI/LPL insurers are watching AI, not yet excluding it.** Brokers report renewal questions about AI governance, some "silent AI" exclusions emerging, and that policies should generally respond; one insurer reportedly asks no AI supplemental questions. Broker commentary, not insurer filings. https://www.brownejacobson.com/insights/the-word-february-2026/pi-insurers-questions-about-clients-ai-usage ; https://kennedyslaw.com/en/thought-leadership/article/2025/from-innovation-to-indemnity-ai-promises-efficiency-but-has-potential-to-leave-solicitors-with-increased-risk-and-costs ; https://thedailyrecord.com/2026/08/25/ai-hallucinations-legal-malpractice-insurance/
- **Billable-hour incentives persist;** client demand, not technology, drives alternative fees (2016/2019 surveys, dated). https://news.bloomberglaw.com/payroll/analysis-billable-hour-thrives-despite-alt-legal-fees
- **In-house purchasing is slow:** 3 to 12 months with procurement and infosec in the loop (ACC/Exterro 2021). https://www.acc.com/sites/default/files/2021-09/ACC_2021_Legal_Tech_Report.pdf
- **Litera** bought Kira (Aug 2021) and ships widely used drafting tools, so a Word-side incumbent exists. https://www.lawnext.com/2021/08/litera-to-acquire-legal-ai-pioneer-kira-systems-enhancing-its-transaction-management-offering.html
- (unsourced) No competitor found that links clause wording to dispute outcome and cost at the firm level; the landscape session should confirm or kill this.

## Questions

### Q10.1: Who is the first paying buyer for Quantify?
- Why it matters: A firm KM lead wants precedent insight, a managing partner wants risk and margin, a GC wants outside-counsel accountability, an LPL insurer wants loss prevention, a funder wants case selection. Each needs different "exposure" semantics and different demo data. Building for all five yields a demo that convinces none.
- Decision it unlocks: The demo's audience, the headline output (clause flag vs portfolio exposure vs underwriting score), and the first sales pitch.
- Options: A) Firm KM/innovation head with a managing-partner sponsor (closest to the overview's "Law Firm X"; the budget holder is often not the person who feels the pain). B) In-house legal department (cares about disputes avoided, but holds only its own contracts; see Q10.2). C) LPL insurer or broker (has claims data and a loss-prevention budget, but long sales cycle and conflicts with firms). D) Litigation funder (proven buyer of outcome data, but wants case prediction, not drafting).
- Recommended default: A, with a partner who runs a transactional group; it matches the overview's framing and the demo can be built on public data. Treat C as a later channel.
- Depends on: Domain 1 (users) and domain 2 (demo scope); Q10.2.
- Can research answer it first? partly (who buys outcome data: Solomonic, Pre/Dicta and Theo sell to funders and firms; no data on who buys clause-to-dispute analytics).
- Evidence: https://solomonic.co.uk/ ; https://lawnext.com/startup-alley-pre-dicta ; https://legaltechnology.com/litigation-outcome-prediction-startup-theo-ai-raises-4-2m-seed-funding/ (accessed 2026-12-01)

### Q10.2: Is the first customer's graph that firm's own history, or a pooled dataset across firms or clients?
- Why it matters: The overview's pitch is "a firm's whole history". One firm's history may hold too few disputes per clause pattern (risks 2 and 3). Pooling fixes sample size but sharpens the cross-client confidentiality risk (risk 6).
- Decision it unlocks: Whether the pipeline is single-tenant (graph per firm) or multi-tenant with a shared pattern layer, and whether the demo shows one firm's graph or a public-data graph.
- Options: A) Single-tenant per firm: simplest and cleanest confidentiality, but thin statistics. B) Single-tenant plus a vendor-run shared layer of anonymized clause-pattern statistics: better statistics, but firms must consent and trust the anonymization. C) Public-data-only pooled graph (court opinions, SEC-filed contracts) with the firm's data scored against it: no consent issue, but biased toward litigated, public disputes.
- Recommended default: C for the demo, A for the first pilot, B only after a firm explicitly opts in. This matches settled decisions (public data fine for the demo, anonymize at graph build).
- Depends on: Q10.4; domain 3 (data sourcing), domain 8 (anonymization/ethics), domain 7 (statistics).
- Can research answer it first? partly (how Lex Machina builds from public dockets vs private data; how Litera Kira handles customer-trained models).
- Evidence: https://www.relx.com/media/press-releases/archive/23-11-2015 ; https://www.lawnext.com/2021/08/litera-to-acquire-legal-ai-pioneer-kira-systems-enhancing-its-transaction-management-offering.html (accessed 2026-12-01)

### Q10.3: Which practice area and contract type is the beachhead?
- Why it matters: Disputes per contract are rare events. The beachhead should be a contract type with a high dispute rate, recorded damages and many repeat clauses. Supply, distribution, M&A (earn-outs, reps and warranties) and construction differ hugely on this.
- Decision it unlocks: The clause taxonomy, the labelled corpus to build, the damages definition and the public-data sources for the demo.
- Options: A) Commercial supply/distribution agreements (matches the overview's "best efforts" example; plenty of reported case law). B) M&A (rich public filings via SEC exhibits; disputes often arbitrated and confidential). C) Construction or real estate (high dispute frequency, and real estate is a leading malpractice-claim area, but fragmented forms). D) Employment or IP licensing (small, repetitive clauses, easier to label).
- Recommended default: A, narrowed to a handful of clause families (efforts standards, limitation of liability, termination, indemnity), since it matches the walk-through and keeps the first labelling job small.
- Depends on: Domain 11 (jurisdiction/practice area), domain 3 (data sourcing), domain 5 (labelling).
- Can research answer it first? partly (where disputes follow contracts in public data; dispute rate by contract type).
- Evidence: https://www.abajournal.com/magazine/article/dubious_honor_real_estate_leads_the_practice_field_for_malpractice_claims_s (accessed 2026-12-01; real-estate claim share only, via search summary)

### Q10.4: What is the moat, and who owns the data that creates it?
- Why it matters: Three candidate moats pull in different directions: (i) proprietary outcome data, a data-rights and anonymization problem; (ii) labelled causation data (which clause caused which dispute), a labelling-operations asset; (iii) network effects across firms, which require pooling (Q10.2). Gavelytics died holding real data without funding, so data alone is not enough.
- Decision it unlocks: Contract terms on data rights (who owns the derived graph and labels), what the pipeline logs (label provenance, reviewer, confidence), and whether to build labelling tooling as a first-class feature.
- Options: A) Labelled causation data as the moat (vendor owns derived pattern statistics and labels; the firm owns raw documents). B) Firm owns everything, Quantify sells software and expertise only: easy sale, no compounding asset. C) Shared consortium dataset with contribution-for-access terms: strongest moat, hardest to start.
- Recommended default: A. The labels (dispute-to-clause judgments with evidence spans, per the overview's "triggered-by" edge) are the scarce, compounding asset, and the pipeline should record them with provenance from day one.
- Depends on: Q10.2; domain 5 (extraction/labelling), domain 8 (anonymization/ethics), domain 4 (graph model).
- Can research answer it first? partly (how Lex Machina, Solomonic and Theo describe their data assets; whether any hold clause-level labels).
- Evidence: https://www.lawnext.com/2023/01/shuttered-legal-analytics-company-gavelytics-is-acquired-by-recently-launched-analytics-company-pre-dicta.html ; https://siliconangle.com/2025/11/12/legal-ai-startup-theo-ai-lands-3m-grow-predictive-litigation-tools/ (accessed 2026-12-01)

### Q10.5: How is Quantify priced?
- Why it matters: Seat pricing (the Harvey model) fits a drafting add-in but not a tool used by a few KM staff and read by many lawyers. Matter pricing ties revenue to deals. A platform fee fits a data asset. The choice sets how usage is metered and what the product must log.
- Decision it unlocks: Whether the build needs seat management, per-matter metering or tenant-level licensing, and what the first pilot offer looks like.
- Options: A) Per-seat (familiar; Harvey is reported near $1,200 per lawyer per month with a 20-seat floor, but those are unverified estimates, and firms are reportedly pushing back on it). B) Per-matter or per-draft-reviewed (aligns with value and with client-billable cost recovery, but revenue is lumpy and metering is needed). C) Annual platform licence by firm and practice group, like Lex Machina quotes (predictable, simple). D) Success-linked or pilot-fee-then-licence (low barrier; weak for a vendor with no track record).
- Recommended default: C, with a fixed-fee paid pilot first, because the demo has no seats or matters to meter and Lex Machina-style quotes by practice area match a graph scoped to one contract type.
- Depends on: Q10.1, Q10.3.
- Can research answer it first? yes (competitor pricing: Lex Machina quote structure, Harvey seats, Pre/Dicta per-case, Kira/Luminance licences; read the Law360 pushback article).
- Evidence: https://www.eesel.ai/blog/harvey-ai-pricing ; https://www.law360.com/pulse/articles/2387366 ; https://getpulsesignal.com/pricing/lexmachina ; https://lawnext.com/startup-alley-pre-dicta (accessed 2026-12-01)

### Q10.6: Does a billable-hour firm have any reason to buy a tool whose success is fewer disputes?
- Why it matters: Better drafting reduces disputes, and disputes are a large revenue line for firms that also draft. If the transactional and litigation partners share a P&L, the sponsor may be conflicted. The overview does not address this.
- Decision it unlocks: The value proposition shown in the demo (risk reduction for the client, negotiation leverage, pricing of fixed-fee deals, business-development proof) and who the internal champion is.
- Options: A) Sell to the transactional side as client retention and risk pricing for fixed-fee deals (where the firm bears the dispute cost). B) Sell as business-development proof (Lex Machina is used for track-record pitching), showing clients evidence-based drafting. C) Skip firm P&L and sell to in-house teams who benefit directly from fewer disputes (see Q10.1).
- Recommended default: A with B as secondary. Firms under fixed-fee or success-fee deals carry the dispute cost themselves, and client demand rather than technology drives that shift (Bloomberg Law, dated surveys).
- Depends on: Q10.1; domain 1 (users).
- Can research answer it first? partly (current alternative-fee share from Altman Weil or Bloomberg Law reports; evidence that firms buy analytics for pitching). The internal incentive at a specific firm is only for Michael to judge.
- Evidence: https://news.bloomberglaw.com/payroll/analysis-billable-hour-thrives-despite-alt-legal-fees ; https://lexmachina.com/about (accessed 2026-12-01)

### Q10.7: What does the product claim, and what does it record, so a wrong or missing flag does not become the firm's negligence claim?
- Why it matters: A missed flag invites "the tool did not warn us"; a spurious flag distorts negotiating positions. Professional duty stays with the lawyer (ABA Opinion 512 on competence and supervision), and vendors such as Harvey disclaim output and exclude consequential damages. The overview already says "not a causal verdict"; the question is what the product must technically do to back that up.
- Decision it unlocks: Required product behaviours: mandatory display of sample size, interval and caveats on every flag; "no flag" worded as "no match in this graph" and never as "safe"; an audit log of what was shown to whom and when; versioned graph snapshots.
- Options: A) Decision-aid framing only: disclaimers in terms plus caveats in every flag (market practice, lowest build). B) A plus an immutable audit trail and graph-version stamp on each flag (supports the firm's supervision duties and later defence of a claim; moderate build). C) B plus a vendor indemnity or higher liability cap negotiated with the firm (a sales differentiator, but needs Quantify's own E&O cover).
- Recommended default: B. An audit trail and a "coverage statement" (how many contracts and disputes the graph holds in this area) are cheap to build early and expensive to retrofit.
- Depends on: Q10.8; domain 7 (uncertainty), domain 9 (architecture).
- Can research answer it first? partly (vendor terms across Harvey, Legora, Kira; broker guidance on AI use and E&O). A lawyer must review actual terms; this is not legal advice.
- Evidence: https://www.americanbar.org/groups/business_law/resources/business-law-today/2024-october/aba-ethics-opinion-generative-ai-offers-useful-framework/ ; https://www.harvey.ai/en-US/legal/platform-agreement ; https://law.stanford.edu/2025/03/21/navigating-ai-vendor-contracts-and-the-future-of-law-a-guide-for-legal-tech-innovators (accessed 2026-12-01)

### Q10.8: Does Quantify carry its own tech E&O cover, and from when?
- Why it matters: Firms' procurement and insurers will ask. Cover for software that advises on legal risk is not routine, and "silent AI" exclusions are reportedly appearing in professional policies. A public-data demo needs none; a pilot on live matters probably does.
- Decision it unlocks: Whether a pilot is gated on an insurance purchase, and whether the first pilot is restricted to historical backtests to avoid reliance risk.
- Options: A) No cover; pilots restricted to retrospective backtests and training sessions (cheapest; limits the pitch). B) Buy tech E&O before any live-matter pilot (spend and underwriter questions). C) Require the firm to accept the tool "as is" under a firm-side supervisory policy (shifts risk; the firm's PI insurer may then ask about it).
- Recommended default: A for the demo and a first retrospective pilot, then B before any live-matter use. Spending and insurance purchases are Michael's call, not an agent's.
- Depends on: Q10.7.
- Can research answer it first? partly (broker commentary on AI and PI; whether insurers ask about specific tools). Quotes need a broker.
- Evidence: https://www.brownejacobson.com/insights/the-word-february-2026/pi-insurers-questions-about-clients-ai-usage ; https://kennedyslaw.com/en/thought-leadership/article/2025/from-innovation-to-indemnity-ai-promises-efficiency-but-has-potential-to-leave-solicitors-with-increased-risk-and-costs (accessed 2026-12-01)

### Q10.9: Should LPL insurers and brokers be a customer, a design partner, or a data source?
- Why it matters: Insurers hold the best dataset on which drafting mistakes cost money (claims files), and the ABA Profile of Legal Malpractice Claims is built from insurer-submitted data. They also have a motive to reward firms that reduce claims. But their claims concern the firm's own malpractice, not clients' contract-to-dispute outcomes, so the data points at a different graph.
- Decision it unlocks: Whether the schema must model malpractice claims as a second kind of dispute node, and whether any early conversation is opened with a broker.
- Options: A) Ignore insurers for now (focus; leaves a plausible channel and data source untouched). B) Approach one broker or insurer as design partner for loss-prevention framing (credible, but long sales cycle and confidentiality). C) Use published aggregate claims statistics only, as a calibration layer.
- Recommended default: C now, and B only after a firm pilot, since insurers' current interest in AI is about governance, not adopting new tools.
- Depends on: Q10.1; domain 3 (data sourcing).
- Can research answer it first? partly (what the 2020-2023 ABA Profile publishes; whether insurers have funded loss-prevention analytics).
- Evidence: https://www.americanbar.org/books/inv/book/445730309/ ; https://thedailyrecord.com/2026/08/25/ai-hallucinations-legal-malpractice-insurance/ (accessed 2026-12-01)

### Q10.10: Is the litigation-funder market a bridge product, or a distraction?
- Why it matters: Funders already pay for outcome data (Solomonic, Pre/Dicta, Theo Ai), but they buy case-level prediction, not drafting flags. The same graph (dispute to resolution to damages) could support case valuation and fund the company earlier than firms do.
- Decision it unlocks: Whether the damages and resolution nodes are modelled for valuation use, and whether a second output type stays on the roadmap.
- Options: A) Stay drafting-only (focus; slower revenue). B) Offer funders a "dispute exposure by clause" view from the same graph (reuses the build; competes with better-funded Theo and Solomonic). C) Pivot to funder or insurer first (fastest revenue; moves the product away from the overview's pitch).
- Recommended default: A for the demo, with the damages model kept general; revisit B after the landscape research shows whether clause-level valuation exists anywhere. This tests, but does not overturn, the settled pitch.
- Depends on: Q10.1; domain 4 (graph model), domain 7 (statistics).
- Can research answer it first? yes (funder buying behaviour, price points, whether any funder uses clause-level data).
- Evidence: https://solomonic.co.uk/ ; https://legaltechnology.com/litigation-outcome-prediction-startup-theo-ai-raises-4-2m-seed-funding/ ; https://abovethelaw.com/2024/06/3-questions-for-a-legal-tech-founder-and-handicapper-part-ii (accessed 2026-12-01)

### Q10.11: Do we build a Word-side drafting product or an analytics product that incumbents could integrate?
- Why it matters: Litera (drafting tools plus Kira), Harvey and others already sit in Word and the DMS. A standalone dashboard avoids that fight but is easy to ignore at drafting time; an add-in competes against their distribution. The overview treats architecture as a separate track, but the go-to-market answer constrains it.
- Decision it unlocks: Whether the demo is a Word add-in, a web review dashboard, or a data API for incumbents; and the partnership strategy.
- Options: A) Standalone review dashboard plus report export (fastest; lowest pilot friction; weakest at the moment of drafting). B) Word add-in (best fit with "flag at drafting"; heavier build and review). C) API or data layer licensed into Harvey, Litera or a CLM (free distribution, but exposes the data moat and incumbents set the terms).
- Recommended default: A for the demo and pilot, with an export shape designed so C stays possible. The data, not the editor, is the bet.
- Depends on: Domain 9 (product architecture), Q10.4.
- Can research answer it first? yes (incumbent integrations and partner programmes; Litera and Harvey add-in capabilities).
- Evidence: https://www.lawnext.com/2021/08/litera-to-acquire-legal-ai-pioneer-kira-systems-enhancing-its-transaction-management-offering.html ; https://sacra.com/c/harvey/ (accessed 2026-12-01)

### Q10.12: Which headline does a flag lead with when buyers want a single exposure number?
- Why it matters: Funders, insurers and GCs buy numbers; partners pass on ranges. A competitor showing a clean score makes an honest interval look weaker. This is a go-to-market tension with the settled output decision (approximation, interval, reasoning), not a challenge to it.
- Decision it unlocks: What the flag leads with (interval, a low/medium/high band, or a point estimate with the interval one click away) and how sales material describes accuracy.
- Options: A) Interval first, always (honest; harder to sell). B) Banded rating with interval and sample size on drill-down (readable; risks being read as a score). C) Point estimate with interval attached (what buyers ask for; conflicts with the settled decision and with Q10.7).
- Recommended default: B, with the banding rule published in the product (for example, no band shown when n is below a stated threshold). It respects the settled decision while giving partners something to read in a meeting.
- Depends on: Q10.7; domain 7 (statistics/uncertainty), domain 2 (demo scope).
- Can research answer it first? partly (how Pre/Dicta and Lex Machina present predictions and uncertainty). The right level of hedge is Michael's call.
- Evidence: https://lawnext.com/startup-alley-pre-dicta ; https://abovethelaw.com/2024/06/3-questions-for-a-legal-tech-founder-and-handicapper-part-ii (accessed 2026-12-01)

### Q10.13: What must a first customer give, and what must Quantify promise, to start a pilot?
- Why it matters: A firm's contracts and dispute files are the pipeline's most sensitive input, and buyers are slow (3 to 12 months reported for in-house, with procurement and infosec). The pilot terms decide whether anything can start before the data process is built.
- Decision it unlocks: A one-page pilot offer (scope, data access, deliverable, duration, fees, confidentiality, exit) and what the demo must show to justify the ask.
- Options: A) Retrospective backtest on a firm-selected set of closed matters, run inside the firm's environment (strong confidentiality, slower to build). B) Quantify-hosted pilot on de-identified extracts (faster; heavier consent and trust demands). C) Public-data-only pilot to win trust before any private data (no friction; weaker proof).
- Recommended default: C leading into A: show the public-data demo, then offer a backtest inside the firm's environment. It matches "public data first" and leaves the confidentiality question to the firm's risk team.
- Depends on: Q10.2, Q10.8; domain 8 (anonymization/ethics), domain 3 (data sourcing).
- Can research answer it first? partly (typical pilot structures from legal-tech vendors; procurement durations). Whether Michael has a first firm to approach is only his to say.
- Evidence: https://www.acc.com/sites/default/files/2021-09/ACC_2021_Legal_Tech_Report.pdf (accessed 2026-12-01)

## Not covered / open for the landscape session

- No evidence yet that anyone sells clause-to-dispute analytics to firms (see the unsourced bullet above).
- Harvey, Lex Machina and Pre/Dicta prices and funding rest on third-party estimates and conflicting reports. Check primary sources before quoting them in a pitch.
- Legora terms, Luminance and CLM-vendor pricing were not researched.
