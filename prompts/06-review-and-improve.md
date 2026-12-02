# Prompt 06: review the specialist-model demo and propose improvements

Paste everything below the line into a new Claude Code session opened on the `quantify` repo.

---

You are reviewing the Quantify demo that prompt 05 built, and proposing what to improve or change next. This is a review session: read, run and measure, then write recommendations. Do not change product code, schema or data unless I approve a specific change in chat. Scratch scripts and the review document are fine.

## What Quantify is

Quantify flags risky contract clauses. It matches a clause to a "wording family" of real clauses (CUAD) and shows how often that kind of clause leads to disputes, and how costly they are, with intervals. A review queue lets a lawyer confirm model-proposed links between real dispute decisions (ASBCA) and clause types. Those confirmed links are what will replace today's SYNTHETIC outcome numbers.

## State on 2026-12-02 (verified at the time; check again before relying on it)

- `main` is at `fdcbb39` (pushed to `origin/main`). Work goes on a new branch from `main`; push nothing without asking.
- The stack:
  - **Postgres 16 + pgvector** in Docker (`infra/docker-compose.yml`, container `infra-db-1`). Migrations 0001–0004.
  - **Data loaded:** 1,140 sources, 515 contracts, 71,251 clauses, 1,222,005 disputes.
  - **API:** FastAPI on :8000 (`api/`).
  - **Web app:** React/Vite on :5173 (`web/`).
  - **Word add-in:** `addin/`. It builds but has never been run inside Word.
- The demo runs end to end:
  - **Check a clause:** the text is embedded with Qwen3-Embedding-0.6B and matched to the nearest of 153 wording-family patterns, abstaining below cosine 0.6. The page shows the typical clause, a template diff, and dispute-rate and loss intervals. Those intervals come from SYNTHETIC outcomes, labelled as such.
  - **Review queue:** 18 Jev link proposals from ASBCA decisions, each with a verbatim evidence span and a Jev money-at-stake band. Approve, reject and edit persist.
- **Tests:** 95 pass with `pytest -q`. The web and add-in builds are clean.

## Read first, in this order

1. `docs/evidence/2026-12-02-specialist-models/VERIFY.md`: the review packet. It has the claims table (11 pass, 7 partial, 1 not run), screenshots, diff audit and a not-verified list.
2. `docs/setup/specialist-bakeoff-results.md`: every bake-off and the pick for each job.
3. `docs/setup/decisions.md`: decisions 14–32 and the model licence table.
4. `docs/setup/runbook.md`: how to run everything, plus "Start here" and "What works today".
5. `docs/research/15-models-stack-data-synthesis.md` (the plan), `docs/research/10-specialist-models-reading.md`, `docs/research/11-specialist-models-similarity-stats.md`, and `data/MANIFEST.md`.
6. The code paths behind the demo:
   - `api/repo.py`, `api/main.py`
   - `pipeline/link/patterns.py`, `propose.py`, `severity.py`
   - `pipeline/stats/estimates.py`, `synthetic.py`
   - `pipeline/models/systemone.py`, `embed.py`, `explain.py`, `extract_local.py`, `encoder_cls.py`
   - `web/src/App.tsx`

## Known gaps and weak spots (start here, but look for others)

- **Outcomes are SYNTHETIC.** No public data links clauses to disputes with outcomes (decision 19). The path to real numbers runs through confirmed review-queue links.
- **Link proposals are unchecked.** One (ASBCA 62938) looks like a weak match. There is no gold set for linking.
- **Severity bands are judged only against a weak silver label:** the largest dollar figure in the excerpt, which often catches contract values. Jev agrees 54.6% exactly, versus 33.1% for always guessing the commonest band.
- **Pattern clustering is uncalibrated:** a cosine cut of 0.45 and an abstain threshold of 0.6, with no lawyer-labelled same-pattern pairs (decision 18).
- **The clause-type encoders aren't used by the demo.** Fine-tuned Legal-BERT is the pick (micro-F1 0.869 LEDGAR, 0.798 CUAD; saved in `data/derived/models/`), but `/score` gets the type from the matched pattern.
- **Extraction:**
  - NuExtract-2.0-2B and Qwen3-1.7B strict-JSON were running full bake-offs when this prompt was written. Check `data/derived/bakeoff/extract-nuextract2.json` and `extract-qwen3-1.7b-json.json`. If they're complete, compare them with GLiNER2 (party F1 0.805) and record them.
  - Extraction isn't wired into any user-facing flow.
- **Data gaps (decision 27):**
  - CBCA decision PDFs aren't parsed.
  - 71 CourtListener rows are broken.
  - EDGAR isn't pulled (`EDGAR_USER_AGENT` is a placeholder).
- **Backends not run:** ScaleDown (expired OpenRouter key), Kanon (no `ISAACUS_API_KEY`), DeBERTa, Lawma and Saul.
- **No significance tests.** ACORD has 56 queries; every bake-off is a single run on a shared GPU.
- **API stability:** the API process once exited by itself with code −1. Its log shows another local tool sending MCP requests to :8000.

## What to do

1. Check the state above by running it:
   - `docker ps`, then `pytest -q`.
   - Start the API and web app (`.claude/launch.json` has both).
   - Run `web/scripts/verify-specialist-models.mjs` (it approves one queue row; restore it with `web/scripts/restore_review_row.py <id>`).
   - Say what differs from the state above.
2. Review the results for soundness:
   - Are the bake-off protocols fair (same items for each system, no leakage, sensible baselines)?
   - Are the picks justified by the margins?
   - Which numbers could mislead a viewer of the demo?
   - Spot-check raw outputs in `data/derived/bakeoff/`. For example, read 10 link proposals and 10 severity bands against their decision text and say how many look right.
3. Review the code for bugs, fragile spots and dead code along the demo paths. Use `/code-review` or the `ponytail-audit` skill if helpful; read the diff since `1348a64` for this work.
4. Propose improvements, ranked by value for effort. Cover at least:
   - the fastest credible route from SYNTHETIC to real outcome numbers;
   - building a small gold set (links, same-pattern pairs, severity) and who labels it;
   - calibrating the pattern and abstain thresholds;
   - whether to wire Legal-BERT and extraction into the product, and how;
   - the demo UX for a first-time viewer (what a lawyer or buyer needs to see);
   - add-in readiness;
   - what to cut.

   For each proposal give the change, why, the expected effect, the cost (time, money, downloads), the risk, and how you'd measure that it worked.
5. Write the result to `docs/setup/review-2026-12.md`:
   - a one-paragraph verdict;
   - the findings, most serious first, each with evidence (file:line or data file plus what you saw);
   - the ranked proposals;
   - a not-checked list.

   Then end your turn with a short summary and ask which proposals to implement.

## How to work

- Plain Canadian English; lead with the answer. Label assumptions.
- Use `michael-evidence-reviewer` to check the review document against these instructions before you report it.
- Dispatch helpers as `lean-worker` (sonnet for code, haiku for chores), with only the inputs they need.

## Hard limits (unchanged from prompt 05)

- No accounts, sign-ups, trials, new API keys, spending or cloud resources. The one exception is metered Jev calls under `doppler run -p quantify -c dev --`; keep them under $1 and report the spend.
- Use keys only if they're already in `.env` or Doppler `quantify/dev`.
- Licence-gate every download and record it in `data/MANIFEST.md`.
- EDGAR only with a real `EDGAR_USER_AGENT`, at 10 requests/second or less.
- Downloads are untrusted: read them with `python -I`.
- No system-wide installs.
- Stop and ask before:
  - any single download over 5 GB;
  - total new downloads above 20 GB;
  - anything that touches Word, the registry or the Windows trust store.
- Never use `docker compose --remove-orphans`: other containers on this machine belong to another project.
