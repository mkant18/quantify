# Prompt 07: finish the ScaleDown bake-offs and carry the demo forward

Paste Part A into a new Claude Code session opened on `M:\Coding_Projects\quantify`, then paste Part B as `/goal`. Prompt 06 (`prompts/06-review-and-improve.md`) is a separate review session; run it after this one.

---

## Part A: session brief

Continue the Quantify specialist-model demo from `main`. Lead with the answer in plain Canadian English. Use TDD for new logic. Record each judgement call in `docs/setup/decisions.md`. Before you report done, run the `verify-plus` skill and have `michael-evidence-reviewer` check the packet.

### State on 2026-12-02 (verified then; check again)

- `main` = `origin/main`: every branch is merged in, and there are no other worktrees. Work on a short branch from `main`, fast-forward `main` when done, and push. Leave no worktree behind.
- **Main checkout:** has `.venv` (uv, Python 3.13, CUDA torch), `web/node_modules`, `addin/node_modules` and `.env`.
- **Postgres:** Docker container `infra-db-1`, migrations 0001–0004. Never use `--remove-orphans`.
- **Running it:** start the API and web app from `.claude/launch.json`. `pytest -q` gives 98 passed.
- **The demo works end to end:**
  - Check a clause: embedding match to a real CUAD wording family, with SYNTHETIC outcome intervals labelled as such.
  - Abstain on unrelated text.
  - Review queue: 18 Jev link proposals from ASBCA decisions, each with a Jev money-at-stake band; approve, reject and edit persist.
- **Evidence:** `docs/evidence/2026-12-02-specialist-models/VERIFY.md`.
- **Results and picks:** `docs/setup/specialist-bakeoff-results.md`. Decisions 14–34 are in `docs/setup/decisions.md`.

### Keys (Doppler project `quantify`, config `dev`; run keyed code under `doppler run -p quantify -c dev --`)

- `TYPESAFE_API_KEY`: Jev, pinned to `jev-1.14.0`.
- `OPENROUTER_API_KEY`: a working key, OpenRouter key name "jev-germany" (`sk-or-v1-941...904`), restricted to ScaleDown models, $10 monthly credit limit (decision 34). Never print key values.
- No `ISAACUS_API_KEY` (Kanon) and no frontier-LLM key.

### The job: make ScaleDown run, then measure it

ScaleDown now accepts the key but rejects both request formats the code sends (HTTP 400):

1. **`scaledown/extract`** (OpenRouter `POST /api/v1/chat/completions`) needs one of two things:
   - a `response_format` of `{"type": "json_schema", "json_schema": {"name": ..., "schema": {"type": "object", "properties": {...}}}}`, where the schema properties describe the entities; or
   - `provider.options.scaledown.entities`, mapping each entity name to its definition.

   Fix `ScaleDownExtractor` in `pipeline/models/extract_local.py`:
   - Send a schema with properties `parties`, `dates`, `amounts` and `outcome`.
   - Probe one call first to see the response shape; it was not captured. One probe with this format (`strict: true`) timed out after 60 s with no reply, so allow about 180 s and try once without `strict`, or with `provider.options.scaledown.entities`, before concluding anything. The `HttpTransport` timeout is 120 s.
   - Map the reply onto the common payload (`validate_payload`, then `check`) so every party, date and amount is checked verbatim against the source.
   - Update the fake-transport tests in `pipeline/tests/test_extract_local.py`.
   - Then run `bakeoff_extract --backend scaledown-extract --limit 3`, then the full run.
   - Compare with GLiNER2 (party F1 0.805, date F1 0.660, 0.09 s/doc; the current pick), NuExtract (0.778 / 0.763) and Qwen3-1.7B (0.776 / 0.780; only 78% of its amounts are verbatim).
2. **`scaledown/classify-1`** (`POST /api/alpha/decisions`) needs choice `criteria` as a record (label to description), not a list. The error was "expected record, received array" at `questions.<id>.criteria`.
   - Fix `choice()` in `pipeline/models/systemone.py`.
   - Check that Jev still accepts the record form: `pipeline/link/propose.py` already sends Jev a record for roles. Laya's `render_options` must handle it too. Add a test.
   - Then run the same frozen samples as the other models:
     - `bakeoff_cls --dataset ledgar --backends scaledown-classify`;
     - the same with `--dataset cuad`;
     - `--dataset cuad-presence`.
   - Compare with fine-tuned Legal-BERT (micro-F1 0.869 LEDGAR / 0.798 CUAD; the pick), Jev (0.743 / 0.772; presence AUROC 0.985) and Laya.
   - Optionally, the severity bake-off: `python -I -m pipeline.link.severity --backend scaledown-classify --bakeoff 200`. That needs a `get_client` entry; check it works with a Score question.
3. **`scaledown/summarize`:** decide whether it adds anything over the template explainer (decision 29). Build it only if it does, and record why either way.
4. Record every result in `specialist-bakeoff-results.md`, change a pick only when the margin justifies it, and update the evidence packet (R11b) and the runbook.

### Also worth doing if time allows (ask before anything large)

- Wire the picked Legal-BERT clause-type classifier into `/score` as a cross-check on the pattern's type, and show disagreement.
- Show GLiNER2 extraction (parties, dates, verbatim amounts) for a pasted clause or decision in the web app.

### Hard limits

- **No new accounts, sign-ups, trials or API keys.** Spending only as metered calls on the existing Jev and OpenRouter keys; keep the session under $2 and report the spend.
- **Downloads:** licence-gate every one and record it in `data/MANIFEST.md`. Stop and ask before any single download over 5 GB, or before total new downloads go above 20 GB.
- **Untrusted data:** read downloads with `python -I`.
- **No system-wide installs.**
- **Never touch Word, the registry or the Windows trust store.** The add-in sideload is Michael's.
- **EDGAR:** only with a real `EDGAR_USER_AGENT`.
- **Push only `main`.**

### Out of this session's reach (report, don't block on them)

- Running the add-in inside Word (Michael's sideload).
- A lawyer reviewing the 18 link proposals. Until then, outcome numbers stay SYNTHETIC (decision 19).

---

## Part B: `/goal`

```
/goal ScaleDown extract and classify-1 run against the existing bake-offs on the same samples, with results recorded and the demo still working. Done when: (1) ScaleDownExtractor sends a json_schema response_format, maps replies through validate_payload/check, and the full bakeoff_extract --backend scaledown-extract run has written extract-scaledown-extract.json; (2) systemone.choice sends criteria as a record, Jev and Laya still pass their tests, and bakeoff_cls has scaledown-classify rows for ledgar, cuad and cuad-presence; (3) specialist-bakeoff-results.md, decisions.md, the runbook and VERIFY.md are updated with the numbers and any pick changes; (4) pytest -q passes, web and addin build, and web/scripts/verify-specialist-models.mjs passes against the live API (restore the approved row after); (5) a verify-plus packet exists and michael-evidence-reviewer has checked it; (6) everything is on main and pushed, with no worktree left. Keyed code runs under doppler run -p quantify -c dev; total spend under $2. Out of scope, and not blockers: the Word sideload and lawyer review.
```
