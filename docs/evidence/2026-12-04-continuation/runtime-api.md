# Runtime precedent API repair

Scope: `api/repo.py`, `api/main.py`, `api/litigation.py`, and runtime API regressions. No provider calls or production writes.

- The isolated scratch fixture returns `clause_instance.embedding` as a string on its cold, unregistered connection. `load_published_analogies` reads `embedding::real[]`, which yields numeric arrays without registering pgvector. The `/score` regression verifies the connection still returns strings after the request, so pattern matching did not register pgvector first.
- `/score` and `/analyze` now return precedent results consistently, including `[]` when skipped or empty. Results identify the reviewed reference clause and set `comparison_scope: reviewed_reference_clause`, `draft_analysis: false`; analogous cases remain different-agreement relationships.
- Retrieval timing is recorded as `precedent_retrieval` within the metered request and the correct clause context. Skips and misses record reasons. Clause type is resolved and filtered before embeddings; no high-similarity type override remains.
- Embedding batches are cached only on the current `spend.Run`, keyed by embedder identity and input texts. Valid 402 fallback is reused instead of retried. Model/untrusted-vector failures keep the sanitized 503 behavior; query and reference retrieval vectors must be finite, compatible 1024-dimensional vectors.
- Targeted evidence: `runtime-api-pytest.txt` records 24 passed for the precedent API and API trace suites. Three previously failing fake-dimension tests pass after relaxing `_embed`'s generic batch check; precedent retrieval still enforces the stored 1024-dimensional contract.
- Asynchronous provider work is registered on the active spend run before waiting (`jev`, `key_terms`). Response spend and trace share one locked completion snapshot. `cost_complete` is false with incomplete/partial/unpriced usage; `pending_stages` identifies timed-out work. Work completing after the spend snapshot remains explicitly incomplete.
- Follow-up evidence: `runtime-async-targeted.txt` records 86 passed across precedent/API traces, the two changed repository trace-path cases, the three fake-embedder cases, and spend/trace tests. A synchronized blocked-future test verifies response and trace report `key_terms` pending at timeout and do not relabel late completion as complete.

No semantic evaluation examples were added; fixture wording covers pgvector serialization and API-boundary behavior only.

Limitations: no paid provider behavior was exercised. Late usage is not recovered or persisted; the request remains marked incomplete. Other asynchronous `/specialists` futures are outside the Jev/key-term tracking scope.
