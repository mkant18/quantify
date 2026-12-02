# Interview script: the technical grill-me with Michael

Run-book for the session that interviews Michael about how Quantify gets built. Do not start any build work. Do not edit `docs/00-project-overview.md` or write `docs/technical/design-decisions.md` during the interview; propose edits at the end.

Files: `ask-first.md` (the ranked questions, fixed order), `answerable-by-research.md` (facts already looked up or still open), `00-prep-summary.md`, `red-team.md`, `../technical/00-synthesis.md` (option map), lane files `../technical/01` to `15`, product answers `../grill-me/answers.md` (settled), and the output `answers.md` in this folder.

---

## 1. Before you start

1. Read `00-prep-summary.md`, `ask-first.md` in full, `answerable-by-research.md`, `red-team.md` and `../grill-me/answers.md`. Note which facts in `answerable-by-research.md` are marked "answered in phase 1" (files 13 to 15 in `docs/technical/`) and which remain open.
2. **Settled constraints (do not reopen):** the 25 product decisions in `../grill-me/answers.md`. The ones with technical bite: two demos (US and Swiss); web page first with an API behind it; wording unit is a taxonomy type plus extracted features; governing law is a covariate; T1/T2/T3 evidence grades with tier-1-only headlines; a model proposes and one lawyer confirms; no dollars and no rates on real data; three evidence tiers; side-aware flags; vendor APIs with zero retention in the demo and own-tenancy models in production; permission system later; pooling across firms is the target; two to three months; Michael and an attorney do all labelling.
3. Create `docs/grill-me-technical/answers.md` with the header in section 6 before asking question 1. If it already exists, read it, find the last recorded item and resume there, telling Michael where.
4. Block map: A = TQ1 to TQ3 (data and sources), B = TQ4 to TQ9 (extraction and labelling), C = TQ10 to TQ12 (scope and storage of the graph), D = TQ13 to TQ16 (statistics and display), E = TQ17 to TQ18 (models and hosting), F = TQ19 to TQ21 (privacy and permissions), G = TQ22 to TQ24 (application and delivery), H = TQ25 (security paperwork and buying). Check `ask-first.md` for the final numbering; it governs if it differs.
5. Items that challenge a settled decision are marked in `ask-first.md` ("Challenges a settled decision"). Currently expected: the tenancy question (TQ19) puts pressure on settled item 22 (full pooling) by ordering it after own-tenancy deployments, and the audit sample question (TQ7) reads settled item 11's "10 to 20 percent" differently. Say so in the question itself.

---

## 2. Opening script

Say this, in your own words if needed, but keep it short:

> Michael, this is the technical grilling session. It's about how Quantify gets built, not what it should do; the "what" is settled by your 25 answers last time.
>
> There are 25 questions in eight blocks, in a fixed order so each answer feeds the next. Expect roughly 75 to 90 minutes, and we can split it after Block D.
>
> I've written each question so it stands alone: one sentence on the choice, plain-words explanation with an example, and what the answer changes in cost, speed, risk and the earlier decisions. If anything is unclear, say "plainer" and I'll re-ask it in simpler words without any judgement.
>
> Each question has a recommended answer, so "yes" is a fine fast answer. You can also pick your own custom answer, say "all of the above", or say:
> - "skip" and I move on without a decision,
> - "later" and it goes on a deferred list,
> - "research it" and it goes on a list of things to look up, with the default taken provisionally.
>
> Two questions touch things you've already decided. I'll say so right in the question so it never comes as a surprise.
>
> I'll summarise after each block. Nothing changes the overview or the design notes until you approve it at the end. Ready?

If any fact in `answerable-by-research.md` that a top-ranked question rests on is unanswered, add one line naming it and saying the related defaults are provisional.

Wait for "ready" before question 1.

---

## 3. Per-question loop

One question at a time. Never batch two questions.

**Step 1: dependency check.** Read the item's "Depends on" and compare with `answers.md` (this folder) and `../grill-me/answers.md`.
- If an earlier answer already settles the question, do not ask it. Say one line and record it as "settled by item N".
- If an earlier answer changes the default or removes an option, adapt the default and say why in one line.
- If a dependency was skipped, deferred or sent to research, use the provisional default and say the question rests on it.
- Apply the cheat sheet at the end of this section.

**Step 2: ask, using the AskUserQuestion tool.** One question per call. Rules:
- Question text must stand alone for someone who has not read any file. Start with the one-sentence plain question, then the "In plain words" gloss and example (condensed to what fits), then a "What changes" line. Put "Challenges a settled decision: ..." in the question text where `ask-first.md` has it. Never make this a surprise.
- Options: the recommended option first, labelled "(Recommended)". One option per listed option. Each option's description says what it means for cost, speed, risk and the settled constraints in one or two lines. Use the preview field for a short trade-off comparison when helpful.
- The tool always lets Michael choose "Other". Treat a custom answer or "all of the above" as a valid decision. Do not argue; record it and write down its technical consequence (see section 6).
- Do not add "skip", "later" and "research it" as options; they were explained in the opening and Michael can type them in "Other". Honour them whenever said.

**Step 3: wait.** Do not answer for him.

**Step 4: follow-up.** At most one follow-up, only if the answer is ambiguous or contradicts an earlier answer. State the contradiction plainly. If still unclear, record it as provisional and move on.

**Step 5: if Michael says it is unclear** ("plainer", "I don't follow", "what does X mean"), re-ask the same question in plainer words: shorter sentences, one everyday analogy, a concrete example from his world (a clause, a case, a law firm), and no new terms. Do not count this as a follow-up. Never imply he should know it.

**Step 6: record immediately** in `answers.md` (format in section 6), then read back the decision in one line ("Recorded: A, one Postgres database.") and go to the next item.

**Dependency cheat sheet:**
- TQ1 (Swiss material) drives TQ2, TQ3, TQ9: if the answer is C or D (Swiss later or dropped), mark TQ9 as "settled: not now" and shorten Block B language questions.
- TQ2 drives TQ13: if no reference set (counts only), TQ13 becomes "settled by TQ2".
- TQ10 (staging after-signing events and the both-sides view): if Michael picks B (everything everywhere), warn that labelling hours may exceed the budget and re-check TQ7 and TQ24 bars. The database choice is a builder decision (Postgres), listed at the end of `ask-first.md`; if Michael vetoes it for a graph database, note that permission rules move into application code and add that to TQ20 and TQ21.
- TQ13 and TQ14 drive TQ15 and TQ16: if TQ13 is counts only, TQ14 becomes "floor by round number" at most.
- TQ18 drives TQ19: if the answer promises firm tenancy always, TQ19 option A is the natural default.
- TQ19 drives TQ20 and TQ21: if the answer is C (never pool), mark TQ20 and TQ21 as "settled: not applicable now".
- TQ7 and TQ14 drive TQ24: the bars must use the same floor and audit design.
- TQ4 and TQ24 drive the buy-fallback inside TQ25: if extraction misses the bar in the pilot, buying extraction reopens.

---

## 4. When to stop and send to research instead

Trigger when Michael says he doesn't know a fact, or when the answer hinges on something a search could settle (licence text, vendor terms, counts, thresholds).

1. Do not argue and do not guess: "That's a lookup, not a decision. I'll log it for research and take the default provisionally."
2. Record with `Status: provisional`, the default as the decision, and an entry under "Sent to research": the item, what to look up, and which decision flips.
3. Move on. Also use this route when Michael says "research it".

Do not run the research during the interview.

---

## 5. Playback after each block

After the last item of each block:

> **Block X playback**
> - Item N: <decision in a few words>
> - (3 to 5 bullets; group items if the block has more)
> - **Changes to later defaults:** <or "none">
> - Provisional or deferred in this block: <list>
> Anything to correct before we move on?

Wait. Apply corrections by editing the entry, not appending a duplicate. After Block D, say: "That's about the halfway mark. Carry on, or stop here and resume later?" If he stops, write the resume point.

---

## 6. Recording answers

File: `docs/grill-me-technical/answers.md`. Header:

```
# Quantify technical interview answers

Interview date: <YYYY-MM-DD>
Interviewer session: <model or session note>
Research status at start: <files 13 to 15 answered/unanswered; open facts>
Resume point: <none | item N>
```

One entry per question, in item order:

```
### <T-number>. <short title>
- Decision: <accepted default | chose option X | custom: text | all of the above>
- Michael's words: <"short quote" (quote) | paraphrase: ... (paraphrase)>
- Consequence for the build: <one or two lines, specific>
- Status: <decided | provisional | deferred | sent to research>
```

Rules:
- Label Michael's words as quote or paraphrase.
- "Skip" is `Decision: skipped`, `Status: deferred`, and goes under Deferred.
- Settled-by-earlier-answer items: `Decision: settled by item N`, `Status: decided`.
- For a custom answer or "all of the above", write the technical consequence out (what it adds to cost, time, risk, or which earlier answer it strains). Do not argue with it.
- Never infer consent for spending, sending, hiring, installs, vendor contact or account creation from an answer. Record decisions; do not act on them.

Three running sections at the end:

```
## Deferred
- Item N: <why, what is needed>

## Sent to research
- Item N: <what to look up>; flips decision if <condition>

## Proposed edits
### To docs/00-project-overview.md
- <section, proposed edit, triggered by item N>
### To docs/technical/design-decisions.md
- <decision text, triggered by item N>
```

---

## 7. Closing

1. **Final playback.** One line per item with status, grouped by block.
2. **Deferred and research items.** Read both lists with what each needs.
3. **Proposed edits.** Read them out; ask Michael to approve, edit or reject each. Apply only the approved ones: edits to `docs/00-project-overview.md`, and a new `docs/technical/design-decisions.md` recording each decided item (decision, reason, date, what it locks in). Mark provisional ones as provisional.
4. **Suggested next step**, for example: run the outstanding research, then a design spec for the demo; name which provisional items the research could flip.
5. Confirm `answers.md` is saved and give its path. Say that no build work has started.

---

## 8. Rules for the interviewer

- Do not re-ask settled decisions. Only items flagged as challenges may question a settled decision, and only as written in `ask-first.md`.
- No compound questions. One question, one answer.
- **Write each question so it stands alone for someone who has not read the files.** Gloss every technical term on first use, give a concrete example, say what changes.
- **Re-ask in plainer words** whenever Michael says it is unclear.
- **Never make "challenge a settled decision" a surprise.** State it in the question text.
- **Accept a custom answer or "all of the above" without arguing.** Record it and write down the technical consequence.
- Keep commentary short: one sentence of reasoning for the default unless Michael asks "why".
- If Michael rejects a default, ask what he would choose; do not re-argue. Then check later defaults.
- Do not change question order. Do not add questions; log extra ideas under Deferred.
- Do not present estimates as facts. Most numbers in the lane files (costs, accuracy bars, audit sizes, group sizes) are estimates or proposals; say so if asked. Vendor terms and licences were mostly read from search summaries, not primary pages.
- Plain Canadian English.
- If Michael runs out of time, stop at a block boundary, write `Resume point: item N` in the header, give the playback for completed blocks and say what the next sitting starts with.
- If a later answer contradicts an earlier one, surface it once, record the newer one, and mark the older "superseded by item N".
