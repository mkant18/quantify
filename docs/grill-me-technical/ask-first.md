# Ask first: the ranked technical interview list

Written 2026-12-01 by the orchestrating session from `docs/technical/00-synthesis.md` and the 12 lane files. There are 25 questions (TQ1 to TQ25; "TQ" so they are not confused with evidence tiers T1, T2, T3), ordered so every question follows the ones it depends on. The product questions are already settled in `docs/grill-me/answers.md`; these are only the build questions that remain. Defaults are leanings, not decisions. Most costs, accuracy bars and group sizes in the options are estimates or proposals; most vendor terms and licences were read from search summaries.

How to use: ask in this order, one at a time with the AskUserQuestion tool, recommended option first. If Michael says a question is unclear, re-ask it in plainer words. See `interview-script.md`.

Questions that are facts a search could settle are not here; they are in `answerable-by-research.md`. Three were run before the interview (files 13 to 15 in `docs/technical/`).

Changes after the red team (`red-team.md`): TQ10 and TQ25 were replaced (the database choice became a builder decision; the buy question folded into TQ4 and TQ25). TQ10 now covers staging settled items 16 and 17; TQ25 covers security paperwork. Items with a "Red-team amendment" line carry a required edit to apply when asking.

Questions that touch a settled decision, stated up front: TQ1 (Swiss demo, settled item 2), TQ7 (audit sample, settled item 11), TQ19 (own tenancy versus pooling, settled item 22), TQ14 (floor set before real counts, settled item 19), TQ10 (staging items 16 and 17), and TQ15 (an interval on an audit click versus settled item 4).

---
## Block A: data and sources

### TQ1. What material does the Swiss demo use?
- Plain question: Where does the Swiss demo get its contract wording and its disputes, given that no public collection of Swiss contracts has been found?
- In plain words: The US demo can take contracts from a public database (EDGAR, the US securities regulator's filing site) and disputes from court opinions. For Switzerland, the research found court decisions (from entscheidsuche.ch, a free search portal for Swiss courts) but no public pile of Swiss contracts. Swiss decisions also anonymise the parties (they appear as "the appellant" rather than a company name) and are written in German, French or Italian. Example: a decision may quote the key sentence of a supply contract's liability cap, so the decision itself can supply both the dispute and the clause wording, though not the whole contract.
- Options:
  - A) Swiss court decisions supply the disputes, and the clause wording comes from what the decisions quote; no separate Swiss contract collection. Cost: lowest (free sources). Risk: no whole contracts, so no "contracts that never went wrong" on the Swiss side, and reuse terms for the decisions are unclear. Fits settled item 2 (two demos) with a thinner Swiss slice.
  - B) Swiss contracts supplied by the attorney's firm (only with consent, later). Cost: low in money, but needs the firm's agreement and raises the confidentiality questions settled item 20 deferred. Risk: slower and uncertain. Cuts against "public data only for the demo".
  - C) Build the US demo first, then the Swiss one. Speed: the US demo is not held up. Risk: the Swiss promise to Swiss firms slips beyond the two-to-three-month budget (settled item 7).
  - D) Drop the Swiss demo. Cost: saves roughly half the data and labelling work. Risk: reverses settled item 2.
- Recommended default: A, because it is free, uses what exists, and keeps the Swiss slice honest about being thinner.
- Why it is on the list: the research found no usable Swiss contract source, and settled item 2 explicitly said this research could flip the Swiss decision. It also shapes TQ5 and TQ9.
- Depends on: none.
- Covers: lane 01; risk 4 (Swiss slice has no verified data path).
- Challenges a settled decision: partly. Settled item 2 (two demos, one Swiss and one US) was marked provisional pending this research; options C and D would soften or reverse it, and option A keeps it but with less data than the US demo.

### TQ2. What are the disputed clauses compared against?
- Plain question: When the demo says a wording shows up more often among disputed clauses, what set of ordinary contracts is the comparison made against?
- In plain words: The one statistic the demo shows (settled item 4) is a comparison: "this wording is in X% of the clauses that ended up in court, against Y% of ordinary clauses". The "ordinary" group is the reference set. The only large public source of ordinary contracts is EDGAR, but EDGAR contracts are big-company filings, not the same population that ends up in court opinions, so any difference may reflect company size rather than the wording. Example: a "reasonable efforts" clause may look over-represented in disputes simply because public companies draft it differently.
- Options:
  - A) EDGAR contracts only, with the mismatch disclosed on screen. Cost: free; avoids the licence problem. Risk: the mismatch can be disclosed and tested but not fixed. Fits the settled rule that anything shown to firms avoids the non-commercial Stanford corpus.
  - B) EDGAR plus the Stanford corpus (a pre-extracted EDGAR collection, licensed non-commercial). Cost: saves filtering time. Risk: anything built from it may inherit the non-commercial limit, which clashes with showing the demo to firms as a commercial product.
  - C) No comparison, counts only. Cost: simplest. Risk: drops the one relative statistic the user settled on (item 4), so the demo shows less.
- Recommended default: A, because it keeps the comparison, avoids the licence snag and is honest about its weakness.
- Why it is on the list: lane 06 and the synthesis name the reference set as the weakest link in the demo (risk 1); if it fails, the one statistic is misleading.
- Depends on: TQ1.
- Covers: lanes 01 and 06; risk 1 (reference set mismatch), risk 8 (licence drift).
- Drafter note: the Swiss slice has no reference set under any option here (no Swiss contract corpus found), so on the default the relative statistic would exist for the US demo only. The question should say that outright.
- Red-team amendment (apply when asking): the reference set must be extracted the same way as the disputed set (for example, EDGAR clauses cut to quote-length), otherwise carve-outs look different on the two sides and the statistic can move on that alone; test this. Also: the Stanford corpus stays out of anything shown to firms.

### TQ3. How do we turn PDFs and web pages into text?
- Plain question: What software reads the contracts and court decisions and turns them into plain text, and where does it run?
- In plain words: Contracts and decisions come as web pages (HTML) or PDFs. Web pages are easy to read with ordinary code. PDFs, especially scans of paper (images of pages), need layout readers or OCR (optical character recognition, software that reads text from an image). Free open-source readers (Docling, Marker) run on our own machine; cloud readers (Azure, Amazon, Mistral) are cents per page but send the document to the vendor. Example: a 40-page scanned German decision is the hard case; a clean EDGAR HTML exhibit is not.
- Options:
  - A) Free readers on our machine, plus a cloud reader only for scanned pages in the demo (public documents only). Cost: low (cloud estimate: roughly US$75 to $500 for 50,000 pages). Risk: accuracy on German, French and Italian scans is unmeasured. Fits settled item 23 (vendor APIs only in the demo, firm's own environment in production).
  - B) All cloud. Speed: simplest and likely most accurate. Risk: cannot be used on real firm documents, so the production path would need rebuilding.
  - C) All local. Cost: free, and the same code later runs in a firm's environment. Risk: weaker on scans; Marker's free licence stops above US$5 million in funding or revenue, which a firm pilot may exceed (lane 01, unverified).
- Recommended default: A, because it is cheap now and keeps the local path that production needs.
- Why it is on the list: it is reversible but gates everything downstream, and settled item 23 requires the reading step to be swappable.
- Depends on: TQ1.
- Covers: lane 01; risk 8 (licence and terms drift).
- Drafter note: lane 01 suggests a 20-document test on German, French and Italian PDFs would settle the reader choice; the question could offer to run that test.

## Block B: extraction and labelling

### TQ4. How do we find clauses and their features?
- Plain question: How does the system find, for example, an efforts clause and read off its features (the efforts standard, what the liability cap is measured against, the carve-outs)?
- In plain words: A "feature" is a lawyer-readable property of a clause, such as "best efforts" versus "reasonable efforts", or whether the liability cap is a fixed sum or a multiple of fees. Settled item 8 says patterns are built from a clause type plus a few such features. Example: the model reads "Supplier shall use commercially reasonable efforts" and returns standard = "commercially reasonable", plus the exact quoted words. A taxonomy is our own list of clause types and allowed feature values; "a fixed answer format" means the model must pick from that list, or "other".
- Options:
  - A) Prompt a general language model with our taxonomy and a fixed answer format; test on a small hand-labelled set. Cost: low (estimate US$0.002 to $0.05 per contract, so roughly US$1 to $25 for 500 contracts). Risk: no benchmark exists for these features; a related benchmark showed an F1 (accuracy-like score) of about 0.64. Fits "models swappable".
  - B) Buy extraction (Zuva). Cost: reported about US$1.25 per document plus fees (unverified). Risk: fixed features, black box, not swappable, and private deployment unconfirmed.
  - C) Train a small model ourselves. Cost: GPU time is cheap, labelling is not: it needs hundreds to thousands of labels. Risk: competes with the 50 to 100 dispute labels for the same hours (settled item 12, no paid labelling).
- Recommended default: A, because it is cheap, fits the label budget and keeps models swappable.
- Why it is on the list: feature accuracy sets the quality of every pattern (settled item 8), and errors here multiply into later steps.
- Depends on: TQ3.
- Covers: lane 02; risk 3 (errors compound), risk 4.

### TQ5. How do we link a dispute to a clause?
- Plain question: How does the system decide which clause a given dispute was about?
- In plain words: No public dataset ties a dispute to the clause behind it. Courts, however, usually quote the clause they are applying. So the default treats the clause the court quotes as the clause in question. The model returns the exact quoted words; our own code then checks that those words really appear in the opinion, so the model cannot invent a quote. Example: an opinion quotes "Licensee shall use best efforts to market the Product"; the code searches the opinion for that string and rejects the link if it is not there.
- Options:
  - A) The court's quoted clause is the clause; the model returns a verbatim quote; our code verifies it. Cost: low and explainable. Risk: the quote may be partial, and this breaks when a Swiss decision in one language quotes a contract in another.
  - B) Search the whole contract for the best-matching clause. Cost: more build. Risk: needs the full contract, which opinions rarely reproduce (settled item 3's sample found none that did).
  - C) Lawyers link everything by hand. Cost: highest hours. Risk: strains the no-paid-labelling rule and the budget.
- Recommended default: A, because it avoids the contract-to-dispute join that no dataset supplies and is checkable by plain code.
- Why it is on the list: it defines what a "clause instance" is in the database and whether any link can be audited automatically.
- Depends on: TQ4.
- Covers: lane 03; risk 3, risk 4.

### TQ6. Who or what proposes the strongest evidence grade?
- Plain question: Who first marks a link as "tier 1" (a court finding that this clause caused or decided the dispute), the model or a fixed rule?
- In plain words: Only tier 1 links count toward headline figures (settled item 10), so wrongly promoting a weaker link to tier 1 is the worst mistake ("tier inflation"). Courts rarely say "this clause caused the dispute", so the rule is conservative. Example: a plain-code rule looks for court-holding phrasing such as "the court held that Section 8.2 was breached" plus a verified quote from TQ5; if both are present the code proposes tier 1, and the attorney confirms or rejects (settled item 11).
- Options:
  - A) A plain-code rule (court-holding phrasing plus verified quote) proposes tier 1; the lawyer confirms. Cost: hours to write. Risk: misses tier 1 links the wording does not signal, so fewer headline counts. Strength: inflation is checkable.
  - B) The model grades freely; the lawyer confirms. Cost: less rule-writing. Risk: people tend to accept the model's proposal (anchoring), and inflation is harder to catch.
  - C) The lawyer grades from scratch. Cost: most hours. Risk: no model help; strains the budget.
- Recommended default: A, because the product's core promise depends on never overstating evidence, and a rule can be tested.
- Why it is on the list: it protects the central claim, and a wrong default here is hard to see after the fact.
- Depends on: TQ5.
- Covers: lane 03; risk 2 (tier 1 yield too low), risk 7 (tier inflation).
- Drafter note: the outline's wording "say tier 1" collides with the item numbering; the question must say "tier 1 (court finding)" throughout.

### TQ7. How large is the audit sample?
- Plain question: How many of the model's proposed links do the second reviewer (Michael or the attorney) also label independently, to measure how often reviewers disagree?
- In plain words: Settled item 11 asks for a double-labelled audit of "10 to 20 percent". Applied to 50 to 100 disputes, that is only 5 to 20 disputes, too few to measure agreement reliably (lane 03's arithmetic, unsourced: at 30 items, a 90% observed agreement could be anywhere from about 74% to 97%). "Kappa" is a standard score for agreement between two reviewers, corrected for luck. The default reads the 10 to 20 percent as a share of proposed links (each dispute has several), double-labels the whole 20-dispute pilot, and keeps a third of the second reviews "blind", meaning the reviewer sees the opinion but not the model's proposal, to avoid simply agreeing with it.
- Options:
  - A) 10 to 20 percent of proposed links, plus the whole 20-dispute pilot double-labelled, plus a blind third. Cost: moderate extra hours, mostly in the pilot. Risk: links in one dispute are not independent, so precision is still worse than the count suggests. Fits settled item 11 and the no-paid-labelling rule (item 12).
  - B) Literally 10 to 20 percent of disputes. Cost: fewest hours. Risk: too few for a trustworthy agreement score.
  - C) Double-label everything. Cost: doubles labelling hours. Risk: may not fit two to three months with two part-time reviewers.
- Recommended default: A, because it keeps the settled "10 to 20 percent" in a form that can measure something.
- Why it is on the list: the audit decides whether any claim survives a sceptical partner.
- Depends on: TQ6; settled item 11.
- Covers: lane 03 (section 4), lane 11; risk 3.
- Challenges a settled decision: lightly. It reinterprets settled item 11's "10 to 20 percent" as a share of links rather than of disputes, and adds full double-labelling of the pilot.
- Red-team amendment (apply when asking): ask the three parts separately if Michael hesitates: (1) read the percentage at link level, (2) fully double-label the pilot, (3) keep a third of second reviews blind to the model.

### TQ8. What tool do we label in?
- Plain question: What do Michael and the attorney use to review and label links?
- In plain words: Labelling is where most of the hours go, and with no paid labelling the tool must be free or cheap. A spreadsheet works for a few dozen items but is awkward for reading a 30-page opinion in a cell. Argilla is a free review tool with confirm-or-reject forms and an overlap setting; Label Studio and Prodigy are other labelling tools. Example: for the 20-dispute pilot, one row per proposed link with dropdowns for grade and side lost, one column per reviewer.
- Options:
  - A) Shared spreadsheet for the 20-dispute pilot; then Argilla or a simple page of our own, chosen by what the pilot shows we need. Cost: free. Risk: Argilla's agreement metrics are unconfirmed (lane 03), and a spreadsheet is clumsy for long opinions.
  - B) Label Studio now. Cost: free Community edition lacks the overlap setting and reviewer assignment (double-labelling needs a workaround); the hosted tier is about US$99 to $149 a month (sources conflict).
  - C) Paid tool (Prodigy) now. Cost: about US$390 to $490 per seat (secondary source). Risk: needs a developer to write its recipes and is licensed per person; conflicts with no paid labelling.
- Recommended default: A, because the pilot tells us what fields we need before we commit to a tool.
- Why it is on the list: the tool shapes how fast labelling goes and whether blind review is possible.
- Depends on: TQ7.
- Covers: lane 03; risk 3.

### TQ9. How are German, French and Italian handled?
- Plain question: Do Swiss decisions stay in their original language, or get translated to English before the system reads them?
- In plain words: Settled item 8 says features must work across the Swiss slice's language or languages. Translating first could lose or distort legal wording (a Swiss term like "Treu und Glauben", roughly good faith, loses nuance), and the lawyer would no longer read the original. Modern models are probably multilingual enough, but this is unmeasured. Example: before any Swiss flag appears, hand-label about 30 clauses in each language and check how often the model agrees. Settled item 12 notes that who can read Swiss decisions was never confirmed.
- Options:
  - A) Keep original languages, no translation; hand-label about 30 clauses per language before any Swiss claim; ask who can read German, French and Italian. Cost: extra labelling hours (about 90 clauses if all three languages are used). Risk: if nobody on the team reads a language, that language cannot be checked.
  - B) Translate to English first. Cost: cheap and simple. Risk: translation errors enter every later step, and the reviewer checks a translation, not the court's words.
  - C) Use only English-language Swiss material. Cost: lowest. Risk: very thin data and a skewed slice.
- Recommended default: A, because a Swiss claim without a language test would be unsupported.
- Why it is on the list: Swiss reading capacity is unconfirmed (settled item 12), and TQ5's quote check breaks across languages.
- Depends on: TQ1, TQ4.
- Covers: lanes 01 and 02; risk 4 (Swiss slice).
- Drafter note: the answer to "who can read which language" may make A impossible for some languages; say that the first action is asking Michael and the attorney, before any model testing.

## Block C: scope and storage of the graph

### TQ10. How much of the "after signing" and "both sides" parts do we build for the demo?
- Plain question: Two earlier decisions add extra work: recording what happened after signing (settled item 17) and a view showing what each side might argue (item 16). Do we build all of that for the demo, or stage it?
- In plain words: For each court case we already record who the parties were, which side lost and which clause mattered. "After signing" events (a supplier's factory burns down, a market price collapses) need a second judgement per case: what actually happened between signing and the dispute. The "both sides" view shows the arguments each side made, using the court's own words. Example: in a supply dispute over "best efforts", the buyer's argument and the supplier's argument are both quoted from the opinion, not written by the model. Every extra field is more hours of Michael's and the attorney's labelling, inside a two-to-three-month budget.
- Options:
  - A) Staged. Record party roles and the losing side for every dispute from day one; record after-signing events only for the US disputes (not Swiss); build the both-sides view from quoted court reasoning only. Cost: moderate; keeps within budget. Risk: the Swiss slice lacks after-signing events. Fits items 16 and 17; item 17 itself named staging as the likely fallback.
  - B) Everything for every dispute in both slices. Cost: highest labelling load; risk of missing the budget or shipping thin labels.
  - C) Defer after-signing events and the both-sides view until after the demo. Cost: lowest; risk: contradicts items 16 and 17 as stated.
- Recommended default: A, because it keeps the settled features and fits the budget.
- Why it is on the list: the red team and the synthesis (conflict 9) found settled items 16 and 17 have no technical plan against the budget.
- Depends on: none. Settled: items 16, 17, 7.
- Covers: lanes 03, 05, 11; synthesis conflict 9.
- Challenges a settled decision: partly. It stages items 16 and 17 rather than delivering them in full; item 17 already expected this fallback.

### TQ11. What makes two clauses "the same pattern"?
- Plain question: Do we define a pattern by lawyer-readable features of the clause, or by how close the clause wordings look to a computer?
- In plain words: A "pattern" is a named group of similar wordings inside one clause type, so that a new clause can be matched to past disputes. An "embedding" turns text into a list of numbers so similar wording lands close together, and "clustering" groups those numbers automatically. The worry is that a small change can flip the legal meaning while barely moving the numbers: "reasonable efforts" versus "best efforts", or one added carve-out (an exception) to a liability cap. A feature-based pattern avoids this: for example, efforts standard = "best efforts" AND cap basis = "fees paid in the prior 12 months" AND carve-out for gross negligence. Lane 4 notes no study has measured this failure on contract clauses, so the default includes a small test (a 60-pair "meaning flip" set, written from real clauses) to find out.
- Options:
  - A. Pattern = taxonomy label plus extracted feature values; embeddings only suggest candidate look-alikes; run a two-day bake-off of embedders with a 60-pair trap set. Readable by a partner, stable when models change, same in any language once features are extracted. Cost: about two days plus about eight hours of labelling (lane 4 estimate); free credits can cover the vendor tests. Risk: only captures features someone thought of; unknown variants land in "other".
  - B. Embeddings and clusters define the patterns. Finds variants nobody listed, but groups can be unstable, can track topic or contract length instead of meaning, and are tied to one embedder (a model swap forces re-grouping).
  - C. Exact text only. Simple and checkable, but any wording difference makes a new "pattern", so counts stay too thin to matter.
- Recommended default: A, because it matches the settled hybrid wording unit and keeps pattern meaning in lawyer-readable features instead of in a model.
- Why it is on the list: It decides what is counted. If patterns shift silently, the over-representation figure shifts with them.
- Depends on: TQ4 (how features are extracted). Settled: hybrid wording unit (item 8).
- Covers: lane 04; risks 3 and 4 (Swiss languages are untested for embedders).

### TQ12. How hard do we wall off the made-up (synthetic) data?
- Plain question: How do we make sure invented demo data can never be counted as a real finding?
- In plain words: The settled plan includes a visibly tagged synthetic layer to show what the product looks like at scale. "Synthetic" means invented records. The danger is one fake dispute leaking into a real count: if a pretend T1 finding (a court-found cause) got counted, a headline number would be false. A strong guard is structural: invented rows live in a separate area of the database that the real-flag code has no permission to read. Lane 7 also suggests a canary test: add one fake T1 row and check the build fails if any headline count changes.
- Options:
  - A. Separate database area plus its own demo screen; a fourth grade value `SYNTHETIC` that headline code rejects; a test that breaks the build if a fake row moves a real number. Low cost (one extra area and role, plus a test). Strongest protection; the synthetic screen is separate, so real and fake never share a chart.
  - B. Same tables with an `is_synthetic` flag column. Cheaper, but one forgotten filter in one query leaks a fake row into a real count.
  - C. No synthetic layer. Removes the risk and the work, but drops what settled item 3 chose (showing scale), so the demo shows only the small real set.
- Recommended default: A, because it makes leakage impossible by design and costs little, while the tag in B alone depends on every future query remembering a filter.
- Why it is on the list: One leaked synthetic row would break the product's core promise that headline numbers come from real, graded findings only.
- Depends on: the builder decision to use one Postgres database (the separation uses Postgres permissions). Settled: tagged synthetic layer (item 3).
- Covers: lane 07 (and lane 05); risks 7 and 10.

## Block D: statistics and display

### TQ13. Which single "relative" number does the demo show?
- Plain question: When a flag says a clause wording shows up more among disputed contracts, which number do we use, and what do we call it?
- In plain words: Public data gives disputes but not how many ordinary contracts had the same clause and no dispute, so we cannot say how often a wording leads to a dispute ("relative risk"). What we can say is how much more common the wording is among disputed contracts than among a reference set of ordinary ones. That is lift, or the closely related odds ratio. For example: "this carve-out wording appears in 3 of 10 disputed contracts and in about 1 in 10 ordinary ones", worded "associated with", never "relative risk" (which would claim something the data cannot support). A small adjustment (adding half a case to empty cells) avoids absurd numbers when a count is zero.
- Options:
  - A. Lift (or odds ratio), disputed set versus the reference set, worded "associated with". Free, easy to say aloud, fits settled item 4 (descriptive plus one relative stat). Risk: the reference set (TQ2) is not the population that produced the disputes, so it can mislead.
  - B. Counts only, no ratio ("3 of 10 versus 1 in 10"). Safest wording, but leaves the lawyer to do the comparison and gives the product no single number.
  - C. An adjusted model that corrects for deal size, industry and the like. More defensible in principle, but with 50 to 100 disputes lane 6 says only two or three adjustments are possible, and it needs more builder skill.
- Recommended default: A, because it fits the data shape and the settled wording, and the mismatch risk is disclosed on screen.
- Why it is on the list: It is the one statistic on screen, and a wrong name for it (relative risk) would overclaim.
- Depends on: TQ2 (the reference set). Settled: item 4.
- Covers: lane 06; risks 1, 2 and 3.
- Red-team amendment (apply when asking): say outright that the Swiss demo is descriptive only (no Swiss reference set exists, see TQ2). The default is lift; offer odds ratio by name only if Michael asks.

### TQ14. How do we decide how much evidence is "enough" to show an alert?
- Plain question: What rule sets the evidence floor (the minimum evidence before a flag shows as a "pattern alert"), and when is it set?
- In plain words: The settled tiers are "pattern alert", "anecdote" (one documented dispute below the floor) and "no evidence". The floor is the line between the first two. If we pick it after seeing which results look good, we are tuning to the answer. Lane 6 suggests settling it by simulation first: make invented data with a known answer, and find how many T1 disputes (court-found causes) you need before the interval around the number reliably shows a real effect. The rule and its reasoning would be published, so a sceptical partner can see the line was not drawn to flatter the demo.
- Options:
  - A. Decide the floor by simulation before looking at real results, and publish the rule. A few days of work (lane 6 estimate); runs in minutes on a laptop. Defensible, but the simulation rests on assumptions, including how many T1 findings exist, which is unknown until after the pilot.
  - B. A round number such as 5 disputes. Instant and easy to explain, but arbitrary; it may be too low (false alerts) or too high (empty demo).
  - C. Set it by eye after seeing results. Looks best in the short run but is the one choice a critic can fairly call tuning to the answer.
- Recommended default: A, because it keeps the floor independent of the results.
- Why it is on the list: With court-found causes (tier 1) expected to be rare, the floor decides how many alerts the demo ever shows, and whether it looks empty.
- Depends on: TQ13 (the statistic being tested) and TQ7 (audit sample, which measures link errors the simulation includes). Settled: three tiers (item 19).
- Covers: lane 06; risks 2, 3 and 7.
- Red-team amendment (apply when asking): this challenges settled item 19 ("floors are set after real counts"). Reword option A: set the floor by simulation using placeholder error rates, freeze and publish the rule before the full gold set is scored, and re-run it once with the pilot error rates.

### TQ15. How do we show the uncertainty on screen?
- Plain question: What does a lawyer see first, and what sits behind a click?
- In plain words: A bare number invites too much trust, and a bare word ("likely") means different things to different readers. Lane 6 found research (mostly from medical and general-public studies, not lawyers) that people reason better with "x of y" counts (natural frequencies) than with percentages, and that showing a numeric range costs little trust. A first screen could read: "Pattern alert: seen in 6 of 14 disputed contracts versus about 8 of 100 ordinary ones." The tier word comes with its rule in plain words (for example "at least k court-found disputes and the range excludes no difference"). An interval (a range the true value is likely to sit in), the prior assumption and the sensitivity checks sit one click away in an audit panel.
- Options:
  - A. Tier word plus its rule, then "x of y" counts; interval and sensitivity on an audit click. Cheap (a day or two, lane 6 estimate); best-supported formats; fits settled item 19. Risk: tier words are still read differently by different people, which is why the rule is shown.
  - B. Interval first ("roughly 2 to 9 times as common"). Honest, but intervals are often misread, and on a thin real set the range will be very wide.
  - C. Tier word only. Cleanest screen, but hides the reasoning a partner needs to review.
- Recommended default: A, because it pairs a simple label with its rule and keeps the detail for those who want it.
- Why it is on the list: This is the screen a partner judges the product by; the settled aim is "honest about uncertainty".
- Depends on: TQ14.
- Covers: lane 06; risks 3 and 7.
- Drafter note: Settled item 4 (and the synthesis) say no intervals on real data in the demo, with intervals kept for the audit view. The default's "interval on an audit click" fits that only if the audit click is treated as the exception; the interview should confirm this is intended.
- Red-team amendment (apply when asking): the audit-click interval puts an interval on real data, which settled item 4 ruled out for the demo. Say so in the question and ask Michael to confirm the audit click as the one exception.

### TQ16. What do we show when one side has too few cases?
- Plain question: When the user picks their side and that side has too few cases to clear the floor, what do we show?
- In plain words: Settled item 16 makes flags side-aware: a lawyer for the supplier sees disputes where the supplier lost. Splitting by side cuts the counts, so a pattern that clears the floor overall may not for one side. For example, 7 disputes in total, but only 2 where the buyer lost: showing "2 of 2" for buyers would be a thin, shaky figure. The default is to show the "either side" figure (all 7), clearly labelled as covering both sides, rather than the thin side figure.
- Options:
  - A. Show the "either side" figure, labelled as such, when a side is below the floor. No extra build; honest, and keeps a number on screen. Risk: a reader skims the label and takes it as their side's figure.
  - B. Show the anecdote only (the individual cases, no number). Most cautious, but the flag looks empty more often.
  - C. Show the thin side figure with a warning. Most specific to the user, but warnings are often ignored and thin figures swing widely.
- Recommended default: A, because it never shows a thin number as if it were solid.
- Why it is on the list: Side-awareness (settled item 16) shrinks counts further, so this rule decides what most flags actually look like.
- Depends on: TQ14.
- Covers: lane 06 (conflict 6); risk 2.
- Red-team amendment (apply when asking): the "either side" figure must never carry the "pattern alert" wording; label it as a different figure.

## Block E: models and hosting

### TQ17. Which AI models does the demo use?
- Plain question: Which vendor models read the contracts and propose links in the demo, and how do we keep them swappable?
- In plain words: The demo reads public documents with AI models sold by vendors (Anthropic, OpenAI, Google and others), and settled item 23 allows vendor APIs with zero retention (vendor deletes inputs rather than keeping them) for this. Cost is small: lane 8 estimates about $20 to $70 for 5,000 contracts on a cheap model per pass and about $400 on a mid-tier model, so cost should not drive the choice. Terms differ by vendor, though: "zero retention" is never total (Anthropic still keeps safety-check results; Google may log for abuse monitoring; OpenAI needs approval), and a swap can quietly change the privacy position. So the default writes each model's data terms next to its name in one config file. Vendors retire models on 60 days to 6 months notice (Anthropic 60 days; OpenAI 6 months for general models, less for previews), so a re-runnable test is also needed.
- Options:
  - A. One cheap and one mid-tier model from one vendor family for extraction and linking, a second vendor as a swap test, data terms recorded beside each model name; public documents only. Roughly $20 to $400 per pass (estimate). Shows swappability for real. Risk: more setup than one vendor.
  - B. One vendor only. Simplest, but untested swappability and exposed to one vendor's retirement dates.
  - C. Open-weight models only (you run them). Best for the later firm-tenancy route, but lane 8 reports the best open model scored 0.54 versus 0.64 for a mid-tier vendor model on one contract benchmark, so the demo would look weaker.
- Recommended default: A, because cost is negligible and it proves swappability while the documents are still public.
- Why it is on the list: It sets the demo's accuracy and records the privacy terms that production later has to meet.
- Depends on: TQ4 and TQ5. Settled: item 23 (vendor API with zero retention in demo; own tenancy in production).
- Covers: lane 08; risks 3, 8 and 10.
- Drafter note: Lane 8 says the model that grades links should come from a different family than the one that proposed them; A's second vendor can serve that purpose too.
- Red-team amendment (apply when asking): the model that grades a link should come from a different vendor family than the one that proposed it.

### TQ18. What do we promise firms about where the AI runs?
- Plain question: Do we promise firms a specific hosting arrangement now, or keep it open and decide firm by firm?
- In plain words: Production runs in the firm's own cloud account ("tenancy"), but there are several ways to do that: open-weight models (free-to-download models the firm runs itself), a hyperscaler's regional service such as Azure or AWS in Zurich, or a Swiss provider. Lane 8 found the strongest models may reach Switzerland only through EU routing, and the bigger Swiss issue is lawyers' professional secrecy (Art. 321 of the Swiss Criminal Code, a lawyer must confirm), not data-protection law. A promise of "Swiss-only" now might be unkeepable with good models; a promise of "always open weights" locks in lower accuracy (see TQ17). The default builds the software in swappable containers (self-contained packages that run in any environment) and decides per firm.
- Options:
  - A. Containers and swappable models; decide per firm (own tenancy with open weights, or a cloud region); no promise about Switzerland yet. No up-front cost and no promise that can be broken. Risk: a Swiss firm may want a firm answer before piloting.
  - B. Promise firm tenancy with open weights always. Strongest privacy story, but accuracy is lower and the firm (or we) must run servers on a rented GPU (cost not sourced).
  - C. Promise Swiss-only hosting. A clear message for Swiss firms, but lane 8 could not confirm that current top models are available in Swiss-only form, so it may not be deliverable.
- Recommended default: A, because it commits to nothing lane 8 could not confirm, and keeps every route open.
- Why it is on the list: It is the production half of settled item 23, and it feeds the tenancy-versus-pooling choice in TQ19.
- Depends on: TQ17.
- Covers: lane 08 (and lane 09 for tenancy); risks 4, 5 and 8.

## Block F: privacy and permissions

### TQ19. Does each firm get its own separate system, or do all firms share one?
- Plain question: should the first real firm's data sit in that firm's own separate system (with only coarse totals ever copied out to a shared pool later), or should we build one shared system for many firms from the start?
- In plain words: "Tenancy" means whose computers and accounts a system lives in. In "own tenancy", the firm gets its own private copy of Quantify, in its own cloud account, and nobody else's data touches it. "Pooling" means combining several firms' results so the statistics have more cases behind them. These two ideas pull against each other: if every firm is walled off, nothing can be combined; if everything is in one shared system, the walls are only software rules. The default is the middle path. The demo is one shared system because it holds only public documents. A real firm gets its own copy, and that copy can later send out only counts that are big enough to be safe (a "thresholded" count is one hidden unless enough cases stand behind it) into a separate shared store. Pooling stays switched off until the legal question is answered.
- Options:
  - A) Demo is one shared system on public data; pooling off by default; each pilot firm gets its own deployment that can later export only thresholded counts to a separate pooled store. Cost and speed: no extra work for the demo; per-firm copies cost more to run at pilot time. Risk: lowest, since a bug cannot leak one firm's data to another. Fits "production in the firm's own tenancy" (item 23) and keeps pooling (item 22) possible later.
  - B) One shared multi-firm system from the start, with software rules keeping firms apart. Cost and speed: cheapest and quickest; pooling is easy. Risk: one mistake in one rule can show a firm another firm's data (lane 9); contradicts "production in the firm's own tenancy" unless firms agree to a vendor-hosted system.
  - C) Never pool; every firm stays alone. Cost and speed: simplest. Risk: lowest privacy risk, but statistics stay thin and it abandons item 22 outright.
- Recommended default: A, because it is the only option that honours both of your settled positions (own tenancy and pooling), and pooling being off by default means the unresolved legal basis (item 20) blocks nothing.
- Why it is on the list: the synthesis calls this the biggest unresolved tension in the design (lane 9, risk 5). Choosing it fixes the model-hosting route, the pooling design and the security-review path.
- Depends on: TQ18 (what we promise firms about where models run).
- Covers: lane 09 (multi-tenant options D1 to D4); lane 10 (options 7, 8); lane 05; synthesis conflict 1; risk 5.
- Challenges a settled decision: yes, item 22 (you chose full pooling). The default does not reject pooling. It orders the work: pooling is designed in but off at first, and the first real firm gets its own copy, so statistics will not combine across firms until a pooled store exists and the legal basis for cross-client use (item 20, deferred) is settled. If you want pooling to work from the first pilot, choose B and accept that firms will have to accept a vendor-hosted system.
- Red-team amendment (apply when asking): ask this as tenancy only; ask pooling timing and export design inside TQ21 if Michael wants it. Say how many separate firm systems one part-time builder can realistically run (unstated; assume one or two).

### TQ20. How many cases must stand behind a number before an outsider may see it?
- Plain question: what is the smallest group of disputes that can stand behind a displayed figure, for a viewer who has not been given permission to see the underlying matters?
- In plain words: item 21 settled that permitted lawyers see full detail and everyone else sees an anonymised view with a "minimum group size". That is the smallest number of cases a figure may rest on before it is shown (for example, "hidden unless at least 5 disputes"). The reason: "6 disputes over this clause type, 5 of them lost" could point to one identifiable client if the group is tiny. There is also a trick called a "differencing attack": if the system shows "disputes in 2020 to 2024: 12" and "disputes in 2020 to 2023: 11", subtracting the two reveals the single 2024 matter, even though neither figure was small on its own. So the minimum has to apply to every combination of filters, not just each number alone. No regulator or ethics body we found sets a number (lane 10, open fact 1).
- Options:
  - A) A provisional number chosen with your attorney's or a privacy counsel's input; click-through to individual disputes hidden for non-permitted viewers; tested against differencing attacks. Cost and speed: a few days of design and a test; the number can be changed later. Risk: low, as long as the number is written down with its rationale. Rare clause variants will show as "anecdote" or not at all (lane 10).
  - B) No minimum. Cost and speed: none. Risk: highest; one-off matters could be identified, and it breaks the settled rule that the anonymised view must resist re-identification (item 21).
  - C) A large minimum (for example 20). Cost and speed: same effort as A. Risk: safest for privacy, but most of what the product exists to show (thin, specific patterns) would disappear.
- Recommended default: A, because no authority supplies the number, so a provisional, explained choice that counsel reviews is honest and cheap to change.
- Why it is on the list: lane 10 ranks "what minimum group size counsel would accept" as its top open fact, and it sets the evidence floor of the whole pooled view. Not needed for the demo, which shows public disputes in full (item 21), but the data model must carry it.
- Depends on: TQ19.
- Covers: lane 10 (options 8, 16; conflicts 1, 2); lane 09 (permission and anonymised-view sketch); risk 6.
- Red-team amendment (apply when asking): propose a number: the lane 15 anchor is at least 5 distinct firms (not 5 disputes) contributing, or 11 as the most conservative public figure; ask for a number per jurisdiction because Swiss and US duties may differ (settled item 20); say which drill-down is hidden for non-permitted viewers.

### TQ21. What exactly may leave a firm and be pooled with other firms?
- Plain question: when firms' results are pooled, may we combine only coded labels, labels plus anonymised text, or only bare totals?
- In plain words: a "structured label" is a coded tag instead of words, such as clause type, a feature (for example "best efforts" versus "reasonable efforts"), evidence grade, each party's role, which side lost, and a deal-size band. Pooling labels means no contract text and no "embeddings" ever leave the firm. An embedding is a list of numbers that represents a passage's meaning; researchers have recovered most of the original wording from them (lane 10), so we treat an embedding of a client clause as client text. Labels can still identify a matter in combination (a rare sector plus a deal-size band plus a year), which is why TQ20's minimum applies here.
- Options:
  - A) Structured labels only (clause type, features, grade, party role, side lost, deal-size band); never text or embeddings. Cost and speed: no extra build; it is just data design. Risk: moderate; labels can act as identifiers in small groups, so TQ20's minimum is the safeguard. Loses some detail.
  - B) Labels plus anonymised text. Cost and speed: needs a redaction step that works across English, German, French and Italian; reviewer hours (lane 10 estimate: moderate at pilot). Risk: highest; tools miss indirect identifiers, and confidentiality duties apply whatever the source (lane 10, option 7 note), with no authority blessing anonymised cross-client use.
  - C) Aggregate counts only (for example, total disputes per clause type). Cost and speed: easiest. Risk: lowest, but you could not show pattern-level or side-aware flags, which are the product.
- Recommended default: A, because it keeps text out of the pool entirely and matches the settled wording unit (a clause type plus lawyer-readable features), so most redaction work leaves the pooling path.
- Why it is on the list: it decides how much the pooled store can hold and so how much privacy risk the pooled layer carries. Lane 10's reasoning: the cheapest technique that keeps the pool to coarse labels gives the biggest risk reduction per hour.
- Depends on: TQ19, TQ20.
- Covers: lane 10 (options 7, 15, 5; conflicts 4, 5); lane 04 (patterns as labels); lane 05; risk 6.
- Red-team amendment (apply when asking): add that the model and extractor version is a pooled label (firms using different models makes features not comparable), that pooled cells are computed on a fixed grid with a query limit so repeated exports cannot be subtracted, and that contracts or disputes two firms both hold are counted once.

## Block G: application and delivery

### TQ22. What do we build the demo web page with, and who builds it?
- Plain question: do we build the demo as a small proper web service that a later Word add-in can reuse, as a quick throwaway page, or pay a developer?
- In plain words: you settled (item 15) that the demo is a web page now and a Word add-in later. An "API" is a back-end service with set web addresses that other programs call; here it holds the flag logic. If the logic sits behind an API, the web page and a later Word add-in are two thin screens calling the same thing. "Streamlit" is a tool that turns a Python script into a quick web page: fast, but it makes a page, not an API, so a Word add-in would need a rebuild. "FastAPI" is a Python tool for building the API itself. "Hosting" means the rented computer it runs on.
- Options:
  - A) A small Python API (FastAPI) plus a thin page that a Word add-in can reuse; host on a cheap container service; you plus AI build it. Cost and speed: hosting roughly $10 to $15 a month on Fly.io or Render (lane 9 list prices); the builder has to learn two pieces, which AI help makes feasible (lane 9). Risk: builder time. Fits item 15 and keeps models swappable.
  - B) A Streamlit-style quick page, rebuilt later. Cost and speed: free to build, fastest. Risk: a rebuild before the Word add-in; side-aware views, login and the audit log are awkward in it (lane 9).
  - C) Hire a developer. Cost and speed: not priced in the lane files; the settled budget is one part-time builder plus AI. Risk: spending and handing over the design.
- Recommended default: A, because the API is the product and keeping it behind a clean interface is what item 15 asks for.
- Why it is on the list: it is the app-layer choice every later screen (flags, permissions, audit log) is built on.
- Depends on: the builder decision on the database.
- Covers: lane 09 (options A1 to A9, hosting H1 to H4); lane 12; risk 9. Settled item 15.

### TQ23. Who can open the demo?
- Plain question: do we limit the demo to invited people, put it on an open public site, or run it only on your laptop in meetings?
- In plain words: the demo uses only public documents, so there is no client confidentiality issue, but two things still matter. One part of the data (the Stanford contracts corpus) is licensed for non-commercial use only, so a public, commercial-looking site would be shaky (lane 9 suggests access-limiting and labelling it). Second, an "audit log" is an append-only record of who looked at what and which model produced it. It is cheap to add now and painful to add later (lane 9). "Invite-only" means each person's email is on an approved list and logs in with a one-time emailed link.
- Options:
  - A) Invite-only link, a visible banner ("public documents only; Stanford-derived items non-commercial"), audit log from day one. Cost and speed: free login (lane 9, magic-link option) and a small amount of build time. Risk: low; limits who can see the Stanford-derived items.
  - B) Open public site. Cost and speed: no login to build. Risk: the licence limit on Stanford material, no record of who saw what, and an unfinished prototype becomes public.
  - C) Run only in meetings on a laptop. Cost and speed: nothing to host. Risk: lowest exposure, but nobody can try it afterwards, and a live failure is more visible (lane 11 suggests cached fallbacks either way).
- Recommended default: A, because it is nearly free and answers the licence point.
- Why it is on the list: it sets how widely a demo built on partly non-commercial material may circulate, and starts the audit trail a firm's security team will ask about.
- Depends on: TQ22.
- Covers: lane 09 (auth C6, audit sketch); lane 12 (licences); lane 01; risk 8.
- Red-team amendment (apply when asking): the demo accepts pasted clauses and uploads (settled items 14, 15). Do not say "no confidentiality issue". Default: the page warns and refuses non-public text in the demo, and the audit log never stores input text. Drop the Stanford wording if TQ2 keeps Stanford out.

### TQ24. How accurate must the demo be before it shows a flag?
- Plain question: what accuracy bars must the demo meet before we let it show a flag, and what should it do when it cannot tell?
- In plain words: the demo's worst failure would be a flag that looks sourced but is not, or a system error that reads as "no evidence", which could look like "safe". "Tier inflation" means a weaker link (say, only a party's pleading) wrongly graded as a court finding, so headline counts, which use court findings only, would be overstated. The defaults are the lane author's proposals, not sourced standards. The "locked set" is a group of lawyer-checked disputes nobody tunes the system against. Counts are shown with "intervals", ranges within which the true value plausibly sits; with 50 to 100 disputes these are wide (lane 11: 40 of 50 correct is about 67 to 89 percent, estimate). A "could not assess" state is a fourth outcome that tells the user the system failed to run, never "no evidence".
- Options:
  - A) Proposals: zero tier inflation on the locked set; counts reported with intervals; a "could not assess" state distinct from "no evidence"; canned examples as a demo-day fallback. Cost and speed: a few days of scripts (lane 11); the fallback is labelled "replay of a saved run". Risk: low.
  - B) Stricter bars, for example accuracy minimums per stage. Cost and speed: more labelling time, and a 50 to 100 item set cannot reliably tell an 85 from an 80 percent method (lane 11 arithmetic). Risk: may block the demo for noise.
  - C) Show everything, labelled "prototype". Cost and speed: fastest. Risk: a wrong flag in front of a sceptical partner; weakens the "never claim safety from absence of evidence" rule (item 19).
- Recommended default: A, because it targets the one failure that would break the product's promise, and the fallback means no silent wrong answers on demo day.
- Why it is on the list: lane 11 stresses that the strongest published criticism of legal AI is answers that look sourced but are not supported by the source, so a bar is needed before showing anything to a sceptic.
- Depends on: TQ7 (the audit sample), TQ14 (how the evidence floor is set).
- Covers: lane 11 (sections 4 to 9); lane 03; lane 06; risks 3, 7, 10.
- Red-team amendment (apply when asking): replace "zero tier inflation" with a stated upper bound (zero errors in 30 items only bounds the true rate near 10 percent) plus a rule that any observed inflation blocks release; add numeric bars for extraction and linking (lane 11 proposals, unsourced).

## Block H: security paperwork and buying

### TQ25. What security paperwork and sign-in do we prepare for the first pilot?
- Plain question: When a firm's IT department asks "is this safe?", what do we have ready, and how do pilot users log in?
- In plain words: Firms send a security questionnaire (common ones are called CAIQ or SIG) and sometimes ask for a SOC 2 report, which is an independent auditor's certificate that your security habits work. SOC 2 is expensive (lane 09 estimates $15,000 to $40,000 in the first year, unverified). A "subprocessor list" is the list of every outside company that touches the data, such as the AI vendor and the web host. "Single sign-on" lets lawyers log in with their firm's own Microsoft account instead of a new password. Example: a firm's IT asks which companies see their text; the answer is a one-page list.
- Options:
  - A) Prepare a pre-filled standard questionnaire, a one-page security overview and a subprocessor list now; use the firm's Microsoft sign-in with a second step (multi-factor) for pilots; defer SOC 2 until a paying pilot asks; buy nothing else for the demo (a bought extraction service stays a fallback only if our own misses the bar in TQ4). Cost: a few days of work. Risk: a cautious firm may want more earlier.
  - B) Start SOC 2 now. Cost: tens of thousands of dollars and months, before any customer asks. Risk: money spent too early.
  - C) Do nothing until a firm asks. Cost: zero. Risk: slows the first pilot; the red team flagged it as a likely blocker.
- Recommended default: A, because it is cheap and answers the questions firms ask first.
- Why it is on the list: the red team found no question covered security review, and every vendor and hosting choice feeds the subprocessor list.
- Depends on: TQ19, TQ22.
- Covers: lane 09, lane 12; synthesis risks 5, 8.

## Settled by the product interview (do not re-ask)

Two demos; web page first, Word add-in later; API behind flags; wording unit hybrid; governing law as covariate; T1/T2/T3 tiers and T1-only headlines; model proposes, one lawyer confirms; no dollars; three evidence tiers; side-aware; vendor APIs with zero retention in demo and own tenancy in production; permission system later; pooling is target; two to three months; no paid labelling.

## Builder decisions (not asked; Michael may veto)
- Database: one ordinary Postgres database with permissions built in (lane 05); a graph database only if queries become awkward.
- Web stack and hosting: a small Python API plus a thin page on a cheap container host, built by Michael with AI help (lane 09); a quick Streamlit-style page is a fallback that would need a rebuild for the Word add-in.
- Buying: nothing bought for the demo (TQ25); a bought extraction service is only a fallback if TQ4 misses its bar.
