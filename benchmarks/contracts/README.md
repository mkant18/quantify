# Contract benchmark

**Paused work-in-progress checkpoint:** 1,245 canonical records; 315 tuning records remain. A known Delaware section8106(c) applicability correction and targeted gold repairs are pending. This is not a released or fully accepted benchmark. See [task-state.md](../../task-state.md).

Synthetic English-language B2B supply, services, and licensing scenarios under selected New York or Delaware law. Cases test explicit contract-text defects, departures from a supplied negotiation brief, and narrow statutory effectiveness questions. Labels are model-reviewed benchmark judgments. They do not carry lawyer certification.

The target tuning set has 1,000 faulty, 150 clean, and 100 insufficient-context cases. The holdout contains 250 faulty, 36 clean, and 24 insufficient-context cases. The manifest counts reflect canonical checkpoint records; pending corrections prevent final acceptance. Related variants share a scenario ID within a single split. Each split can test the same rules using independently conceived scenarios. Use the manifest's split-specific shard lists to load only the requested split. The manifest records SHA-256 hashes of all frozen holdout shards. Keep holdout texts, gold and review records out of the tuning run.

The model-visible fields are text, client_side, brief, jurisdiction, and facts. Canonicalize those fields as UTF-8 JSON with sorted keys, compact separators, and unescaped Unicode before SHA-256 hashing. Treat each blank-line-separated paragraph as a clause, in order from c1. Evidence offsets count characters with a zero-based start and an exclusive end in the full text. The gold contains focal reviewed decisions, and an omitted decision supplies no gold label for that clause and rule.

The sole substantive reviewer assigns labels from the input and rule registry before comparing author labels. Reviews record the independent verdict and the reason. Cases returned for revision must be reviewed again. A machine check of matching IDs, hashes, offsets, counts or other structure does not constitute substantive review.

The legal cases cover four source-catalogued Article 2 rules under New York and Delaware law. They address merchantability disclaimers (§ 2-316), liquidated damages (§ 2-718), express remedy exclusivity (§ 2-719), and contractual periods for filing suit (§ 2-725). Each legal case stipulates a domestic sale of goods and identifies the governing jurisdiction and benchmark date. The authority registry links official statutory texts and records the material predicates and exceptions. Each legal label is a source-checked synthetic judgment about the targeted clause's legal effect. The services and licensing scenarios assess drafting defects and alignment with negotiation briefs.


Representative tuning cases:

- Misleading heading, A-h08T-021. A support-only caption precedes operative permission to use identifiable customer data for model training.
- Exception and negation, A-h07T-034. An as-is receipt covers visible finish only. A separate signed rider governs internal-fatigue claims and omits merchantability.
- Cross-reference, B-t08F-011. A contemporaneously signed product schedule expressly overrides the master agreement's filing period for the specific sensor defect.
- Interacting defects, A-3016. A minority nonvoting stake triggers an exit right that also omits the agreed competitor requirement and shortens notice.
- Repaired pair, A-h07T-039 and A-h07T-043. The same facts and brief isolate the warranty clock's change from carrier pickup to commissioning.
