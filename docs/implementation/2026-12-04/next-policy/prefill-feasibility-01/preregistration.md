# Grounded prefill feasibility gate 01

Measure the serial prefill component of the tested grounded Check architecture on this Windows host before investing in output-format repair. The target is the original 3.0-second warm Check budget. Prior grounded endpoint traces observed final prompt lengths of 700 and 941 tokens. The gate uses those lengths with fixed placeholder content and makes no semantic judgments.

Use the sealed wording-grounded-02 manifest for model, runtime environment, and application-source identity. Use its cached Qwen3-1.7B revision with the existing local engine loader. Run CPU float32, serial batch one, with KV cache enabled and logits for the last position only, matching the installed greedy generation prefill. Leave the native torch thread settings alone and set the same OMP and MKL environment from the sealed run. Set the paid cap to zero and block network connections. No methods for generation, decoding outputs, or provider access are called.

Construct six placeholder prompts per length. Use the registered chat template and thinking-disabled generation prefix. Use five fields of fixed placeholder strings with a pair ordinal. Encode the fixed filler phrase without special tokens, repeat its token IDs, and take exactly the needed prefix. Insert those IDs immediately before the user turn terminator. Keep every original template token. The helper records final token counts and SHA-256 of the decoded input text and exact token IDs. Decoding here is only for input receipt hashing. There is no generated text, so no output text hash applies.

Load the model once. Run one warmup forward at 700 tokens, then three six-forward unions at 700 and three six-forward unions at 941, in that order. Use a fresh KV cache on every forward. Record wall duration per call and per union, torch thread counts, package versions, cold load time including runtime snapshot verification, and resident memory. Exclude prompt preparation and result serialization from union wall time. Build the create-once output file beside this preregistration. Do not run while the active grounded endpoint processes are using the model.

If every measured union exceeds 3.0 seconds before embedding, ranking, and generation, stop work on a constrained decoder for this sampled serial architecture. If at least one union meets the target, the gate is inconclusive about end-to-end feasibility. Neither result qualifies other hardware or execution strategies. A failed or partial benchmark has no timing verdict.

Run only after the helper and preregistration are committed and the root agent has authorized the weighted prefill check. Use the project Python and a unique JSONL filename in this directory.

From the isolated worktree, after the owner clears the active runners:

```powershell
& 'M:/Coding_Projects/quantify/.venv/Scripts/python.exe' -B docs/implementation/2026-12-04/next-policy/prefill-feasibility-01/prefill.py result-01.jsonl
```
