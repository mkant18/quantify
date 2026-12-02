# Prompt 03: close the research gaps, then run the grill-me interview

Run this in a fresh session in this folder, starting from `main`. First create and switch to a new branch, `grill-me-interview`. It has two phases. Do phase 1 fully before starting phase 2.

---

This is an execution brief. Don't run a brainstorming or design interview about *how* to do this task, and don't ask clarifying questions before starting phase 1. If something is ambiguous, make a reasonable call, write it down and keep going. Phase 2 *is* an interview with Michael, run exactly as `docs/grill-me/interview-script.md` describes.

## Read first

- `docs/00-project-overview.md` (section 7 holds the settled decisions)
- `docs/research/00-synthesis.md`
- `docs/grill-me/00-prep-summary.md`
- `docs/grill-me/ask-first.md` (25 ranked questions)
- `docs/grill-me/answerable-by-research.md` (the "Research first" section is phase 1's task list)
- `docs/grill-me/interview-script.md`

Read lane files, domain files and `question-bank.md` only when a specific question needs them.

## Phase 1: close the research that blocks the interview

Goal: no interview question should depend on a fact a search could settle. Work through research tasks 1 to 4 in `answerable-by-research.md`, then any other tasks there that change an ask-first default. Skip anything `docs/research/` already answers with a primary source.

Priorities:
1. **Count the real contract-to-dispute pairs (task 1).** Sample court opinions in contract cases, from Harvard's Caselaw Access Project first and from CourtListener for research only, since its commercial use needs a partnership. Find how many quote the disputed clause *and* state the outcome or damages, for efforts clauses, limitation of liability and indemnity under US commercial law. Report a rough yield ("X of Y sampled opinions usable") and an estimate of the reachable total. This decides ask-first items 3 and 4.
2. **Read the primary licence terms (task 2)** for Harvard's Caselaw Access Project, the CourtListener API and bulk data, the CUAD repository, the Stanford Material Contracts Corpus, SEC EDGAR fair access, and CanLII. Quote the operative clause, giving the URL and access date.
3. **Find the primary rule texts on cross-client use and on AI vendors processing client documents (task 3).** Cover the FLSC Model Code and LSO rules 3.3 and 3.4; ABA Model Rules 1.6 and 1.9(c) with Formal Opinions 512 and 477R; and the SRA. Mark anything you can't reach as unverified; never paraphrase it as confirmed.
4. **Find base rates (task 4):** how often commercial contracts end in a dispute, and what share of disputes settle confidentially or go to arbitration.

How:
- Use `lean-worker` sub-agents on `model: sonnet`, one per task, launched in parallel in one message. Each writes its own file, `docs/research/08-<topic>.md`, and replies with only the path and a summary of at most 100 words. Keep a soft cap of about 25 searches or fetches per agent. Every factual claim gets a URL and access date, or is marked unsourced. Agents must not spawn their own agents, download dataset files, create accounts or install anything. Reading or sampling pages is fine.
- Then you, not a sub-agent, append a dated section to `docs/research/00-synthesis.md` headed "Addendum: research for the grill-me interview". It should say what was found, what remains unverified, and which ask-first defaults it changes.
- Update `docs/grill-me/ask-first.md` where a finding changes an option or a recommended default. Add a short "Changes after phase 1 research" list at the top naming each changed item and why. Don't reorder the items unless a dependency changed.
- Commit phase 1 on `grill-me-interview` with a clear message before starting phase 2.

Before phase 2, give Michael a playback of at most 10 lines: what research settled, which defaults changed and what is still unknown. Then start the interview.

## Phase 2: run the grill-me interview

Follow `docs/grill-me/interview-script.md` exactly. The essentials:
- Use the opening script: how long it takes, and how to skip, defer or send something to research.
- Go in `ask-first.md` order, **one question at a time**. Use the AskUserQuestion tool for each question: put the recommended default first and labelled "(Recommended)", one option per listed option, and a short preview of the trade-off. Michael can always choose "Other". State any "Challenges settled decision" note in the question text.
- After each answer, check whether it changes the defaults or the relevance of later items, and adapt them, saying so in one line.
- Record every answer straight away in `docs/grill-me/answers.md`, in the format the script gives. Keep the running Deferred, Sent to research and Overview changes to propose sections.
- If an answer hinges on a fact a search could settle, don't argue. Log it under "Sent to research", take the default provisionally and move on.
- At the end of each block, play back what was decided and ask Michael to confirm before continuing.
- If Michael wants to stop, stop at a block boundary and record where to resume.

Don't edit `docs/00-project-overview.md` during the interview. At the end, list the proposed overview edits, drawn from `answers.md` and the list at the end of `red-team.md`, and apply them only after Michael approves each one.

## Done means

- Phase 1 research files and the synthesis addendum are written and committed, and `ask-first.md` reflects them.
- `docs/grill-me/answers.md` records a decision or a status for every ask-first item reached.
- Overview edits were applied only with Michael's approval.
- No product code was written.
- Everything is committed on `grill-me-interview`, and nothing is pushed.

## Report

End with:
- the decisions made, one line each
- what was deferred or sent to research
- the overview edits applied
- the recommended next step, for example a design spec for the demo
