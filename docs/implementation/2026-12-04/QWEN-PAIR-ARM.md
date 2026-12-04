# Qwen pair development comparison

Run qwen_pair first. It replaces the BGE scorer with the pinned Qwen reranker and retains the evidence documents, instructions already used by the Qwen adapter, six candidates per dense lane, source eligibility, one reference per case and three-case return limit. The support document remains the published reviewed issue, similarity basis and exact quote. The second document remains the published material-differences text. The draft is the query for both. Keep eligible frozen hits.

Use the existing contract drafting instruction with the card-format system and assistant text. Compute raw yes-minus-no for each pair. Support must be at least zero and support minus differences must be strictly positive. Rank by support, composite cosine and stable reference key. A missing, oversized, non-finite or unscored pair cannot add the reference. Each reference receives its own decision.

Offline CPU float32, batch two, one resident scorer, final-position logits, and no generation or KV cache. Count all input tokens supplied to the model, including prefix and suffix. The 1024-token Qwen limit replaces the model-specific 512-token BGE limit. Keep the four-clause per-request or declared multipart allowance, existing serialized access, half-second queue wait and 65-second elapsed guard before each batch. A started batch cannot be interrupted. Record the raw margins, actual full-pair lengths, device, dtype, time, oversize and scored pair counts, and process peak working set. Check memory before launch.

First run the unchanged seven-input wording_dev split through matched real /score and /analyze endpoints. Preserve all raw results, exact required reference and nearest forbidden contrasts, existing hits and new safety errors. Require no introduced safety errors and at least one additional supported Check group with no loss of previously successful supported groups. Compare cold and warm times and keep known availability and partial reasons explicit. A failed result leaves qwen_pair disabled. Consider the proposed separately registered qwen_joint arm only after the pair result is recorded. No reserved inputs are involved. For the later engineering check, use the exact already exposed ex_113 and ex_112 with their existing case and source judgments.

The independent heading repair uses the existing six-word /analyze threshold on /score too. Inputs under six words skip matching, classification and retrieval and return none/not_checked with too_short. This explicitly corrects the protected path for short segments. Six words still enter matching. Real browser evidence predates this repair, and the API boundary test exercises the new behavior.

After committing the application and evaluator, freeze a new run and verify the resulting sealed manifest before any weighted inference.

    $quantifyPython = 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe'
    $evidence = 'docs/implementation/2026-12-04/runs'
    & $quantifyPython -B -m eval.preflight --run wording-qwen-pair-01 --split wording_dev --policy qwen_pair --index "$evidence/prepare-fields-01/index.npz"
    & $quantifyPython -B -m eval.implementation_regression --manifest "$evidence/wording-qwen-pair-01/manifest.json"

Use a fresh run name after interruption. Preserve failed simple and BGE comparison directories.
