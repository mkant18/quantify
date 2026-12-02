# Lane 4: "The Scale AI for law" (expert legal labelling vendors and networks)

Researched: 2026-12-01   Agent: Claude (Sonnet 5.5), research lane 4

## Bottom line (3 to 6 sentences)

Expert legal labelling is a real, active market, but it is built around AI labs, not law-firm analytics. The main supply channels are expert marketplaces (Mercor, Handshake AI, Micro1), the big labelling firms' expert arms (Scale AI, Surge AI), and at least one legal-specific provider (Axiom Law). Published expert-lawyer rates run from about $55 to $150 an hour on Mercor's own page, with the platform reporting a $110 average. Vendor rate cards for managed projects are not public. My rough estimate for labelling dispute-to-clause causation on about 300 disputes is $50k to $250k, with about $100k as a working central case. That figure is low-reliability: it rests on my own assumptions about hours per dispute, because no source gives a price for this task. CUAD, the closest published precedent, was labelled by trained law students and valued by its authors at over $2 million on a notional $500 an hour. That is a valuation, not cash spent.

## Findings

**F1. CUAD's labelling method and cost.** CUAD has 510 commercial contracts, over 13,000 labels and 41 clause categories. Law-student annotators first did about 70 to 100 hours of training (videos, workshops with lawyers, 100+ pages of rules, quizzes). Experienced attorneys supervised, and three further annotators checked each annotation. The authors value the work at over $2 million. A search summary of the paper gives the basis as 9,283 pages, each reviewed at least four times at 5 to 10 minutes a page, at $500 an hour. My arithmetic on those inputs is 9,283 x 4 x (5 to 10 min) = about 3,100 to 6,200 hours, which is $1.5M to $3.1M. That is consistent with "over $2M". The arXiv abstract page confirms only "dozens of legal experts" and "over 13,000 annotations".
Sources: https://analyticsindiamag.com/ai-features/explained-cuad-the-dataset-for-legal-nlp (accessed 2026-12-01); search summary quoting the paper at https://arxiv.org/pdf/2103.06268 (accessed 2026-12-01); https://arxiv.org/abs/2103.06268 (accessed 2026-12-01).
Confidence: single-source for training hours and page-level basis (secondary summaries; I could not read the paper text myself, because the PDF fetched as compressed binary). The $2M and 510/13,000/41 figures appear in two independent summaries, so those are verified at secondary level.

**F2. The $2M is a notional value, not cash.** The $500 an hour is an assumed professional billing rate, so actual student-annotator cash cost was presumably far lower. I found no source stating the real cash outlay.
Source: same as F1 (accessed 2026-12-01).
Confidence: unverified as to actual spend. The notional basis is single-source.

**F3. Mercor is the most visible legal-expert marketplace.** Mercor's own lawyer page lists about $55 to $150+ an hour, with generalist legal projects at $55 to $135. Individual postings range from $65 to $75 up to $100 to $200 an hour. Some projects pay by task first, then hourly after the first task is approved. Mercor told Bloomberg its workers average $110 an hour. Bloomberg reported offers up to $400 an hour for a civil rights attorney, which is a top-end outlier. Tasks include writing legal problems from matters the expert handled, with a reference answer, and grading model work. Mercor's page returned HTTP 403 to my fetch, so rates come from search-result excerpts of that page plus PYMNTS.
Sources: https://www.mercor.com/experts/lawyers/ (via search excerpt, accessed 2026-12-01); https://www.pymnts.com/?p=4328308 (accessed 2026-12-01); https://work.mercor.com/jobs/list_AAABmaA-Nd0YmQLsl9hB8b2d/law-expert-new-research-project (search excerpt, accessed 2026-12-01).
Confidence: verified for the $55 to $150 range and $110 average (vendor page excerpt plus PYMNTS, relaying Bloomberg). Individual posting rates are single-source and may be stale.

**F4. Handshake AI pays lawyers $90 to $110 an hour.** Handshake's AI Fellowship needs a law degree, a licence and practice experience. Tasks are prompt design and reviewing model responses. Handshake pays the fellows itself.
Source: https://www.pymnts.com/?p=4328308 (accessed 2026-12-01).
Confidence: single-source.

**F5. Scale AI has an expert arm but publishes no legal pricing.** Its experts page lists "Law & Policy" among 370+ fields, says projects are matched to "verified domain experts", and gives no pricing or QC detail. Pricing runs through a demo request. A Scale careers page lists a Legal Fellow role (UK) under its Human Frontier Collective. I could not fetch the fellows' legal page (404).
Sources: https://scale.com/experts (accessed 2026-12-01); https://scale.com/careers/4613333005 (search listing, accessed 2026-12-01).
Confidence: verified (vendor pages) that the offering exists. Pricing is not available.

**F6. Surge AI, Micro1 and Turing.** Business Insider, as relayed by a secondary site, says Mercor and Micro1 enlisted thousands of lawyers, retired judges and paralegals to invent legal scenarios and grade model answers, working after hours. A Contrary Research profile says Surge AI uses domain experts including lawyers and has them write rubrics and verifiers. I found nothing legal-specific for Turing.
Sources: https://letsdatascience.com/news/lawyers-teach-ai-legal-reasoning-in-moonlight-work-16cea5c8 (dated 2026-07-02, accessed 2026-12-01); https://research.contrary.com/report/surge-ai (search excerpt, accessed 2026-12-01).
Confidence: single-source for each, and secondary.

**F7. Axiom Law is a legal-specific supplier to AI companies.** Axiom offers preference evaluations, gold-standard answers, dataset curation, RLHF and post-training, and embedded legal engineering. It claims 100+ attorneys deployed on AI training and evaluation work (60 added in 2025) out of 4,000+ lawyers. Teams are typically 5 to 15 lawyers. It uses credentialed attorneys rather than crowdsourced labelers, holds ISO 27001:2022 certification, and has an unnamed legal-AI customer case study. It publishes no rates, only a claim of 56% savings against equivalent law-firm spend. QC detail is thin.
Source: https://www.axiomlaw.com/solutions/legal-ai-training (accessed 2026-12-01).
Confidence: single-source (vendor marketing).

**F8. Typical QC in legal annotation.** Multiple annotators per item, with disagreements reconciled. Experts often disagree on ambiguous legal concepts, so standard agreement metrics are described as brittle. Layered tasks, with AI handling easy steps, are proposed to cut cost. CUAD's QC was training plus attorney supervision plus three further annotators per label (F1). Mercor-style QC is the first-task approval gate before hourly pay (F3) and structured vetting interviews (search summary only).
Sources: https://arxiv.org/html/2504.01349v1 (accessed 2026-12-01); F1 and F3 sources.
Confidence: single-source for the general QC claims, and verified for CUAD's.

**F9. Hourly-rate benchmarks for lower-cost contract attorneys.** Salary.com gives a document-review attorney average wage of $85 an hour (range $74 to $96, April 2025). Zippia gives a much lower figure of about $37.81. Upwork lists contract-law freelancers at $30 to $75 (entry), $75 to $150 (mid) and $200 to $600+ (expert). These are worker wages or freelancer rates, not vendor billing rates, and they disagree. ComplexDiscovery's Summer 2025 survey covers review-vendor billing, but I did not get its hourly figures.
Sources: https://salary.com/research/salary/listing/document-review-attorney-hourly-wages ; https://www.zippia.com/salaries/document-review-attorney ; https://www.upwork.com/hire/contract-law-professionals/cost/ ; https://complexdiscovery.com/buyers-guide/the-human-core-of-ediscovery-review-services-in-the-summer-2025-pricing-survey/ (all via search excerpts, accessed 2026-12-01).
Confidence: single-source each. They conflict, so treat as a range only.

**F10. Who supplies legal training data to AI labs.** Named in the sources above: Mercor, Micro1, Handshake AI, Scale AI, Surge AI and Axiom Law. Prolific says experts make up 30% of its participants, with no legal breakdown (PYMNTS). I could not confirm which lab buys from which vendor for legal work, as the sources say only "AI labs" or "AI developers".
Sources: https://www.pymnts.com/?p=4328308 ; https://letsdatascience.com/news/lawyers-teach-ai-legal-reasoning-in-moonlight-work-16cea5c8 ; https://www.axiomlaw.com/solutions/legal-ai-training (all accessed 2026-12-01).
Confidence: single-source for most. The existence of the market is verified across several sources.

**F11. Other meanings of "Scale AI for law".** Scale AI itself sells an "AI Legal Drafting Assistant" that fine-tunes models on a customer's contracts and playbooks. That is a product, not a labelling service. Separately, "Scale" is also the name of a venture firm (which led GC AI's $60M Series B) and a law firm (Scale LLP). The phrase could also mean a legal-data infrastructure company that sells structured data or benchmark sets, rather than labour. I found no company that markets itself with that exact phrase.
Sources: https://scale.com/enterprise/prebuilt-applications/ai-legal-drafting-assistant ; https://www.scalevp.com/blog/announcing-our-investment-in-gc-ai (both via search excerpts, accessed 2026-12-01).
Confidence: single-source.

### Cost estimate: dispute-to-clause causation, about 300 disputes

This is my own model, not a quoted price. The task for each dispute is to read the dispute record (complaint, opinion or settlement), find the contract clause(s) implicated, judge whether the clause caused the dispute, and record outcome and cost where stated.

Assumptions (all mine unless marked):
- Hours of expert time per dispute per pass: 1.5 (low), 2.5 (mid), 4 (high). No source gives this. CUAD's 5 to 10 minutes per page (F1) implies a 30-page contract plus a dispute record is already 2.5 to 5 hours per pass at full-page review, so 4 hours is plausible for the high case.
- Passes (second annotator plus adjudication share): 2.0 / 2.5 / 3.0. CUAD used 4 reviews per page (F1), so this is deliberately lighter.
- Blended all-in rate: $60 / $110 / $200 an hour. Low is the bottom of Mercor's range (F3). Mid is Mercor's reported average (F3). High allows for a managed-vendor margin (an assumption, because no rate card is public) and senior litigators.

Arithmetic (300 disputes):
- Low: 300 x 1.5 h x 2.0 = 900 h. 900 x $60 = $54,000.
- Mid: 300 x 2.5 h x 2.5 = 1,875 h. 1,875 x $110 = $206,250.
- High: 300 x 4 h x 3.0 = 3,600 h. 3,600 x $200 = $720,000.

Lean variant (what I would actually propose): an LLM drafts candidate clause-to-dispute links, one lawyer verifies at about 1.5 h each, and 20% get a second reviewer. That is 300 x 1.5 x 1.2 = 540 h, so 540 x $110 = about $59k. It needs the human-in-the-loop design suggested by the legal-annotation paper (F8).

Working range: about $50k to $250k, central about $100k. The $720k high case is a ceiling and does not look like the likely outcome. As a CUAD cross-check, $2M / 510 contracts is about $3,900 of notional value per contract. At that rate, 300 items would be about $1.2M notional. Real cash cost should be a fraction of that.

Reliability: low. The rate range is moderately supported (F3, F4, F9). Hours per dispute and passes are guesses. The estimate excludes project management, tooling, annotation-guideline design (CUAD spent 70 to 100 training hours per annotator), pilot rounds, source-document sourcing, and any vendor minimums. A 20-dispute paid pilot would turn the hours guess into a measured number cheaply (20 x 2.5 h x $110 = about $5.5k).

## What I could not find or confirm

- Any vendor rate card or per-task price for managed legal annotation (Scale, Surge, Micro1, Turing, Axiom). All are scoped by conversation.
- The CUAD paper's own text. Both PDF fetches returned compressed binary, so CUAD figures come from secondary summaries. Student pay rates and actual cash cost are not found.
- Which AI labs buy legal data from which vendor.
- Whether any vendor has done causal or dispute-outcome labelling. All found work is clause extraction, model-answer grading, or scenario writing.
- Law-student or legal-clinic labelling networks as a priced service. I found none, beyond CUAD's own volunteer-style student model.
- ComplexDiscovery's actual hourly review-vendor rates, and independent data on Micro1, Turing legal and Prolific legal rates.
- MAUD and LegalBench provenance and cost. A search summary mentioned MAUD taking 10,000+ hours but I did not verify it.

## Implications for Quantify

- The labour supply exists at roughly $55 to $150 an hour. The demo does not need a vendor, because a small paid pilot with a few lawyers (or Michael's own review) on public data could test the labelling method first.
- Our task, causation between a clause and a dispute, is harder than CUAD's clause spotting. It needs a written guideline with a definition of "caused" and a schema, so budget for guideline design and a disagreement-resolution step, not only hours.
- An LLM-draft-then-lawyer-verify workflow is the cheapest credible path and matches what the literature suggests (F8).
- Vendors serve AI labs. A small buyer may get little attention from Scale or Surge. Marketplaces (Mercor, Handshake) and Axiom are likelier fits, but confirm their appetite for small custom projects.
- Confidentiality matters if firm data is ever labelled. Mercor-style gig workers are a poor fit for client contracts, and Axiom's ISO 27001 is the sort of thing a firm would ask about. Public data avoids this for the demo.

## Open questions this raises for Michael

1. Is the aim to buy labels for the demo, or to understand whether a labelling vendor could be a long-term partner or competitor? This changes how much weight to give this lane.
2. Which public disputes and contracts will the demo use? Court opinions that quote the clause would be much cheaper to label than separate contract and dispute files.
3. Should I treat "Scale AI for law" as expert labelling (this report), or as a data-infrastructure company that sells legal datasets?
4. Is a roughly $5k pilot to measure hours per dispute acceptable, given that every cost figure here hinges on it?
5. Would you want lawyers you know (not marketplace strangers) to do the labelling, given confidentiality and credibility?

## Sources (full list)

All accessed 2026-12-01. "Excerpt" means I saw only a search-result excerpt, not the full page.
- https://arxiv.org/abs/2103.06268 (CUAD abstract page)
- https://arxiv.org/pdf/2103.06268 (CUAD paper; text not readable by my fetch, cited via search summary)
- https://analyticsindiamag.com/ai-features/explained-cuad-the-dataset-for-legal-nlp
- https://www.mercor.com/experts/lawyers/ (HTTP 403 to fetch; excerpt only)
- https://work.mercor.com/jobs/list_AAABmaA-Nd0YmQLsl9hB8b2d/law-expert-new-research-project (excerpt)
- https://www.pymnts.com/?p=4328308 (relays Bloomberg)
- https://letsdatascience.com/news/lawyers-teach-ai-legal-reasoning-in-moonlight-work-16cea5c8
- https://scale.com/experts
- https://scale.com/careers/4613333005 (excerpt)
- https://scale.com/enterprise/prebuilt-applications/ai-legal-drafting-assistant (excerpt)
- https://research.contrary.com/report/surge-ai (excerpt)
- https://www.axiomlaw.com/solutions/legal-ai-training
- https://arxiv.org/html/2504.01349v1
- https://salary.com/research/salary/listing/document-review-attorney-hourly-wages (excerpt)
- https://www.zippia.com/salaries/document-review-attorney (excerpt)
- https://www.upwork.com/hire/contract-law-professionals/cost/ (excerpt)
- https://complexdiscovery.com/buyers-guide/the-human-core-of-ediscovery-review-services-in-the-summer-2025-pricing-survey/ (excerpt)
- https://www.scalevp.com/blog/announcing-our-investment-in-gc-ai (excerpt)
