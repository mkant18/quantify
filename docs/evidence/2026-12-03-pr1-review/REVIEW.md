# PR 1 review

Original head: daa4f8245e2e140cb17603a6d32190b618112836. Base: main 3c8e6ca397036cdbc9c63f102a32d2428571f545.

Merge blockers repaired:
- P1: PR conflicts with newer classifier-first matching and navigable graph on main. Preserve unrestricted CUAD classification, type-scoped retrieval, abstention, unusual-wording warnings and the newer graph; retain PR guide, review context, RoBERTa panel, consensus, heading stripping and paragraph splitting.
- P1: Reopen would bypass the existing hosted reviewer-token gate. Gate every review mutation, including reopen, and fail closed on Vercel if no write token is configured. Test both denial and authenticated transitions; preserve the existing serverless adapter and same-origin API.
- P2: The PR graph included rejected/none links and duplicated disputes per attribution. Preserve main graph deduplication and filtering, covered by real Postgres integration tests and graph browser checks.
- P2: Classifier-constrained retrieval was labeled independent cross-model verification. Describe the actual classifier-guided pipeline. Preserve the separate specialist panel as a comparison of model outputs.
- P2: Keyword fallbacks fabricated cosine similarities and could relabel another type's result. Remove invented similarities; explicitly identify keyword matches and synthetic demo outcomes. Preserve uncapped-before-cap keyword precedence.
- P2: URL-synced wording filters lost other choices after selecting a type. Populate choices from the overview and verify switching between Cap On Liability and Change Of Control through the built UI.
- P2: Review context implied the corpus contract was litigated and that decisions retrained models. Explain candidate wording links and synthetic baselines. Validate blank/invalid evidence ranges at the API boundary and respect the selected pattern version.

Validation: Python suite, production TypeScript/Vite build, Oxlint; existing graph browser regression (8 captures); built-app desktop/mobile guide and analyzer/filter checks; reviewer token denial and approve/reject/edit/reopen in a separate synthetic MemoryRepo API. Live database review rows were not changed.

Limitations: regression examples refined during development are not held-out accuracy evidence. Hosted deployment uses keyword fallback without a configured embedding worker; local heavyweight models are not running on Vercel. Numerical risk and loss estimates remain synthetic. Supabase data export and optional worker were retained from the existing release branch but were not executed or redeployed. Concurrent litigation work is excluded.

Final exact-commit and production results: see verification.json and production.json when completed. Full transient logs: .git/review-pr1/ in the owner checkout.
