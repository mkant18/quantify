# Future work: switch the embedder to Qwen3-Embedding-4B

**Status: deferred (Decision 51). On the back burner: revisit only AFTER the pilot is fully done (Michael, 2026-12-11).** The shipped embedder is the hosted Qwen3-Embedding-0.6B, matching the stored
vectors. Nothing here changes production until the gate below passes. The detailed build plan already exists:
`docs/implementation/2026-12-10/embed-4b-parallel/PLAN.md` (Gate 0, then Phase 1 v2 corpus, Phase 2 live shadow).

## Why consider it
- 4B scores about 4-5 points higher than 0.6B on the general MTEB averages (Qwen3-Embedding release; recheck the model card).
- Storage is not a cost: OpenRouter's `dimensions=1024` cut matches the `vector(1024)` columns. Embedding spend is cents
  (`qwen/qwen3-embedding-4b` is $0.02 per million tokens, `pipeline/spend.py`).
- The real cost is rebuilding everything derived from the vectors: `clause_instance.embedding`, wording families
  (`clause_pattern`, `clause_pattern_member`), their estimates, and re-tuning the 0.45 cluster cut and the 0.6 abstain cut,
  which were set on 0.6B similarity values and are uncalibrated.

## Why not yet
- Bake-off (`docs/setup/bakeoff-results.md`): 4B no better than 0.6B on any metric measured, about 5x slower locally.
  That test did not measure wording-family grouping.
- A 6-clause smoke at 1024 dims merged cap and uncapped liability into one family at threshold 0.5. The 0.6B test expects them to split.
- 4B is more semantic, and wording-family grouping needs surface-wording sensitivity. A downstream reranker and the
  Legal-BERT/Jev/ScaleDown cross-checks also absorb part of any embedding gap.

## Steps
1. **Gate 0 (about 1 hour, under $0.01).** Run `pipeline.eval.embed_compare --left stored --right openrouter` and record the
   Go/No-go numbers in the standby PLAN. No-go means stop and revisit when a labelled set or a new model exists.
2. **Labelled evaluation.** Gate 0 compares the spaces to each other, not to the truth. Build or obtain lawyer-labelled
   same-wording pairs (cap vs uncapped, change of control vs anti-assignment) and score both models on them. Without labels,
   do not switch.
3. **Version-2 corpus beside version 1** (standby PLAN Phase 1): export the 4B vectors, build `clause_pattern` version 2,
   choose the 4B threshold by scan, fit estimates v2. Version 1 and `clause_instance.embedding` stay untouched; rollback is a DELETE.
4. **Live shadow** (Phase 2): compute the 4B family beside the primary for real traffic and compare, with no change to the response.
5. **Cutover**, only if steps 1-4 hold: rebuild `clause_instance.embedding` with 4B, set `PATTERN_VERSION=2`,
   `PATTERN_EMBED_MODEL=qwen3-4b` and `LOCAL_EMBED_MODEL=openrouter`; the corpus guard then accepts the 4B embedder.
   Also move the stored reference index (`api/reference_index.py`, currently pinned to local 0.6B) to the same model.

## Risks to check at step 3
- OpenRouter routes to different providers; vectors can vary in the third decimal. Pin a provider or probe 20 texts twice.
- The 6-clause smoke result: if cap and uncapped merge again at every sane threshold, 4B is a no-go for family grouping,
  whatever the benchmark says. It may still suit the reference-retrieval lane, which is a different task.
