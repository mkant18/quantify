# Grill-me read-only check report

Checked 2026-12-01 (rerun after ask-first.md grew to 25 items). No file was edited except this report. No agents spawned.

## Check 1: Files exist and git scope

**PASS**

- Expected files all present: `question-bank.md`, `ask-first.md`, `answerable-by-research.md`, `interview-script.md`, `red-team.md`, `00-prep-summary.md`, and `domains/01-users.md` to `domains/11-jurisdiction-practice.md`.
- `git status --porcelain` shows `?? docs/grill-me/` (in scope) and `?? docs/research/` (expected, written by the parallel research session, noted only).

## Check 2: ask-first does not re-ask settled decisions

**PASS**

- Overview section 7 has seven decisions. Items that touch them carry explicit notes: item 3 (decision 2, public data), item 4 (decision 4, "in part"), item 17 (decision 3), item 20 (decision 7), item 21 (decision 3, display-time anonymization).
- Item 24 ("Challenges the overview's framing") and item 14 ("softly challenges workstream F") are not settled decisions and need no note.

## Check 3: Options and defaults

**PASS (0 missing)**

- All 25 items have `- Options:` with at least A and B, and all 25 have `- Recommended default:`.

## Check 4: Dependencies in order

**PASS (0 forward dependencies)**

- Every `- Depends on:` id that is an ask-first item maps to an earlier item number. Examples: item 9 on Q4.1 (8) and Q11.1 (5); item 12 on QR.4 (11) and Q2.14 (7); item 16 on Q5.1 (10) and Q5.8 (12); item 24 on Q2.1 (1) and QR.5 (20); item 25 on QR.10 (4) and QR.8 (24).
- Research-task references (tasks 1, 2, 3) are fine.

## Check 5: Ids resolve, research tasks, interview script

**PASS (0 unresolved)**

- All 24 id-bearing headings resolve in `question-bank.md`. Full entries: Q2.1, Q11.2, Q11.1, Q2.4, Q2.14, Q4.1, Q11.5, Q5.1, Q5.8, Q1.1, Q1.2, Q9.1, Q1.10, QR.2, Q7.8.
- Merged stubs, each target present as a heading: QR.7 into Q2.3, QR.10 into Q7.12, QR.4 into Q5.2, QR.5 into Q8.7, QR.6 into Q8.5, QR.8 into Q10.1, QR.12 into Q6.1, QR.1 into Q7.5, Q8.9 into Q10.2.
- Research tasks 1, 2 and 3 exist as `### 1.`, `### 2.`, `### 3.` in `answerable-by-research.md`.
- `interview-script.md` says 25 questions and its block map reads "E = 20 to 25".

## Check 6: Sources

**FAIL (2 locations, one minor issue)**

- Domain files: all 145 `- Evidence:` bullets across `domains/*.md` contain a URL, "unsourced" or "none". Pass.
- `red-team.md`: six `- Evidence:` headers have no inline text, but their indented sub-bullets all contain URLs. Pass under the stated rule.
- Numeric claims:
  - `ask-first.md` item 4 and `00-prep-summary.md` (line 25) quote the "8% (4% to 14%)" figure as "the section 5" example. The figure does exist in `docs/00-project-overview.md` section 5 (line 35, labelled "about 8%; roughly 4% to 14% at 95% confidence"), but neither file names that file. Fix: write "`docs/00-project-overview.md` section 5" at both places.
  - "about 550 contracts per wording" (ask-first item 22) is attributed to the red team and labelled unsourced in `red-team.md`. Pass.
  - "about $5.5k" and "about 20 disputes" (item 12) are attributed to `docs/research/00-synthesis.md`. Pass.
  - "10 to 20% audit sample" (item 11) is labelled an unsourced estimate. Pass.
  - "50 to 100 disputes" (item 12) is a sizing proposal, not a world claim. Not flagged.
  - "at least 3 disputes and 30 contracts" (item 19) is an example threshold. Not flagged.

## Total unresolved issues: 1

- Check 6: the "8% (4% to 14%)" attribution in `ask-first.md` item 4 and `00-prep-summary.md` line 25 does not name `docs/00-project-overview.md`.
- Earlier report (24 items) is superseded. Its check 1 and check 6 failures (domain evidence lines, `docs/research/`) no longer hold on the current files.

## Resolution (orchestrator, 2026-12-01)
Check 6's remaining issue is fixed: both "8% (4% to 14%)" mentions now name `docs/00-project-overview.md` section 5 and mark the figure as hypothetical. Unresolved issues: 0.
