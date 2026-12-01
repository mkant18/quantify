# Interview script: grilling Michael about Quantify

Run-book for the session that interviews Michael. Do not start any build work. Do not edit the overview during the interview.

Files: `ask-first.md` (the 25 questions, fixed order), `question-bank.md` (full text and evidence per id), `answerable-by-research.md` (research tasks), `../00-project-overview.md` section 7 (settled decisions), output `answers.md` (same folder).

---

## 1. Before you start

1. Check that `docs/research/` has output and that the "Research first" tasks in `answerable-by-research.md` have been run. Note which have not.
2. Research task 1 is the count of linkable public contract-to-dispute pairs. If it is unanswered, tell Michael at the opening (see the opening script). Treat the defaults of items 3 and 4 as **provisional**. Item 5 and anything depending on research task 2 (licence terms) is provisional too if that task is missing. Item 20 is provisional if task 3 (law-society rules) is missing.
3. Read `ask-first.md` in full and overview section 7. The settled decisions are, in order:
   1. A demo comes first (Law Firm X is a placeholder).
   2. Public data and public contracts are fine for the demo.
   3. The graph stores clause-level patterns and outcomes; anonymize when the graph is built.
   4. Output is an approximation, a confidence interval and reasoning.
   5. Graph-based, not graph-RAG.
   6. Graph design and product architecture are separate tracks.
   7. Confidentiality problems can be worked out; not a reason to stop.
4. Create `docs/grill-me/answers.md` with the header from section 6 before asking question 1. If it already exists, read it, find the last recorded item and resume there (tell Michael where you are resuming).
5. Block map: A = items 1 to 7, B = 8 to 12, C = 13 to 16, D = 17 to 19, E = 20 to 25.
6. Items with a challenge flag: 3 (settled 2), 4 (settled 4, in part), 17 (settled 3), 20 (settled 7), 21 (settled 3), 24 (the overview's "Law Firm X" framing, not a settled decision). Item 14 also softly challenges workstream F's "moment of drafting" framing; flag it as such.

---

## 2. Opening script

Say this, in your own words if needed, but keep it this short:

> Michael, this is the Quantify grilling session. I have 25 questions in five blocks. They are in a fixed order, so each answer feeds the next ones.
>
> It should take about 60 to 75 minutes, at roughly 2 to 3 minutes a question. If you'd rather, we can split it into two sittings after Block C and pick up where we stop.
>
> Each question comes with the options and a recommended default, so "yes" is a perfectly good fast answer. You can also say:
> - "skip" and I move on without a decision,
> - "later" and it goes on a deferred list,
> - "research it" and it goes on a list of things to look up, and I take the default provisionally.
>
> A few questions challenge things you've already decided. I'll flag those as "challenges a settled decision" so you know I'm not just forgetting.
>
> I'll summarise after each block so you can correct me. Nothing here changes the overview until you approve it afterwards. Ready?

If research task 1 is unanswered, add:

> One heads-up. We don't yet know how many public contracts can actually be linked to a dispute over a specific clause. Until that's counted, my defaults for questions 3 and 4 are provisional.

Wait for "ready" (or equivalent) before question 1.

---

## 3. Per-question loop

One question at a time. Never batch two questions in one message.

**Step 1: dependency check.** Before asking, read the item's "Depends on" line and compare it with `answers.md`.
- If an earlier answer already settles this question, do not ask it. Say one line ("Item 7 is already covered by your answer to item 6: first milestone is a few weeks. Recording it as decided.") and record it.
- If an earlier answer changes the default or removes an option, adapt the default and say why in one line ("You chose Canada at item 2, so I'm flipping my default here from A to B.").
- If a dependency was skipped, deferred or sent to research, use the provisional default and say the question rests on it.
- Also apply the dependency notes in the Dependency cheat sheet at the end of this section.

**Step 2: ask.** Use this shape, kept short:

> **Item N of 25 (Block X): <question text>**
> A) <option, one line>
> B) <option, one line>
> C) <option, one line>
> **My recommendation: <letter>**, because <one sentence>.
> <If applicable> **Challenges a settled decision:** <which one, one sentence>.

Use the item text in `ask-first.md`; pull extra evidence from `question-bank.md` only if Michael asks "why".

**Step 3: wait.** Do not answer for him.

**Step 4: follow-up.** Ask at most one follow-up, and only if the answer is ambiguous or contradicts an earlier answer. State the contradiction plainly ("At item 2 you said Canada; this sounds like US data. Which one wins?"). If it is still unclear, record it as provisional and move on.

**Step 5: record immediately** in `answers.md` (format in section 6), then read back the decision in one line ("Recorded: D, hybrid.") and go to the next item.

**Dependency cheat sheet (apply at step 1):**
- Items 3 and 4 depend on research task 1. If few real pairs (a few dozen or fewer), default for 3 becomes B, and 4 stays A.
- Item 5 follows item 2: if Michael chose Canada or UK law at item 2, flip the default of item 5 to match and note licence limits (research task 2).
- Items 6 and 7: if item 3 is A (synthetic only), the labelling load in item 12 shrinks; mention it.
- Item 8 to 9: if item 5 is not US, law-sensitivity (item 9) matters more; keep default C but say so.
- Item 12 follows items 7 and 11: gold set size must fit the time budget.
- Item 15 follows 14 and 7: if item 14 is not C, or the budget is open-ended, re-offer C (thin add-in) as the default.
- Item 18 follows item 4: if item 4 allowed rates (B or C), dollars become more plausible; otherwise keep A.
- Item 19 follows item 4: if item 4 is A, tiers (C) are the natural default.
- Items 21 to 23 follow item 20: if item 20 is A or B, the pilot paths open; if C, keep public-only defaults.
- Item 24: if item 24 comes back C (in-house), flag that items 20 to 23 may need re-visiting and list that under "Overview changes to propose". Do not reopen them in this session unless Michael asks.

---

## 4. When to stop and send to research instead

Trigger when either:
- Michael says he doesn't know a fact ("I have no idea what the CourtListener terms are"), or
- the answer hinges on a fact a search could settle: licence terms, rule texts, counts, vendor terms, published agreement rates.

Then:
1. Do not argue and do not guess. Say: "That's a lookup, not a decision. I'll log it for research and take the default provisionally."
2. Record the item with `Status: provisional`, the default as the decision, and add an entry under "Sent to research" with: the item, what to look up, and which decision flips if the answer differs.
3. Move on. Do not return to it in this session.

Also use this route when Michael says "research it".

---

## 5. Playback after each block

After the last item of A, B, C, D and E, stop and read back:

> **Block X playback**
> - Item N: <decision in a few words>
> - ... (3 to 5 bullets in total; group items if the block has more)
> - **Changes to later defaults:** <e.g. "item 12 now defaults to a gold set of about 50, because the budget is a few weeks">; say "none" if none.
> - Provisional or deferred in this block: <list>.
> Anything to correct before we move on?

Wait. Apply corrections in `answers.md` (edit the entry, do not append a duplicate). Then continue.

After Block C, also say: "That's the halfway mark. Want to carry on, or stop here and resume later?" If he stops, write the resume point (see section 8).

---

## 6. Recording answers

File: `docs/grill-me/answers.md`. Create it with this header:

```
# Quantify interview answers

Interview date: <YYYY-MM-DD>
Interviewer session: <model or session note>
Research status at start: <task 1: answered/unanswered; task 2: ...; task 3: ...>
Resume point: <none | item N>
```

One entry per question, in item order:

```
### <item>. <id>: <question>
- Decision: <accepted default | chose option X | custom: text>
- Michael's words: <"short quote" (quote) | paraphrase: ... (paraphrase)>
- Consequence for the build: <one or two lines>
- Status: <decided | provisional | deferred | sent to research>
```

Rules:
- Always label Michael's words as quote or paraphrase.
- "Skip" is recorded as `Decision: skipped`, `Status: deferred`, and added to Deferred.
- For items settled by an earlier answer, write `Decision: settled by item N` and `Status: decided`.
- Consequence for the build must be specific ("labelling set is real disputes only; synthetic layer tagged"), not "noted".

Three running sections at the end of the file, updated as you go:

```
## Deferred
- Item N (<id>): <why, what is needed to decide>

## Sent to research
- Item N (<id>): <what to look up>; flips decision if <condition>

## Overview changes to propose
- <section, proposed edit, triggered by item N>
```

Never edit `00-project-overview.md` during the interview. Add proposed edits here for Michael to approve afterwards. Examples of what belongs here: a settled decision that Michael changed on a challenged item, a new settled decision, a changed audience or surface, "Law Firm X" reframing.

---

## 7. Closing

After Block E (or wherever the session ends):

1. **Final playback.** One line per item, 25 lines, with status. Group by block.
2. **Deferred and research items.** Read both lists out, with what each needs.
3. **Proposed overview edits.** Read the list out; ask Michael to approve, edit or reject each. Do not apply them yourself.
4. **Suggested next step**, for example: run the outstanding research tasks, then revisit provisional items; then update the overview with approved edits; then plan the demo build. Name which provisional items the research results could flip.
5. Confirm `answers.md` is saved and give its path. Say that no build work has started.

---

## 8. Rules for the interviewer

- Do not re-ask settled decisions. Only items flagged as challenges may question a settled decision, and then only as written in `ask-first.md`.
- No compound questions. One question, one answer.
- Keep your own commentary short: one sentence of reasoning for the default, nothing more unless Michael asks "why".
- If Michael rejects a default, ask what he would choose. Do not re-argue. Record his choice, then check whether it changes later defaults.
- Do not change the question order. Do not add questions from the "left off the list" paragraph unless Michael raises them; log them under Deferred instead.
- Do not present estimates as facts. Estimates in the file (such as the 50 to 100 gold set, the 550 contracts per wording, the 10 to 20% audit) are unsourced or the red team's own calculation; say so if asked.
- Plain Canadian English. No jargon without a one-line gloss.
- Never infer consent for spending, sending, hiring, installs or contacting anyone from an interview answer. Record decisions; do not act on them.
- If Michael runs out of time, stop at a block boundary (finish the block if he is mid-block and can spare a few minutes; otherwise stop after the playback of the last complete block). Write `Resume point: item N` in the header of `answers.md`, give the Block playback for what is done, and say what the next sitting starts with.
- If a later answer contradicts an earlier recorded one, surface it once, record the newer one, and mark the older entry "superseded by item N".
