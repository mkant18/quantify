# Prep summary: the technical interview, on one page

Written 2026-12-01. Product decisions are settled (`docs/grill-me/answers.md`). This interview settles how the demo gets built. Sources: `docs/technical/00-synthesis.md` and 12 lane files, three follow-up research files (13 to 15), and an independent red team (`red-team.md`). Most prices, licences and accuracy figures are search-summary level or estimates.

## The 10 most consequential questions (in `ask-first.md`)
1. **TQ1, Swiss material.** No public Swiss contract collection exists, so the Swiss demo can only use what court decisions quote. Challenges settled item 2.
2. **TQ2 and TQ13, the comparison set and the one statistic.** The demo's only relative number compares litigated clauses to EDGAR clauses, which are different populations. Biggest risk to honesty.
3. **TQ5 and TQ6, linking and grading.** Treat the court's quoted clause as the clause and require a verified quote. Cheap and checkable, but breaks across languages.
4. **TQ7 and TQ24, audit size and accuracy bars.** 10 to 20 percent of 50 to 100 disputes is too few for a trustworthy agreement number; bars must be bounds, not "zero errors".
5. **TQ14, the evidence floor.** Decides how many alerts ever appear; the first-draft default clashed with settled item 19.
6. **TQ19, own system per firm versus shared.** Own tenancy and pooling pull opposite ways; challenges settled item 22 in ordering.
7. **TQ20 and TQ21, minimum group size and what pools.** No authority gives a number for law-firm data (published figures run 3 to 11); pool labels only, never text.
8. **TQ23, who can open the demo.** The demo takes pasted text, so client confidentiality is a real issue even in the demo.
9. **TQ4 and TQ9, feature extraction and Swiss languages.** No benchmark exists for efforts standards, cap basis or German, French and Italian contracts; a small hand-labelled test is needed first.
10. **TQ10, how much after-signing and both-sides work.** Settled items 16 and 17 add the most labelling hours.

## Top risks (from the synthesis)
Reference-set mismatch; too few court-found causes so the demo looks empty; compounding errors across extraction, linking, grading and the statistic; no verified Swiss data path; own-tenancy versus pooling contradiction; re-identification at display time; tier inflation or "no evidence" read as "safe"; licence and terms drift; builder capacity; leakage and model memory flattering the demo.

## Which choices lock in the most
Tenancy (TQ19) locks hosting, pooling, security paperwork. The wording unit (settled) locks the extraction schema (TQ4). The linking method (TQ5) locks the clause definition and the Swiss language problem. The statistic (TQ13) locks the reference set (TQ2) and denominator fields. The database (builder decision: Postgres) locks permissions and the synthetic wall.

## What research already settled
Swiss reuse terms are unclear but the text is likely unprotected (file 13); vendor zero-retention status for public demo documents is mapped (file 14); published minimum group sizes run 3 to 11 (file 15). Open facts are in `answerable-by-research.md`.

## Format
25 questions in eight blocks, about 75 to 90 minutes, split after Block D if wanted. Each question has a plain-words gloss, an example, options with what they mean for cost, speed, risk and the settled decisions, and a recommended default. See `interview-script.md`.
