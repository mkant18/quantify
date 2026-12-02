# Quantify research synthesis
Written: 2026-12-01   Author: main session (Claude Opus 5.5), from lane files 01–07
Citation key: [L1]–[L7] = `01-existing-products.md` … `07-regulatory-scan.md`; [L5b] = `05b-ai-models.md`. Every claim below traces to a finding in those files, and the sources and confidence levels are there. Items marked **(inference)** are my reasoning across lanes, not sourced findings. Items marked **(unverified)** were not confirmed by the lane.

---

## 1. The answer

### Why doesn't this exist?
**Short version: the evidence Quantify needs has never sat in one place, and part of it was never recorded at all.**

1. **The two halves of the data don't join.** Contract corpora (CUAD, LEDGAR, MAUD, EDGAR exhibits) carry no dispute outcomes. Court corpora (CourtListener, Harvard CAP, Trellis, Docket Alarm) carry disputes and sometimes damages, but not the full contract behind them. No public or cheap dataset links a clause to a dispute and its damages [L3].
2. **The denominator is missing.** A rate needs the contracts that *never* led to a dispute and how long each was watched. Litigation data shows only the tail. Whether a firm's own records include undisputed contracts is an open question (inference; [L5] Q3). The overview's own strawman graph has the same gap [L5]. Public litigation also shows only the disputes that were not settled quietly, so selection bias and confidential settlements are the best-evidenced barriers [L2].
3. **"Which clause caused it" is expensive expert judgment, with no benchmark and no model.** The lane found no specialist model or benchmark for dispute-to-clause linking, though its search was not exhaustive [L5b]. Labelling causation is harder than CUAD-style clause spotting. Labelling about 300 disputes is estimated at $50k–$250k, but that estimate is low-reliability [L4].
4. **Confidentiality makes cross-client reuse legally uncertain.** Per secondary summaries (the primary rule texts were blocked), the duties protect information *relating to the representation*, not just names. No authority found either forbids or approves anonymized cross-client reuse [L7].
5. **The academic work stops short.** Empirical research studies how often terms appear, how bond prices react and how drafting habits form. About 13 searches found no study measuring which clause caused which dispute and what it cost. That is a negative result, not a conclusive one. The one text-to-dispute prediction found is narrow: it predicts whether Polymarket market rules lead to disputes, and its authors say the scores suit ranking groups, not forecasting single disputes [L2, spot-check #20]. Lawyers rarely revise boilerplate, which also confounds any wording effect [L2].
6. **Plausible but unevidenced:** billable-hour disincentives, malpractice exposure for relying on a score, and data silos between firms [L2]. Do not present these as findings.

**What exists instead:** contract tools extract, review and draft clauses, and litigation tools predict outcomes by judge, motion or case type. Nothing found joins the two at clause level. The closest thing is a 2019 academic proposal ("Predictive Contracting", Spencer Williams) [L1]. Some vendors' marketing mentions "historical outcomes" without showing a method, so prospects may believe this already exists [L1].

### Cheapest credible path to a demo (inference, built from lane recommendations)
1. **Build the demo from disputes, not contracts.** Use court opinions in contract cases that quote the disputed clause and state the outcome or damages, so the clause-to-dispute link and the amount come from one document. This is far cheaper to label than separate contract and dispute files [L3, L4]. Pair them with EDGAR material contracts and CUAD's clause taxonomy to show "the same wording elsewhere" [L3]. The free opinion source is Harvard CAP. CourtListener's API needs a partnership for commercial use (see §3, §8).
2. **Be honest about the denominator.** Either show the full statistical machinery on a clearly labelled semi-synthetic graph, or limit public-data claims to relative over-representation ("this wording appears in X% of litigated efforts clauses vs Y% of EDGAR efforts clauses"). Never show an absolute dispute rate from litigation-only data [L5]. Use "associated with", not "caused" [L2, L5].
3. **Label cheaply.** Have a model propose the clause link and a lawyer verify it [L4, L5b]. Start with a pilot of about $5.5k on about 20 disputes (20 × 2.5 h × $110) to measure hours per dispute before trusting any larger budget [L4].
4. **Use an off-the-shelf stack** (see §4–5): Neo4j Community and Python (PyMC or Stan), a legal embedder via API, a CUAD-trained extractor, human-in-the-loop linking, and a sideloaded Word task pane with a web fallback [L5, L5b, L6].
5. **Use public data only**, which sidesteps nearly all the confidentiality questions until a lawyer clears a real-firm design [L7].

The demo proves the *mechanism*: provenance, pattern grouping and honest intervals. It cannot prove the *thesis* that wording drives cost. That needs a firm's own book, including undisputed contracts [L5] (inference).

---

## 2. Closest existing products
Source: [L1] except where marked. "Links wording → outcome/cost": none shown for any of them (Ironclad partly claims it).

| Product | Category | What it does | Delivery | Links wording → outcome/cost? |
|---|---|---|---|---|
| Kira (Litera) | Contract analytics | Clause extraction and review | — | No |
| Luminance | Contract AI | Review, redline, negotiation | Not established [L6] | No ("historical outcomes" language, method not shown) |
| Spellbook | Drafting assistant | Drafting and redlining | Inside Word (vendor says "integrated directly into Word"; "add-in" form not confirmed) [L1, L6] | No |
| Harvey | Legal AI platform | Drafting, research, review | Not established [L6] | No |
| Ironclad | CLM | Contract lifecycle and extraction | — | Partly claimed ("clause-performance analytics"); no dispute or cost link shown |
| Workday/Evisort | CLM / contract AI | Extraction and analytics | — | No |
| Lex Machina | Litigation analytics | Outcome stats by judge, court, case type | — | No (court-level, weakly sourced) |
| Pre/Dicta | Litigation prediction | Motion and outcome prediction by judge | — | No |
| Trellis | State court analytics | Dockets, verdicts, damages awards (vendor-stated) [L3] | — | No |
| Solomonic | UK litigation analytics | Court outcome data | — | No |
| Theo AI | Litigation prediction | Case-outcome prediction | — | No |
| Williams, "Predictive Contracting" (2019) | Academic proposal | Proposes contract-outcome prediction | n/a | Concept only, closest match. Journal page blocked on re-check, so not re-verified |

Lexion and Bloomberg Law were weakly sourced [L1]. DocJuris and SpotDraft were covered only through search summaries, and Icertis not in depth [L1].

---

## 3. Ranked dataset shortlist [L3]
| Rank | Source | Role | Cost | Commercial demo? | Notes |
|---|---|---|---|---|---|
| 1 | SEC EDGAR exhibits | Contract text | Free | Likely (public filings); SEC page does not address commercial use | Fair-access rules: 10 requests/s and a declared user agent |
| 2 | CUAD | Clause taxonomy and labels (41 categories) | Free | CC BY 4.0 on the annotations | Licence covers the labels, not the contracts |
| 3a | Harvard Caselaw Access Project (CAP) | Dispute side: opinions that quote clauses and state awards | Free (bulk data still hosted) | Likely. Restrictions expired March 2024 and the host says "without restriction on access or use", but no licence is named, so confirm | Access terms confirmed by spot-check #2. Opinions only; damages not structured. Promoted above the lane's ranking by me (inference): it is the only free dispute source whose terms appear to allow use |
| 3b | Trellis | Dispute side with verdicts and damages (state courts; vendor-confirmed coverage) | ~$99/month (third-party price, **not re-checked**) | Terms unread; confirm first | Vendor says it indexes damages awards; field-level detail not confirmed |
| 3c | Docket Alarm | Dispute side, dockets | $39.99/month + $4 per document (published) | Terms unread | No damages data |
| 3d | CourtListener | Opinions and RECAP dockets | Free | **Not without a partnership.** The membership API "may not be used to power a revenue-positive commercial product"; commercial users are sent to a partnership agreement. Site content is CC BY-ND. No licence is stated for case-law or bulk data | Fine for research and exploration; a commercial demo needs a Free Law Project agreement (spot-check #1) |
| 4 | MAUD | Merger deal points | Free (CC BY 4.0 per LegalBench) | Probably; not verified at the repository | Only if the demo covers merger terms |

**Excluded for the demo:** Pile of Law (non-commercial licence), plus BAILII bulk use (reported prohibited) and SEDAR+ (subscription for bulk; commercial reuse reported restricted) [L3]. The BAILII and SEDAR+ points are single-source: the BAILII terms page returned 404 and the SEDAR+ terms were not read in full. CanLII terms could not be read, because the site returned 403 [L3]. Westlaw, Lexis, Bloomberg Law and Practical Law are not needed for a demo, and their prices are unpublished [L3]. ContractNLI's licence conflicts between sources and should be checked at the repository [L3].

**Still missing:** no public dataset gives a clause-to-dispute link with damages. The link has to be hand-built from opinions that quote the clause, or synthesised [L3]. Whether that is feasible at demo scale is unverified [L3].

---

## 4. Model stack (specialist-focused, per Michael's direction) [L5b]
**Key finding:** specialists win when *fine-tuned* on a narrow labelled task. For example, Lawma 8B beat GPT-4 on court-case classification, though that is the authors' own result. They are unproven as *prompted* assistants on contracts: in the one CUAD comparison found, a general GPT model led and no legal LLM was tested. The strongest specialist evidence is for **legal embedders** (Voyage law-2, Isaacus Kanon), but that benchmark is run by a vendor.

| Job | Demo (public data, cloud OK) | Production (client data) |
|---|---|---|
| Clause extraction | Small open model or Legal-BERT fine-tuned on CUAD (check Legal-BERT's share-alike licence) | Fine-tuned small open-weight model (Llama 3 8B or Qwen class) on the firm's human-checked labels, in the firm's VPC or on-premises |
| Grouping wording variants | `voyage-law-2` or Kanon 2.5 embedder via API, compared on a hand-labelled sample, plus clustering | Air-gappable embedder: Kanon 2 via SageMaker or an open embedder. Kanon 2.5 is not air-gapped per the vendor. |
| Dispute → clause linking | No specialist exists. Model proposes, lawyer verifies; provenance stored on the edge | Cross-encoder or classifier fine-tuned on lawyer-checked links, with a human review queue for every link |
| Explanation text (optional) | Saul-7B-Instruct, or a frontier model as a labelling and checking aid only | Same open-weight base, in-tenant |

Suggested next step from [L5b]: a two-day embedder bake-off on CUAD using free credits.

## 5. Data model and statistics [L5]
Everything below is a **recommendation** from [L5], not a sourced finding. The survival and confounder methods rest on general statistical knowledge, which the lane marks unverified.
- **Store:** a property graph, Neo4j Community for the demo (GPLv3; confirm that is acceptable). The graph handles provenance and traversal, and all statistics run in Python with Stan or PyMC.
- **Reuse ontologies as labels, not as storage:** CUAD categories as the clause types, SALI LMSS for matters and practice areas, ECLI/ELI as citation keys. Skip LKIF, FIBO and LegalRuleML.
- **Clause patterns:** a hybrid. Apply the fixed taxonomy first, then cluster embeddings inside each type, then a lawyer approves a versioned "Pattern".
- **Fixes to the strawman (section 9 of the overview):**
  - Add undisputed contracts with an observation window (`obs_start`, `obs_end`, `dispute_history_known`). This is the denominator.
  - Make **Attribution** its own node, recording who judged the link (court, lawyer or model), the evidence span and the confidence.
  - Merge Resolution and Damages into one **Outcome** node, with `amount_status` and `basis` (claimed, awarded, paid or costs).
  - Add a **Source** node for every fact, and Contract→Contract amendment links.
- **Statistics:**
  - Dispute rate: a hierarchical (partially pooled) Poisson or piecewise-exponential model with exposure time.
  - Cost: a separate severity model with a censoring or missing-data layer for undisclosed amounts.
  - Expected exposure: combined by simulation into an interval.
  - Every flag shows a sensitivity range for undisclosed outcomes and the covariates adjusted for, such as template lineage [L2].

## 6. Delivery surface [L6]
**Recommendation (Michael to decide):** a **sideloaded Word task-pane add-in** for the demo, with the same HTTPS page as a plain web fallback.
- The Word JavaScript API reads the selected clause. From WordApi 1.6 it can also read, accept and reject tracked changes.
- *Writing* tracked insertions is unconfirmed and needs a spike.
- Microsoft says sideloading is for testing only. A pilot needs one of three routes: Marketplace, the integrated apps portal, or centralized deployment. Admin deployment is the realistic route, and it depends on the firm's Microsoft 365 and Exchange setup.
- Marketplace listing and DMS integration (iManage and NetDocuments, both gated) come later.
- Google Docs is a weak fit and its capabilities are unverified.
- Spellbook works inside Word, which suggests Word is the norm for drafting tools. This is single-source, and other Word add-in listings are unverified. Harvey's and Luminance's surfaces were not established.

---

## 7. Top risks
1. **Overclaiming causation.** Public data supports associations and case histories only [L2, L5]. A causal-sounding score invites the malpractice concern, even though that concern is unevidenced [L2].
2. **The data shape.** Without undisputed contracts and observation windows, no rate can be computed [L5]. A firm's own book may not contain them; this is the central open question.
3. **Court-data licence.** CAP names no licence. CourtListener's API bars revenue-positive commercial use without a partnership. Trellis's and Docket Alarm's terms are unread [L3, spot-check].
4. **Re-identification through the product itself.** Clicking through to "the 11 disputes behind this flag" exposes matters. Small cells and distinctive damages figures identify deals, so the design needs access tiers and minimum cell sizes, and no authority gives a threshold [L7].
5. **Consent for historic matters.** Existing engagement letters won't cover reuse, and per secondary summaries ABA Opinion 512 says boilerplate consent is not adequate **(unverified at primary source)** [L7].
6. **Label cost is a guess.** $50k–$250k for about 300 disputes rests on assumed hours per dispute; run the 20-dispute pilot (about $5.5k) first [L4].
7. **Market confusion.** Vendors' "historical outcomes" language means buyers may think this exists. The demo needs a visible clause → dispute → cost chain [L1].

## 8. Contradictions and weak spots between lanes
- **CourtListener licence (resolved by the spot-check).** [L3]'s "CC BY-ND" claim applies only to the site's own content. The real constraint is the membership API terms: no revenue-positive commercial product without a partnership. No licence is named for the case-law data. Net effect: CourtListener moves down the shortlist, and Harvard CAP moves up as the free dispute source.
- **Academic attributions corrected by the spot-check.**
  - The pari passu persistence work is Gulati and Scott ("The Three and a Half Minute Transaction"; listed as withdrawn on the Columbia repository). It is not Scott, Choi and Gulati.
  - The "stickiness" article is Nyarko (2021), on dispute-resolution templates.
  - Lera et al. predict outcomes from court filings, not contract text.
  - [L2]'s claim that both preprints frame their results as associational is not supported: the Mahrous and Di Pietro abstract doesn't say so, and Lera et al. isn't about contract text.
  - The boilerplate-persistence point still holds (Gulati and Scott: over 90% of later contracts did not clarify the clause).
- **Demo data: real vs synthetic.** [L1] leans to public court data, [L5] to semi-synthetic and [L3] to a paid court source. Resolved in §1: use real opinions for the linked examples, and label anything synthetic, including the denominator.
- **Evidence depth.** [L7] rests mostly on search-result summaries, because the ABA, LSO and FLSC sites blocked automated access. [L2]'s academic figures also come mostly from summaries, and [L4]'s CUAD figures are secondary. Treat these as leads, not citations, until read at the source.
- **No contradictions** between [L5] and [L5b] (embedding clustering inside the taxonomy) or between [L4] and [L5b] (model drafts, lawyer verifies).

## 9. "Scale AI for law"
I read the phrase as "expert legal labelling at scale" [L4]. That market exists: Mercor ($55–150/hr for lawyers, $110 average, as reported by the lane; Mercor's page returned 403 on re-check, so treat this as single-source), Handshake AI, Micro1, Scale AI, Surge AI and Axiom Law. It is built around AI labs, so a small buyer may get little attention [L4]. The alternative reading, a data-infrastructure company *selling* legal datasets, maps onto Trellis, Docket Alarm and Lex Machina, the court-data side [L3, L4]. Neither offers contract-to-dispute links.

## 10. What could not be verified (selected)
Spot-check result (`99-spot-check.md`): of 21 claims, 11 were confirmed, 7 partly confirmed (corrected above), 0 not confirmed, and 3 unreachable (Mercor rates, ABA Opinion 512, Williams 2019).
- CanLII bulk and automated-use terms (403) [L3].
- Commercial database prices and Trellis's own price [L3].
- ContractNLI licence [L3].
- ABA Opinion 512 at primary source [L7].
- FLSC Model Code and LSO text at primary source [L7].
- GDPR and privilege-waiver depth [L7].
- Academic study figures (search summaries) [L2].
- CUAD paper figures (secondary) [L4].
- Vendor rate cards [L4].
- Voyage's legal benchmark figures [L5b].
- Vendor data-retention terms [L5b].
- Tracked-change write API, Google Docs and DMS APIs [L6].
- Harvey's and Luminance's delivery surfaces [L6].
- Lex Machina, Lexion and Bloomberg Law product details [L1].

## 11. Open questions for Michael (ordered by how much the answer changes the design)
1. **Single firm, its own matters, inside its own walls, or a pooled cross-firm graph?** This decides the confidentiality, consent and silo risks [L2, L7].
2. **Will a firm's book include undisputed contracts with dates?** If not, Quantify can show relative patterns but never rates [L5].
3. **Association or causation?** Is "what happened with similar wording" enough, or must the product claim causation [L1, L2]?
4. **Is a labelled semi-synthetic demo acceptable,** or must every number trace to a real public case [L3, L5]?
5. **Production hosting.** On-premises or the firm's own tenant only, or third-party APIs allowed? This decides the model stack [L5b, L7].
6. **Who sees matter-level provenance** (the matter team, the whole firm, or aggregates only), and is a minimum cell size acceptable [L7]?
7. **Historic matters without fresh consent, or new matters under updated engagement letters only [L7]?**
8. **Demo clause family and jurisdiction.** Efforts clauses or pari passu? US only, or Ontario, BC or UK [L2, L3, L5, L7]?
9. **Labelling.** Who verifies the links, and is the 20-dispute pilot (about $5.5k) approved [L4]?
10. **Does "cost" include legal fees,** or only damages and settlements [L5]?
11. **Word client and write path.** Which Word client, is there a test M365 tenant, and does the demo need to write tracked changes [L6]?
12. **Licences.** Is Neo4j's GPLv3 acceptable for the demo, and Legal-BERT's share-alike licence for the product [L5, L5b]?
13. **Engage ethics counsel** before the design interview to answer the "Lawyer to confirm" items [L7]?

---

## Addendum: research for the grill-me interview
Added 2026-12-01 by the main session from `08-contract-dispute-yield.md`, `08-licence-terms.md`, `08-ethics-rules-primary.md` and `08-base-rates.md` (each written by a sub-agent; figures below are theirs and carry their reliability notes). The brief's research tasks 1 to 4 were run. Tasks 5 to 8 (prior art, labelling costs, delivery facts, statistics checks) were not run because none changes an ask-first default beyond what the lane files already cover.

### What was found
1. **Contract-to-dispute yield (task 1).** In a hand-picked sample of 15 US opinions read from Harvard CAP static files, 13 quoted the disputed clause and stated an outcome ("usable"), and 5 also stated a dollar figure. The sample is small, not random, skews to well-known appellate cases from 1976 to 2008, and was read through a summarising tool, so treat 87% as an upper bound. The agent's own planning range is 40 to 85% usable and 15 to 35% with damages (judgement, unsourced). None of the 15 opinions reproduced the full contract, so clause-level pairs are plausible but contract-level pairs (the full agreement plus the dispute) are not. One search found no published EDGAR-to-docket linkage. The reachable total is not estimated, because CourtListener's API (401) and site (403) blocked the sampler and CAP has no full-text search.
2. **Licences (task 2).** Harvard's March 2024 post says the data can be released "without restriction on access or use" but names no licence; the case.law terms were unreadable. CourtListener bulk data is "free of known copyright restrictions" (Public Domain Mark); its REST API is rate-limited (125 requests a day) and says "Commercial agreements are also available". Contracts filed as exhibits may carry third-party copyright. CUAD annotations are CC BY 4.0. The Stanford Material Contracts Corpus site says CC BY-NC-SA 4.0 with a contact for commercial use (the arXiv header says CC BY, which most likely covers the paper). EDGAR: 10 requests a second, declared user agent, content "free to access and reuse". CanLII terms were unreadable; CanLII v. Caseway settled in March 2026 (press only, terms confidential), so there is no precedent.
3. **Ethics rules (task 3).** From the primary texts reached (FLSC Model Code April 2024, SRA 6.3 and 6.5, state copies of ABA 1.6 and 1.9), none mentions anonymisation, so anonymised cross-client use is **unsettled**. FLSC 3.3-2 is the strictest: use of confidential information for a third person's benefit needs consent. ABA 1.9(c) bars only use to a former client's disadvantage. The only direct text on AI vendors is the LSO's April 2024 white paper (guidance, read from a mirror).
4. **Base rates (task 4).** No study gives the share of contracts that end in a dispute, the share of disputes that are public, or observed versus latent rates. Verified figure: 1,681 of 407,379 US federal civil terminations (0.4%) ended during or after trial in the year to 30 Sep 2025. Eisenberg and Lanvers estimate 58 to 72% of filed cases settle (two districts, abstract only). ICC awards publish only without objection and the LCIA makes awards confidential by default; no figure exists for the share of awards published. No study of dollar-figure frequency in opinions was found.

### What remains unverified
- The reachable total of usable pairs (needs an authenticated CourtListener query run by a human or a permitted account).
- Whether pairs link to full contracts on EDGAR (not measured).
- CAP's own terms text, CourtListener /terms/, CanLII terms, CUAD's contract origin, and whether MCC ShareAlike reaches derived labels or embeddings.
- ABA Formal Opinion 512 and 477R, LSO rules 3.3 and 3.4 text, ABA 1.8(b), UK AI guidance, any state bar opinion on AI vendor consent.
- The contract-only row of the federal court table; Fortune 1000 and World Justice Project figures; AAA publication counts.
- Licences for LEDGAR, Pile of Law, BAILII and the UK National Archives (not attempted).

### Ask-first defaults this changes
- **Item 3 (QR.7):** default D stays but is still provisional. Clause-level pairs from opinions look workable; full-contract pairs do not, so the "same wording elsewhere" side relies on EDGAR and CUAD, not on the disputed contract.
- **Item 4 (QR.10):** default A is hardened. No sourced base rate exists, so no absolute rate from public data.
- **Item 5 (Q11.1):** default A stays. Licence wording corrected: CourtListener's bulk opinions carry a Public Domain Mark; the API is what needs a commercial agreement. MCC is benchmark only. CanLII is out.
- **Item 20 (QR.5):** default C is supported, since the texts leave anonymised cross-client use unsettled and FLSC 3.3-2 is strict. Still not legal advice.
- **Items 21 to 25:** no change.
