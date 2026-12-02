# Prompt 05: run the technical grill-me interview with Michael

Run this in a fresh session in this folder. First create and switch to a new branch cut from `claude/michael-technical-interview-e9d9fe` (suggested name: `technical-interview`). It prepares nothing new: the research and question list already exist. Its job is to interview Michael, record his answers, and propose (not apply) edits.

---

This is an execution brief for the session, but the interview itself is a conversation with Michael. Do not run a brainstorming or design interview about how to do the task, and do not ask Michael anything except the interview questions. If something about the setup is ambiguous, make a reasonable call, write it down and keep going. Write no product code, install nothing, create no accounts, contact no vendors, buy nothing.

## Read first (in this order)

1. `docs/grill-me-technical/00-prep-summary.md` (one page).
2. `docs/grill-me-technical/interview-script.md`: the run-book. Follow it exactly.
3. `docs/grill-me-technical/ask-first.md`: the 25 ranked questions (TQ1 to TQ25), including every "Red-team amendment" line, which you must apply when asking that question.
4. `docs/grill-me-technical/answerable-by-research.md` and `docs/grill-me-technical/red-team.md`.
5. `docs/grill-me/answers.md`: the 25 settled product decisions. Do not reopen them, except where `ask-first.md` flags a question as challenging one; state that in the question text.
6. `docs/technical/00-synthesis.md`, and lane files `docs/technical/01` to `15` only when a question needs the evidence (for example when Michael asks "why").

## How to run it

- Use the opening script in `interview-script.md`, including how to say "skip", "later" or "research it", and that "plainer" gets a re-ask in simpler words.
- Go in `ask-first.md` order, one question at a time, with the AskUserQuestion tool: recommended option first and labelled "(Recommended)", one option per listed option, a short description of cost, speed, risk and settled-constraint fit for each. Michael can always choose "Other"; accept a custom answer or "all of the above" without arguing and write down its technical consequence.
- Write each question so it stands alone for someone who has not read any file. Gloss every technical term the first time. Give a concrete example. Say what changes.
- If Michael says a question is unclear, re-ask it in plainer words (shorter sentences, one everyday analogy, an example from law practice, no new terms). Never imply he should already know.
- Never make "challenges a settled decision" a surprise: say it in the question text (TQ1, TQ7, TQ10, TQ14, TQ15, TQ19 are flagged).
- After each answer, check the dependency cheat sheet in the script, adapt later defaults and say so in one line.
- Record every answer straight away in `docs/grill-me-technical/answers.md` in the script's format (header, one entry per question, running Deferred, Sent to research and Proposed edits sections). Label his words as quote or paraphrase.
- If an answer hinges on a fact a search could settle, do not argue and do not search: log it under "Sent to research", take the default provisionally and move on.
- Play back each block and ask Michael to confirm before continuing. After Block D offer to stop and resume later; if he stops, stop at a block boundary and write the resume point.
- Do not edit `docs/00-project-overview.md` or write `docs/technical/design-decisions.md` during the interview.

## After the last question

1. Read the final playback, the Deferred and Sent-to-research lists, and the Proposed edits, as the script says.
2. Propose, never apply without approval, two sets of edits and ask Michael to approve, edit or reject each:
   - edits to `docs/00-project-overview.md` (for example technical risks added to section 8, the demo's tenancy and pooling stance, and workstream descriptions);
   - a new `docs/technical/design-decisions.md` recording each decided item: the decision, the reason, the date, what it locks in, and a "provisional" tag where the status is provisional.
3. Apply only the approved edits. Commit on the branch with a clear message. Do not push.

## Done means

- `docs/grill-me-technical/answers.md` has a decision or a status for every question reached.
- Overview and design-decisions edits were applied only with Michael's approval.
- No product code, installs, accounts, vendor contact or purchases.
- Everything committed on the branch, nothing pushed.

## Report

End with:
- the decisions made, one line each (grouped by block)
- what was deferred or sent to research
- the edits applied to the overview and to `design-decisions.md`
- which provisional decisions the outstanding research could flip
- the recommended next step (for example a design spec for the demo, or the 20-dispute pilot)
