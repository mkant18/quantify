# Specialist-model bake-off (prompt 05, 2026-12-02)

Policy: each job uses the smallest task-specific model that wins on held-out data. A frontier LLM is only a baseline or fallback, and no frontier key exists, so none ran. Raw results are in `M:/Coding_Projects/quantify/data/derived/bakeoff/`. Keyed runs used `doppler run -p quantify -c dev --`.

**Short answer** (details per job below):

| Job | Pick for the demo | Runner-up / note |
|---|---|---|
| Embed | Qwen3-Embedding-0.6B | Unchanged. On ACORD with the corrected protocol it scores 0.634 graded nDCG@10. |
| Rerank | bge-reranker-v2-m3, on top 50 | About +5 points of nDCG@10 for 1.5 s per query. Qwen3-Reranker-0.6B scores slightly higher but is 8 times slower. 56 queries; no significance test. |
| Clause presence (yes/no) | Jev (`jev-1.14.0`) | Laya is well behind (AUROC 0.73 vs 0.99). |
| Clause type | PENDING: fine-tuned encoder vs Jev | See the table. |
| Segment | Rules splitter with inline headings | Kanon 2 Enricher needs `ISAACUS_API_KEY`; it skipped. |
| Extract | PENDING | |
| Link (dispute to clause) | Retrieval + Jev noul and role, then a lawyer | No gold exists; proposals go to the review queue. |
| Explain | PENDING | |

## Embed and rerank: ACORD (56 test queries, ranking each query's rated pool of about 1,083 clauses; decision 24)

| System | nDCG@10 graded | nDCG@10 binary | First-stage Recall@50 | s/query |
|---|---|---|---|---|
| Qwen3-Embedding-0.6B | 0.634 | 0.884 | 0.782 | 2.1 (includes embedding the corpus) |
| + bge-reranker-v2-m3 (top 50) | 0.686 | 0.903 | | 1.5 |
| + Qwen3-Reranker-0.6B (top 50) | 0.699 | 0.929 | | 12.5 |
| BGE-M3 | 0.571 | 0.806 | 0.668 | 2.2 |
| + bge-reranker-v2-m3 (top 50) | 0.660 | 0.865 | | 2.4 |

Ranked across the whole corpus, as in `bakeoff-results.md`, Qwen3-0.6B scores 0.141 and the rerankers add about 1 point. Unrated clauses fill the top 10 there and count as irrelevant. For reference, the paper's BM25 baseline scores 54.0. These are single runs on a shared GPU, so the times are rough. With 56 queries, the reranker gains are not tested for significance.

## Not run, and why

| Backend | Reason |
|---|---|
| ScaleDown classify-1, extract, summarize (OpenRouter) | The key copied from `carrier-ops/dev` returns HTTP 401 "API key expired". The backend skips with that message. |
| Kanon 2 Embedder, kanon-2-reranker, Kanon 2 Enricher, Kanon universal classifier | No `ISAACUS_API_KEY`. |
| Lawma 8B, Saul-7B-Instruct | Over the download limits; decision 16. |
| Frontier LLM baseline (Anthropic, OpenAI) | No key in `.env` or Doppler `quantify`. |
