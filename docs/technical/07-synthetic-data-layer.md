# Lane 7: Synthetic data layer

Date: 2026-12-01. Read with `00-lane-brief.md`. Nothing here is a recommendation. Facts carry a URL and access date of 2026-12-01, or are marked `[unsourced]`, `[inference]` or `[unverified]`.

## 1. Scope

The settled design says a visibly tagged synthetic layer illustrates scale only and never feeds a headline number. This layer answers two questions. First, how do we make a fake graph (contracts, clauses, disputes, cause links, counterparties) that looks plausible enough to show what a mature product would look like? Second, how do we make it structurally impossible, not just unlikely, for a synthetic row to reach a headline count, the over-representation statistic or the evidence tier on a real flag? Existing research already frames this: `docs/research/00-synthesis.md` §1 and its open question 4 (labelled semi-synthetic demo), and `docs/grill-me/domains/02-demo-scope.md` Q2.3 (hybrid with synthetic excluded from headlines) and `docs/grill-me/domains/07-statistics-uncertainty.md` (option C: a simulation check with a known planted rate). This file adds the generation methods and the guard rails.

Glossary. **Synthetic data**: invented records made to look like real ones. **Semi-synthetic**: real inputs (for example real clauses) with invented outcomes attached. **Planted effect**: a known pattern the generator deliberately builds in, so we can test whether the flag engine finds it. **Model collapse**: quality loss when AI models are trained repeatedly on AI-made data.

## 2. Option table

| # | Option | Mainstream or exotic | Maturity | Rough cost (demo / pilot) | Licence | Fit with settled constraints | Main risk | Evidence quality |
|---|---|---|---|---|---|---|---|---|
| 1 | Hand-written statistical simulation (Python script drawing clauses, disputes and links from stated probabilities; graph shape via NetworkX generators) | Mainstream | High | Near zero; 2 to 4 days / same | NetworkX BSD-style [unverified]; numpy BSD | Strong: every assumption is written down; no model API; side-aware roles and T1/T2/T3 grades are just columns | Planted effect equals what the engine finds (circular) | Secondary (NetworkX docs) |
| 2 | Agent-based simulation (Mesa: simulated parties negotiate, sign, dispute) | Mainstream in research, rare in legal | Medium | Low; 1 to 2 weeks / same | Apache 2.0 in older releases; current licence `[unverified]` | Weak to fair: richer but more code than needed; hard for a non-engineer to audit | Looks sophisticated, adds nothing a table of probabilities does not | Secondary |
| 3 | SDV (Synthetic Data Vault) multi-table synthesizer fitted to real data | Mainstream (tabular) | High for tables, low for text | Free tier; paid tiers `[unverified]` | Business Source License; restrictions not read `[unverified]` | Poor now: needs real linked data, which is the scarce thing. Possible later on a firm's structured matter table | Licence terms; learns from tiny n, so copies or garbage | Primary (repo) |
| 4 | LLM-generated contracts, clauses and dispute narratives | Mainstream (2025 benchmarks) | Medium | A few dollars per thousand items; ~$20 to $200 / more | Depends on model terms `[unverified]` | Fair: models are swappable; demo may use vendor APIs on public text. Text must be tagged and never re-enter the gold set | Fluent but too uniform; invented "courts' reasoning" can pass as real | Primary (CLAUSE, ACE papers) |
| 5 | Template and rule-based text (fill clause templates with Faker-style fake names and amounts) | Mainstream | High | Near zero | Faker MIT `[unverified]` | Strong: fully auditable, no hallucinated law | Obviously repetitive; weak realism | Unsourced |
| 6 | Perturbation of real data (swap parties, rewrite clause wording, shuffle which clause goes with which dispute) | Mainstream in NLP | Medium | Low | n/a (depends on source; Stanford corpus is non-commercial only per brief) | Fair: realistic text, but derived items inherit source licence and the Stanford non-commercial limit | Derived items look real; provenance blurs; licence leak | Primary (CLAUSE perturbs CUAD) |
| 7 | Semi-synthetic: real EDGAR clauses plus simulated disputes and outcomes with a planted effect | Mainstream in statistics and causal-inference testing | High | Low | EDGAR is public | Strong for the "does the engine recover a known effect" check (07-statistics option C); weak as a scale illustration if viewers think the disputes are real | Same circularity; real clause text can lend false credibility | Secondary (`docs/research/00-synthesis.md`) |
| 8 | Hand-written exemplar set (10 to 30 fictional matters written by Michael and the attorney) | Mainstream | High | 1 to 3 days of lawyer time | Own | Strong for realism of legal content; does not show scale | Time; small | Unsourced |
| 9 | Aggregate-only illustration (counts and charts with no underlying rows) | Mainstream | High | Near zero | Own | Strong on leakage (no rows to leak); weak because it cannot drive the real flag UI | Reads as a mock-up, not a graph | Unsourced |
| 10 | Vendor synthetic legal data | Mainstream marketing | Unknown | Quote only | Vendor | Poor: no contact with vendors; claims are marketing | Dummy data may reduce engagement per one unverified panel summary | Secondary (see note) |
| 11 | Differentially private synthetic data from a firm's real matter table (later, pilot only) | Exotic | Low to medium | High effort | Open-source libraries exist `[unverified]` | Fits pluggable anonymisation step in principle | Legal basis deferred; not a demo item | Unsourced |

## 3. Notes per option

**1. Hand-written simulation.** Cheapest and most auditable. Generate a bipartite structure (contracts to clauses to disputes) by drawing counts from stated distributions. NetworkX ships stochastic block model, configuration model and degree-based generators, but lists no bipartite random generator, so a simple script is likelier than a library call. [NetworkX generators](https://networkx.org/documentation/stable/reference/generators.html) (accessed 2026-12-01). Put the assumptions in a single file (`assumptions.yaml`) that the demo can display. [inference]

**2. Agent-based.** Mesa is the usual Python framework. The search could not confirm the current licence; older listings say Apache 2.0. [Mesa on GitHub](https://github.com/projectmesa/mesa) and [PyPI listing](https://pypi.python.org/pypi/Mesa) (accessed 2026-12-01). [inference] Overkill for illustrating scale.

**3. SDV.** Publicly available under the Business Source License, and it can synthesise multiple connected tables. I did not read the licence text, so the commercial-use limits are `[unverified]`. [SDV repo](https://github.com/sdv-dev/SDV) (accessed 2026-12-01). It copies the statistics of real tables; with no real linked contract-to-dispute data at demo time, there is nothing to fit. [inference]

**4. LLM-generated text.** Two 2025 to 2026 examples. CLAUSE (arXiv 2511.00340) is described by its authors as a fully AI-generated legal discrepancy benchmark built on CUAD and ContractNLI; it used Gemini 2.0 Flash, an automated YES/NO verifier, and three NLP experts reviewing 25% of items (98.58% validated). The authors warn that verification reduces legal risk to a binary, each flaw is tested in isolation, and strong scores are not deployment certification. [CLAUSE v2](https://arxiv.org/html/2511.00340v2) (accessed 2026-12-01). ACE (EACL 2026) reports 92.64% accuracy on synthetic scenarios against 80.29% on real court cases, a realism gap that matters here. [search result summary of ACE](https://preview.aclanthology.org/ingest-eacl/2026.eacl-long.377.pdf) (accessed 2026-12-01; I did not read the full paper, `[unverified]`). A German legal relation-extraction dataset was built with a template-based, privacy-preserving LLM pipeline. [LREC 2026](https://aclanthology.org/2026.lrec-1.830/) (accessed 2026-12-01; summary only).

**5. Templates.** Unsourced; standard practice. Best when the synthetic items are meant to look plainly fake, which helps the "visibly tagged" goal. [inference]

**6. Perturbation.** CLAUSE does this to CUAD. The risk specific to Quantify: Stanford Material Contracts Corpus is non-commercial only (brief), so a perturbed copy should be treated as carrying that limit. [inference]

**7. Semi-synthetic.** The existing synthesis already offers this as the honest way to show "the full statistical machinery" (`docs/research/00-synthesis.md` §1, open question 4). Its legitimate use is a recovery test: plant an over-representation of, say, 2x for a wording in disputes, run the engine, and check whether the engine reports about 2x or fails visibly (`docs/grill-me/domains/07-statistics-uncertainty.md`, option C). This tests the code, not the world.

**8 and 9.** Cheap fallbacks. Option 8 gives the most credible legal content. Option 9 removes leakage risk by having no rows. Both unsourced.

**10. Vendor data.** A vendor (Seedless) is on record pitching synthetic datasets for legal AI demos; one law-firm blog says dummy data undermined engagement. Both are marketing or unverified (`docs/grill-me/domains/02-demo-scope.md`). [HPCwire](https://www.hpcwire.com/bigdatawire/this-just-in/seedless-targets-legal-ai-data-challenges-with-synthetic-datasets/) (accessed 2026-12-01).

**11. Differential privacy.** Relevant only for the pooled, cross-firm target architecture, not the demo. `[unsourced]`

## 4. Guard rails that keep synthetic items out of headline numbers

Ranked from strongest to weakest. They stack; none should stand alone.

| Guard rail | What it does | Strength | Cost |
|---|---|---|---|
| A. Separate database or schema | Synthetic rows live in `synthetic.*`; the real flag API's database role has no permission to read that schema. A query cannot leak what it cannot see. | Strongest | Low (one extra schema and role) |
| B. Row-level flag in every table | `is_synthetic` column, NOT NULL, no default, so a loader that forgets it fails. Add a `generator_run_id` and `assumptions_hash`. | Strong | Low |
| C. Real-only views | Headline queries read only from views such as `real_edges_t1`; the base tables are not queryable by the headline code. | Strong | Low |
| D. Row-level security (Postgres) | Policies hide synthetic rows from the headline role. Table owners and superusers bypass it unless forced, so the app must not connect as owner. [PostgreSQL docs](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) (accessed 2026-12-01) | Medium | Medium |
| E. Visible ID and name prefixes | `SYN-` on IDs; fake party names fixed to a reserved list (for example "Synthia Corp"); fake case citations in an impossible format | Medium; protects against screenshots | Low |
| F. UI treatment | Persistent banner, distinct colour, "synthetic" chip on every card and chart, never mixed in one chart series with real | Medium | Low to medium |
| G. Tests that fail the build | (1) Insert one canary synthetic T1 row, run every headline query, assert counts unchanged. (2) Assert no headline view or SQL references the synthetic schema (text scan). (3) Assert every API response containing synthetic items has `provenance="synthetic"`. (4) Assert the evidence-floor and tier logic treat synthetic as zero. (5) Run the suite after each generator change. | Strongest at catching regressions | Medium; the single most valuable test is the canary |
| H. Text watermarking | Embedding a hidden statistical mark in generated text (such as SynthID-Text). Works only where the model provider offers it; paraphrasing degrades detection; open-source detection exposes scores but hosted APIs return only yes/no. [Scalable watermarking (PMC)](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11499265/), [Watermarking Without Standards](https://arxiv.org/pdf/2505.23814), [OpenAI provenance signals](https://help.openai.com/en/articles/8912793-provenance-signals-in-openai-generated-content) (accessed 2026-12-01) | Weak for this use | Not worth it; a column does the job better [inference] |
| I. Plain visible marker in clause text | A fixed visible suffix or a first-line prefix such as "[SYNTHETIC]" on generated text | Medium; survives copy and paste | Trivial |

Design point `[inference]`: the guard that matters most is that real and synthetic never share a table or a chart axis. Flags on a user's pasted clause should be computed from real data only; the synthetic layer should live behind a separate demo screen ("illustrative scale view") so no real flag can quietly count synthetic items.

## 5. Research on synthetic data in legal, and on collapse and circularity

**Legal use so far.** The recent legal examples are benchmarks built by perturbing real contracts and verifying with a model plus a sample of human review (CLAUSE, ACE, the multi-agent contradiction benchmark arXiv 2510.03418), plus a German privacy-preserving template pipeline. None is about estimating dispute risk. Their own authors note the realism gap (ACE: 92.64 on synthetic versus 80.29 on real) and that benchmark performance does not certify deployment. Sources above and [arXiv 2510.03418](https://arxiv.org/html/2510.03418v2) (accessed 2026-12-01; summary only, `[unverified]`).

**Model collapse.** Shumailov et al. (Nature, July 2024) show that models trained recursively on model-generated data lose the tails of the original distribution, in language models, variational autoencoders and Gaussian mixtures; an author correction in March 2025 changed wording of a mathematical assumption, not the main findings. [Nature paper (PDF mirror)](https://www.pure.ed.ac.uk/ws/portalfiles/portal/460496122/ShumailovEtalNature2024AIModelsCollapseWhen.pdf) and [correction](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11981929/) (accessed 2026-12-01). Gerstgrasser et al. find that collapse happens when synthetic data replaces real data but not when it accumulates alongside it, with a bounded error in a linear model. [arXiv 2404.01413](https://arxiv.org/abs/2404.01413) (accessed 2026-12-01). Other work says accumulation is not a guaranteed fix and that too much synthetic data can leave a model worse than real-only training (secondary summary: [search results](https://arxiv.org/html/2509.08972v1), accessed 2026-12-01, `[unverified]`).

**What this means here `[inference]`.** Collapse is a risk only if synthetic text feeds model training or a model-based extractor's examples. In the settled design the extractor uses vendor models via API, not training, so direct collapse risk is low. The real risks are circularity: (a) synthetic items used as few-shot examples, taxonomy seeds or in the gold set, which would make the model "recover" its own output; (b) a planted effect that the engine then "finds", which proves only that the code runs; (c) LLM-written disputes that reuse the same model that proposes the links, so agreement is inflated. Rules that follow: no synthetic item enters the gold set, the audit sample, a prompt example or an evaluation of extraction accuracy; the generator and the link-proposing model should be different families where possible; and any recovery test is labelled "code test", not "validation".

## 6. Conflicts with settled constraints

- **Stanford corpus is non-commercial only.** Perturbing or LLM-paraphrasing its text creates derivatives that carry the limit. Any synthetic item built from it should be marked and kept out of anything shown to a firm commercially. Safer: build from EDGAR text only.
- **"No dollar figures and no rates on real data" versus "synthetic layer shows rates".** Consistent, but a viewer sees one product. If a synthetic rate and a real "associated with" statistic sit on one screen, the evidence tiers blur. Needs a separate screen, not a toggle on the same chart.
- **Evidence tiers.** Synthetic links need no T1/T2/T3 grade, or they would look like findings. Use a fourth value such as `SYNTHETIC` that the headline code rejects. This extends the schema; the settled three-tier rule still holds for real data. [inference]
- **Side-aware flags and party roles.** The generator must also invent roles and which side lost, which doubles the invented material and the chance of a plausible but absurd outcome.
- **One part-time non-engineer builder.** Options 2, 3 and any watermarking are heavier than the budget wants.
- **Pooling across firms (target architecture).** Synthetic data cannot stand in for firm data when the anonymisation step is tested; it only checks the pipeline plumbing.

## 7. Leaning (not a recommendation)

- **Generation method:** leaning to option 1 for structure plus option 5 (templates) for text, with a small slice from option 4 (LLM) for realism, all produced from one visible assumptions file. Reason: cheap, auditable, and the viewer can see the numbers are assumptions. Option 8 for the few matters that must look legally right.
- **Semi-synthetic (7):** leaning to use it as a private test harness, not a screen. Reason: it checks the code without selling a fake finding.
- **Separation:** leaning to a separate schema with a no-access role (A) plus NOT NULL flag column (B) plus real-only views (C). Reason: structural, cheap, works in plain Postgres or SQLite equivalents (SQLite has no roles, so a separate database file would be the equivalent `[inference]`).
- **Tests:** leaning to the canary-row test (G1) as a required first test before any real flag logic. Reason: it catches the most damaging failure.
- **UI:** leaning to banner plus chip plus separate screen (F). Skip watermarking.
- **SDV and agent-based:** leaning to skip for the demo; revisit SDV only for a firm's own structured table in a pilot.

## 8. Unverified and open facts (ranked)

1. SDV Business Source License terms: whether demo or pilot use inside a firm is allowed. Would settle whether option 3 is open at all.
2. Whether vendor model terms permit using outputs to build and show a synthetic dataset (output ownership, no use-to-compete clauses). Would settle option 4's legality.
3. Whether any derivative of Stanford Material Contracts Corpus text, including paraphrase, remains under its non-commercial limit. Would decide whether option 6 is usable.
4. Full text of ACE (EACL 2026) and arXiv 2510.03418, to cite the realism gap and validation method firsthand.
5. Current Mesa and NetworkX licence text (only older or silent pages read).
6. Whether a viewer-engagement study exists on dummy versus real demo data (the one claim found is unverified in `docs/grill-me/domains/02-demo-scope.md`).
7. Whether Postgres row-level security is available on the chosen hosting (depends on the database lane).

## 9. Sources

| URL | Title | Accessed |
|---|---|---|
| https://arxiv.org/html/2511.00340v2 | Better Call CLAUSE: A Discrepancy Benchmark for Auditing LLMs Legal Reasoning Capabilities | 2026-12-01 |
| https://preview.aclanthology.org/ingest-eacl/2026.eacl-long.377.pdf | ACE benchmark (EACL 2026), via search summary | 2026-12-01 |
| https://arxiv.org/html/2510.03418v2 | Multi-agent legal contradiction benchmark, via search summary | 2026-12-01 |
| https://aclanthology.org/2026.lrec-1.830/ | German legal relation extraction dataset (LREC 2026), via search summary | 2026-12-01 |
| https://arxiv.org/abs/2404.01413 | Is Model Collapse Inevitable? (Gerstgrasser et al.) | 2026-12-01 |
| https://www.pure.ed.ac.uk/ws/portalfiles/portal/460496122/ShumailovEtalNature2024AIModelsCollapseWhen.pdf | AI models collapse when trained on recursively generated data (Nature 2024) | 2026-12-01 |
| https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11981929/ | Author Correction to the above | 2026-12-01 |
| https://arxiv.org/html/2509.08972v1 | ForTIFAI (collapse mitigation), via search summary | 2026-12-01 |
| https://github.com/sdv-dev/SDV | Synthetic Data Vault repository | 2026-12-01 |
| https://networkx.org/documentation/stable/reference/generators.html | NetworkX graph generators | 2026-12-01 |
| https://github.com/projectmesa/mesa | Mesa agent-based modelling (licence not confirmed) | 2026-12-01 |
| https://www.postgresql.org/docs/current/ddl-rowsecurity.html | PostgreSQL row security policies | 2026-12-01 |
| https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11499265/ | Scalable watermarking for identifying LLM outputs (SynthID-Text) | 2026-12-01 |
| https://arxiv.org/pdf/2505.23814 | Watermarking Without Standards Is Not AI Governance | 2026-12-01 |
| https://help.openai.com/en/articles/8912793-provenance-signals-in-openai-generated-content | Provenance signals in OpenAI-generated content | 2026-12-01 |
| https://www.hpcwire.com/bigdatawire/this-just-in/seedless-targets-legal-ai-data-challenges-with-synthetic-datasets/ | Seedless synthetic legal datasets (marketing) | 2026-12-01 |
| docs/research/00-synthesis.md; docs/grill-me/domains/02-demo-scope.md; docs/grill-me/domains/07-statistics-uncertainty.md | Internal | 2026-12-01 |
