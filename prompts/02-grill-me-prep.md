# Prompt 02: grill-me prep (sub-agent driven)

Paste everything below the line into a fresh Claude Code session opened in `M:\Coding_Projects\quantify`.

---

This is an execution brief. The decisions in the project overview are settled, so do not run a brainstorming or design interview and do not ask clarifying questions before starting. If something is ambiguous, make a reasonable call, write it down, and keep going.

**Your job is to prepare a grill-me interview with Michael, not to run it.** Do not interview him. Do not ask him the questions you generate. Produce the preparation so that a later session can run the interview efficiently.

I am explicitly asking you to use sub-agents, and to do a lot of research. Spawn them as described below. This is a research and writing task only. Do not write product code, install anything, create accounts or download dataset files.

## Read first

Read `docs/00-project-overview.md`. It describes Quantify, a tool for law firms that turns a firm's history of contracts and litigation into a graph, so drafting and negotiation decisions rest on evidence (which clause caused which dispute, and what it cost) instead of "trust me". We are designing a demo first. Section 6 lists the workstreams and section 8 the known risks.

If `docs/research/00-synthesis.md` exists, read the synthesis only, and tell the domain agents to read it and the lane files it points to. If it doesn't exist yet, do **not** wait for it. Do your own targeted research instead, and note which questions the research session is likely to answer.

## What "grill me" means

Later, Michael wants to be questioned hard and one question at a time, so that every important design decision gets surfaced, argued and settled. The failure mode to avoid is a long generic questionnaire. The goal is a **short, ordered, specific set of questions where each answer changes what gets built**, each with options, trade-offs and a recommended default so Michael can accept, reject or adjust quickly.

## How to orchestrate

- If a research or parallel-agent skill fits (`anthropic-skills:deep-research`, `deeper-research`, `fable-orchestrator`, `superpowers:dispatching-parallel-agents`), use it, but it must follow the cost discipline below. Otherwise orchestrate by hand as described here.
- Launch the domain agents and the red-team agent **in parallel, in one message**. Use `lean-worker` for every agent, with `model` set per the routing table in "Cost discipline" below. It has web search, web fetch and file writing, and starts light. Do not use `general-purpose` unless an agent truly needs MCP tools or skills.
- Give each agent: the project one-liner, the path to the overview (and the research synthesis if it exists), its domain brief, the question format, and the quality bar from this prompt.
- One writer per file. Each agent writes its own file in `docs/grill-me/domains/`. Sub-agents write everything except the ranking files (see cost discipline).
- Each domain agent should **do real research** to sharpen its questions: how existing products handle the issue, what the literature says, what the options and trade-offs actually are. Cite sources (URL and access date) for any factual claim. Do not invent sources.

## Cost discipline

You are the expensive model. Spend yourself only on decisions. Everything rote goes to cheaper sub-agents.

**Only you do:**
- Write each agent's brief.
- Read each domain file's **Top 3** list and "what we already know" section, plus the red-team file's summary, and nothing else. Read more only if something looks wrong or two domains contradict each other, and then read just the contested questions.
- Decide the ranking: write `ask-first.md` and `00-prep-summary.md`, and add the "what this changes in the overview" list to `red-team.md`.
- Write the final report.

**Sub-agents do, never you:** all the research, drafting every domain's questions, assembling and de-duplicating the question bank, writing the interview script, and the mechanical checks.

**Model per agent** (always `lean-worker`, with `model` passed explicitly):

| Agent | Model | Why |
|---|---|---|
| 11 domain agents | sonnet | research plus drafting specific, well-judged questions |
| red-team agent | sonnet | needs real argument |
| question-bank assembly and de-duplication | sonnet | needs judgment about duplicates |
| interview-script writer, `answerable-by-research.md` | sonnet | follows the spec you give it; you read the result once |
| final mechanical checks | haiku | format, cross-reference and cycle checks |

Don't use a more expensive model for any sub-agent than the table says. If a haiku check fails to run, rerun it once on sonnet.

**Keep your own context small:**
- Tell every agent to write its full file to disk and **reply with only the file path and a summary of at most 100 words**. Never ask an agent to return a file's contents.
- Agents must not spawn their own agents.
- Soft cap of about 25 searches or fetches per agent. When it hits the cap it stops and writes up what it has.
- A brief is the agent's section below, the question format, and the quality bar, nothing more. Don't paste the overview into any agent's brief. Tell agents to read `docs/00-project-overview.md` themselves.

## Domain agents

Each writes `docs/grill-me/domains/<number>-<domain>.md` containing 8 to 15 candidate questions in the format below, a short "what we already know" section, and, **at the top, a "Top 3" list**: the three questions in this domain whose answers would change the build most, one line each.

1. **Users and the moment of use.** Who is the user (partner, associate, in-house counsel, knowledge lawyer)? When does the flag matter: first draft, redline, negotiation call, post-signing audit? What do they do with a flag? What would make them ignore it or distrust it?
2. **Demo scope and success criteria.** Who is the demo for and what must they believe afterwards? What is the smallest demo that convincingly shows the idea? What does "good enough" look like for a first demo, and what would be misleading to show?
3. **Data sourcing and licensing.** Which contracts and disputes for the demo? Which public sources, and can they be used commercially? What would a real firm need to supply? What is the path from demo data to a firm's real data?
4. **Graph model and granularity.** What is a "wording"? Clause type, pattern or exact text? How are patterns defined and versioned? What node and edge types are essential for the demo versus later? Critique the strawman in section 9 of the overview.
5. **Extraction and labelling.** How are clauses extracted and how is a dispute linked to the clause that caused it? Who judges causation, and how is disagreement handled? How much human labelling is realistic? What accuracy is required before a flag is shown?
6. **AI model selection.** Which models for extraction, linking and similarity? What quality bar, cost and hosting? May client contracts be sent to a model API, and under what conditions? Build, buy or fine-tune?
7. **Statistics and showing uncertainty.** What does the estimate mean and how is the interval produced? How are rare events, small samples, settlements and undisclosed damages handled? How are confounders (deal size, jurisdiction, counterparty) handled? How does the interface show "we don't know" honestly? What stops the tool overclaiming?
8. **Anonymization, confidentiality and ethics.** What must anonymization achieve to be defensible? What can still identify a client (deal size, industry, rare clause text)? What do law society rules, privilege and privacy law require? Who owns derived patterns? What would a firm's general counsel or ethics partner object to?
9. **Product architecture.** Word add-in, other editors, a dashboard, an API, or a mix? Where does the graph live and who hosts it? How does a flag get to the lawyer at the moment of drafting? Single firm versus many firms?
10. **Business model, liability and go-to-market.** Who buys it and why? Pricing? Liability if a flag is wrong or missing? Incentives of billable-hour firms? Which firm or practice area is the first customer? What is the moat?
11. **Jurisdiction and practice area.** Which governing law, courts and practice area first (commercial contracts, M&A, supply, employment, construction)? How much does the answer change the data and the model?

## Red-team agent

Writes `docs/grill-me/red-team.md`. Its job is to argue **why Quantify fails or shouldn't be built the way the overview describes**: statistical, legal, commercial, practical and ethical. For each argument: the strongest version of the objection, evidence if any, what would have to be true for it to be wrong, and the question to ask Michael. It must also check the overview's own claims and decisions for weak spots (for example, does "anonymize when building the graph" actually protect clients? Does a clause-level pattern graph leave out what actually drives disputes?). It should be blunt, specific and fair.

## Question format (put in every agent's brief)

```
### Q<domain>.<n>: <the question, in one sentence>
- Why it matters: <what goes wrong or gets built wrong if this is left open>
- Decision it unlocks: <the concrete thing that gets settled>
- Options: A) ... B) ... C) ...  (each with its main trade-off)
- Recommended default: <which option and why, in a sentence>
- Depends on: <other question ids, or none>
- Can research answer it first? yes / partly / no  (and what to look up)
- Evidence: <source URL and access date, if any>
```

## Quality bar

- **Specific to Quantify.** No generic product questions ("who are your users?") without a Quantify-specific angle. Every question should only make sense for this project.
- **Does not re-ask what the overview already settles** (section 7). Where a question challenges a settled decision, say so explicitly and say why it is worth reopening.
- **Answers change the build.** If every answer leads to the same next step, cut the question.
- **One decision per question.** No compound questions.
- **A real recommended default** with a reason, so Michael can say "yes" quickly. Don't sit on the fence.
- **Separate what research can answer** from what only Michael can decide. Never plan to ask Michael something that a web search could answer.

## After the agents finish

Delegate the assembly as the cost discipline says. You personally write only `ask-first.md` and `00-prep-summary.md`, and add the "what this changes in the overview" list to `red-team.md`. The combined outputs in `docs/grill-me/` are:

- `question-bank.md`: all questions, grouped by domain, de-duplicated, with ids kept stable.
- `ask-first.md`: the **ranked list of 15 to 25 questions to ask first**, ordered by dependency and by how much each answer changes what gets built. For each, one line on why it is on the list.
- `answerable-by-research.md`: questions that research should close **before** the interview, with what to look up.
- `interview-script.md`: how a later session should run the interview. Cover: the order of questions; one question at a time; always state the recommended default and why; playback of what was decided after each domain; where to record answers (`docs/grill-me/answers.md`); when to stop and send a question to research instead; and an opening script that tells Michael how long it will take and how to skip or defer questions.
- `red-team.md`: from the red-team agent, lightly edited. Add a short "what this changes in the overview" list.
- `00-prep-summary.md`: one page. The 10 most consequential open questions, the top 3 risks from the red team, which workstreams look under-specified, and anything in the overview you think should change before the interview.

Then spawn one `lean-worker` on `haiku` to check that: the `ask-first` list contains no question the overview already settles; every question in `ask-first` has options and a recommended default; dependencies are acyclic and the order respects them; every factual claim has a source or is marked unsourced.

## Report

Reply with: the 10 questions that matter most, the biggest weakness found in the overview, anything the research session should answer first, and the paths of the files. Do not start the interview.

## Done means

`docs/grill-me/` contains the question bank, ask-first list, research-answerable list, interview script, red-team file, prep summary and the domain files; the checking pass found no unresolved issues; nothing outside `docs/grill-me/` was changed; and Michael has not been asked any of the questions.
