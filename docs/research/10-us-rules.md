# 10 - US rules: summary and reading guide

Access date 2026-12-01. Not legal advice. This file summarises three detail files; check them for quotes, URLs and the full unverified lists. Companion to `09-swiss-rules.md` and `08-ethics-rules-primary.md`.

- `10-us-aba-primary.md`: ABA Model Rules 1.6, 1.8(b), 1.9(c), 5.3 and ABA Opinions 512, 498, 479. americanbar.org returned 403 throughout, so rule text is Minnesota's copy and ABA opinions were read from third-party copies.
- `10-us-state-ai-opinions.md`: Texas 705, Florida 24-1, North Carolina 2024 FEO 1 and D.C. 388 verified from the pages; California, Pennsylvania, New York and others secondary only.
- `10-us-data-and-upl.md`: copyright in opinions and contracts, EDGAR redactions, unauthorized practice of law, advertising claims, privacy, defamation.

## Answers to the two open questions

1. Anonymised or aggregated cross-client use: still unsettled in the US, but the gap is more favourable than Canada or Switzerland.
   - ABA 1.8(b) and 1.9(c) bar use only "to the disadvantage" of the client, and 1.8(b) comment [5] says benefit-only use is not prohibited. That is a drafting gap, not a safe harbour, and the comment's example is published know-how, not a client's own confidential terms.
   - Rule 1.6 (reveal) is a separate, wider duty, and no text read says whether showing client B a pattern derived from client A's contracts is a "reveal". No ABA text defines or excludes anonymised data.
   - No state opinion found addresses clause libraries, precedent banks, pooling or benchmarking. D.C. 388 says anonymisation is no safe harbour. Absence in a capped search is not proof none exists.
2. Vendor AI: the US position is clearer than the Swiss one and points to consent plus vendor diligence.
   - ABA Opinion 512 (read in full): informed consent before inputting client information into a self-learning tool, even a firm-internal one; boilerplate is not enough; vendor review under Rule 5.3 including whether the vendor retains or trains on inputs. It never uses the words anonymise or aggregate.
   - States vary: Florida requires informed consent before confidential information goes to a third-party tool; Texas says consider it; North Carolina requires advance consent when substantive work is delegated.
   - No text says zero-retention or no-training vendor terms alone remove the consent duty. The demo's plan (zero retention plus client consent) matches the cautious reading.

## Correction to file 08

Informed consent sits in ABA Rule 1.6(a) ("unless the client gives informed consent"), not in 1.6(b)(1) as file 08's synthesis implied. ABA 1.8(b) is now read (Minnesota copy). ABA Opinion 512 is now read in full, so it is no longer secondary-only.

## Data and product consequences for the US demo

(Inference from the data file unless a row number is cited there.)

- Opinion text is low risk; never ingest vendor headnotes or annotations. Thomson Reuters v. Ross (Third Circuit affirmed 2026-09-29, interlocutory, en banc request expected; secondary sources only) makes that the live exposure.
- Keep quoted clause text short and linked to the filing. Fair use for EDGAR exhibit text is unverified.
- Redacted EDGAR exhibits show brackets, so a missing term is not an absent clause; show a redaction flag.
- Stanford MCC (non-commercial) matters more than any case here; keep public-facing output on EDGAR and CC BY data.
- Unauthorized practice of law: a tool for supervised lawyers is low risk; avoid "sign / do not sign" or "unenforceable" outputs and any consumer version. A clear "not a substitute for an attorney" notice is a cheap step.
- Do not call outputs "predictive" or "accurate" without tested evidence; show base rates with sample size, source and date range.
- Names: fair report privilege supports restating a court record, not a model's claim that clause A caused dispute B. Use "linked to" or "alleged", show the evidence grade, and keep entity-level nodes with minimal individual names. Offer a correction route.
- The California business-to-business privacy exemption expired in 2023; do not rely on it.

## Still unverified (top items)

- The ABA's own rule pages; Opinions 477R and 08-451 in their own text.
- Fair use for EDGAR exhibit text; the Ross outcome after any en banc request; sealing rules.
- California 2026 guidance, Pennsylvania 2024-200, New York opinions (secondary only).
- Heppner (S.D.N.Y., February 2026) on privilege for AI-tool input: secondary only.
- Texas UPL statute text; Utah and Florida sandbox status; state advertising rules on AI accuracy claims.
