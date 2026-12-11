# Session prompt: find more source material and build out the graph

Paste everything below the line into a new Claude Code session opened in `/home/micha/dev/quantify`.

---

You are working on Quantify. It turns contracts and the disputes they caused into one graph: contract → clause/wording pattern → dispute → outcome, with an evidence grade on each cause link. It then flags risky wording in new drafts, with provenance. The bottleneck is data, in two kinds:
- **Linked pairs**: a contract whose clause text is available, joined to a dispute (an opinion, docket or board decision) about that clause.
- **Training and eval material**: clause classification, clause-similarity and defect/brief examples.

Your job is to find more of both, verify the licences, ingest what passes, and grow the graph.

## Read first
1. `docs/00-project-overview.md` covers the pitch, workstreams A–G, decisions and known risks. Note especially risk 7: without a denominator, no rate can be computed.
2. `data/MANIFEST.md` lists every dataset already pulled, with licence quotes, plus the pending and blocked lists. Don't re-pull those. Do finish the pending items.
3. `docs/research/03-datasets.md`, `08-contract-dispute-yield.md`, `08-licence-terms.md`, `09-swiss-data.md`, `10-us-data-and-upl.md` and `13-training-data-repos.md` are earlier research. Start where they stop, especially at "What I did not find or did not check".
4. `docs/setup/decisions.md`: Decision 6 sets the licence rule; Decisions 47–50 cover the product identity and the hosted-API-only runtime.
5. The code:
   - `pipeline/ingest/sources/*.py`, one module per source. Follow the pattern.
   - `pipeline/ingest/load_all.py`, `analogous_litigation.py` and `litigation_research.py`.
   - `pipeline/link/` (`propose.py`, `patterns.py`, `severity.py`, `self_test.py`, `analogy_probe.py`).
   - `pipeline/db/migrations` for the graph schema.

## Already known
- **Downloaded:**
  - FJC IDB contract cases (1.26M, metadata only, no text)
  - CourtListener: only 214 contract opinions kept, of 144k scanned
  - ASBCA (836), CBCA (300)
  - CUAD (510 contracts), LEDGAR, ACORD, ALEA ×3, MLEB, ICAT, Contractual Events (Zenodo)
- **Pending:**
  - EDGAR exhibit-10 is blocked only by a placeholder `EDGAR_USER_AGENT`. Ask the user for the contact string; never invent one or use their email unasked.
  - CourtListener opinions have no court join. It needs the dockets file or the API.
  - No loader reads the CourtListener opinions yet.
- **Blocked** (respect it; don't work around it): fjc.gov IDB files (robots), asbca.mil (403), LegalBench-RAG, Stanford MCC (NC), COLIEE.
- Raw data lives in `$QUANTIFY_DATA_DIR/raw/<folder>/`, outside the repo. Only `data/MANIFEST.md` is tracked.

## What to do
1. **Search systematically for new sources.** Candidates to check, not to assume:
   - Opinions that quote the disputed clause verbatim. This is the highest-value join: the opinion text carries the clause and the outcome.
   - The CourtListener API/RECAP for dockets with contract exhibits.
   - SEC 8-K/10-K litigation disclosures that name a material contract.
   - State appellate courts with open bulk data.
   - GAO bid protests, Court of Federal Claims, and the other boards of contract appeals.
   - Arbitration award repositories with open licences.
   - Swiss sources: entscheidsuche.ch, the federal Supreme Court open data, cantonal courts (see `09-swiss-data.md`).
   - New Hugging Face/Zenodo/GitHub legal datasets released since 2026-12-02.
   - Clause-level NLI/QA sets.
   
   For each candidate, record:
   - the licence, quoted at the source, with its URL and access date
   - commercial-use status
   - robots/terms status
   - size
   - whether full contract text is available
   - the expected **linked-pair yield**: estimate it by sampling, not by guessing
2. **Rank the candidates** by expected linked pairs per hour of work, and write the result to `docs/research/16-source-expansion-2026-12.md`. Note the training value of each candidate separately from its graph value.
3. **Ingest the top sources** that pass the licence rule. Do it in priority order, and finish the pending EDGAR and CourtListener items first.
   - Write one module per source in `pipeline/ingest/sources/`, each with an offline self-test.
   - Add a row to `data/MANIFEST.md` in the existing format, with the exact licence excerpt.
   - Keep downloads polite: declare a user agent, honour robots.txt and crawl-delay, and add retries with backoff.
4. **Build out the graph.**
   - Load the new material and run clause extraction and pattern grouping.
   - Propose contract↔dispute links with `pipeline/link/propose.py`. Give every link an evidence grade and keep the source passage.
   - Report the count of new nodes, edges and graded cause links, plus the per-pattern denominators: contracts observed with no dispute.
   - Run `python -m pipeline.link.self_test` and the analogy probe against a local dev Postgres. Gate rules 11 and 13 have never run on this machine for lack of a populated corpus. Getting them to run is a goal in itself.
5. **Training/eval material.**
   - Assemble any new labelled clause or defect examples as a **separate tune-only** set.
   - Never mix them into `benchmarks/contracts/`, and never open its holdout split.
   - Deduplicate against existing benchmarks so nothing leaks.

## Hard constraints
- **Licence rule (Decision 6).**
  - Download only if the licence, read at the source, allows commercial use, or the work is a US government work.
  - When the call is unclear, stop and ask the user. Don't decide alone.
  - No paid sources, no account sign-ups, and no new API keys without the user's yes.
  - Never spoof a user agent or use a headless browser to get past a block.
- **Size.**
  - Ask before any single pull over 5 GB, and before the total of new downloads passes 20 GB.
  - Stream and filter where you can, as `courtlistener.py` does.
- **Privacy.** No personal data beyond what is in the public record. Put the user's name or email in nothing sent to an outside service unless the user gives them for that purpose.
- **Graph claims stay descriptive.** No dollar figures or rates from real data in the demo (overview §7).
- **Repo hygiene.**
  - Never commit raw data, `.env` or `t3.json`.
  - Work on a new branch.
  - End commits with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - If you use subagents, use only Haiku.
  - Keep the unit tier green: `pytest -m "not postgres and not accounting and not legacy_local and not live"`, with 0 skips.

## Deliverables
1. The ranked source report.
2. New ingest modules with self-tests.
3. An updated `data/MANIFEST.md`.
4. A graph growth summary (nodes, edges, graded links, denominators, before vs after).
5. A tune-only training set with a dedup report.
6. A list of every decision you left for the user: licence calls, credentials, large downloads.
