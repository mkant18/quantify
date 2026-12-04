# Litigation research corpus — 3 December 2026

This is the portable, reviewable research package. Original local downloads remain under `data/research/litigation-2026-12-03`; the large FJC raw caption leads and all 510 full contract exports are intentionally not duplicated here. Public source URLs, retained observations, search limitations and source hashes accompany the research. CUAD annotations and excerpts are attributed to The Atticus Project's CUAD v1 dataset, CC BY 4.0; see `data/MANIFEST.md` for dataset provenance and underlying-contract licensing limits.

`canonical-results.json` and `coverage.csv` cover all 510 contracts. `monetary-events.csv` distinguishes claims, obligations, payments and other non-additive amounts. Raw worker batches are `results-NN.json` and `deep-results-NN.json`. `curated-cases.json`, `deep-curated-cases.json` and the independent `verified-matches.json` determine publication; worker self-assessments never do. `verified-sources` contains retrieved court documents and hash-checked texts, including the signed Azul order and the separate proposed order.

The exact-contract pass found 14 supported connections across 12 contracts, 10 candidate contracts and 488 contracts without a verified public match. The 14 include seven court proceedings and separately labeled bankruptcy, arbitration and private resolutions. The 510 receipt gates establish retained research coverage; they do not prove legal accuracy or absence of other litigation. Grouped response URLs are not assigned to individual searches unless separately examined. See the narrative report one directory above and `docs/evidence/2026-12-03-litigation-research/DEEP-VERIFY.md` for the earlier pass's scope and verification.

The [analogous case report](analogous/REPORT.md) and `analogous` subdirectory add separately reviewed judicial cases compared with specific stored CUAD clauses. Those are different agreements and parties. An analogy is a research judgment, not an adjudicated defect, an exact-contract match or a predictive loss estimate. Unlinked contracts and unexamined precedents remain open research work. A reported award does not prove payment; sources and procedural limits control the interpretation of each monetary event.

## Reproduce on the existing CUAD database

From the repository root, using the project Python environment:

```powershell
python docs/research/litigation-2026-12-03/verify-package.py
python -m pipeline.ingest.migrate
python -m pipeline.ingest.litigation_research --directory docs/research/litigation-2026-12-03
python -m pipeline.ingest.analogous_litigation --directory docs/research/litigation-2026-12-03/analogous
python docs/research/litigation-2026-12-03/audit-expanded.py
python docs/research/litigation-2026-12-03/build-report.py
python docs/research/litigation-2026-12-03/analogous/build-report.py
```

`contract-identities.json` locks numeric contract IDs to external dataset identities; the importer fails before research writes if that mapping differs. Analogies additionally require the exact clause ID, contract identity, type and full text. The separate review is bound to a hash of the entire curated case, so a changed holding or comparison requires review again. Text paths are relative to this package. Import twice to check idempotence; existing outcome, estimate and attribution rows are not modified. Do not apply these IDs to an unrelated database.

No paid docket access was used. Missing docket documents, redacted settlements, payment evidence and appeal histories remain explicit gaps. Local graph verification is not a hosted deployment or proof of exhaustive case discovery.
