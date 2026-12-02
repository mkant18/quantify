# Quantify: project overview

Status: early design. Nothing is built. Law Firm X is a placeholder, not a real client.
Written: 2026-12-01.

## 1. Pitch

Quantify turns a law firm's whole history of contracts and litigation into a graph. Each contract is linked to any dispute it caused, which clauses triggered the dispute, and what the dispute cost. When a new draft contains a clause that resembles one that went wrong before, Quantify flags it. The flag says where it comes from, roughly what exposure it carries, how sure we are, and why. The goal is to make drafting and negotiation decisions on facts instead of on the experience of whichever lawyer is in the room. At the demo stage the pitch is evidence and provenance first (which past disputes, which wording, what the court said); dollar exposure arrives with a firm's own data.

## 2. The problem

When lawyers choose between one wording and another, they debate it in a nebulous way. Nobody has a clear picture of what makes one wording succeed where another fails. So the profession leans on "trust me": the partner's memory, the precedent file, the form that was used last time. Firms already hold the evidence (their own contracts and the disputes that followed), but it is scattered and nobody can query it.

## 3. Core idea

- Contracts and litigation become **nodes in one graph**. A contract that ended up in a dispute is linked to that dispute.
- The link carries the important part: **which clause caused the dispute**, and **how much damage** resulted.
- A new draft is checked against the graph. A clause that resembles a past troublemaker is flagged.
- Each flag shows its **provenance** (the past contracts and disputes behind it), an **approximate exposure**, a **confidence interval**, and the **reasoning**.
- Over a large enough history, this lets a firm compare two wordings by their track record.

The name comes from the aim: to quantify the damage attached to a particular wording versus an alternative.

## 4. What Quantify is not

- **Not a precise number.** Output is an approximation with a confidence interval and an explanation.
- **Not a causal verdict.** A flag is evidence from past outcomes, not proof that a wording causes disputes.
- **Not graph-RAG.** Quantify computes counts and estimates over typed edges (contracts, clauses, disputes, outcomes) and shows the source passages behind each number. A language model may write the explanation, but it does not produce the numbers.

## 5. Illustrative flag walk-through

Everything below is **hypothetical**. The numbers are invented to show the shape of a flag.

> **Flag: "best efforts" obligation, supply agreement, deal size over $10M.**
> This wording appears in 140 contracts in the graph, observed for [N] contract-years in total. In 11 of them (about 8%; roughly 4% to 14% at 95% confidence, reflecting sampling noise only) a dispute followed in which a [court / reviewing lawyer / model] identified the efforts clause as a cause (evidence grade shown per dispute). When that happened, recorded losses ranged from [low] to [high], with a median of [median]. The alternative wording "commercially reasonable efforts" appears in [n] contracts, with [x] such disputes.
> **Why you should care:** the disputes mostly turned on whether "best efforts" required the supplier to take loss-making steps.
> **Caveats:** small sample; most disputes in the graph settled with undisclosed amounts (an amount is recorded for [k] of the 11); deal size and counterparty are not yet adjusted for.
> **Sources:** 11 disputes, 140 contracts (click through).

## 6. Workstreams

| | Workstream | The question it answers |
|---|---|---|
| A | **Graph model** | What are the nodes and edges, how is a "wording" defined, and what granularity (clause type, clause pattern, exact text)? |
| B | **Data and sourcing** | Where do contracts and disputes come from for the demo and later? Public filings, case law, purchasable datasets, a firm's own files. |
| C | **Extraction and labelling** | How do we get clauses out of contracts and decide which clause caused a dispute? Which AI models do the extraction and linking, and who checks the labels? |
| D | **Quantification engine** | How do we turn sparse, biased observations into an estimate and a confidence interval? Which statistics, and which embedding or similarity models group wording variants? |
| E | **Anonymization and confidentiality** | How is client identity stripped when the graph is built, and what professional-responsibility rules apply to cross-client use? |
| F | **Product architecture** | Web page first, Word add-in later, other editor integrations, a review dashboard? How does a flag reach the lawyer at first draft, redline review, pre-negotiation and post-signing review? |
| G | **Demo scope** | What is the smallest demo that convincingly shows the idea to a firm? |

Workstreams A to E are the "how the graph is built" track. F is the separate architecture track. G cuts across both.

## 7. Decided so far (from Michael)

- A demo comes first. Law Firm X is a placeholder.
- Public data and public contracts are fine for the demo, as permission; feasibility depends on how many contract-to-dispute pairs public sources link. The demo's claims are descriptive: no dollar figures and no rates from real data.
- The graph stores **clause-level patterns and outcomes**, plus counterparty, deal context (governing law is a covariate, not part of a pattern's identity), party role and post-signing events. Each cause link carries an evidence grade. Anonymization is done when the graph is built and holds at display time: a permission-based view shows full detail to permitted lawyers and an anonymised view to everyone else.
- Output is an approximation, a confidence interval and reasoning, not a precise number.
- The system is graph-based, not graph-RAG.
- Graph design and product architecture are separate design tracks.
- Confidentiality problems can be worked out; they are not a reason to stop. The legal basis for cross-client use is deferred and jurisdiction-specific (Switzerland and the US may differ). The demo uses public data and does not raise it. The target architecture pools across firms.
- The demo is a web page, with a Word add-in later. Demos are built for two jurisdictions: the US and Switzerland.
- Users are any attorney, drafting associate first. Every flag carries its own reasoning so a partner can review it.

## 8. Known risks (flagged by Claude, not yet discussed in depth)

1. **Causation versus correlation.** Wording may travel with other factors (deal size, counterparty, jurisdiction, forum, industry). Flags need to say so.
2. **Selection bias.** Most disputes settle, many confidentially, and damages are often not recorded. The data that exists is a skewed slice of what happened.
3. **Small samples.** Any specific wording may appear in only a handful of contracts, and disputes are rare events.
4. **Unit of analysis.** A clause *type* (for example, limitation of liability) is too coarse. Exact text is too fine. The useful level is a wording *pattern* in between, and defining it is hard.
5. **Who decides what caused a dispute?** The link from dispute to clause is a judgment. If it is wrong, every downstream number is wrong.
6. **Cross-client use of information.** Using one client's dispute to flag another client's draft raises confidentiality and privilege questions for the firm.
7. **No denominator or exposure time.** Without the contracts that never led to a dispute and how long each was observed, no rate can be computed.
8. **Post-signing drivers.** Performance failures, counterparty behaviour and market shocks drive disputes as much as wording does.
9. **One firm's history may be too small.** Comparing an 8% and a 4% dispute rate may need about 550 contracts per wording (the red team's own unsourced calculation).
10. **Feedback.** Flags change drafting, which changes future data.

## 9. Strawman graph sketch

This is **Claude's proposal for the research to attack**. It is not a decision.

**Nodes**
- **Contract**: one agreement, with anonymized attributes.
- **Clause instance**: the actual text of one clause in one contract.
- **Clause pattern**: a canonical wording family that many clause instances map to. Statistics attach here.
- **Deal context**: size band, industry, jurisdiction, governing law (a covariate, not part of pattern identity), party type and party role (all anonymized). Counterparty and post-signing events (performance failures, market shocks) are recorded alongside.
- **Dispute**: a claim, arbitration or proceeding.
- **Resolution**: a decision, award or settlement.
- **Damages**: recorded or estimated loss, with the source and how reliable it is.

**Edges**
- Contract **contains** Clause instance.
- Clause instance **is-instance-of** Clause pattern.
- Contract **has-context** Deal context.
- Dispute **arose-from** Contract.
- Dispute **triggered-by** Clause instance. This edge carries provenance: the evidence span, who made the judgment (court, lawyer, model), an evidence grade (court finding, pleaded by a party, or inferred) and a confidence.
- Dispute **resolved-by** Resolution.
- Resolution **awarded** Damages.

```
Contract ──contains──► Clause instance ──instance-of──► Clause pattern
   │                        ▲                                (stats live here)
   │ has-context            │ triggered-by
   ▼                        │
Deal context            Dispute ──resolved-by──► Resolution ──► Damages
                           ▲
                           └──── arose-from ──── Contract
```

## 10. Open questions and next steps

Two follow-up sessions are prepared as prompts. Run each in a fresh session in this folder.

1. [`prompts/01-landscape-research.md`](../prompts/01-landscape-research.md): research what already exists, why nobody has done this well for big law, what data can be bought or obtained, what the "Scale AI for law" equivalent is, and which models and architectures fit. Outputs go to `docs/research/`.
2. [`prompts/02-grill-me-prep.md`](../prompts/02-grill-me-prep.md): prepare a question bank and interview plan for a later grill-me session with Michael. It does not run the interview. Outputs go to `docs/grill-me/`.

The two can run at the same time. The grill-me prep reads the research outputs if they exist, but does not wait for them.

## 11. Planned file layout

```
quantify/
  docs/
    00-project-overview.md     (this file)
    research/                  (written by prompt 01)
    grill-me/                  (written by prompt 02)
  prompts/
    01-landscape-research.md
    02-grill-me-prep.md
```
