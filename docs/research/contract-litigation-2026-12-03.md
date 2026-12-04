# Contract litigation research — 3 December 2026

[Follow-up analogous case report](litigation-2026-12-03/analogous/REPORT.md).

Public-source research covers all 510 live CUAD contracts, retaining each agreement/version separately. Three GPT-6 Luna research agents worked in 17 batches; the parent checked positive links against original contracts and primary sources. An additional pass audited query identity and repaired role-label searches. 3364 executed queries are retained.

Follow-up expanded research: 510/510 contracts revisited across docket/opinion indexes, issuer disclosures and agreement-specific searches. Each expanded record retains search receipts, source observations, an explicit remaining gap and next action. Searches use public web indexes of docket/opinion sites and issuer disclosures, not authenticated searches of every court. Merged search responses without per-query attribution are marked as batch leads; they do not establish individual query hit counts. No negative observation is represented as proof that no proceeding exists.

Federal caption cross-check: all 510 contracts were screened against the retained 1,260,062-row FJC contract-case mirror. Its filing dates run from July 28, 1964 to June 30, 2021. Captions may be truncated or omit additional parties; state, bankruptcy and private proceedings are outside this dataset. The source hash, matching code, raw hits and reviewed leads are retained locally. No raw monetary field was promoted to an actual recovery. The existing Playboy/eFashion link was corroborated by its exact federal party/docket record; generic-name and different-agreement hits were rejected.

14 source-checked agreement-to-proceeding or settlement connections across 12 contract records were imported into the local graph/corpus. Search statuses: {"no_public_match_found": 488, "verified_match": 12, "candidate_match": 10}. A public no-hit is not evidence that no litigation occurred. These statuses describe this research pass; private arbitration, confidential settlements and unavailable dockets remain gaps.

Relationship types: {"bankruptcy_administration": 2, "private_settlement": 2, "court_litigation": 7, "private_termination": 2, "arbitration": 1}. These are distinct evidence categories, not a count of breach judgments.

The PhaseBio/SFJ case has a confirmed USD 32.9 million gross transaction cash payment, inclusive of a direct lender payoff. It accompanied an asset transfer satisfying a USD 120 million secured claim; these are not USD 152.9 million damages, and net cash retained by PhaseBio and future royalty economics remain unresolved. Other verified cash payments include ElectraMeccanica/Zongshen USD 8 million (with additional noncash consideration), MusclePharm/AS Parties USD 3 million and Flotek/ADM USD 1.75 million. The follow-up located Mossimo Q1 2002 disclosure confirming its USD 1,760,993 termination principal and interest fully paid by March 31, 2002; cumulative interest remains unquantified. CityNet USD 90,000 is a termination obligation with payment unverified. Lifeway USD 400,000 was paid under an exact endorsement settlement; a later successor-agreement suit sought repayment, so final net cost remains unresolved. Stamps.com/Intuit USD 2.3 million payment is confirmed, but the direct contract edge was WITHHELD because the litigation disclosure does not identify the May 1999 contract version; it remains a candidate. MD Anderson claimed over USD 21 million; the reviewed settlement disclosure does not quantify the final settlement. Amounts within one case can overlap: claimed, settled, paid, noncash and accounting entries must not be added together.

Bankruptcy administration is distinguished from litigation over a clause: Bon-Ton’s agency agreement was created in its bankruptcy; Azul’s original maintenance agreement is identified in signed assumption/amendment order Doc. 1104, entered December 22, 2025. Neither establishes contract defects caused damages. The January 2016 Azul amendment remains a candidate because the reviewed motion does not identify that particular version.

The corpus now retains 3 full official court opinions/orders (135,229 characters), along with source-linked judicial excerpts, monetary events, search notes and unresolved candidates. CUAD categories identify clause presence; they are not findings of drafting defects. No model causal attribution was silently approved, and synthetic estimates and existing outcome rows were not rewritten.

[Open the local graph](http://127.0.0.1:5184/graph). Search a contract name, then open its directly linked proceeding or settlement. [All-contract coverage CSV](litigation-2026-12-03/coverage.csv) · [Monetary events CSV](litigation-2026-12-03/monetary-events.csv) · [Canonical evidence JSON](litigation-2026-12-03/canonical-results.json). The graph runs locally on this computer. The source records and CSVs are retained in the research package; a pull request does not deploy the database.

**Contract 26: BONTONSTORESINC_04_20_2018-EX-99.3-AGENCY AGREEMENT**

In re The Bon-Ton Stores, Inc., et al.. Bankruptcy administration: approval of agency transaction April 18, execution April 19. Case commenced February 4 2018 before the agreement; no ensuing bilateral breach litigation established.

Relationship: bankruptcy_administration; agreement scope: exact_agreement; case evidence: court_filing_and_issuer_disclosure.

Contract was created and approved within Chapter 11 liquidation. This is a court-proceeding link, not proof that contract wording caused litigation or loss.

Sources: [Bon-Ton Stores Form 8-K, April 20, 2018](https://www.sec.gov/Archives/edgar/data/878079/000095014218001037/eh1800625_8k.htm).

**Contract 81: ELECTRAMECCANICA VEHICLES CORP. - Manufacturing Agreement**

ElectraMeccanica / Zongshen manufacturing contract dispute (private settlement). Private contract dispute settled by deed effective May 4, 2023. No public court or arbitration docket identified. Settlement performance reported complete by Dec. 31, 2023.

Relationship: private_settlement; agreement scope: amended_agreement_lineage; case evidence: issuer_disclosure_no_docket.

SEC Exhibit 10.8 and its index identify the same Manufacturing Agreement later resolved by the May 2023 Settlement Deed. This was a private settlement, not a judicial decision or award. The disclosed outcome components are reported by kind and are not summed.

Sources: [ElectraMeccanica Form 8-K, Exhibit 10.1, Settlement Deed](https://www.sec.gov/Archives/edgar/data/1637736/000110465923059738/tm2315493d1_ex10-1.htm); [Xos 2024 Form 10-Q: ElectraMeccanica contract termination liability](https://www.sec.gov/Archives/edgar/data/1819493/000162828024039717/R68.htm); [ElectraMeccanica Form F-1, Exhibit Index identifying Exhibit 10.8 as dated September 29, 2017](https://www.sec.gov/Archives/edgar/data/1637736/000165495418000971/electrameccanicavehiclesc.htm); [ElectraMeccanica Form F-1, Exhibit 10.8 Manufacturing Agreement](https://www.sec.gov/Archives/edgar/data/1637736/000165495418000971/manufacturingagreementexe.htm).

**Contract 91: AzulSa_20170303_F-1A_EX-10.3_9943903_EX-10.3_Maintenance Agreement1**

In re Azul S.A., et al.. Signed order Doc.1104 entered December22 2025 approves amendment and assumption, effective immediately. This is bankruptcy administration, not a merits damages award. Performance and subsequent appellate history remain unverified.

Relationship: bankruptcy_administration; agreement scope: amended_agreement_lineage; case evidence: signed_court_order.

Judge Sean H. Lane authorized amendment and assumption of the March9 2015 GMA, as amended. The signed order requires implementation and payments under its Term Sheet. Prepetition arrears receive general unsecured treatment with repayment waived; postpetition arrears are payable but amounts and dates are redacted. A conditional USD0 cure amount does not establish zero total loss.

Sources: [Azul Chapter 11 Doc 1018: motion and proposed assumption terms, December 8 2025](https://cases.stretto.com/public/x444/13716/PLEADINGS/1371612082580000000161.pdf#page=16); [Signed Judge Sean H. Lane order, Doc.1104, December22 2025, with Term Sheet](https://cases.stretto.com/public/x444/13716/PLEADINGS/1371612222580000000065.pdf); [Azul F-1/A, Exhibit 10.3, Global Maintenance Master Agreement](https://www.sec.gov/Archives/edgar/data/1432364/000119312517069359/d278992dex103.htm).

**Contract 182: PhasebioPharmaceuticalsInc_20200330_10-K_EX-10.21_12086810_EX-10.21_Development Agreement**

PhaseBio Pharmaceuticals, Inc. v. SFJ Pharmaceuticals X, Ltd. (bankruptcy adversary). Settlement and asset transfer closed January 13, 2023. The court-filed 2024 plan reports the adversary was jointly dismissed with prejudice January 23, 2023. The actual signed approval/dismissal orders have not yet been independently retrieved; later royalty and administrative-claim arrangements remain relevant.

Relationship: court_litigation; agreement scope: exact_agreement; case evidence: executed_settlement_and_court_filed_plan.

SFJ asserted a right to the bentracimab program after PhaseBio's going-concern notice under CDA section 3.20. PhaseBio disputed ownership, liens and enforceability, including an ipso-facto defense. Settlement recognized a USD 120 million secured claim satisfied by asset transfer and USD 32.9 million cash consideration from SFJ. The 2024 plan confirms that gross cash payment, including direct DIP-lender payoff. These figures are not additive damages; net cash retained by PhaseBio and future royalty economics remain unresolved.

Sources: [Executed January 13, 2023 settlement; exact CDA and both proceedings](https://www.sec.gov/Archives/edgar/data/1169245/000116924523000002/phasebio_sfj-settlementa.htm); [Executed January 13, 2023 Program Transfer Agreement](https://www.sec.gov/Archives/edgar/data/1169245/000116924523000002/sfj-pbxprogramtransferag.htm); [Court-filed 2024 plan, reproduced in SEC exhibit; closing and cash payment](https://www.sec.gov/Archives/edgar/data/1169245/000119312524178615/d854608dex21.htm).

**Contract 182: PhasebioPharmaceuticalsInc_20200330_10-K_EX-10.21_12086810_EX-10.21_Development Agreement**

SFJ Pharmaceuticals X, Ltd. v. PhaseBio Pharmaceuticals, Inc.. Settlement and asset transfer closed January 13, 2023. The court-filed 2024 plan reports the adversary was jointly dismissed with prejudice January 23, 2023. The actual signed approval/dismissal orders have not yet been independently retrieved; later royalty and administrative-claim arrangements remain relevant.

Relationship: court_litigation; agreement scope: exact_agreement; case evidence: executed_settlement_and_court_filed_plan.

SFJ asserted a right to the bentracimab program after PhaseBio's going-concern notice under CDA section 3.20. PhaseBio disputed ownership, liens and enforceability, including an ipso-facto defense. Settlement recognized a USD 120 million secured claim satisfied by asset transfer and USD 32.9 million cash consideration from SFJ. The 2024 plan confirms that gross cash payment, including direct DIP-lender payoff. These figures are not additive damages; net cash retained by PhaseBio and future royalty economics remain unresolved.

Sources: [Executed January 13, 2023 settlement; exact CDA and both proceedings](https://www.sec.gov/Archives/edgar/data/1169245/000116924523000002/phasebio_sfj-settlementa.htm); [Executed January 13, 2023 Program Transfer Agreement](https://www.sec.gov/Archives/edgar/data/1169245/000116924523000002/sfj-pbxprogramtransferag.htm); [Court-filed 2024 plan, reproduced in SEC exhibit; closing and cash payment](https://www.sec.gov/Archives/edgar/data/1169245/000119312524178615/d854608dex21.htm).

**Contract 206: GWG HOLDINGS, INC. - ORDERLY MARKETING AGREEMENT**

Paul Capital Advisors, L.L.C., et al. v. Holland, et al.. Letter opinion denied most motions to dismiss remaining contract and tort claims at the pleading stage; discovery and potential summary judgment remained. No final liability or damages outcome established by this opinion.

Relationship: court_litigation; agreement scope: agreement_named_in_complaint; case evidence: court_stamped_complaint_and_official_opinion.

Plaintiffs alleged that a complex transaction left them with $150 million cash for assets they valued at $500 million, after GWG stock and bonds retained by trusts failed to become liquid. The opinion allowed most remaining claims to proceed past dismissal; it did not determine recovery or specifically adjudicate liability under the OMA.

Sources: [GWG Holdings Form 8-K, Exhibit 10.3, Orderly Marketing Agreement](https://www.sec.gov/Archives/edgar/data/1522690/000121390019000219/f8k122818ex10-3_gwgholdings.htm); [Paul Capital Advisors, L.L.C. v. Holland, Letter Opinion](https://courts.delaware.gov/Opinions/Download.aspx?id=352450); [Court-stamped public Verified Complaint, March4 2022, paragraphs146–152](https://kansasreflector.com/wp-content/uploads/2022/04/PCAlawsuit.pdf).

**Contract 266: LifewayFoodsInc_20160316_10-K_EX-10.24_9489766_EX-10.24_Endorsement Agreement**

Lifeway Foods, Inc. / Ludmila Smolyansky endorsement royalty dispute and private settlement. The exact original agreement dispute was privately settled and terminated in September 2022; payment of USD 400,000 is confirmed. An April 2023 action sought repayment under the successor termination agreement. An August 2024 shareholder filing reports voluntary dismissal, but a signed dismissal order and any repayment were not retrieved.

Relationship: private_settlement; agreement scope: exact_agreement; case evidence: issuer_disclosure_no_docket.

Ludmila alleged unpaid royalties beginning April2022; Lifeway denied liability. The parties settled the royalty dispute and terminated the March14 2016 agreement for USD400,000. A 2023 proxy confirms payment, but also reports litigation seeking at least USD400,000 back for alleged breach of the successor termination agreement. No court adjudication of the 2016 endorsement terms or final net recovery established.

Sources: [Original March14 2016 Endorsement Agreement, Exhibit10.24](https://www.sec.gov/Archives/edgar/data/814586/000107261316000724/exh10-24_17915.htm); [Settlement and Mutual General Release, dated August30 2022, Exhibit10.2](https://www.sec.gov/Archives/edgar/data/814586/000168316822006336/lifeway_1002.htm); [Lifeway 2023 definitive proxy: USD400,000 paid and subsequent repayment suit](https://www.sec.gov/Archives/edgar/data/814586/000168316823002759/lifeway_def14a.htm); [Concerned Shareholders preliminary consent statement, August13 2024 (non-issuer party filing)](https://www.sec.gov/Archives/edgar/data/1227847/000168316824005547/lifeway_prec14a.htm).

**Contract 289: MOSSIMOINC_04_14_2000-EX-10.14-ENDORSEMENT AGREEMENT**

Term Payment Agreement with David Duval Enterprises, Inc. (no public court docket located). Private endorsement termination/payment agreement. SEC Q1 2002 confirms all amounts due paid by March31 2002. No court proceeding identified.

Relationship: private_termination; agreement scope: exact_agreement; case evidence: issuer_disclosure_no_docket.

January1 2000 endorsement terminated effective November1 2000. Termination principal USD1,760,993 plus interest; complete payment confirmed by March31 2002. No judicial decision or proof of drafting defect.

Sources: [Mossimo Form 10-K, Exhibit: Term Payment Agreement](https://www.sec.gov/Archives/edgar/data/1005181/000101968701000563/0004.txt); [Mossimo Form 10-K for year ended Dec. 31, 2001](https://www.sec.gov/Archives/edgar/data/1005181/000101968702000412/mossimo_10k-123101.txt); [Mossimo Q1 2002 Form10Q: termination obligation paid](https://www.sec.gov/Archives/edgar/data/1005181/000101968702000935/mossimo_10q-033102.txt); [Justia reproduction of SEC Exhibit10.15: Term Payment Agreement (original exhibit unavailable in this review)](https://contracts.justia.com/companies/mossimo-inc-59525/contract/1178542/).

**Contract 336: UAGHINC_04_14_2004-EX-10.18-MAINTENANCE AGREEMENT**

Private termination and settlement agreement with CityNet Telecommunications. Private settlement dated Oct. 28, 2003; maintenance agreement terminated Nov. 30, 2003. Payment not independently verified.

Relationship: private_termination; agreement scope: exact_agreement; case evidence: issuer_disclosure_no_docket.

UAXS agreed to pay CityNet a $90,000 fee as full/final settlement of specified mutual amounts.

Sources: [SEC-filed October 28, 2003 termination and settlement letter, Exhibit 10.19](https://www.sec.gov/Archives/edgar/data/1070699/000110465904010112/a04-2906_1ex10d19.htm).

**Contract 360: MusclepharmCorp_20170208_10-KA_EX-10.38_9893581_EX-10.38_Co-Branding Agreement**

Private arbitration between MusclePharm and AS Parties. AS Parties initiated arbitration; MusclePharm counterclaimed. Settlement effective Jan. 4, 2017; company reports full payment by Sept. 30, 2017. No arbitral award or judgment disclosed.

Relationship: arbitration; agreement scope: exact_agreement; case evidence: issuer_disclosure_no_public_award.

Settlement totaled $3m and was paid in full. AS Parties valued claim at $4m; extra $1m was conditional on default and no default is reported.

Sources: [MusclePharm 10-K Exhibit 10.38](https://www.sec.gov/Archives/edgar/data/1415684/000114420414018989/v372213_ex10-38.htm); [MusclePharm 8-K settlement disclosure](https://www.sec.gov/Archives/edgar/data/1415684/000141568417000003/mslp010420178k.htm); [MusclePharm 10-K 2017](https://www.sec.gov/Archives/edgar/data/1415684/000165495418003486/mslp_10k.htm).

**Contract 383: FLOTEKINDUSTRIESINCCN_05_09_2019-EX-10.1-SUPPLY AGREEMENT**

Florida Chemical Company, LLC and Archer-Daniels-Midland Company v. Flotek Industries, Inc. and Flotek Chemistry, LLC. August 17 2021 opinion granted an anti-suit injunction for claims covered by the SPA Delaware forum provision, not a merits damages judgment. October 29 2021 settlement resolved all claims among the parties and terminated the terpene agreement; Flotek SEC disclosure confirms 1750000 USD paid to ADM January 3 2022.

Relationship: court_litigation; agreement scope: amended_agreement_lineage; case evidence: official_court_opinion.

The supply agreement lacked its own forum clause, but the court applied the broader forum clause in the related stock purchase agreement, including against the nonsignatory subsidiary. Minimum purchase requirements, price reporting and audit rights were background to the alleged underlying breaches. Settlement payment is a global resolution, not damages allocated to a drafting defect.

Sources: [Florida Chemical v Flotek, official August 17 2021 opinion](https://courts.delaware.gov/Opinions/Download.aspx?id=323380); [Flotek 2021 Form 10-K, Commitments and Contingencies: Terpene Supply Agreement](https://www.sec.gov/Archives/edgar/data/928054/000092805422000071/R23.htm); [Flotek March 26 2021 Form 8-K: termination and lawsuit](https://www.sec.gov/Archives/edgar/data/928054/000092805421000048/usgaap-20210326.htm); [Executed February 28 2019 Supply Agreement, Exhibit 10.1](https://www.sec.gov/Archives/edgar/data/928054/000092805419000033/exhibit101-supplyagree.htm).

**Contract 383: FLOTEKINDUSTRIESINCCN_05_09_2019-EX-10.1-SUPPLY AGREEMENT**

Flotek Industries, Inc. and Flotek Chemistry, LLC v. Archer-Daniels-Midland Company, Florida Chemical Company, LLC and Joshua Snively (Texas action). Texas companion action confirmed by official Delaware opinion and issuer disclosure. Later global settlement encompasses all parties; actual Texas dismissal order and docket history not retrieved.

Relationship: court_litigation; agreement scope: amended_agreement_lineage; case evidence: official_companion_opinion_and_issuer_disclosure_docket_pending.

Flotek sued ADM, FloridaChemical and JoshuaSnively in HarrisCounty over negotiation, minimum commitments and audit rights in the terpene supply agreement. The Delaware court later addressed forum/enforcement issues. USD1.75million was a shared global settlement paidJanuary3 2022; its sole monetary event record is attached to the Delaware companion to prevent double counting. No Texas-specific allocation or damages judgment established.

Sources: [Flotek Q1 2021 SEC disclosure: Texas action and Delaware companion](https://www.sec.gov/Archives/edgar/data/928054/000092805421000085/R20.htm); [Florida Chemical v Flotek, official August 17 2021 opinion](https://courts.delaware.gov/Opinions/Download.aspx?id=323380); [Indexed reproduction of original Texas petition header; reported cause2021-18037](https://trellis.law/doc/59477971/plaintiffs-original-petition).

**Contract 394: ADAPTIMMUNETHERAPEUTICSPLC_04_06_2017-EX-10.11-STRATEGIC ALLIANCE AGREEMENT**

The University of Texas M.D. Anderson Cancer Center v. Adaptimmune LLC (SEC-reported litigation). Settled July 16, 2025; SEC says dismissal conditioned on full payment. Public docket number, amount, and completed payment/dismissal not located.

Relationship: court_litigation; agreement scope: exact_agreement; case evidence: issuer_disclosure_no_docket.

MD Anderson alleged claims exceeding $21 million excluding fees and costs. Adaptimmune denied and counterclaimed. Parties later settled and released claims; final settlement consideration unknown.

Sources: [Adaptimmune Q 1 2025 filing](https://www.adaptimmune.com/investors-and-media/sec-filings/all-sec-filings/content/0001558370-25-007571/0001558370-25-007571.pdf); [Adaptimmune Q 2 2025 filing](https://www.adaptimmune.com/investors-and-media/sec-filings/all-sec-filings/content/0001558370-25-011307/0001558370-25-011307.pdf); [Strategic Alliance Agreement Exhibit 10.11](https://www.sec.gov/Archives/edgar/data/1621227/000110465916156035/a16-17244_1ex10d11.htm); [Adaptimmune July 16 2025 Form 8-K, Item 8.01: settlement of MD Anderson litigation](https://www.sec.gov/Archives/edgar/data/1621227/000155837025009278/adap-20250716x8k.htm); [Official Harris County docket search: registered login required](https://www.hcdistrictclerk.com/eDocs/Public/Search.aspx?Tab=tabDocket).

**Contract 494: PlayboyEnterprisesInc_20090220_10-QA_EX-10.2_4091580_EX-10.2_Content License Agreement_ Marketing Agreement_ Sales-Purchase Agreement1**

Playboy.com, Inc. v. eFashion Solutions, LLC. SEC-filed August26 2009 amendment specifies conditional settlement/dismissal. Exact party/docket/court FJC administrative record reports filingJune17 and terminationSeptember8 2009 with dispositioncode13(settled under existing mapping); signed dismissal and finalpayment not retrieved.

Relationship: court_litigation; agreement scope: amended_agreement_lineage; case evidence: issuer_disclosure_docket_named.

The SEC-filed settlement amendment ties the suit to the exact contract and provides for payment of specified past-due amounts and a conditional dismissal. Amounts are redacted. No final judicial decision or public award located.

Sources: [Fourth Amendment to Content License, Marketing and Sales Agreement](https://www.sec.gov/Archives/edgar/data/1072341/000114036109025055/ex10_3.htm); [Underlying Jan. 15, 2008 content license, marketing and sales agreement](https://www.sec.gov/Archives/edgar/data/1072341/000134100409000449/ex10-2.htm); [Playboy.com v. eFashion Solutions docket](https://dockets.justia.com/docket/illinois/ilndce/1%3A2009cv03657/232478).

Software checks for this follow-up: 117 Python tests passed (102 pipeline and 15 API); web build and lint passed. The original browser checks exercised contract → actual proceeding → judicial language/payment source and a 390px layout; final expanded-coverage viewer verification is recorded separately in the evidence folder. Software checks do not establish legal accuracy or prove that no case exists. Evidence and test logs are in docs/evidence/2026-12-03-litigation-research. Worker drafts were corrected for case identity, currency units, agreement dates, finality and version mismatches before publication. Raw worker files remain inspectable; canonical-results.json and database evidence contain the parent’s corrections.
